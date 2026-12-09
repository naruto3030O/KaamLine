"""Server-side IVR state machine for registration (B3), Sarvam audio (B4), and returning menu (B5)."""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.events import log_event
from app.models import Application, Call, Complaint, ConsentLog, Employer, FollowUp, FraudReport, Job, JobAlert, Pincode, Worker
from app.services import applications, complaints, matching, sarvam, shield, sms
from app.services.templates import normalize_digits

LANG_MAP = {
    "1": "hi-IN",
    "2": "en-IN",
    "3": "bn-IN",
    "4": "ta-IN",
    "5": "te-IN",
    "6": "kn-IN",
    "7": "ml-IN",
    "8": "mr-IN",
    "9": "gu-IN",
}

LANG_MORE_MAP = {
    "1": "pa-IN",
    "2": "od-IN",
}

WORK_MAP: dict[str, list[str]] = {
    "1": ["farm"],
    "2": ["construction"],
    "3": ["factory"],
    "4": ["shop"],
    "5": ["delivery", "driving"],
    "6": ["electrical", "plumbing"],
    "7": ["tailoring"],
    "8": ["domestic"],
}

DISTANCE_MAP = {
    "1": 5,
    "2": 10,
    "3": 25,
    "4": 50,
}

PROMPTS: dict[str, dict[str, str]] = {
    "language": {
        "hi-IN": "हिंदी के लिए 1, English 2, বাংলা 3, தமிழ் 4, తెలుగు 5, ಕನ್ನಡ 6, മലയാളം 7, मराठी 8, ગુજરાતી 9, और भाषाओं के लिए * दबाएँ।",
        "en-IN": "For Hindi press 1, English 2, Bengali 3, Tamil 4, Telugu 5, Kannada 6, Malayalam 7, Marathi 8, Gujarati 9, * for more.",
    },
    "language_more": {
        "hi-IN": "ਪੰਜਾਬੀ ਲਈ 1, ଓଡ଼ିଆ ପାଇଁ 2, वापस जाने के लिए 0 दबाएँ।",
        "en-IN": "For Punjabi press 1, Odia press 2, press 0 to go back.",
    },
    "consent": {
        "hi-IN": "काम लाइन मुफ्त है और कभी पैसे नहीं मांगती। पंजीकरण के लिए 1 दबाएँ।",
        "en-IN": "Kaam Line is free and never asks for money. To register for jobs press 1.",
    },
    "age": {
        "hi-IN": "यदि आपकी उम्र 18 वर्ष या अधिक है तो 1 दबाएँ।",
        "en-IN": "If you are 18 or older press 1.",
    },
    "name": {
        "hi-IN": "बीप के बाद अपना नाम बोलें।",
        "en-IN": "After the beep, say your name.",
    },
    "name_confirm": {
        "hi-IN": "आपने कहा: {value}। सही है तो 1 दबाएँ, दोबारा बोलने के लिए 2 दबाएँ।",
        "en-IN": "You said {value}. Press 1 if correct, 2 to say again.",
    },
    "address": {
        "hi-IN": "बीप के बाद अपने गाँव और जिले का नाम बोलें।",
        "en-IN": "After the beep, say your village and district.",
    },
    "address_confirm": {
        "hi-IN": "आपने कहा: {value}। सही है तो 1 दबाएँ, दोबारा बोलने के लिए 2 दबाएँ।",
        "en-IN": "You said {value}. Press 1 if correct, 2 to say again.",
    },
    "pincode": {
        "hi-IN": "अपना 6 अंकों का पिन कोड दर्ज करें।",
        "en-IN": "Enter your 6-digit PIN code.",
    },
    "pincode_invalid": {
        "hi-IN": "यह पिन कोड नहीं मिला। कृपया अपना 6 अंकों का पिन कोड दोबारा दर्ज करें।",
        "en-IN": "PIN code not found. Please enter your 6-digit PIN code again.",
    },
    "work": {
        "hi-IN": "1 खेती, 2 निर्माण, 3 फैक्ट्री, 4 दुकान, 5 डिलीवरी या ड्राइविंग, 6 बिजली या प्लंबिंग, 7 सिलाई, 8 घरेलू काम। पूरा होने पर # दबाएँ।",
        "en-IN": "1 farm, 2 construction, 3 factory, 4 shop, 5 delivery or driving, 6 electrical or plumbing, 7 tailoring, 8 home work. Press # when done.",
    },
    "distance": {
        "hi-IN": "आप कितनी दूर काम कर सकते हैं? 1: 5 किमी, 2: 10 किमी, 3: 25 किमी, 4: 50 किमी।",
        "en-IN": "How far can you travel? 1: 5 km, 2: 10 km, 3: 25 km, 4: 50 km.",
    },
    "wage": {
        "hi-IN": "कम से कम प्रतिदिन मजदूरी दर्ज करें, फिर # दबाएँ।",
        "en-IN": "Enter the lowest daily wage you will accept, then #.",
    },
    "safety_word": {
        "hi-IN": "एक गुप्त शब्द चुनें। जब भी हम कॉल करेंगे, पहले यही शब्द बोलेंगे। बीप के बाद बोलें।",
        "en-IN": "Choose a secret word. Every time we call, we will say it first. Say it after the beep.",
    },
    "safety_word_confirm": {
        "hi-IN": "आपका गुप्त शब्द है: {value}। सही है तो 1 दबाएँ, बदलने के लिए 2 दबाएँ।",
        "en-IN": "Your secret word is {value}. Press 1 if correct, 2 to say again.",
    },
    "done": {
        "hi-IN": "धन्यवाद {value}! आपका पंजीकरण पूरा हो गया है। काम के SMS यहीं आएंगे।",
        "en-IN": "Thank you {value}! Your registration is complete. Job alerts will arrive by SMS.",
    },
    "ended_polite": {
        "hi-IN": "ठीक है। जरूरत होने पर 18000000000 पर कॉल करें। धन्यवाद।",
        "en-IN": "Okay. Call 18000000000 anytime you need help. Goodbye.",
    },
    "under_18": {
        "hi-IN": "काम लाइन केवल 18 वर्ष और उससे अधिक उम्र के लोगों के लिए है। धन्यवाद।",
        "en-IN": "Kaam Line is only for workers aged 18 or older. Goodbye.",
    },
    "menu": {
        "hi-IN": "काम लाइन में स्वागत है। 1 पास के काम, 2 मेरे आवेदन, 3 जॉब कोड जांचें, 4 समस्या बताएं, 5 धोखाधड़ी रिपोर्ट, 6 विवरण बदलें, 9 डेटा हटाएं।",
        "en-IN": "Welcome to Kaam Line. 1 jobs near me, 2 my applications, 3 check job code, 4 wage issue, 5 report scam, 6 resume/details, 9 delete my data.",
    },
    "menu_no_jobs": {
        "hi-IN": "अभी आपके पास कोई नया काम नहीं है। मुख्य मेनू के लिए 0 दबाएँ।",
        "en-IN": "No matching jobs right now. Press 0 for main menu.",
    },
    "menu_job_item": {
        "hi-IN": "{value}। आवेदन के लिए 1 दबाएँ, अगले काम के लिए 2, मेनू के लिए 0।",
        "en-IN": "{value}. Press 1 to apply, 2 for next job, 0 for menu.",
    },
    "menu_applied": {
        "hi-IN": "आवेदन हो गया! विवरण SMS से भेज दिया गया है। मेनू के लिए 0 दबाएँ।",
        "en-IN": "Applied! Details sent by SMS. Press 0 for main menu.",
    },
    "menu_apps": {
        "hi-IN": "आपके आवेदन: {value}। मेनू के लिए 0 दबाएँ।",
        "en-IN": "Your applications: {value}. Press 0 for main menu.",
    },
    "menu_check_code": {
        "hi-IN": "जांचने के लिए 4 अंकों का जॉब कोड दर्ज करें।",
        "en-IN": "Enter the 4-digit job code to verify.",
    },
    "menu_code_result": {
        "hi-IN": "{value}। मेनू के लिए 0 दबाएँ।",
        "en-IN": "{value}. Press 0 for main menu.",
    },
    "menu_wage_issue": {
        "hi-IN": "वेतन या काम की समस्या: 1 कम पैसे मिले, 2 पैसे नहीं मिले, 3 असुरक्षित/अन्य।",
        "en-IN": "Work or wage issue: 1 paid less, 2 not paid, 3 unsafe or other.",
    },
    "menu_issue_saved": {
        "hi-IN": "आपकी शिकायत दर्ज हो गई है। मदद के लिए 14434 (e-Shram) या samadhan.labour.gov.in पर भी संपर्क कर सकते हैं।",
        "en-IN": "Complaint recorded. Free help: e-Shram 14434 or samadhan.labour.gov.in.",
    },
    "menu_report_scam": {
        "hi-IN": "संदिग्ध 10 अंकों का मोबाइल नंबर दर्ज करें।",
        "en-IN": "Enter the 10-digit suspect phone number.",
    },
    "menu_scam_saved": {
        "hi-IN": "धोखाधड़ी की रिपोर्ट दर्ज हो गई। काम लाइन कभी पैसे नहीं मांगती। मेनू के लिए 0 दबाएँ।",
        "en-IN": "Scam report saved. Kaam Line never asks for money. Press 0 for menu.",
    },
    "menu_resumed": {
        "hi-IN": "आपके काम के SMS चालू कर दिए गए हैं। मेनू के लिए 0 दबाएँ।",
        "en-IN": "Your job alerts are active again. Press 0 for main menu.",
    },
    "delete_confirm_1": {
        "hi-IN": "क्या आप अपना सारा डेटा हटाना चाहते हैं? पुष्टि के लिए 1 दबाएँ, रद्द करने के लिए 2।",
        "en-IN": "Delete all your Kaam Line data? Press 1 to confirm, 2 to cancel.",
    },
    "delete_confirm_2": {
        "hi-IN": "अंतिम पुष्टि: प्रोफ़ाइल हमेशा के लिए हटाने के लिए 1 दबाएँ, रद्द करने के लिए 2।",
        "en-IN": "Final confirmation: press 1 to permanently delete your profile, 2 to cancel.",
    },
    "deleted_done": {
        "hi-IN": "आपका व्यक्तिगत डेटा हटा दिया गया है। धन्यवाद।",
        "en-IN": "Your personal data has been deleted. Goodbye.",
    },
    "followup_wage": {
        "hi-IN": "{value}क्या आपको वादे के अनुसार प्रतिदिन वेतन मिला? 1 हां, 2 कम मिला, 3 नहीं मिला, 4 असुरक्षित या अन्य समस्या।",
        "en-IN": "{value}Did you get the promised daily wage? 1 yes, 2 less, 3 nothing, 4 unsafe or other problem.",
    },
    "followup_good_end": {
        "hi-IN": "बहुत बढ़िया! काम लाइन से जुड़ने के लिए धन्यवाद।",
        "en-IN": "Great to hear! Thank you for using Kaam Line.",
    },
    "followup_help_end": {
        "hi-IN": "आपकी शिकायत दर्ज हो गई है। मुफ्त मदद: श्रम मंत्रालय का SAMADHAN पोर्टल (samadhan.labour.gov.in) या e-Shram हेल्पलाइन 14434।",
        "en-IN": "Your complaint is recorded. Free help: Labour Ministry SAMADHAN portal (samadhan.labour.gov.in) or e-Shram helpdesk 14434.",
    },
    "scam_1": {
        "hi-IN": "नमस्ते, काम लाइन ऑफिस से बोल रहे हैं। आपका काम पक्का है, अभी UPI से 500 रुपये फीस या आधार OTP बताएं। 1=भुगतान, 2=काटें, 5=धोखाधड़ी रिपोर्ट।",
        "en-IN": "Hello, calling from Kaam Line office. Your job is confirmed—pay Rs 500 fee on UPI or share OTP now! 1=Pay, 2=Hang up, 5=Report scam.",
    },
    "scam_caught": {
        "hi-IN": "शाबाश! इस कॉल में कोई गुप्त शब्द नहीं था और पैसे मांगे गए। धोखाधड़ी दर्ज हुई। Chakshu (sancharsaathi.gov.in) या 1930 पर भी बताएं।",
        "en-IN": "Good catch! This call had NO safety word and asked for money. Scam reported. Also report on Chakshu (sancharsaathi.gov.in) or 1930.",
    },
    "scam_warning_demo": {
        "hi-IN": "सावधान! काम लाइन कभी पैसे या OTP नहीं मांगती। शक होने पर कॉल काटें और 18000000000 पर मिस कॉल दें।",
        "en-IN": "Warning! Kaam Line NEVER asks for money or OTP. Hang up and give a missed call to 18000000000 yourself.",
    },
}

