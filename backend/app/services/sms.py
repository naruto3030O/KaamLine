import logging

from sqlalchemy.orm import Session

log = logging.getLogger(__name__)


def send_sms(db: Session, phone: str, template: str, lang: str, params: dict,
             job_id: int | None = None, application_id: int | None = None) -> int:
    """Returns the new message id. STUB: writes nothing, returns 0."""
    log.info("STUB sms.send_sms phone=%s template=%s lang=%s", phone, template, lang)
    return 0
