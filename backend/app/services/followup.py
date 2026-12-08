import logging

from sqlalchemy.orm import Session

log = logging.getLogger(__name__)


def on_hired(db: Session, application_id: int) -> None:
    """Schedules day3 and day30 follow-ups."""
    log.info("STUB followup.on_hired application_id=%s", application_id)


def on_job_ended(db: Session, application_id: int) -> None:
    """Sends feedback SMS and rings the worker."""
    log.info("STUB followup.on_job_ended application_id=%s", application_id)