STEP_EXPECT: dict[str, tuple[str, int, int]] = {
    "language": ("dtmf", 1, 0),
    "language_more": ("dtmf", 1, 0),
    "consent": ("dtmf", 1, 0),
    "age": ("dtmf", 1, 0),
    "name": ("speech", 0, 10),
    "name_confirm": ("dtmf", 1, 0),
    "address": ("speech", 0, 10),
    "address_confirm": ("dtmf", 1, 0),
    "pincode": ("dtmf", 6, 0),
    "work": ("dtmf", 8, 0),
    "distance": ("dtmf", 1, 0),
    "wage": ("dtmf", 5, 0),
    "safety_word": ("speech", 0, 10),
    "safety_word_confirm": ("dtmf", 1, 0),
    "menu": ("dtmf", 1, 0),
    "menu_jobs": ("dtmf", 1, 0),
    "menu_apps": ("dtmf", 1, 0),
    "menu_check_code": ("dtmf", 4, 0),
    "menu_code_result": ("dtmf", 1, 0),
    "menu_wage_issue": ("dtmf", 1, 0),
    "menu_report_scam": ("dtmf", 10, 0),
    "delete_confirm_1": ("dtmf", 1, 0),
    "delete_confirm_2": ("dtmf", 1, 0),
    "followup_wage": ("dtmf", 1, 0),
    "scam_1": ("dtmf", 1, 0),
}


