"""Preview of the job_alert SMS an employer's job will produce.

The real templates are owned by B (services/templates.py). This mirrors the contract in section 2.9 so the
employer can see the message before posting. When B's template exists, switch this to call it so there is
one source of truth.
"""
SAMPLE_KM = "5.5"


def render_job_alert_preview(job_code: str, title: str, wage: int, hours, days: int, village: str,
                             trust: int | None = None) -> str:
    """Same wording as B's English job_alert template, with the employer's trust score that workers now see."""
    h = f"{float(hours):g}"
    trust_part = f"Employer trust {trust}/100. " if trust is not None else ""
    return (
        f"Job {job_code}: {title}, Rs {wage}/day, {h}h x {days}d, {village} ({SAMPLE_KM} km). {trust_part}"
        f"To apply: Call 1800 1800, say your secret word, press 4, and enter code {job_code}. "
        f"Kaam Line never asks for money."
    )
