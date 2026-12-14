"""SMS templates and local-script digit normalization for Kaam Line."""

# Mapping from Indian-script digits to ASCII 0-9.
_DIGIT_RANGES = (
    0x0966,  # Devanagari (hi-IN, mr-IN)
    0x09E6,  # Bengali (bn-IN)
    0x0A66,  # Gurmukhi (pa-IN)
    0x0AE6,  # Gujarati (gu-IN)
    0x0B66,  # Odia (od-IN)
    0x0BE6,  # Tamil (ta-IN)
    0x0C66,  # Telugu (te-IN)
    0x0CE6,  # Kannada (kn-IN)
    0x0D66,  # Malayalam (ml-IN)
)

_DIGIT_TABLE: dict[int, str] = {}
for _base in _DIGIT_RANGES:
    for _offset in range(10):
        _DIGIT_TABLE[_base + _offset] = str(_offset)


def normalize_digits(text: str) -> str:
    """Trim whitespace and convert local-script digits to ASCII 0-9."""
    return text.strip().translate(_DIGIT_TABLE)


TEMPLATES: dict[str, dict[str, str]] = {
    "registered": {
        "en-IN": "Welcome {name}! You are registered on Kaam Line. We will SMS matching jobs. Reply 9 to pause.",
        "hi-IN": "नमस्ते {name}! काम लाइन पर आपका पंजीकरण हो गया। काम के SMS यहीं आएंगे। रोकने के लिए 9 भेजें।",
        "bn-IN": "স্বাগতম {name}! কাম লাইনে আপনার নাম নথিভুক্ত হয়েছে। কাজের SMS এখানেই আসবে। বন্ধ করতে 9 পাঠান।",
        "ta-IN": "வணக்கம் {name}! காம் லைனில் பதிவு முடிந்தது. வேலை SMS இங்கே வரும். நிறுத்த 9 அனுப்பவும்.",
        "te-IN": "స్వాగతం {name}! కామ్ లైన్‌లో మీ నమోదు పూర్తయింది. ఉద్యోగ SMS ఇక్కడ వస్తాయి. ఆపడానికి 9 పంపండి.",
        "kn-IN": "ಸ್ವಾಗತ {name}! ಕಾಮ್ ಲೈನ್‌ನಲ್ಲಿ ನಿಮ್ಮ ನೋಂದಣಿ ಪೂರ್ಣಗೊಂಡಿದೆ. ಕೆಲಸದ SMS ಇಲ್ಲಿ ಬರುತ್ತವೆ. ನಿಲ್ಲಿಸಲು 9 ಕಳುಹಿಸಿ.",
        "ml-IN": "സ്വാഗതം {name}! കാം ലൈനിൽ രജിസ്ട്രേഷൻ പൂർത്തിയായി. ജോലി SMS ഇവിടെ വരും. നിർത്താൻ 9 അയയ്ക്കുക.",
        "mr-IN": "नमस्कार {name}! काम लाइनवर तुमची नोंदणी झाली आहे. कामाचे SMS इथे येतील. थांबवण्यासाठी 9 पाठवा.",
        "gu-IN": "નમસ્તે {name}! કામ લાઇન પર તમારી નોંધણી થઈ ગઈ છે. કામના SMS અહીં આવશે. રોકવા માટે 9 મોકલો.",
        "pa-IN": "ਸਤ ਸ੍ਰੀ ਅਕਾਲ {name}! ਕਾਮ ਲਾਈਨ 'ਤੇ ਤੁਹਾਡੀ ਰਜਿਸਟ੍ਰੇਸ਼ਨ ਹੋ ਗਈ ਹੈ। ਕੰਮ ਦੇ SMS ਇੱਥੇ ਆਉਣਗੇ। ਰੋਕਣ ਲਈ 9 ਭੇਜੋ।",
        "od-IN": "ସ୍ୱାଗତ {name}! କାମ ଲାଇନରେ ଆପଣଙ୍କ ପଞ୍ଜୀକରଣ ହୋଇଗଲା। କାମର SMS ଏଠାକୁ ଆସିବ। ବନ୍ଦ କରିବାକୁ 9 ପଠାନ୍ତୁ।",
    },
    "job_alert": {
        "en-IN": (
            "Kaam Line: a new job for you. {title} in {village} ({km} km): {pay}{usual_note}{job_meta}; "
            "{hours} hours a day, {days} days a week.{trust_note} "
            "Want this job? Reply {job_code}-01. Not interested? Reply {job_code}-02. "
            "Kaam Line never asks for money."
        ),
        "hi-IN": (
            "काम लाइन: आपके लिए नया काम। {title}, {village} ({km} km): {pay}{usual_note}{job_meta}; "
            "रोज़ {hours} घंटे, हफ़्ते में {days} दिन।{trust_note} "
            "यह काम चाहिए तो {job_code}-01 लिखकर भेजें। नहीं चाहिए तो {job_code}-02 भेजें। "
            "काम लाइन कभी पैसे नहीं मांगती।"
        ),
    },
    # Added by A (2026-12-13): several jobs on the same days, side by side, so the worker picks one.
    # {lines} is one line per job: "1) Mason helper, Rampur 2 km, Rs 500/day, 6 days, code 4821".
    "job_choice": {
        "en-IN": (
            "Kaam Line: {count} jobs on the same days near you. Compare and pick one:\n{lines}\n"
            "Reply with the code of the job you want and -01, for example {first_code}-01. "
            "Kaam Line never asks for money."
        ),
        "hi-IN": (
            "काम लाइन: आपके पास एक ही दिनों के {count} काम। तुलना करके एक चुनें:\n{lines}\n"
            "जो काम चाहिए, उसका कोड -01 के साथ भेजें, जैसे {first_code}-01। "
            "काम लाइन कभी पैसे नहीं मांगती।"
        ),
    },
    "job_groups": {
        "en-IN": (
            "Kaam Line work groups. Reply with a number: "
            "1 Construction, 2 Farming, 3 Driving/Delivery, 4 Repair/ITI, "
            "5 Factory, 6 Shop/Office, 7 Beauty/Tailoring/Home, 8 Hotel/Health/Security."
        ),
        "hi-IN": (
            "काम लाइन: काम के समूह। नंबर भेजें: "
            "1 निर्माण 2 खेती 3 गाड़ी/डिलीवरी 4 मरम्मत/ITI "
            "5 फ़ैक्टरी 6 दुकान/ऑफ़िस 7 ब्यूटी/सिलाई/घर 8 होटल/स्वास्थ्य/सुरक्षा।"
        ),
    },
    # Added by A (2026-12-13): a government scheme that fits the worker (app/services/schemes.py).
    "scheme_info": {
        "en-IN": (
            "Kaam Line, a government scheme for you: {scheme}. {summary}{eligibility_note} "
            "Apply via {where}. Free info; never pay an agent. Reply 1 for next scheme."
        ),
        "hi-IN": (
            "काम लाइन, आपके लिए सरकारी योजना: {scheme}। {summary}{eligibility_note} "
            "आवेदन: {where}। यह मुफ़्त है, किसी एजेंट को पैसे न दें। अगली योजना के लिए 1 भेजें।"
        ),
        "bn-IN": (
            "কাম লাইন, আপনার জন্য সরকারি প্রকল্প: {scheme}। {summary}{eligibility_note} "
            "আবেদন: {where}। এটি বিনামূল্যে, এজেন্টকে টাকা দেবেন না। পরের প্রকল্পের জন্য 1 পাঠান।"
        ),
        "ta-IN": (
            "காம் லைன், உங்களுக்கான அரசுத் திட்டம்: {scheme}. {summary}{eligibility_note} "
            "விண்ணப்பம்: {where}. இலவசம்; யாருக்கும் பணம் கொடுக்காதீர்கள். அடுத்த திட்டத்திற்கு 1 அனுப்பவும்."
        ),
        "te-IN": (
            "కామ్ లైన్, మీ కోసం ప్రభుత్వ పథకం: {scheme}. {summary}{eligibility_note} "
            "దరఖాస్తు: {where}. ఉచితం; ఎవరికీ డబ్బు ఇవ్వకండి. తదుపరి పథకానికి 1 పంపండి."
        ),
        "kn-IN": (
            "ಕಾಮ್ ಲೈನ್, ನಿಮಗಾಗಿ ಸರ್ಕಾರಿ ಯೋಜನೆ: {scheme}. {summary}{eligibility_note} "
            "ಅರ್ಜಿ: {where}. ಉಚಿತ ಮಾಹಿತಿ; ಏಜೆಂಟರಿಗೆ ಹಣ ನೀಡಬೇಡಿ. ಮುಂದಿನ ಯೋಜನೆಗೆ 1 ಕಳುಹಿಸಿ."
        ),
        "ml-IN": (
            "കാം ലൈൻ, നിങ്ങൾക്കുള്ള സർക്കാർ പദ്ധതി: {scheme}. {summary}{eligibility_note} "
            "അപേക്ഷ: {where}. സൗജന്യമാണ്; ഏജന്റുമാർക്ക് പണം നൽകരുത്. അടുത്ത പദ്ധതിക്ക് 1 അയയ്ക്കുക."
        ),
        "mr-IN": (
            "काम लाइन, तुमच्यासाठी सरकारी योजना: {scheme}. {summary}{eligibility_note} "
            "अर्ज: {where}. मोफत माहिती; एजंटला पैसे देऊ नका. पुढील योजनेसाठी 1 पाठवा."
        ),
        "gu-IN": (
            "કામ લાઇન, તમારા માટે સરકારી યોજના: {scheme}. {summary}{eligibility_note} "
            "અરજી: {where}. મફત છે; એજન્ટને પૈસા ન આપો. આગળની યોજના માટે 1 મોકલો."
        ),
        "pa-IN": (
            "ਕਾਮ ਲਾਈਨ, ਤੁਹਾਡੇ ਲਈ ਸਰਕਾਰੀ ਯੋਜਨਾ: {scheme}। {summary}{eligibility_note} "
            "ਅਰਜ਼ੀ: {where}। ਇਹ ਮੁਫ਼ਤ ਹੈ, ਏਜੰਟ ਨੂੰ ਪੈਸੇ ਨਾ ਦਿਓ। ਅਗਲੀ ਯੋਜਨਾ ਲਈ 1 ਭੇਜੋ।"
        ),
        "od-IN": (
            "କାମ ଲାଇନ, ଆପଣଙ୍କ ପାଇଁ ସରକାରୀ ଯୋଜନା: {scheme}। {summary}{eligibility_note} "
            "ଆବେଦନ: {where}। ଏହା ମାଗଣା; ଏଜେଣ୍ଟଙ୍କୁ ଟଙ୍କା ଦିଅନ୍ତୁ ନାହିଁ। ପରବର୍ତ୍ତୀ ଯୋଜନା ପାଇଁ 1 ପଠାନ୍ତୁ।"
        ),
    },
    "no_more_schemes": {
        "en-IN": "Kaam Line: All matching government schemes for your profile have been sent. Call 1800 1800 and press 7 anytime to hear them again.",
        "hi-IN": "काम लाइन: आपकी जानकारी के अनुसार सभी उपयुक्त सरकारी योजनाएँ भेजी जा चुकी हैं। दोबारा सुनने के लिए 1800 1800 पर कॉल करके 7 दबाएँ।",
    },
    "applied": {
        "en-IN": "Applied for job {job_code} ({business}){job_details}. Your details are shared. They will SMS/call for screening.",
        "hi-IN": "काम {job_code} ({business}){job_details} में आवेदन हो गया। आपका विवरण भेजा गया है। आगे की जानकारी यहीं मिलेगी।",
    },
    "screening_invite": {
        "en-IN": (
            "{business} invites you on {date_time} at {place}. "
            "Reply 1=I will come, 2=Cannot. Kaam Line never asks for money."
        ),
        "hi-IN": (
            "{business} ने {date_time} को {place} बुलाया है। "
            "1=आऊंगा/आऊंगी, 2=नहीं। काम लाइन कभी पैसे नहीं मांगती।"
        ),
    },
    "hired_receipt": {
        "en-IN": "Hired by {business}: {pay}, {hours}h/day, {pay_cycle} pay{payment_info}, starts {start_date}. Keep this SMS.",
        "hi-IN": "{business} में काम पक्का: {pay}, {hours}घं/दिन, {pay_cycle} भुगतान{payment_info}, शुरू {start_date}। यह SMS संभालकर रखें।",
    },
    "rejected": {
        "en-IN": "Update: Job {job_code} is filled or closed. We will send you new matching jobs soon.",
        "hi-IN": "सूचना: काम {job_code} भर चुका है। जल्द ही नए काम के SMS भेजेंगे।",
    },
    "followup_check": {
        "en-IN": "Check-in from Kaam Line for {business}: Did you get promised pay? Reply 1=All good, 2=Problem (we will call).",
        "hi-IN": "{business} में काम कैसा चल रहा है? क्या पूरा वेतन मिला? 1=सब ठीक, 2=समस्या (हम कॉल करेंगे)।",
    },
    "fraud_warning": {
        "en-IN": "Alert: Number ending {suspect_number} was reported for fraud. Kaam Line never asks for money or OTP.",
        "hi-IN": "सावधान: {suspect_number} पर खत्म होने वाले नंबर की धोखाधड़ी रिपोर्ट हुई है। काम लाइन पैसे/OTP नहीं मांगती।",
    },
    "paused": {
        "en-IN": "Job alerts paused. Call 1800 1800 anytime to resume.",
        "hi-IN": "काम के SMS रोक दिए गए हैं। दोबारा शुरू करने के लिए 1800 1800 पर कॉल करें।",
    },
    "fraud_ack": {
        "en-IN": "Fraud report noted. Report suspicious calls on Chakshu (sancharsaathi.gov.in) or 1930 if money was lost.",
        "hi-IN": "धोखाधड़ी की रिपोर्ट दर्ज हुई। Chakshu (sancharsaathi.gov.in) या पैसे कटने पर 1930 पर भी रिपोर्ट करें।",
    },
    "help": {
        "en-IN": "Kaam Line SMS: Reply 1=Yes/Apply, 2=No, 9=Pause alerts, 0=Report fraud. Or call 1800 1800.",
        "hi-IN": "काम लाइन SMS: 1=हां/आवेदन, 2=नहीं, 9=SMS रोकें, 0=धोखाधड़ी रिपोर्ट। या 1800 1800 पर कॉल करें।",
    },
    "declined": {
        "en-IN": "Okay, skipped job {job_code}. We will send other matching jobs.",
        "hi-IN": "ठीक है, काम {job_code} छोड़ दिया गया। हम अन्य काम भेजेंगे।",
    },
    "screening_confirmed": {
        "en-IN": (
            "Confirmed! {business}{place_part}{emp_phone_part}. "
            "Never pay anything. Tell a family member where you are going. You may bring someone with you. Problem? Call 1800 1800."
        ),
        "hi-IN": (
            "{business} के साथ जांच पक्की{place_part}{emp_phone_part}। "
            "कभी भी पैसे न दें। घर पर बताकर जाएं और चाहें तो किसी को साथ ले जाएं। समस्या हो तो 1800 1800 पर कॉल करें।"
        ),
    },
    "screening_checkin": {
        "en-IN": "Safety check-in for {business}: Did you reach safely? Reply 1=Yes, 2=There was a problem.",
        "hi-IN": "{business} में जांच के लिए सुरक्षित पहुंच गए? 1=हाँ सुरक्षित हूँ, 2=कोई समस्या है।",
    },
    "screening_declined": {
        "en-IN": "Noted that you cannot attend screening for {business}.",
        "hi-IN": "सूचना दर्ज हो गई कि आप {business} की जांच में नहीं आ पाएंगे।",
    },
    "job_closed": {
        "en-IN": "Sorry, job {job_code} is already closed.",
        "hi-IN": "माफ करें, काम {job_code} बंद हो चुका है।",
    },
    "already_applied": {
        "en-IN": "You have already applied for job {job_code}.",
        "hi-IN": "आपने काम {job_code} के लिए पहले ही आवेदन किया है।",
    },
    "already_hired": {
        "en-IN": "You are already hired for job {hired_code} ({hired_title}). You can apply for another job only after finishing that work.",
        "hi-IN": "आप पहले से काम {hired_code} ({hired_title}) पर नियुक्त हैं। यह काम खत्म होने के बाद ही आप नए काम के लिए आवेदन कर सकते हैं।",
    },
    "unknown_job": {
        "en-IN": "Job code {job_code} not found. Check the 4-digit code and try again.",
        "hi-IN": "काम कोड {job_code} नहीं मिला। 4 अंकों का कोड जांचें।",
    },
    "followup_good": {
        "en-IN": "Glad to hear work is going well! Call 1800 1800 anytime if you need help.",
        "hi-IN": "यह जानकर खुशी हुई कि काम ठीक चल रहा है! मदद के लिए 1800 1800 पर कॉल करें।",
    },
    "followup_calling": {
        "en-IN": "We are calling you now to record the wage/work issue.",
        "hi-IN": "समस्या दर्ज करने के लिए हम अभी आपको कॉल कर रहे हैं।",
    },
}


