"""SQLite database (SQLAlchemy). Every table here has a screen in the app to manage it."""
from datetime import datetime

from sqlalchemy import (Boolean, Column, DateTime, Float, ForeignKey, Integer, JSON, String, Text,
                        create_engine)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from app.backend.paths import DB_PATH

engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
Base = declarative_base()


def now():
    return datetime.now()


class Doctor(Base):
    __tablename__ = "doctors"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)
    role = Column(String, default="doctor")  # doctor | admin
    active = Column(Boolean, default=True)


class Patient(Base):
    __tablename__ = "patients"
    id = Column(Integer, primary_key=True)
    code = Column(String, unique=True, nullable=False)
    sex = Column(Integer, nullable=False)  # 1 man, 2 woman
    birth_year = Column(Integer, nullable=False)
    created_by = Column(Integer, ForeignKey("doctors.id"))
    created_at = Column(DateTime, default=now)
    archived = Column(Boolean, default=False)
    visits = relationship("Visit", back_populates="patient", cascade="all, delete-orphan", order_by="Visit.date")


class Visit(Base):
    __tablename__ = "visits"
    id = Column(Integer, primary_key=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    doctor_id = Column(Integer, ForeignKey("doctors.id"))
    date = Column(DateTime, default=now)
    inputs = Column(JSON, nullable=False)          # raw lab values typed by the doctor
    features = Column(JSON)                        # derived values shown back (eGFR, HOMA...)
    subtype_probs = Column(JSON)
    subtype_model = Column(String)
    patient = relationship("Patient", back_populates="visits")
    recommendation = relationship("Recommendation", uselist=False, back_populates="visit", cascade="all, delete-orphan")
    treatment = relationship("Treatment", uselist=False, back_populates="visit", cascade="all, delete-orphan")


class Recommendation(Base):
    __tablename__ = "recommendations"
    id = Column(Integer, primary_key=True)
    visit_id = Column(Integer, ForeignKey("visits.id"), nullable=False)
    policy_version = Column(Integer)
    context = Column(JSON)                         # the exact x the policy saw (used for training)
    scores = Column(JSON)                          # {drug: {"mean":.., "width":.., "prob":..}}
    suggested = Column(String)
    propensity = Column(Float)
    allowed = Column(JSON)                         # list of 0/1 per drug class
    masked = Column(JSON)                          # {drug: reason}
    visit = relationship("Visit", back_populates="recommendation")


class Treatment(Base):
    __tablename__ = "treatments"
    id = Column(Integer, primary_key=True)
    visit_id = Column(Integer, ForeignKey("visits.id"), nullable=False)
    drug = Column(String, nullable=False)
    accepted = Column(Boolean, default=False)      # gave the suggested drug
    note = Column(Text, default="")
    created_at = Column(DateTime, default=now)
    visit = relationship("Visit", back_populates="treatment")
    feedback = relationship("Feedback", uselist=False, back_populates="treatment", cascade="all, delete-orphan")


class Feedback(Base):
    __tablename__ = "feedback"
    id = Column(Integer, primary_key=True)
    treatment_id = Column(Integer, ForeignKey("treatments.id"), nullable=False)
    reward = Column(Integer, nullable=False)       # 1 correct, 0 wrong
    comment = Column(Text, default="")
    reviewed_by = Column(Integer, ForeignKey("doctors.id"))
    reviewed_at = Column(DateTime, default=now)
    treatment = relationship("Treatment", back_populates="feedback")


class DrugClass(Base):
    __tablename__ = "drug_classes"
    id = Column(Integer, primary_key=True)
    key = Column(String, unique=True, nullable=False)   # fixed keys the policy knows
    name = Column(String, nullable=False)
    active = Column(Boolean, default=True)              # hidden classes are never suggested


class SafetyRule(Base):
    __tablename__ = "safety_rules"
    id = Column(Integer, primary_key=True)
    drug = Column(String, nullable=False)
    feature = Column(String, nullable=False)
    op = Column(String, nullable=False)
    value = Column(Float, nullable=False)
    message = Column(String, nullable=False)
    active = Column(Boolean, default=True)


class PolicyVersion(Base):
    __tablename__ = "policy_versions"
    id = Column(Integer, primary_key=True)
    version = Column(Integer, unique=True, nullable=False)
    family = Column(String)
    params = Column(JSON)
    path = Column(String)
    created_at = Column(DateTime, default=now)
    status = Column(String, default="archived")   # active | archived
    hidden = Column(Boolean, default=False)
    ips = Column(Float)
    snips = Column(Float)
    dr = Column(Float)
    dr_low = Column(Float)
    dr_high = Column(Float)
    n_samples = Column(Integer, default=0)
    note = Column(String, default="")


class TrainingSession(Base):
    __tablename__ = "training_sessions"
    id = Column(Integer, primary_key=True)
    started_at = Column(DateTime, default=now)
    ended_at = Column(DateTime)
    trigger = Column(String, default="schedule")  # schedule | manual
    status = Column(String, default="running")    # running | promoted | kept | skipped | failed
    reason = Column(Text, default="")
    n_new = Column(Integer, default=0)
    n_logs = Column(Integer, default=0)
    promoted_version = Column(Integer)
    candidates = Column(JSON)
    log = Column(Text, default="")
    hidden = Column(Boolean, default=False)


class Setting(Base):
    __tablename__ = "settings"
    key = Column(String, primary_key=True)
    value = Column(String, nullable=False)


def init_db():
    Base.metadata.create_all(engine)
