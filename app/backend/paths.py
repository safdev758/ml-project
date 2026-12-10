import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "app" / "backend"
# SUCEDRE_DATA lets tests keep their database and policies somewhere else
DATA = Path(os.environ.get("SUCEDRE_DATA", BACKEND))
DB_PATH = DATA / "sucedre.db"
POLICY_DIR = DATA / "policies"
SESSIONS_DIR = Path(os.environ.get("SUCEDRE_SESSIONS", ROOT / "sessions"))
FRONTEND_DIST = ROOT / "app" / "frontend" / "dist"
for p in (DATA, POLICY_DIR, SESSIONS_DIR):
    p.mkdir(parents=True, exist_ok=True)
