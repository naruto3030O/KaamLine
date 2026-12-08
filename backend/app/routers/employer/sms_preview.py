"""Preview of the job_alert SMS an employer's job will produce.

The real templates are owned by B (services/templates.py). This mirrors the contract in section 2.9 so the
employer can see the message before posting. When B's template exists, switch this to call it so there is
one source of truth.
"""
SAMPLE_KM = "5.5"


def render_job_alert_preview(job_code: str, title: str, wage: int, hours, days: int, village: str) -> str:
    h = f"{float(hours):g}"
    return (
        f"Kaam Line: {title}. Rs{wage}/day, {h} hrs, {days} days/wk. {village}, {SAMPLE_KM} km. "
        f"Job {job_code}. Reply 1 to apply, 2 not interested. Kaam Line never asks for money."
    )