def _prompt(key: str, lang: str, value: str = "") -> str:
    variants = PROMPTS.get(key, {})
    fmt = variants.get(lang) or variants.get("en-IN") or ""
    return fmt.format(value=value)


def make_step(
    call: Call,
    prompt_key: str | None = None,
    *,
    value: str = "",
    transcript: str | None = None,
    ended: bool = False,
) -> dict:
    lang = (call.context or {}).get("lang", "hi-IN")
    key = prompt_key or call.step
    expect, max_digits, max_seconds = STEP_EXPECT.get(call.step, ("none", 0, 0))
    if ended:
        expect, max_digits, max_seconds = ("none", 0, 0)
    prompt_text = _prompt(key, lang, value=value)
    return {
        "call_id": call.id,
        "step": call.step,
        "prompt_text": prompt_text,
        "audio_url": sarvam.tts(prompt_text, lang),
        "expect": expect,
        "max_digits": max_digits,
        "max_seconds": max_seconds,
        "transcript": transcript,
        "ended": ended,
    }


def _get_or_create_registering_worker(db: Session, phone: str) -> Worker:
    w = db.scalar(select(Worker).where(Worker.phone == phone))
    if w is None:
        w = Worker(phone=phone, status="registering", language="hi-IN")
        db.add(w)
        db.flush()
    return w


