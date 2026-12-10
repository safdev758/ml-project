"""Sucèdre API. Run:  uvicorn app.backend.main:app --reload   (from the project root)"""
import threading
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

import numpy as np
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ValidationError
from sqlalchemy import text

from src.data.schema import DRUG_CLASSES, DRUG_LABELS, SUBTYPES
from src.rl.safety import DEFAULT_RULES, OPS
from app.backend import ml, sessions
from app.backend.db import (SessionLocal, init_db, Doctor, Patient, Visit, Recommendation, Treatment, Feedback,
                            DrugClass, SafetyRule, PolicyVersion, TrainingSession, Setting)
from app.backend.paths import FRONTEND_DIST


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def seed():
    """First start only. Each seeded row has a screen to edit, hide or delete it."""
    db = SessionLocal()
    if not db.query(Doctor).count():
        db.add(Doctor(name="Admin", email="admin@sucedre.local", role="admin"))
    if not db.query(DrugClass).count():
        for k in DRUG_CLASSES:
            db.add(DrugClass(key=k, name=DRUG_LABELS[k]))
    if not db.query(SafetyRule).count():
        for r in DEFAULT_RULES:
            db.add(SafetyRule(**r))
    for k, v in sessions.DEFAULT_SETTINGS.items():
        if not db.get(Setting, k):
            db.add(Setting(key=k, value=v))
    if not db.query(PolicyVersion).count():
        path = ml.install_v1()
        db.add(PolicyVersion(version=1, family="linucb", params={"alpha": 0.5, "lam": 1.0}, path=str(path),
                             status="active", note="warm start from simulated visits (no real marks yet)"))
    db.commit()
    sessions.schedule(db)
    db.close()


@asynccontextmanager
async def lifespan(app):
    init_db()
    seed()
    yield
    if sessions.scheduler.running:
        sessions.scheduler.shutdown(wait=False)


