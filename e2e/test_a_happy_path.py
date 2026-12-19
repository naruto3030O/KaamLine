"""A's happy path, in a real browser: language toggle, signup, post a job, listing check publishes it and alerts
workers, a fee job is blocked with reasons (also shown in Hindi), and the admin sees it in the live feed and metrics.

Needs the demo seed (python backend/reset_demo.py --yes). Safe to run any number of times: it creates a new
employer each run and leaves the seed untouched.
"""
import datetime as dt
import re
import time

from conftest import API, WEB


def choose(page, code):
    """Open the language list and pick one (the first visible language button on the page)."""
    page.locator('[data-testid^="lang-toggle"]:visible').first.click()
    page.get_by_test_id(f"lang-{code}").click()


def test_employer_happy_path(page):
    run = str(int(time.time() * 1000))[-9:]
    email, phone = f"e2e{run}@demo.example", "9" + run
    today = dt.date.today().isoformat()
    tomorrow = (dt.date.today() + dt.timedelta(days=1)).isoformat()

    # 1. Landing page, Hindi and back
    page.goto(WEB + "/")
    page.get_by_role("heading", name=re.compile("^Hire reliable workers")).wait_for()
    choose(page, "hi")
    page.get_by_role("heading", name=re.compile("^भरोसेमंद कामगार पाएँ")).wait_for()
    assert page.evaluate("document.documentElement.lang") == "hi"
    choose(page, "ta")
    page.get_by_role("heading", name=re.compile("^நம்பகமான தொழிலாளர்கள்")).wait_for()
    assert page.evaluate("document.documentElement.lang") == "ta"
    choose(page, "en")
    page.get_by_role("heading", name=re.compile("^Hire reliable workers")).wait_for()

    # 2. Sign up
    page.get_by_role("link", name="Register").click()
    page.get_by_label("Business name").fill(f"E2E Builders {run}")
    page.get_by_label("Your name").fill("Esha Test")
    page.get_by_label("Mobile number").fill(phone)
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password", exact=True).fill("password123")
    page.get_by_role("button", name="Create account").click()
    page.get_by_role("heading", name="Hello, Esha Test").wait_for()

    # 3. Post a job in three steps
    page.get_by_role("link", name="Post a job").first.click()
    page.get_by_label("Type of work").click()
    page.get_by_role("option", name="Construction").click()
    page.get_by_label("Job title").fill("Mason helper")
    page.get_by_label("What will the worker do?").fill("Help our masons build a house near the temple.")
    page.get_by_label("Workers needed").fill("3")
    page.get_by_role("button", name="Next").click()
    page.get_by_label("Daily wage (₹)").fill("500")
    page.get_by_label("Start date").click()                   # our themed calendar
    page.locator(f'[data-date="{tomorrow}"]').click()
    page.get_by_label("Last day to apply").click()
    page.locator(f'[data-date="{today}"]').click()
    page.get_by_text("UPI", exact=True).click()                       # how the worker will be paid
    page.get_by_role("button", name="Next").click()
    page.get_by_label("Where is the work?").fill("999001")
    page.get_by_role("button", name=re.compile("999001")).click()
    preview = page.get_by_test_id("sms-preview")
    preview.wait_for()
    assert "Kaam Line never asks for money." in preview.inner_text()
    page.get_by_role("button", name="Save as draft").click()
    page.get_by_role("button", name="Check and publish").click()

    # 4. The listing check publishes it and matching alerts nearby workers
    result = page.get_by_test_id("check-result")
    result.get_by_role("heading", name="Published").wait_for()
    alerted = int(re.search(r"Workers alerted:\s*(\d+)", result.inner_text()).group(1))
    assert alerted >= 1, "no worker alerted: is the demo seed loaded? (python backend/reset_demo.py --yes)"
    job_code = re.search(r"job code (\d{4})", page.get_by_role("heading", name=re.compile("SMS workers will receive")).inner_text()).group(1)

    # 5. A job that asks workers for money is blocked, with reasons
    fee_id = page.evaluate("""async ([api, start, start_today]) => {
        const r = await fetch(api + '/api/employer/jobs', {method: 'POST', headers: {'Content-Type': 'application/json',
          Authorization: 'Bearer ' + localStorage.getItem('kaamline_employer_token')}, body: JSON.stringify({
          category: 'other', title: 'Easy job', description: 'Pay ₹500 registration fee to join. WhatsApp me.',
          openings: 5, daily_wage: 500, pay_cycle: 'daily', hours_per_day: 8, days_per_week: 6, start_date: start,
          apply_by: start_today, pincode: '999001', benefits: []})});
        return (await r.json()).id }""", [API, tomorrow, today])
    page.goto(f"{WEB}/jobs/{fee_id}")
    page.get_by_role("button", name="Check and publish").click()
    result = page.get_by_test_id("check-result")
    result.get_by_role("heading", name="Rejected").wait_for()
    assert "Asks workers to pay money" in result.inner_text()

    # 6. The same result in Bengali and Hindi, including the reason
    choose(page, "bn")
    result.get_by_role("heading", name="বাতিল").wait_for()
    assert "কর্মীদের কাছে টাকা চাওয়া হয়েছে" in result.inner_text()
    choose(page, "hi")
    result.get_by_role("heading", name="अस्वीकृत").wait_for()
    assert "कामगारों से पैसे माँगे गए हैं" in result.inner_text()
    page.get_by_role("link", name="डैशबोर्ड").first.click()
    page.get_by_role("heading", name="नमस्ते, Esha Test").wait_for()
    page.set_viewport_size({"width": 360, "height": 740})
    assert page.evaluate("document.documentElement.scrollWidth") <= 360, "Hindi dashboard overflows at 360 px"
    page.set_viewport_size({"width": 1280, "height": 900})
    choose(page, "en")
    page.get_by_role("button", name="Log out").click()
    page.wait_for_url("**/login")

    # 7. The admin sees the agents at work and the impact numbers
    page.get_by_label("Email").fill("admin@kaamline.demo")
    page.get_by_label("Password", exact=True).fill("demo1234")
    page.get_by_role("button", name="Log in").click()
    page.wait_for_url(re.compile(r".*/admin(/metrics)?$"))   # staff land on their own pages, not the employer dashboard
    assert page.get_by_role("link", name="Post a job").count() == 0
    page.get_by_role("link", name="Live feed").click()
    page.get_by_text(f"Listing check passed job {job_code}").wait_for()
    page.get_by_text(re.compile(r"Listing check blocked job \d{4}")).first.wait_for()
    page.get_by_text(re.compile(f"Matching sent job {job_code} to")).first.wait_for()
    page.get_by_role("link", name="Impact").click()
    tile = page.locator("section[aria-label='Headline metrics'] > div", has_text="Fake listings blocked")
    tile.wait_for()
    assert int(re.search(r"(\d+)\s*jobs", tile.inner_text()).group(1)) >= 2   # the seeded fake job and this run's