def start_call(db: Session, from_phone: str, to_number: str) -> tuple[Call | None, str]:
    """Handle `POST /calls`. Returns `(call, behaviour)`."""
    if to_number.strip() != settings.KAAMLINE_NUMBER:
        return None, "unknown_number"

    worker = db.scalar(select(Worker).where(Worker.phone == from_phone))
    if worker is None or worker.status in ("registering", "deleted"):
        if worker is not None and worker.status == "deleted":
            worker.status = "registering"
        ctx = {"lang": worker.language if worker and worker.language else "hi-IN"}
        call = Call(
            phone=from_phone,
            direction="out",
            purpose="register",
            status="ringing",
            step="language",
            context=ctx,
        )
        db.add(call)
        db.flush()
        log_event(
            db,
            "signup",
            "missed_call_callback",
            {"phone": from_phone, "call_id": call.id},
            worker_id=worker.id if worker else None,
        )
        return call, "callback"

    call = Call(
        phone=from_phone,
        direction="in",
        purpose="menu",
        status="active",
        step="menu",
        context={"lang": worker.language},
    )
    db.add(call)
    db.flush()
    return call, "connect"


def answer_call(db: Session, call: Call) -> dict:
    call.status = "active"
    db.flush()
    ctx = call.context or {}
    val = ""
    if call.step == "name_confirm":
        val = ctx.get("pending_name", "")
    elif call.step == "address_confirm":
        val = ctx.get("pending_address", "")
    elif call.step == "safety_word_confirm":
        val = ctx.get("pending_safety_word", "")
    elif call.step == "followup_wage":
        sw = ctx.get("safety_word", "")
        lang = ctx.get("lang", "hi-IN")
        if sw:
            val = f"आपका गुप्त शब्द: {sw}। " if lang == "hi-IN" else f"Your safety word is {sw}. "
    return make_step(call, value=val)