app = FastAPI(title="Sucèdre", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# ---------- serializers ----------
def ser_patient(p: Patient):
    last = p.visits[-1] if p.visits else None
    return {"id": p.id, "code": p.code, "sex": p.sex, "birth_year": p.birth_year, "archived": p.archived,
            "created_at": p.created_at.isoformat(), "n_visits": len(p.visits),
            "last_visit": last.date.isoformat() if last else None,
            "last_subtype": max(last.subtype_probs, key=last.subtype_probs.get) if last and last.subtype_probs else None}


def ser_visit(v: Visit):
    rec, tr = v.recommendation, v.treatment
    fb = tr.feedback if tr else None
    return {
        "id": v.id, "patient_id": v.patient_id, "patient_code": v.patient.code, "doctor_id": v.doctor_id,
        "date": v.date.isoformat(), "inputs": v.inputs, "features": v.features,
        "subtype_probs": v.subtype_probs, "subtype_model": v.subtype_model,
        "stability": ml.subtype_model().stability,
        "recommendation": None if rec is None else {
            "policy_version": rec.policy_version, "scores": rec.scores, "suggested": rec.suggested,
            "propensity": rec.propensity, "allowed": rec.allowed, "masked": rec.masked},
        "treatment": None if tr is None else {"id": tr.id, "drug": tr.drug, "accepted": tr.accepted, "note": tr.note,
                                              "created_at": tr.created_at.isoformat()},
        "feedback": None if fb is None else {"id": fb.id, "reward": fb.reward, "comment": fb.comment,
                                             "reviewed_at": fb.reviewed_at.isoformat()},
    }


def ser_policy(p: PolicyVersion):
    return {c.name: (getattr(p, c.name).isoformat() if isinstance(getattr(p, c.name), datetime) else getattr(p, c.name))
            for c in PolicyVersion.__table__.columns}


def ser_session(s: TrainingSession, full=False):
    d = {c.name: (getattr(s, c.name).isoformat() if isinstance(getattr(s, c.name), datetime) else getattr(s, c.name))
         for c in TrainingSession.__table__.columns}
    if not full:
        d.pop("candidates", None)
    return d


def simple(obj):
    return {c.name: getattr(obj, c.name) for c in obj.__table__.columns}


# ---------- auth (prototype: sign in by email, no password) ----------
class Login(BaseModel):
    email: str


@app.post("/api/auth/login")
def login(body: Login, db=Depends(get_db)):
    d = db.query(Doctor).filter_by(email=body.email.strip().lower(), active=True).first()
    if not d:
        raise HTTPException(401, "No active doctor with this email")
    return simple(d)


# ---------- doctors ----------
class DoctorIn(BaseModel):
    name: str
    email: str
    role: str = "doctor"
    active: bool = True


@app.get("/api/doctors")
def doctors(db=Depends(get_db)):
    return [simple(d) for d in db.query(Doctor).order_by(Doctor.name)]


@app.post("/api/doctors")
def create_doctor(body: DoctorIn, db=Depends(get_db)):
    d = Doctor(**{**body.model_dump(), "email": body.email.strip().lower()})
    db.add(d)
    db.commit()
    return simple(d)


@app.patch("/api/doctors/{id}")
def update_doctor(id: int, body: DoctorIn, db=Depends(get_db)):
    db.execute(text("BEGIN IMMEDIATE"))
    d = db.get(Doctor, id) or abort404()
    if body.role != "admin" or not body.active:
        require_remaining_admin(db, d)
    for k, v in body.model_dump().items():
        setattr(d, k, v.strip().lower() if k == "email" else v)
    db.commit()
    return simple(d)


@app.delete("/api/doctors/{id}")
def delete_doctor(id: int, db=Depends(get_db)):
    db.execute(text("BEGIN IMMEDIATE"))
    d = db.get(Doctor, id) or abort404()
    require_remaining_admin(db, d)
    db.delete(d)
    db.commit()
    return {"ok": True}


def require_remaining_admin(db, doctor):
    if doctor.role == "admin" and doctor.active:
        other = db.query(Doctor).filter(Doctor.id != doctor.id, Doctor.role == "admin", Doctor.active.is_(True))
        if not other.first():
            raise HTTPException(400, "Keep at least one active administrator.")


def abort404():
    raise HTTPException(404, "Not found")


# ---------- patients ----------
class PatientIn(BaseModel):
    code: str
    sex: int
    birth_year: int
    archived: bool = False
    created_by: Optional[int] = None


@app.get("/api/patients")
def patients(archived: bool = False, db=Depends(get_db)):
    q = db.query(Patient).filter_by(archived=archived).order_by(Patient.created_at.desc())
    return [ser_patient(p) for p in q]


@app.get("/api/patients/{id}")
def patient(id: int, db=Depends(get_db)):
    p = db.get(Patient, id) or abort404()
    return {**ser_patient(p), "visits": [ser_visit(v) for v in reversed(p.visits)]}


@app.post("/api/patients")
def create_patient(body: PatientIn, db=Depends(get_db)):
    if db.query(Patient).filter_by(code=body.code).first():
        raise HTTPException(400, "A patient with this code exists")
    p = Patient(**body.model_dump())
    db.add(p)
    db.commit()
    return ser_patient(p)


@app.patch("/api/patients/{id}")
def update_patient(id: int, body: PatientIn, db=Depends(get_db)):
    p = db.get(Patient, id) or abort404()
    for k, v in body.model_dump(exclude={"created_by"}).items():
        setattr(p, k, v)
    db.commit()
    return ser_patient(p)


@app.delete("/api/patients/{id}")
def delete_patient(id: int, db=Depends(get_db)):
    p = db.get(Patient, id) or abort404()
    db.delete(p)
    db.commit()
    return {"ok": True}


# ---------- visits: predict + recommendation ----------
class LabInputs(BaseModel):
    age_dx: Optional[float] = None
    bmi: Optional[float] = None
    waist: Optional[float] = None
    hba1c: Optional[float] = None
    glucose: Optional[float] = None
    insulin_lab: Optional[float] = None
    tg: Optional[float] = None
    hdl: Optional[float] = None
    creatinine: Optional[float] = None
    on_insulin: int = 0


class VisitIn(BaseModel):
    patient_id: int
    doctor_id: Optional[int] = None
    inputs: LabInputs


def run_prediction(db, patient: Patient, inputs: dict):
    if all(value is None for key, value in inputs.items() if key not in {"age_dx", "on_insulin"}):
        raise HTTPException(422, "Enter at least one lab value or body measurement to calculate a result.")
    raw = {**inputs, "age": datetime.now().year - patient.birth_year, "sex": patient.sex}
    if raw.get("age_dx") is None:
        raw["age_dx"] = raw["age"]
    rules = [simple(r) for r in db.query(SafetyRule).all()]
    hidden = [d.key for d in db.query(DrugClass).filter_by(active=False)]
    pv, policy = sessions.active_policy(db)
    return raw, ml.predict(raw, rules, hidden, policy, pv.version)


def apply_prediction(v: Visit, raw, out):
    v.inputs, v.features = raw, out["features"]
    v.subtype_probs, v.subtype_model = out["subtype_probs"], out["subtype_model"]
    r = out["recommendation"]
    if v.recommendation is None:
        v.recommendation = Recommendation()
    for k, val in r.items():
        setattr(v.recommendation, k, val)


@app.post("/api/visits")
def create_visit(body: VisitIn, db=Depends(get_db)):
    p = db.get(Patient, body.patient_id) or abort404()
    raw, out = run_prediction(db, p, body.inputs.model_dump())
    v = Visit(patient_id=p.id, doctor_id=body.doctor_id)
    apply_prediction(v, raw, out)
    db.add(v)
    db.commit()
    return ser_visit(v)


@app.get("/api/visits/{id}")
def get_visit(id: int, db=Depends(get_db)):
    return ser_visit(db.get(Visit, id) or abort404())


@app.patch("/api/visits/{id}")
def update_visit(id: int, body: VisitIn, db=Depends(get_db)):
    v = db.get(Visit, id) or abort404()
    if v.treatment is not None:
        raise HTTPException(400, "A treatment is already saved for this visit; start a new visit instead")
    raw, out = run_prediction(db, v.patient, body.inputs.model_dump())
    apply_prediction(v, raw, out)
    db.commit()
    return ser_visit(v)


@app.delete("/api/visits/{id}")
def delete_visit(id: int, db=Depends(get_db)):
    v = db.get(Visit, id) or abort404()
    db.delete(v)
    db.commit()
    return {"ok": True}


# ---------- treatments ----------
class TreatmentIn(BaseModel):
    visit_id: int
    drug: str
    note: str = ""


@app.post("/api/treatments")
def create_treatment(body: TreatmentIn, db=Depends(get_db)):
    v = db.get(Visit, body.visit_id) or abort404()
    if body.drug not in DRUG_CLASSES:
        raise HTTPException(400, "Unknown drug class")
    if v.treatment:
        raise HTTPException(400, "This visit already has a treatment")
    v.treatment = Treatment(drug=body.drug, note=body.note,
                            accepted=bool(v.recommendation and v.recommendation.suggested == body.drug))
    db.commit()
    return ser_visit(v)


@app.patch("/api/treatments/{id}")
def update_treatment(id: int, body: TreatmentIn, db=Depends(get_db)):
    t = db.get(Treatment, id) or abort404()
    t.drug, t.note = body.drug, body.note
    t.accepted = bool(t.visit.recommendation and t.visit.recommendation.suggested == body.drug)
    db.commit()
    return ser_visit(t.visit)


@app.delete("/api/treatments/{id}")
def delete_treatment(id: int, db=Depends(get_db)):
    t = db.get(Treatment, id) or abort404()
    db.delete(t)
    db.commit()
    return {"ok": True}


# ---------- reviews / feedback ----------
@app.get("/api/reviews")
def reviews(status: str = "waiting", db=Depends(get_db)):
    q = db.query(Treatment).order_by(Treatment.created_at)
    items = [t for t in q if (t.feedback is None) == (status == "waiting")]
    if status != "waiting":
        items = sorted(items, key=lambda t: t.feedback.reviewed_at, reverse=True)
    return [{**ser_visit(t.visit), "days_waiting": (datetime.now() - t.created_at).days} for t in items]


class FeedbackIn(BaseModel):
    treatment_id: int
    reward: int
    comment: str = ""
    reviewed_by: Optional[int] = None


@app.post("/api/feedback")
def mark(body: FeedbackIn, db=Depends(get_db)):
    t = db.get(Treatment, body.treatment_id) or abort404()
    if body.reward not in (0, 1):
        raise HTTPException(400, "reward must be 0 or 1")
    if t.feedback:
        t.feedback.reward, t.feedback.comment, t.feedback.reviewed_at = body.reward, body.comment, datetime.now()
    else:
        t.feedback = Feedback(reward=body.reward, comment=body.comment, reviewed_by=body.reviewed_by)
    db.commit()
    return ser_visit(t.visit)


@app.delete("/api/feedback/{id}")
def unmark(id: int, db=Depends(get_db)):
    f = db.get(Feedback, id) or abort404()
    db.delete(f)
    db.commit()
    return {"ok": True}


# ---------- drug classes, safety rules, settings ----------
class DrugIn(BaseModel):
    name: str
    active: bool


@app.get("/api/drug-classes")
def drug_classes(db=Depends(get_db)):
    order = {k: i for i, k in enumerate(DRUG_CLASSES)}
    return sorted([simple(d) for d in db.query(DrugClass)], key=lambda d: order.get(d["key"], 99))


@app.patch("/api/drug-classes/{id}")
def update_drug(id: int, body: DrugIn, db=Depends(get_db)):
    d = db.get(DrugClass, id) or abort404()
    d.name, d.active = body.name, body.active
    db.commit()
    return simple(d)


class RuleIn(BaseModel):
    drug: str
    feature: str
    op: str
    value: float
    message: str
    active: bool = True


RULE_FEATURES = ["egfr", "bmi", "hba1c", "age", "age_dx", "glucose", "tg", "hdl", "waist", "on_insulin"]


def check_rule(body: RuleIn):
    if body.drug not in DRUG_CLASSES or body.op not in OPS or body.feature not in RULE_FEATURES:
        raise HTTPException(400, "Invalid drug, feature or operator")


@app.get("/api/safety-rules")
def rules(db=Depends(get_db)):
    return {"rules": [simple(r) for r in db.query(SafetyRule)], "features": RULE_FEATURES, "ops": list(OPS)}


@app.post("/api/safety-rules")
def create_rule(body: RuleIn, db=Depends(get_db)):
    check_rule(body)
    r = SafetyRule(**body.model_dump())
    db.add(r)
    db.commit()
    return simple(r)


@app.patch("/api/safety-rules/{id}")
def update_rule(id: int, body: RuleIn, db=Depends(get_db)):
    check_rule(body)
    r = db.get(SafetyRule, id) or abort404()
    for k, v in body.model_dump().items():
        setattr(r, k, v)
    db.commit()
    return simple(r)


@app.delete("/api/safety-rules/{id}")
def delete_rule(id: int, db=Depends(get_db)):
    r = db.get(SafetyRule, id) or abort404()
    db.delete(r)
    db.commit()
    return {"ok": True}


@app.get("/api/settings")
def get_settings(db=Depends(get_db)):
    return {**sessions.get_settings(db), "next_run": sessions.next_run()}


@app.patch("/api/settings")
def patch_settings(body: dict, db=Depends(get_db)):
    db.execute(text("BEGIN IMMEDIATE"))
    updates = {key: value for key, value in body.items() if key in sessions.DEFAULT_SETTINGS}
    try:
        settings = sessions.TrainingSettings.model_validate({**sessions.get_settings(db), **updates})
    except ValidationError as exc:
        detail = "; ".join(f"{err['loc'][0]}: {err['msg']}" for err in exc.errors())
        raise HTTPException(422, detail) from exc
    for key, value in settings.model_dump().items():
        row = db.get(Setting, key) or Setting(key=key)
        row.value = str(value)
        db.add(row)
    db.commit()
    sessions.schedule(db)
    return {**sessions.get_settings(db), "next_run": sessions.next_run()}


# ---------- policies & sessions ----------
@app.get("/api/policies")
def policies(db=Depends(get_db)):
    return [ser_policy(p) for p in db.query(PolicyVersion).order_by(PolicyVersion.version.desc())]


@app.post("/api/policies/{id}/activate")
def activate(id: int, db=Depends(get_db)):
    p = db.get(PolicyVersion, id) or abort404()
    db.query(PolicyVersion).filter_by(status="active").update({"status": "archived"})
    p.status, p.hidden = "active", False
    db.commit()
    return ser_policy(p)


class HideIn(BaseModel):
    hidden: bool


@app.patch("/api/policies/{id}")
def hide_policy(id: int, body: HideIn, db=Depends(get_db)):
    p = db.get(PolicyVersion, id) or abort404()
    if p.status == "active" and body.hidden:
        raise HTTPException(400, "The active policy can't be hidden")
    p.hidden = body.hidden
    db.commit()
    return ser_policy(p)


@app.get("/api/sessions")
def list_sessions(db=Depends(get_db)):
    return [ser_session(s) for s in db.query(TrainingSession).order_by(TrainingSession.started_at.desc())]


@app.get("/api/sessions/{id}")
def get_session(id: int, db=Depends(get_db)):
    return ser_session(db.get(TrainingSession, id) or abort404(), full=True)


@app.patch("/api/sessions/{id}")
def hide_session(id: int, body: HideIn, db=Depends(get_db)):
    s = db.get(TrainingSession, id) or abort404()
    s.hidden = body.hidden
    db.commit()
    return ser_session(s)


@app.post("/api/sessions/run-now")
def run_now():
    t = threading.Thread(target=sessions.run_session, kwargs={"trigger": "manual"}, daemon=True)
    t.start()
    t.join(timeout=60)
    return {"ok": True}


@app.get("/api/today")
def today(db=Depends(get_db)):
    pv = db.query(PolicyVersion).filter_by(status="active").first()
    last = db.query(TrainingSession).order_by(TrainingSession.started_at.desc()).first()
    waiting = sum(1 for t in db.query(Treatment) if t.feedback is None)
    cfg = sessions.get_settings(db)
    new_marks = sessions.pending_marks(db)
    return {"active_policy": ser_policy(pv) if pv else None, "last_session": ser_session(last) if last else None,
            "waiting": waiting, "new_marks": new_marks, "min_new_marks": int(cfg["min_new_marks"]),
            "patients": db.query(Patient).filter_by(archived=False).count(),
            "visits": db.query(Visit).count(), "next_run": sessions.next_run(),
            "subtypes": SUBTYPES, "drugs": DRUG_LABELS}


# ---------- built frontend ----------
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        f = FRONTEND_DIST / path
        return FileResponse(f if path and f.is_file() else FRONTEND_DIST / "index.html")
