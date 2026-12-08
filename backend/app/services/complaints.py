import logging

from sqlalchemy.orm import Session

log = logging.getLogger(__name__)


def record_outcome(db: Session, application_id: int, kind: str, outcome: str, note: str | None) -> None:
    """Updates follow_ups, complaints, trust score."""
    log.info("STUB complaints.record_outcome application_id=%s kind=%s outcome=%s", application_id, kind, outcome)