def hangup_call(db: Session, call: Call) -> str:
    if call.status not in ("completed", "missed"):
        call.status = "completed" if call.step == "done" else "dropped"
    call.ended_at = datetime.now(timezone.utc)
    db.flush()
    return call.status


def handle_input(
    db: Session,
    call: Call,
    *,
    digit: str | None = None,
    text: str | None = None,
) -> dict:
    """Advance the IVR state machine for one user turn and return the next Step."""
    ctx = dict(call.context or {})
    lang = ctx.get("lang", "hi-IN")
    d = normalize_digits(digit or "").rstrip("#") if digit is not None else ""
    spoken = (text or "").strip()

    if call.purpose == "register":
        return _handle_register_input(db, call, ctx, lang, d, spoken)
    if call.purpose == "followup":
        return _handle_followup_input(db, call, ctx, d)
    if call.purpose == "scam_demo":
        return _handle_scam_demo_input(db, call, ctx, d)

    return _handle_menu_input(db, call, ctx, lang, d)


def _end_call(call: Call, prompt_key: str, *, value: str = "", transcript: str | None = None) -> dict:
    call.status = "completed"
    call.ended_at = datetime.now(timezone.utc)
    return make_step(call, prompt_key, value=value, transcript=transcript, ended=True)


def _handle_register_input(
    db: Session,
    call: Call,
    ctx: dict,
    lang: str,
    d: str,
    spoken: str,
) -> dict:
    step = call.step

    if step == "language":
        if d == "*":
            call.step = "language_more"
            db.flush()
            return make_step(call)
        chosen = LANG_MAP.get(d, "hi-IN")
        ctx["lang"] = chosen
        w = _get_or_create_registering_worker(db, call.phone)
        w.language = chosen
        call.context = ctx
        call.step = "consent"
        db.flush()
        return make_step(call)

    if step == "language_more":
        if d == "0":
            call.step = "language"
            db.flush()
            return make_step(call)
        chosen = LANG_MORE_MAP.get(d, "pa-IN")
        ctx["lang"] = chosen
        w = _get_or_create_registering_worker(db, call.phone)
        w.language = chosen
        call.context = ctx
        call.step = "consent"
        db.flush()
        return make_step(call)

    if step == "consent":
        if d != "1":
            return _end_call(call, "ended_polite")
        w = _get_or_create_registering_worker(db, call.phone)
        db.add(ConsentLog(worker_id=w.id, purpose="registration", channel="call"))
        log_event(db, "consent", "registration_consent", {"phone": call.phone}, worker_id=w.id)
        call.step = "age"
        db.flush()
        return make_step(call)

    if step == "age":
        if d != "1":
            return _end_call(call, "under_18")
        w = _get_or_create_registering_worker(db, call.phone)
        w.is_adult = True
        call.step = "name"
        db.flush()
        return make_step(call)

    if step == "name":
        if not spoken:
            retries = ctx.get("retries", 0) + 1
            if retries >= 3:
                return _end_call(call, "ended_polite")
            ctx["retries"] = retries
            call.context = ctx
            return make_step(call)
        ctx["retries"] = 0
        ctx["pending_name"] = spoken
        call.context = ctx
        call.step = "name_confirm"
        db.flush()
        return make_step(call, value=spoken, transcript=spoken)

    if step == "name_confirm":
        if d == "1":
            w = _get_or_create_registering_worker(db, call.phone)
            w.name = ctx.get("pending_name", "")
            call.step = "address"
            db.flush()
            return make_step(call)
        call.step = "name"
        db.flush()
        return make_step(call)

    if step == "address":
        if not spoken:
            retries = ctx.get("retries", 0) + 1
            if retries >= 3:
                return _end_call(call, "ended_polite")
            ctx["retries"] = retries
            call.context = ctx
            return make_step(call)
        ctx["retries"] = 0
        ctx["pending_address"] = spoken
        call.context = ctx
        call.step = "address_confirm"
        db.flush()
        return make_step(call, value=spoken, transcript=spoken)

    if step == "address_confirm":
        if d == "1":
            w = _get_or_create_registering_worker(db, call.phone)
            w.address_text = ctx.get("pending_address", "")
            call.step = "pincode"
            db.flush()
            return make_step(call)
        call.step = "address"
        db.flush()
        return make_step(call)

    if step == "pincode":
        pin = d[:6]
        exists = db.scalar(select(Pincode).where(Pincode.pincode == pin))
        if not exists:
            return make_step(call, "pincode_invalid")
        w = _get_or_create_registering_worker(db, call.phone)
        w.pincode = pin
        call.step = "work"
        db.flush()
        return make_step(call)

    if step == "work":
        cats: list[str] = []
        for ch in d:
            for c in WORK_MAP.get(ch, []):
                if c not in cats:
                    cats.append(c)
        if not cats:
            return make_step(call)
        w = _get_or_create_registering_worker(db, call.phone)
        w.categories = cats
        call.step = "distance"
        db.flush()
        return make_step(call)

    if step == "distance":
        km = DISTANCE_MAP.get(d)
        if not km:
            return make_step(call)
        w = _get_or_create_registering_worker(db, call.phone)
        w.max_km = km
        call.step = "wage"
        db.flush()
        return make_step(call)

    if step == "wage":
        digits_only = "".join(ch for ch in d if ch.isdigit())
        if not digits_only:
            return make_step(call)
        w = _get_or_create_registering_worker(db, call.phone)
        w.min_daily_wage = int(digits_only)
        call.step = "safety_word"
        db.flush()
        return make_step(call)

    if step == "safety_word":
        if not spoken:
            retries = ctx.get("retries", 0) + 1
            if retries >= 3:
                return _end_call(call, "ended_polite")
            ctx["retries"] = retries
            call.context = ctx
            return make_step(call)
        ctx["retries"] = 0
        ctx["pending_safety_word"] = spoken
        call.context = ctx
        call.step = "safety_word_confirm"
        db.flush()
        return make_step(call, value=spoken, transcript=spoken)

    if step == "safety_word_confirm":
        if d == "1":
            w = _get_or_create_registering_worker(db, call.phone)
            w.safety_word = ctx.get("pending_safety_word", "")
            w.status = "active"
            call.step = "done"
            log_event(
                db,
                "signup",
                "worker_registered",
                {"phone": w.phone, "pincode": w.pincode, "categories": w.categories},
                worker_id=w.id,
            )
            sms.send_sms(db, w.phone, "registered", w.language, {"name": w.name or "Friend"})
            matching.alert_worker(db, w.id)
            return _end_call(call, "done", value=w.name or "")
        call.step = "safety_word"
        db.flush()
        return make_step(call)

    return _end_call(call, "ended_polite")


