"""Pay: per day or per month, and how a job's pay is written for people.

Every job keeps `daily_wage` filled. For a monthly job it is the salary per working day
(salary / working days in an average month), so matching, the listing check and the phone side
compare every job the same way.
"""
import math

WEEKS_PER_MONTH = 52 / 12
PAY_UNITS = ("day", "month")
JOB_LENGTHS = ("short", "seasonal", "long_term")
PAYMENT_METHODS = ("cash", "upi", "bank")


def per_day(monthly_salary: int, days_per_week: int) -> int:
    """₹12,000 a month at 6 days a week -> ₹462 a day (26 working days)."""
    return max(1, math.floor(monthly_salary / (days_per_week * WEEKS_PER_MONTH) + 0.5))


def pay_text(pay_unit: str, daily_wage: int, monthly_salary: int | None) -> str:
    """Rs 12000/month or Rs 500/day: the way the employer offered it."""
    return f"Rs {monthly_salary}/month" if pay_unit == "month" and monthly_salary else f"Rs {daily_wage}/day"
