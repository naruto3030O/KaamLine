"""Preview of the job_alert SMS an employer's job will produce.

The real templates are owned by B (services/templates.py). This mirrors the contract in section 2.9 so the
employer can see the message before posting. When B's template exists, switch this to call it so there is
one source of truth.
"""
SAMPLE_KM = "5.5"

from app.services.matching import pay_words, trust_sentence  # noqa: E402


def render_job_alert_preview(job_code: str, job, village: str, trust: int | None = None) -> str:
    """B's English job_alert wording, plus what we now tell workers: pay as offered (per day or per month),
    a long-term or seasonal job, training, and the employer's trust in words."""
    h = f"{float(job.hours_per_day):g}"
    extras = []
    if job.job_length == "long_term":
        extras.append("long-term job")
    elif job.job_length == "seasonal":
        extras.append("seasonal job")
    if job.training_given:
        extras.append("training given")
    meta = "".join(f", {e}" for e in extras)
    trust_part = trust_sentence(trust, "en-IN") if trust is not None else ""
    return (
        f"Kaam Line: a new job for you. {job.title} in {village} ({SAMPLE_KM} km): {pay_words(job, 'en-IN')}{meta}; "
        f"{h} hours a day, {job.days_per_week} days a week.{trust_part} "
        f"Want this job? Reply {job_code}-01. Not interested? Reply {job_code}-02. "
        f"Kaam Line never asks for money."
    )