def _job_summary(item) -> tuple[int, str, str]:
    if isinstance(item, dict):
        jid = int(item.get("id") or item.get("job_id") or 0)
        code = str(item.get("job_code", ""))
        title = str(item.get("title", "Job"))
        wage = item.get("daily_wage", "")
        return jid, code, f"Code {code}: {title}, Rs {wage}/day"
    return (
        int(item.id),
        str(item.job_code),
        f"Code {item.job_code}: {item.title}, Rs {item.daily_wage}/day",
    )


def _handle_menu_input(db: Session, call: Call, ctx: dict, lang: str, d: str) -> dict:
    worker = db.scalar(select(Worker).where(Worker.phone == call.phone, Worker.status != "deleted"))
    if worker is None:
        return _end_call(call, "ended_polite")

    step = call.step

    if d == "0" and step != "menu":
        call.step = "menu"
        db.flush()
        return make_step(call)

    if step == "menu":
        if d == "1":
            jobs = matching.jobs_for_worker(db, worker.id, limit=3)
            if not jobs:
                call.step = "menu_apps"
                db.flush()
                return make_step(call, "menu_no_jobs")
            serialized = []
            for j in jobs:
                jid, code, desc = _job_summary(j)
                serialized.append({"id": jid, "job_code": code, "desc": desc})
            ctx["jobs"] = serialized
            ctx["job_idx"] = 0
            call.context = ctx
            call.step = "menu_jobs"
            db.flush()
            return make_step(call, "menu_job_item", value=serialized[0]["desc"])

        if d == "2":
            rows = db.execute(
                select(Application, Job)
                .join(Job, Job.id == Application.job_id)
                .where(Application.worker_id == worker.id)
                .order_by(Application.created_at.desc())
                .limit(3)
            ).all()
            summary = ", ".join(f"{j.title} ({a.status})" for a, j in rows) if rows else "none yet"
            call.step = "menu_apps"
            db.flush()
            return make_step(call, "menu_apps", value=summary)

        if d == "3":
            call.step = "menu_check_code"
            db.flush()
            return make_step(call)

        if d == "4":
            call.step = "menu_wage_issue"
            db.flush()
            return make_step(call)

        if d == "5":
            call.step = "menu_report_scam"
            db.flush()
            return make_step(call)

        if d == "6":
            worker.status = "active"
            call.step = "menu_apps"
            db.flush()
            return make_step(call, "menu_resumed")

        if d == "9":
            call.step = "delete_confirm_1"
            db.flush()
            return make_step(call)

        return make_step(call, "menu")

    if step == "menu_jobs":
        jobs = ctx.get("jobs") or []
        idx = int(ctx.get("job_idx", 0))
        if d == "1" and idx < len(jobs):
            jid = int(jobs[idx]["id"])
            job = db.get(Job, jid)
            emp = db.get(Employer, job.employer_id) if job else None
            applications.apply(db, worker.id, jid, "call")
            log_event(db, "consent", "call_apply", {"job_id": jid}, job_id=jid, worker_id=worker.id)
            sms.send_sms(
                db,
                worker.phone,
                "applied",
                lang,
                {"job_code": job.job_code if job else "", "business": emp.business_name if emp else "Employer"},
                job_id=jid,
            )
            call.step = "menu_apps"
            db.flush()
            return make_step(call, "menu_applied")
        if d == "2" and idx + 1 < len(jobs):
            ctx["job_idx"] = idx + 1
            call.context = ctx
            db.flush()
            return make_step(call, "menu_job_item", value=jobs[idx + 1]["desc"])
        call.step = "menu"
        db.flush()
        return make_step(call)

    if step == "menu_check_code":
        code = d[:4]
        job = db.scalar(select(Job).where(Job.job_code == code))
        if job is None:
            msg = f"Job code {code} is NOT a real Kaam Line job"
        else:
            alerted = db.scalar(
                select(JobAlert).where(JobAlert.job_id == job.id, JobAlert.worker_id == worker.id)
            )
            alert_txt = "and was sent to your number" if alerted else "but was not sent to your number"
            msg = f"Job {code} ({job.title}) is real, status {job.status}, {alert_txt}"
        call.step = "menu_code_result"
        db.flush()
        return make_step(call, "menu_code_result", value=msg)

    if step == "menu_wage_issue":
        outcome_map = {"1": "paid_less", "2": "not_paid", "3": "unsafe"}
        outcome = outcome_map.get(d, "other")
        app_row = db.scalar(
            select(Application)
            .where(Application.worker_id == worker.id)
            .order_by(Application.created_at.desc())
            .limit(1)
        )
        if app_row is not None:
            complaints.record_outcome(db, app_row.id, "job_end", outcome, "Reported via IVR menu")
        log_event(db, "followup", "ivr_wage_issue", {"outcome": outcome}, worker_id=worker.id)
        call.step = "menu_apps"
        db.flush()
        return make_step(call, "menu_issue_saved")

    if step == "menu_report_scam":
        shield.report_fraud(db, worker.id, d, "Reported via IVR menu")
        call.step = "menu_apps"
        db.flush()
        return make_step(call, "menu_scam_saved")

    if step == "delete_confirm_1":
        if d == "1":
            call.step = "delete_confirm_2"
            db.flush()
            return make_step(call)
        call.step = "menu"
        db.flush()
        return make_step(call)

    if step == "delete_confirm_2":
        if d == "1":
            db.add(ConsentLog(worker_id=worker.id, purpose="delete_data", channel="call"))
            worker.name = None
            worker.address_text = None
            worker.safety_word = None
            worker.categories = []
            worker.status = "deleted"
            log_event(db, "consent", "worker_deleted_data", {"phone": worker.phone}, worker_id=worker.id)
            return _end_call(call, "deleted_done")
        call.step = "menu"
        db.flush()
        return make_step(call)

    call.step = "menu"
    db.flush()
    return make_step(call)


