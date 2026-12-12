"""SQLAlchemy models mirroring db/schema.sql exactly. The schema file is the source of truth."""
from datetime import date, datetime
from decimal import Decimal

from geoalchemy2 import Geography
from sqlalchemy import (ARRAY, BigInteger, Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String,
                        Text, UniqueConstraint, func, text)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NOW = func.now()


class Base(DeclarativeBase):
    pass


def _pk():
    return mapped_column(BigInteger, primary_key=True, autoincrement=True)


def _ts():
    return mapped_column(DateTime(timezone=True), server_default=NOW)


class Pincode(Base):
    __tablename__ = "pincodes"
    pincode: Mapped[str] = mapped_column(String(6), primary_key=True)
    village: Mapped[str] = mapped_column(Text)
    district: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text)
    geo = mapped_column(Geography("POINT", srid=4326))


class Employer(Base):
    __tablename__ = "employers"
    id: Mapped[int] = _pk()
    business_name: Mapped[str] = mapped_column(Text)
    contact_name: Mapped[str] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text, unique=True)
    phone: Mapped[str] = mapped_column(Text, unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    udyam_or_gst: Mapped[str | None] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text, server_default="employer")
    verification: Mapped[str] = mapped_column(Text, server_default="pending")
    trust_score: Mapped[int] = mapped_column(Integer, server_default="50")
    created_at: Mapped[datetime] = _ts()


class Worker(Base):
    __tablename__ = "workers"
    id: Mapped[int] = _pk()
    phone: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str | None] = mapped_column(Text)
    address_text: Mapped[str | None] = mapped_column(Text)
    pincode: Mapped[str | None] = mapped_column(String(6), ForeignKey("pincodes.pincode"))
    language: Mapped[str] = mapped_column(Text, server_default="hi-IN")
    categories: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    max_km: Mapped[int] = mapped_column(Integer, server_default="10")
    min_daily_wage: Mapped[int] = mapped_column(Integer, server_default="0")
    is_adult: Mapped[bool] = mapped_column(Boolean, server_default="false")
    safety_word: Mapped[str | None] = mapped_column(Text)
    iti_verified: Mapped[bool] = mapped_column(Boolean, server_default="false")
    status: Mapped[str] = mapped_column(Text, server_default="registering")
    created_at: Mapped[datetime] = _ts()


class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[int] = _pk()
    employer_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("employers.id"), index=True)
    job_code: Mapped[str] = mapped_column(String(4), unique=True)
    title: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    daily_wage: Mapped[int] = mapped_column(Integer)
    pay_cycle: Mapped[str] = mapped_column(Text)
    hours_per_day: Mapped[Decimal] = mapped_column(Numeric(3, 1))
    days_per_week: Mapped[int] = mapped_column(Integer)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    apply_by: Mapped[date | None] = mapped_column(Date)
    place: Mapped[str | None] = mapped_column(Text)
    pay_unit: Mapped[str] = mapped_column(Text, default="day", server_default="day")
    monthly_salary: Mapped[int | None] = mapped_column(Integer)
    job_length: Mapped[str] = mapped_column(Text, default="short", server_default="short")
    payment_method: Mapped[str | None] = mapped_column(Text)
    training_given: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    pf_esi: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    openings: Mapped[int] = mapped_column(Integer)
    pincode: Mapped[str] = mapped_column(String(6), ForeignKey("pincodes.pincode"))
    benefits: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    status: Mapped[str] = mapped_column(Text, server_default="draft")
    risk_score: Mapped[int] = mapped_column(Integer, server_default="0")
    risk_reasons: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    created_at: Mapped[datetime] = _ts()
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class JobAlert(Base):
    __tablename__ = "job_alerts"
    __table_args__ = (UniqueConstraint("job_id", "worker_id"),)
    id: Mapped[int] = _pk()
    job_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("jobs.id"))
    worker_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("workers.id"))
    distance_km: Mapped[Decimal] = mapped_column(Numeric(6, 1))
    match_reason: Mapped[str] = mapped_column(Text)
    response: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime] = _ts()


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("job_id", "worker_id"),)
    id: Mapped[int] = _pk()
    job_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("jobs.id"))
    worker_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("workers.id"))
    status: Mapped[str] = mapped_column(Text, server_default="applied")
    channel: Mapped[str] = mapped_column(Text)
    screening_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    screening_place: Mapped[str | None] = mapped_column(Text)
    agreed_daily_wage: Mapped[int | None] = mapped_column(Integer)
    agreed_monthly_salary: Mapped[int | None] = mapped_column(Integer)
    hired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _ts()


class ConsentLog(Base):
    __tablename__ = "consent_log"
    id: Mapped[int] = _pk()
    worker_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("workers.id"))
    job_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("jobs.id"))
    purpose: Mapped[str] = mapped_column(Text)
    channel: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = _ts()


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = _pk()
    phone: Mapped[str] = mapped_column(Text)
    direction: Mapped[str] = mapped_column(Text)
    sender: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    language: Mapped[str | None] = mapped_column(Text)
    template: Mapped[str | None] = mapped_column(Text)
    job_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("jobs.id"))
    application_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("applications.id"))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _ts()


class Call(Base):
    __tablename__ = "calls"
    id: Mapped[int] = _pk()
    phone: Mapped[str] = mapped_column(Text)
    direction: Mapped[str] = mapped_column(Text)
    purpose: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="ringing")
    step: Mapped[str] = mapped_column(Text, server_default="start")
    context: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = _ts()
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class FollowUp(Base):
    __tablename__ = "follow_ups"
    __table_args__ = (UniqueConstraint("application_id", "kind"),)
    id: Mapped[int] = _pk()
    application_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("applications.id"))
    kind: Mapped[str] = mapped_column(Text)
    outcome: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Complaint(Base):
    __tablename__ = "complaints"
    id: Mapped[int] = _pk()
    application_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("applications.id"))
    kind: Mapped[str] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="open")
    employer_reply: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _ts()


class FraudReport(Base):
    __tablename__ = "fraud_reports"
    __table_args__ = (UniqueConstraint("worker_id", "suspect_number"),)
    id: Mapped[int] = _pk()
    worker_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("workers.id"))
    suspect_number: Mapped[str] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _ts()


class AgentEvent(Base):
    __tablename__ = "agent_events"
    id: Mapped[int] = _pk()
    agent: Mapped[str] = mapped_column(Text)
    action: Mapped[str] = mapped_column(Text)
    detail: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    job_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("jobs.id"))
    worker_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("workers.id"))
    created_at: Mapped[datetime] = _ts()
