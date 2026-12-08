import logging

from sqlalchemy.orm import Session

from app.models import Application

log = logging.getLogger(__name__)


def apply(db: Session, worker_id: int, job_id: int, channel: str) -> Application:
    """Writes consent_log, then application. Will raise JOB_CLOSED, NOT_ALERTED, ALREADY_APPLIED."""
    log.info("STUB applications.apply worker_id=%s job_id=%s channel=%s", worker_id, job_id, channel)
    return Application(job_id=job_id, worker_id=worker_id, channel=channel, status="applied")  # not persisted


def decline(db: Session, worker_id: int, job_id: int) -> None:
    log.info("STUB applications.decline worker_id=%s job_id=%s", worker_id, job_id)


def confirm_screening(db: Session, application_id: int) -> None:
    log.info("STUB applications.confirm_screening application_id=%s", application_id)