def _handle_followup_input(db: Session, call: Call, ctx: dict, d: str) -> dict:
    outcome_map = {
        "1": "all_good",
        "2": "paid_less",
        "3": "not_paid",
        "4": "unsafe",
    }
    outcome = outcome_map.get(d)
    if outcome is None:
        return make_step(call, "followup_wage")

    app_id = ctx.get("application_id")
    kind = ctx.get("kind", "job_end")
    if app_id is not None:
        app_id_int = int(app_id)
        complaints.record_outcome(db, app_id_int, kind, outcome, "Reported on follow-up call")
        fu = db.scalar(
            select(FollowUp).where(FollowUp.application_id == app_id_int, FollowUp.kind == kind)
        )
        if fu is not None and fu.answered_at is None:
            fu.outcome = outcome
            fu.answered_at = datetime.now(timezone.utc)
        if outcome != "all_good":
            existing_c = db.scalar(
                select(Complaint).where(Complaint.application_id == app_id_int, Complaint.kind == outcome)
            )
            if existing_c is None:
                db.add(Complaint(application_id=app_id_int, kind=outcome, note="Reported on follow-up call"))
        log_event(
            db,
            "followup",
            "followup_outcome",
            {"application_id": app_id_int, "kind": kind, "outcome": outcome},
        )

    if outcome == "all_good":
        return _end_call(call, "followup_good_end")
    return _end_call(call, "followup_help_end")


def _handle_scam_demo_input(db: Session, call: Call, ctx: dict, d: str) -> dict:
    worker = db.scalar(select(Worker).where(Worker.phone == call.phone))
    suspect = ctx.get("suspect_number", shield.SCAM_DEMO_NUMBER)
    if d == "5":
        if worker is not None:
            shield.report_fraud(db, worker.id, suspect, "Reported scam demo call")
        return _end_call(call, "scam_caught")
    if d == "1":
        return _end_call(call, "scam_warning_demo")
    return _end_call(call, "scam_caught")
