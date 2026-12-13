"""Preview of the job_alert SMS an employer's job will produce.

The real templates are owned by B (services/templates.py). This mirrors the contract in section 2.9 so the
employer can see the message before posting. When B's template exists, switch this to call it so there is
one source of truth.
"""
SAMPLE_KM = "5.5"

from app.services.pay import pay_text  # noqa: E402
from app.services.matching import trust_words  # noqa: E402


def render_job_alert_preview(job_code: str, job, village: str, trust: int | None = None) -> str:
    """B's English job_alert wording, plus what we now tell workers: pay as offered (per day or per month),
    a long-term or seasonal job, training, and the employer's trust score."""
    h = f"{float(job.hours_per_day):g}"
    extras = []
    if job.job_length == "long_term":
        extras.append("Long-term job")
    elif job.job_length == "seasonal":
        extras.append("Seasonal job")
    if job.training_given:
        extras.append("training given")
    extra = (", ".join(extras) + ". ") if extras else ""
    extra = extra[:1].upper() + extra[1:]
    trust_part = f"{trust_words(trust, 'en-IN')}. " if trust is not None else ""
    return (
        f"Job {job_code}: {job.title}, {pay_text(job.pay_unit, job.daily_wage, job.monthly_salary)}, "
        f"{h}h x {job.days_per_week}d, {village} ({SAMPLE_KM} km). {extra}{trust_part}"
        f"To apply: Call 1800 1800, say your secret word, press 4, and enter code {job_code}. "
        f"Kaam Line never asks for money."
    )
