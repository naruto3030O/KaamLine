import logging

from sqlalchemy.orm import Session

log = logging.getLogger(__name__)


def alert_worker(db: Session, worker_id: int) -> int:
    """After registration: send open matching jobs. Returns alerts sent."""
    log.info("STUB matching.alert_worker worker_id=%s", worker_id)
    return 0


def jobs_for_worker(db: Session, worker_id: int, limit: int = 3) -> list:
    """Voice menu 'jobs near me'."""
    log.info("STUB matching.jobs_for_worker worker_id=%s limit=%s", worker_id, limit)
    return []
