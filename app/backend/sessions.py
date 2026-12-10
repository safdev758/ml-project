"""The timed offline RL session as run by the app, and its scheduler."""
import json
import threading
import traceback
from datetime import datetime

import joblib
import numpy as np
import pandas as pd
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from src.data.schema import DRUG_CLASSES, CONTEXT_DIM
from src.rl import offline_session
from app.backend import ml
from app.backend.db import SessionLocal, Feedback, PolicyVersion, Setting, Treatment, TrainingSession
from app.backend.paths import POLICY_DIR, SESSIONS_DIR

scheduler = BackgroundScheduler()
_run_lock = threading.Lock()

DEFAULT_SETTINGS = {"schedule_hour": "2", "schedule_minute": "0", "min_new_marks": "20", "min_per_action": "5"}


def get_settings(db):
    s = {r.key: r.value for r in db.query(Setting).all()}
    return {**DEFAULT_SETTINGS, **s}


def active_policy(db):
    pv = db.query(PolicyVersion).filter_by(status="active").first()
    return pv, ml.load_policy(pv.path)


def collect_logs(db):
    rows = (db.query(Feedback, Treatment).join(Treatment, Feedback.treatment_id == Treatment.id).all())
    X, a, r, p, allowed, acc, meta = [], [], [], [], [], [], []
    for fb, tr in rows:
        rec = tr.visit.recommendation
        if rec is None or tr.drug not in DRUG_CLASSES:
            continue
        X.append(rec.context)
        a.append(DRUG_CLASSES.index(tr.drug))
        r.append(fb.reward)
        accepted = tr.drug == rec.suggested
        p.append(rec.propensity if accepted else 0.0)
        allowed.append(rec.allowed)
        acc.append(accepted)
        meta.append({"visit_id": tr.visit_id, "drug": tr.drug, "reward": fb.reward, "accepted": accepted,
                     "reviewed_at": fb.reviewed_at.isoformat()})
    d = len(X[0]) if X else CONTEXT_DIM
    logs = {
        "X": np.array(X, float).reshape(-1, d), "action": np.array(a, int), "reward": np.array(r, float),
        "propensity": np.array(p, float), "allowed": np.array(allowed, bool).reshape(-1, len(DRUG_CLASSES)),
        "accepted": np.array(acc, bool),
    }
    return logs, pd.DataFrame(meta)


def run_session(trigger="schedule"):
    if not _run_lock.acquire(blocking=False):
        return None
    db = SessionLocal()
    ts = TrainingSession(trigger=trigger, started_at=datetime.now())
    db.add(ts)
    db.commit()
    try:
        cfg = get_settings(db)
        last = (db.query(TrainingSession).filter(TrainingSession.id != ts.id, TrainingSession.status != "failed")
                .order_by(TrainingSession.started_at.desc()).first())
        since = last.started_at if last else datetime.min
        n_new = db.query(Feedback).filter(Feedback.reviewed_at > since).count()

        logs, meta = collect_logs(db)
        folder = SESSIONS_DIR / ts.started_at.strftime("%Y-%m-%d_%H%M%S")
        folder.mkdir(parents=True, exist_ok=True)
        meta.to_csv(folder / "logs.csv", index=False)
        np.savez(folder / "logs.npz", **logs)

        cur_pv, cur = active_policy(db)
        result, new_policy = offline_session.run(
            logs, current_policy=cur, prior=ml.warm_prior(), prior_weight=0.2, n_new=n_new,
            min_new=int(cfg["min_new_marks"]), min_per_action=int(cfg["min_per_action"]))
        (folder / "result.json").write_text(json.dumps(result, indent=2, default=float))

        ts.n_new, ts.n_logs = n_new, len(logs["action"])
        ts.status, ts.reason = result["status"], result["reason"]
        ts.candidates = json.loads(json.dumps(result.get("candidates", []), default=float))
        if new_policy is not None:
            v = (db.query(PolicyVersion).order_by(PolicyVersion.version.desc()).first().version) + 1
            path = POLICY_DIR / f"policy_v{v}.joblib"
            joblib.dump(new_policy, path)
            b = result["best"]
            db.query(PolicyVersion).filter_by(status="active").update({"status": "archived"})
            db.add(PolicyVersion(version=v, family=b["family"], params={k: b[k] for k in ("eps", "alpha", "v", "lam") if k in b},
                                 path=str(path), status="active", ips=b["ips"], snips=b["snips"], dr=b["dr"],
                                 dr_low=b["dr_low"], dr_high=b["dr_high"], n_samples=ts.n_logs,
                                 note=f"promoted by session {ts.id}"))
            ts.promoted_version = v
        if result.get("current") and cur_pv is not None and cur_pv.dr is None:
            c = result["current"]
            cur_pv.ips, cur_pv.snips, cur_pv.dr, cur_pv.dr_low, cur_pv.dr_high = c["ips"], c["snips"], c["dr"], c["dr_low"], c["dr_high"]
        ts.log = f"{n_new} new marks, {ts.n_logs} marked visits in total. {result['reason']}"
    except Exception:
        ts.status, ts.reason, ts.log = "failed", "error, see log", traceback.format_exc()
    finally:
        ts.ended_at = datetime.now()
        db.commit()
        db.close()
        _run_lock.release()
    return ts.id


def schedule(db):
    cfg = get_settings(db)
    trig = CronTrigger(hour=int(cfg["schedule_hour"]), minute=int(cfg["schedule_minute"]))
    if scheduler.get_job("nightly"):
        scheduler.reschedule_job("nightly", trigger=trig)
    else:
        scheduler.add_job(run_session, trig, id="nightly", kwargs={"trigger": "schedule"})
    if not scheduler.running:
        scheduler.start()


def next_run():
    job = scheduler.get_job("nightly")
    return job.next_run_time.isoformat() if job and job.next_run_time else None
