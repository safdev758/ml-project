"""Regression checks using a temporary SQLite database and synthetic records."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient


class ReportedRegressions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = cls.enterClassContext(tempfile.TemporaryDirectory(prefix="sucedre-regressions-"))
        cls.enterClassContext(patch.dict(os.environ, {"SUCEDRE_DATA": scratch, "SUCEDRE_SESSIONS": scratch}))
        from app.backend.db import engine
        from app.backend.main import app

        cls.addClassCleanup(engine.dispose)
        cls.client = cls.enterClassContext(TestClient(app, raise_server_exceptions=False))

    def request(self, method, path, body=None, status=200):
        response = self.client.request(method, path, json=body)
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def patient(self):
        patient = self.request("POST", "/api/patients", {"code": self.id(), "sex": 2, "birth_year": 1970})
        self.addCleanup(self.request, "DELETE", f"/api/patients/{patient['id']}")
        return patient

    def visit(self):
        return self.request("POST", "/api/visits", {"patient_id": self.patient()["id"], "inputs": {"bmi": 29}})

    def test_blank_measurements_are_rejected_without_saving(self):
        patient = self.patient()
        body = {"patient_id": patient["id"], "inputs": {"age_dx": 49, "on_insulin": 1}}
        self.request("POST", "/api/visits", body, status=422)
        self.assertEqual(self.request("GET", f"/api/patients/{patient['id']}")["visits"], [])
        visit = self.request("POST", "/api/visits", {**body, "inputs": {"bmi": 29}})
        path = f"/api/visits/{visit['id']}"
        self.request("PATCH", path, body, status=422)
        self.assertEqual(self.request("GET", path)["inputs"]["bmi"], 29)

    def assert_no_suggestion(self, patient, expected_reasons):
        visit = self.request("POST", "/api/visits", {"patient_id": patient["id"], "inputs": {"bmi": 29}})
        rec = visit["recommendation"]
        self.assertIsNone(rec["suggested"])
        self.assertIsNone(rec["propensity"])
        self.assertFalse(any(rec["allowed"]))
        self.assertEqual(rec["masked"], expected_reasons)
        self.assertEqual(self.request("GET", f"/api/visits/{visit['id']}")["recommendation"], rec)

    def test_all_classes_hidden(self):
        patient = self.patient()
        classes = self.request("GET", "/api/drug-classes")
        for drug in classes:
            path = f"/api/drug-classes/{drug['id']}"
            self.request("PATCH", path, {"name": drug["name"], "active": False})
            self.addCleanup(self.request, "PATCH", path, {"name": drug["name"], "active": drug["active"]})
        self.assert_no_suggestion(patient, {drug["key"]: "hidden in Settings" for drug in classes})

    def test_all_classes_masked_by_rules(self):
        patient = self.patient()
        classes = self.request("GET", "/api/drug-classes")
        for drug in classes:
            rule = self.request("POST", "/api/safety-rules", {
                "drug": drug["key"], "feature": "bmi", "op": "==", "value": 29, "message": "Synthetic QA rule",
            })
            self.addCleanup(self.request, "DELETE", f"/api/safety-rules/{rule['id']}")
        self.assert_no_suggestion(patient, {drug["key"]: "Synthetic QA rule" for drug in classes})

    def test_treatment_write_response_matches_saved_visit(self):
        visit = self.visit()
        saved = self.request("POST", "/api/treatments", {
            "visit_id": visit["id"], "drug": visit["recommendation"]["suggested"], "note": "Synthetic treatment",
        })
        stored = self.request("GET", f"/api/visits/{visit['id']}")["treatment"]
        self.assertIsNotNone(stored)
        self.assertEqual(saved["treatment"], stored)

    def add_mark(self):
        visit = self.visit()
        path = f"/api/visits/{visit['id']}"
        self.request("POST", "/api/treatments", {"visit_id": visit["id"], "drug": visit["recommendation"]["suggested"]})
        treatment = self.request("GET", path)["treatment"]
        saved = self.request("POST", "/api/feedback", {"treatment_id": treatment["id"], "reward": 1, "comment": "Synthetic review"})
        return saved["feedback"], self.request("GET", path)["feedback"]

    def test_feedback_write_response_matches_saved_visit(self):
        saved, stored = self.add_mark()
        self.assertIsNotNone(stored)
        self.assertEqual(saved, stored)

    def test_skipped_sessions_leave_pending_feedback(self):
        self.add_mark()
        before = self.request("GET", "/api/today")["new_marks"]
        self.assertGreater(before, 0)
        for _ in range(2):
            self.request("POST", "/api/sessions/run-now")
            session = self.request("GET", "/api/sessions")[0]
            self.assertEqual(session["status"], "skipped")
            self.assertEqual(session["n_new"], before)
            self.assertEqual(self.request("GET", "/api/today")["new_marks"], before)

    def test_invalid_schedule_is_rejected_without_changing_configuration(self):
        before = self.request("GET", "/api/settings")
        self.addCleanup(self.request, "PATCH", "/api/settings", before)
        for invalid in ({"schedule_hour": 99}, {"schedule_minute": -1}, {"min_new_marks": 0}, {"min_per_action": -1}):
            with self.subTest(invalid=invalid):
                response = self.client.patch("/api/settings", json={"schedule_minute": 7, **invalid})
                self.assertEqual(response.status_code, 422, response.text)
                self.assertEqual(self.request("GET", "/api/settings"), before)

    def test_startup_recovers_from_invalid_legacy_schedule(self):
        code = """
from fastapi.testclient import TestClient
from app.backend.db import Setting, SessionLocal, engine, init_db
from app.backend.main import app

init_db()
with SessionLocal.begin() as db:
    db.add_all([Setting(key="schedule_hour", value="99"), Setting(key="schedule_minute", value="17")])
with TestClient(app) as client:
    response = client.get("/api/settings")
    assert response.status_code == 200, response.text
    assert response.json()["schedule_hour"] == "2", response.text
    assert response.json()["schedule_minute"] == "17", response.text
    assert "T02:17:" in response.json()["next_run"], response.text
engine.dispose()
"""
        with tempfile.TemporaryDirectory(prefix="sucedre-legacy-settings-") as scratch:
            env = {**os.environ, "SUCEDRE_DATA": scratch, "SUCEDRE_SESSIONS": scratch}
            result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_last_active_admin_cannot_be_disabled_demoted_or_deleted(self):
        admin = self.request("POST", "/api/auth/login", {"email": "admin@sucedre.local"})
        path = f"/api/doctors/{admin['id']}"
        body = {key: admin[key] for key in ("name", "email", "role", "active")}
        self.addCleanup(self.request, "PATCH", path, body)
        self.request("PATCH", path, {**body, "active": False}, status=400)
        self.request("PATCH", path, {**body, "role": "doctor"}, status=400)
        self.request("DELETE", path, status=400)
        self.request("POST", "/api/auth/login", {"email": admin["email"]})


if __name__ == "__main__":
    # Run this same file from either checkout to compare the original and fixed behavior.
    sys.path.insert(0, str(Path.cwd()))
    unittest.main()
