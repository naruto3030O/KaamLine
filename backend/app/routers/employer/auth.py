import re

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import (ApiError, create_token, current_employer, hash_password, verify_password)
from app.core.db import get_db
from app.models import Employer
from app.routers.employer.ratelimit import login_limiter, signup_limiter
from app.services import complaints
from app.services.listing_check import short_text_problems

router = APIRouter()

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class SignupIn(BaseModel):
    business_name: str = ""
    contact_name: str = ""
    phone: str = ""
    email: str = ""
    password: str = ""
    udyam_or_gst: str | None = None


class LoginIn(BaseModel):
    email: str = ""
    password: str = ""


def normalize_phone(raw: str) -> str | None:
    """Accepts 9876543210, 09876543210, 919876543210, +91 98765 43210. Returns +91XXXXXXXXXX or None."""
    digits = re.sub(r"[\s\-()]", "", raw)
    if digits.startswith("+"):
        digits = digits[1:]
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return "+91" + digits if re.fullmatch(r"[6-9][0-9]{9}", digits) else None


def employer_out(e: Employer) -> dict:
    return {"id": e.id, "business_name": e.business_name, "contact_name": e.contact_name, "email": e.email,
            "phone": e.phone, "udyam_or_gst": e.udyam_or_gst, "role": e.role, "verification": e.verification,
            "trust_score": e.trust_score}


@router.post("/signup", dependencies=[Depends(signup_limiter)])
def signup(body: SignupIn, db: Session = Depends(get_db)):
    business, contact = body.business_name.strip(), body.contact_name.strip()
    email, phone = body.email.strip().lower(), normalize_phone(body.phone)
    if not business or not contact:
        raise ApiError("VALIDATION", "Business name and contact name are required.", 422)
    if not EMAIL_RE.match(email):
        raise ApiError("VALIDATION", "Enter a valid email address.", 422)
    if phone is None:
        raise ApiError("VALIDATION", "Enter a valid 10-digit Indian mobile number.", 422)
    # bcrypt cannot hash more than 72 bytes (a Hindi letter takes 3), so cap the length instead of failing with a 500.
    if not 8 <= len(body.password) <= 64 or len(body.password.encode()) > 72:
        raise ApiError("VALIDATION", "Use 8 to 64 characters for the password (fewer if it has Hindi letters).", 422)
    # The business name goes into worker SMS ("applied", "hired" receipts), so it gets the same scam check as a job.
    for label, value in (("Business name", business), ("Contact name", contact)):
        if short_text_problems(value):
            raise ApiError("VALIDATION", f"{label} cannot contain phone numbers, links or requests for money.", 422)
    if db.scalar(select(Employer.id).where(Employer.email == email)):
        raise ApiError("EMAIL_TAKEN", "An account with this email already exists.", 409)
    if db.scalar(select(Employer.id).where(Employer.phone == phone)):
        raise ApiError("PHONE_TAKEN", "An account with this phone number already exists.", 409)
    # Role is always 'employer' and verification 'pending' here; admins are never created through signup.
    emp = Employer(business_name=business, contact_name=contact, email=email, phone=phone,
                   password_hash=hash_password(body.password), udyam_or_gst=(body.udyam_or_gst or "").strip() or None,
                   trust_score=complaints.BASE_SCORE)
    db.add(emp)
    db.commit()
    return {"token": create_token(emp.id, emp.role), "employer": employer_out(emp)}


@router.post("/login", dependencies=[Depends(login_limiter)])
def login(body: LoginIn, db: Session = Depends(get_db)):
    emp = db.scalar(select(Employer).where(Employer.email == body.email.strip().lower()))
    # Same message for unknown email and wrong password. Over-long passwords can never match (and bcrypt would raise).
    too_long = len(body.password.encode()) > 72
    if emp is None or too_long or not verify_password(body.password, emp.password_hash):
        raise ApiError("INVALID_CREDENTIALS", "Email or password is incorrect.", 401)
    return {"token": create_token(emp.id, emp.role), "employer": employer_out(emp)}


@router.get("/me")
def me(emp: Employer = Depends(current_employer)):
    return employer_out(emp)