class _SafeDict(dict):
    def __missing__(self, key: str) -> str:
        return ""


def render_template(template: str, lang: str, params: dict) -> str:
    """Render an SMS template in `lang` (falls back to hi-IN, then en-IN)."""
    if template == "raw":
        return str(params.get("body", ""))

    variants = TEMPLATES.get(template)
    if not variants:
        return str(params.get("body", template))

    fmt = variants.get(lang) or variants.get("hi-IN") or variants.get("en-IN", "")
    enriched = dict(params)
    if not enriched.get("pay"):
        wage = enriched.get("wage", 0)
        if enriched.get("pay_unit") == "month" and enriched.get("monthly_salary"):
            enriched["pay"] = f"Rs {enriched['monthly_salary']}/month"
        else:
            enriched["pay"] = f"Rs {wage}/day"
    if "trust_note" not in enriched:
        tr = enriched.get("trust")
        if tr is not None and str(tr).strip() != "":
            enriched["trust_note"] = f" · भरोसा {tr}/100" if lang == "hi-IN" else f" · Employer trust {tr}/100"
        else:
            enriched["trust_note"] = ""
    if "usual_note" not in enriched:
        from app.services.listing_config import USUAL_DAILY_WAGE

        cat = str(enriched.get("category") or "")
        usual = USUAL_DAILY_WAGE.get(cat)
        if usual and enriched.get("pay_unit") != "month":
            lo, hi = int(usual * 0.9), int(usual * 1.1)
            enriched["usual_note"] = f" (आसपास दर: Rs {lo}-{hi})" if lang == "hi-IN" else f" (usual here: Rs {lo}-{hi})"
        else:
            enriched["usual_note"] = ""
    if "job_meta" not in enriched:
        meta_parts = []
        jl = enriched.get("job_length")
        if jl == "long_term":
            meta_parts.append("लंबा काम" if lang == "hi-IN" else "long-term job")
        elif jl == "seasonal":
            meta_parts.append("मौसमी काम" if lang == "hi-IN" else "seasonal job")
        if enriched.get("training_given"):
            meta_parts.append("ट्रेनिंग मिलेगी" if lang == "hi-IN" else "training given")
        enriched["job_meta"] = (", " + ", ".join(meta_parts)) if meta_parts else ""
    if "payment_info" not in enriched:
        pay_parts = []
        pm = str(enriched.get("payment_method") or "").lower()
        if pm == "upi":
            pay_parts.append("UPI से" if lang == "hi-IN" else "via UPI")
        elif pm == "bank":
            pay_parts.append("बैंक से" if lang == "hi-IN" else "via Bank")
        elif pm == "cash":
            pay_parts.append("कैश में" if lang == "hi-IN" else "in Cash")
        jl = enriched.get("job_length")
        if jl == "long_term":
            pay_parts.append("लंबा काम" if lang == "hi-IN" else "long-term")
        elif jl == "seasonal":
            pay_parts.append("मौसमी काम" if lang == "hi-IN" else "seasonal")
        enriched["payment_info"] = (", " + ", ".join(pay_parts)) if pay_parts else ""
    if "job_details" not in enriched:
        detail_parts = []
        title_s = str(enriched.get("title") or "").strip()
        place_s = str(enriched.get("place") or enriched.get("village") or "").strip()
        if title_s:
            detail_parts.append(title_s)
        if place_s:
            detail_parts.append(place_s)
        has_pay = bool(params.get("pay")) or int(enriched.get("wage") or 0) > 0 or (
            enriched.get("pay_unit") == "month" and enriched.get("monthly_salary")
        )
        if has_pay:
            detail_parts.append(str(enriched["pay"]))
        if enriched.get("hours") and enriched.get("days"):
            h_s = f"{float(enriched['hours']):g}"
            detail_parts.append(
                f"रोज़ {h_s}घं/{enriched['days']} दिन" if lang == "hi-IN" else f"{h_s}h/day, {enriched['days']}d/wk"
            )
        enriched["job_details"] = (" — " + ", ".join(detail_parts)) if detail_parts else ""
    enriched.setdefault("eligibility_note", "")
    return fmt.format_map(_SafeDict(enriched))
