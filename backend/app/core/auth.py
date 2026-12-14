from datetime import datetime, timedelta, timezone
import hmac

import bcrypt
import jwt
from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.models import Employer

ALGO = "HS256"


class ApiError(HTTPException):
    """Raises the contract error shape: {"error": {"code", "message"}}."""

    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(status_code=status_code, detail={"error": {"code": code, "message": message}})


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def verify_password(pw: str, hashed: str) -> bool:
    return bcrypt.checkpw(pw.encode(), hashed.encode())


def create_token(employer_id: int, role: str, hours: int = 12) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=hours)
    return jwt.encode({"sub": str(employer_id), "role": role, "exp": exp}, settings.JWT_SECRET, algorithm=ALGO)


def current_employer(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> Employer:
    if not authorization.startswith("Bearer "):
        raise ApiError("UNAUTHORIZED", "Missing bearer token", 401)
    try:
        data = jwt.decode(authorization[7:], settings.JWT_SECRET, algorithms=[ALGO])
    except jwt.PyJWTError:
        raise ApiError("UNAUTHORIZED", "Invalid or expired token", 401)
    emp = db.get(Employer, int(data["sub"]))
    if emp is None:
        raise ApiError("UNAUTHORIZED", "Unknown account", 401)
    return emp


def current_admin(emp: Employer = Depends(current_employer)) -> Employer:
    if emp.role != "admin":
        raise ApiError("FORBIDDEN", "Admin only", 403)
    return emp


def require_sim_key(x_sim_key: str = Header(default="")) -> None:
    expected = (settings.SIMULATOR_KEY or "").strip()
    if not expected or (not settings.DEMO_MODE and expected == "dev-sim-key"):
        raise ApiError("BAD_SIM_KEY", "Simulator authentication is not configured for production.", 401)
    if not hmac.compare_digest(x_sim_key, expected):
        raise ApiError("BAD_SIM_KEY", "Missing or wrong X-Sim-Key", 401)
