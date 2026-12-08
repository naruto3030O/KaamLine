from sqlalchemy.orm import Session

from app.models import AgentEvent


def log_event(db: Session, agent: str, action: str, detail: dict | None = None,
              job_id: int | None = None, worker_id: int | None = None) -> AgentEvent:
    """Record an agent action. Caller owns the commit."""
    ev = AgentEvent(agent=agent, action=action, detail=detail or {}, job_id=job_id, worker_id=worker_id)
    db.add(ev)
    db.flush()
    return ev
