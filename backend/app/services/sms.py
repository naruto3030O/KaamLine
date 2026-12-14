"""SMS sending, storage, and reply parsing for Kaam Line."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import ApiError
from app.core.config import settings
from app.core.events import log_event
from app.models import Application, Call, Employer, FollowUp, Job, Message, Worker
from app.services import applications, complaints, matching, supabase_sync
from app.services.templates import normalize_digits, render_template

REPLYABLE_TEMPLATES = {"job_alert", "screening_invite", "followup_check", "screening_checkin", "job_groups", "scheme_info"}

_SMS_GROUP_ROLES = {
    "1": ("राजमिस्त्री, पेंटर, बढ़ई, वेल्डर, टाइल मिस्त्री", "Mason, Painter, Carpenter, Welder, Tile fitter"),
    "2": ("खेत मज़दूर, फ़सल कटाई, डेयरी, मुर्गी पालन, ट्रैक्टर चालक", "Farm worker, Harvest, Dairy, Poultry, Tractor driver"),
    "3": ("ड्राइवर, ट्रक चालक, ई-रिक्शा, डिलीवरी, लोडिंग", "Driver, Truck driver, E-rickshaw, Delivery, Loader"),
    "4": ("बिजली मिस्त्री, प्लंबर, मोबाइल रिपेयर, AC रिपेयर, बाइक मैकेनिक", "Electrician, Plumber, Mobile repair, AC repair, Bike mechanic"),
    "5": ("मशीन ऑपरेटर, पैकिंग, फ़ैक्टरी हेल्पर, फ़िटर, गोदाम", "Machine operator, Packing, Factory helper, Fitter, Warehouse"),
    "6": ("दुकान सेल्स, कैशियर, कंप्यूटर ऑपरेटर, बैंक मित्र, टेलीकॉलर", "Shop sales, Cashier, Computer operator, Bank mitra, Telecaller"),
    "7": ("ब्यूटी पार्लर, सिलाई, रसोइया, घरेलू काम, सफ़ाई", "Beauty parlour, Tailor, Cook, House help, Cleaning"),
    "8": ("होटल हेल्पर, वेटर, वार्ड हेल्पर, सुरक्षा गार्ड", "Hotel helper, Waiter, Ward helper, Security guard"),
}


def send_sms(
    db: Session,
    phone: str,
    template: str,
    lang: str,
    params: dict,
    job_id: int | None = None,
    application_id: int | None = None,
) -> int:
    """Render and store an outbound SMS in `messages`. Returns the new message id."""
    body = render_template(template, lang, params)
    msg = Message(
        phone=phone,
        direction="out",
        sender=settings.SMS_SENDER_ID,
        body=body,
        language=lang,
        template=template,
        job_id=job_id,
        application_id=application_id,
    )
    db.add(msg)
    db.flush()
    return msg.id


def _worker_for_phone(db: Session, phone: str) -> Worker | None:
    return db.scalar(select(Worker).where(Worker.phone == phone, Worker.status != "deleted"))


def _latest_replyable(db: Session, phone: str) -> Message | None:
    cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    return db.scalar(
        select(Message)
        .where(
            Message.phone == phone,
            Message.direction == "out",
            Message.template.in_(REPLYABLE_TEMPLATES),
            Message.created_at >= cutoff,
        )
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(1)
    )


def _error_code(exc: Exception) -> str:
    if isinstance(exc, ApiError) and isinstance(exc.detail, dict):
        return str(exc.detail.get("error", {}).get("code", ""))
    return str(exc)


def _apply_for_job(db: Session, worker: Worker, job: Job, lang: str) -> int:
    if job.status != "published" or (job.openings or 0) <= 0:
        return send_sms(db, worker.phone, "job_closed", lang, {"job_code": job.job_code}, job_id=job.id)
    conflict = matching.hired_conflict(db, worker, job)
    if conflict is not None:
        return send_sms(
            db,
            worker.phone,
            "already_hired",
            lang,
            {"hired_code": conflict["job_code"], "hired_title": conflict["title"]},
            job_id=job.id,
        )
    emp = db.get(Employer, job.employer_id)
    business = emp.business_name if emp else "Employer"
    try:
        app_row = applications.apply(db, worker.id, job.id, "sms")
        app_id = getattr(app_row, "id", None)
        # One database (2026-12-13, A): applying does not use up an opening; openings are counted from
        # hires (matching.openings_left), and the employer closes the job. No openings change here.
        db.flush()
        supabase_sync.push_application(worker, job.job_code, "sms")
        log_event(
            db,
            "consent",
            "sms_apply",
            {"job_code": job.job_code, "remaining_openings": 0 if job.status == "closed" else job.openings},
            job_id=job.id,
            worker_id=worker.id,
        )
        existing_sms_id = db.scalar(
            select(Message.id)
            .where(
                Message.phone == worker.phone,
                Message.template == "applied",
                Message.job_id == job.id,
            )
            .order_by(Message.id.desc())
            .limit(1)
        )
        if existing_sms_id is not None:
            return existing_sms_id
        return send_sms(
            db,
            worker.phone,
            "applied",
            lang,
            {
                "job_code": job.job_code,
                "business": business,
                "title": job.title,
                "place": job.place or worker.address_text or worker.pincode or "",
                "wage": job.daily_wage,
                "pay_unit": getattr(job, "pay_unit", "day"),
                "monthly_salary": getattr(job, "monthly_salary", None),
                "hours": float(getattr(job, "hours_per_day", 8)),
                "days": int(getattr(job, "days_per_week", 6)),
            },
            job_id=job.id,
            application_id=app_id,
        )
    except Exception as exc:
        code = _error_code(exc)
        if "JOB_CLOSED" in code:
            return send_sms(db, worker.phone, "job_closed", lang, {"job_code": job.job_code}, job_id=job.id)
        if "ALREADY_APPLIED" in code:
            return send_sms(db, worker.phone, "already_applied", lang, {"job_code": job.job_code}, job_id=job.id)
        if "ALREADY_HIRED" in code:
            conflict = matching.hired_conflict(db, worker, job) or {"job_code": "", "title": ""}
            return send_sms(
                db,
                worker.phone,
                "already_hired",
                lang,
                {"hired_code": conflict["job_code"], "hired_title": conflict["title"]},
                job_id=job.id,
            )
        return send_sms(db, worker.phone, "unknown_job", lang, {"job_code": job.job_code})


def _apply_supabase_job(db: Session, worker: Worker, job_code: str, lang: str) -> int:
    supa_job = supabase_sync.find_job_by_code(job_code)
    if not supa_job:
        return send_sms(db, worker.phone, "unknown_job", lang, {"job_code": job_code})
    if supa_job.get("status") != "published" or int(supa_job.get("openings") or 0) <= 0:
        return send_sms(db, worker.phone, "job_closed", lang, {"job_code": job_code})
    conflict = matching.hired_conflict(db, worker, supa_job)
    if conflict is not None:
        return send_sms(
            db,
            worker.phone,
            "already_hired",
            lang,
            {"hired_code": conflict["job_code"], "hired_title": conflict["title"]},
        )
    supabase_sync.decrement_job_openings(job_code)
    supabase_sync.push_application(worker, job_code, "sms")
    log_event(
        db,
        "consent",
        "sms_apply_supabase",
        {"job_code": job_code},
        worker_id=worker.id,
    )
    business = supabase_sync.get_employer_name(supa_job.get("employer_id"))
    return send_sms(
        db,
        worker.phone,
        "applied",
        lang,
        {
            "job_code": job_code,
            "business": business,
            "title": supa_job.get("title") or "",
            "place": supa_job.get("place") or supa_job.get("pincode") or "",
            "wage": int(supa_job.get("daily_wage") or 0),
            "pay_unit": supa_job.get("pay_unit") or "day",
            "monthly_salary": supa_job.get("monthly_salary"),
            "hours": float(supa_job.get("hours_per_day") or 8),
            "days": int(supa_job.get("days_per_week") or 6),
        },
    )


def handle_inbound_sms(db: Session, phone: str, raw_body: str) -> tuple[Message, Message | None]:
    """Store an inbound SMS and process digit replies (`1`, `1 <code>`, `2`, `9`, `0`)."""
    inbound = Message(
        phone=phone,
        direction="in",
        sender=phone,
        body=raw_body.strip(),
        read_at=datetime.now(timezone.utc),
    )
    db.add(inbound)
    db.flush()

    worker = _worker_for_phone(db, phone)
    lang = worker.language if worker else "hi-IN"
    norm = normalize_digits(raw_body)
    parts = norm.split()

    reply_id: int | None = None

    if norm == "9":
        if worker is not None:
            worker.status = "paused"
            log_event(db, "matching", "worker_paused_sms", {"worker_id": worker.id}, worker_id=worker.id)
        reply_id = send_sms(db, phone, "paused", lang, {})
    elif norm == "0":
        from app.services import shield

        latest_out = db.scalar(
            select(Message)
            .where(Message.phone == phone, Message.direction == "out")
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(1)
        )
        if worker is not None and latest_out is not None and latest_out.sender != settings.SMS_SENDER_ID:
            shield.report_fraud(db, worker.id, latest_out.sender, "Reported via SMS 0")
        else:
            log_event(
                db,
                "fraud_shield",
                "sms_fraud_trigger",
                {"worker_id": worker.id if worker else None},
                worker_id=worker.id if worker else None,
            )
        reply_id = send_sms(db, phone, "fraud_ack", lang, {})
    elif "-" in norm and len(norm.split("-")) == 2:
        code_part, action_part = [p.strip() for p in norm.split("-", 1)]
        if code_part.isdigit() and 4 <= len(code_part) <= 6 and action_part in {"01", "1", "02", "2"}:
            job = db.scalar(select(Job).where(Job.job_code == code_part))
            if worker is None:
                reply_id = send_sms(db, phone, "unknown_job", lang, {"job_code": code_part})
            elif action_part in {"01", "1"}:
                if job is not None:
                    reply_id = _apply_for_job(db, worker, job, lang)
                else:
                    reply_id = _apply_supabase_job(db, worker, code_part, lang)
            else:
                if job is not None:
                    applications.decline(db, worker.id, job.id)
                reply_id = send_sms(
                    db,
                    phone,
                    "declined",
                    lang,
                    {"job_code": code_part},
                    job_id=job.id if job is not None else None,
                )
        else:
            reply_id = send_sms(db, phone, "help", lang, {})
    elif len(parts) == 2 and parts[0] == "1" and parts[1].isdigit() and len(parts[1]) == 4:
        job = db.scalar(select(Job).where(Job.job_code == parts[1]))
        if worker is None:
            reply_id = send_sms(db, phone, "unknown_job", lang, {"job_code": parts[1]})
        elif job is not None:
            reply_id = _apply_for_job(db, worker, job, lang)
        else:
            reply_id = _apply_supabase_job(db, worker, parts[1], lang)
    elif norm in {"3", "4", "5", "6", "7", "8"}:
        latest = _latest_replyable(db, phone)
        if latest is not None and latest.template == "job_groups":
            roles_hi, roles_en = _SMS_GROUP_ROLES[norm]
            body = (
                f"काम लाइन: {roles_hi}। 1800 1800 पर कॉल करके अपना काम बोलें।"
                if lang == "hi-IN"
                else f"Kaam Line: {roles_en}. Call 1800 1800 and say the job name you want."
            )
            reply_id = send_sms(db, phone, "raw", lang, {"body": body})
        else:
            reply_id = send_sms(db, phone, "help", lang, {})
    elif norm in {"1", "2"}:
        supabase_sync.sync_messages_for_phone(db, phone)
        latest = _latest_replyable(db, phone)
        if latest is not None and latest.template == "job_groups":
            roles_hi, roles_en = _SMS_GROUP_ROLES[norm]
            body = (
                f"काम लाइन: {roles_hi}। 1800 1800 पर कॉल करके अपना काम बोलें।"
                if lang == "hi-IN"
                else f"Kaam Line: {roles_en}. Call 1800 1800 and say the job name you want."
            )
            reply_id = send_sms(db, phone, "raw", lang, {"body": body})
        elif latest is None or worker is None:
            reply_id = send_sms(db, phone, "help", lang, {})
        elif latest.template == "scheme_info":
            if norm == "1":
                from app.services import schemes

                next_scheme = schemes.send_scheme_sms(db, worker)
                if next_scheme is not None:
                    reply_id = db.scalar(
                        select(Message.id)
                        .where(Message.phone == phone, Message.direction == "out", Message.template == "scheme_info")
                        .order_by(Message.id.desc())
                        .limit(1)
                    )
                else:
                    reply_id = send_sms(db, phone, "no_more_schemes", lang, {})
            else:
                reply_id = send_sms(db, phone, "help", lang, {})
        elif latest.template == "job_alert":
            job = db.get(Job, latest.job_id) if latest.job_id is not None else None
            if job is not None:
                if norm == "1":
                    reply_id = _apply_for_job(db, worker, job, lang)
                else:
                    applications.decline(db, worker.id, job.id)
                    reply_id = send_sms(db, phone, "declined", lang, {"job_code": job.job_code}, job_id=job.id)
            else:
                import re

                m = re.search(r"\b(\d{4,6})-0[12]\b", latest.body or "") or re.search(r"\b(\d{4,6})\b", latest.body or "")
                code = m.group(1) if m else ""
                if norm == "1" and code:
                    local_by_code = db.scalar(select(Job).where(Job.job_code == code))
                    if local_by_code is not None:
                        reply_id = _apply_for_job(db, worker, local_by_code, lang)
                    else:
                        reply_id = _apply_supabase_job(db, worker, code, lang)
                elif norm == "2" and code:
                    local_by_code = db.scalar(select(Job).where(Job.job_code == code))
                    if local_by_code is not None:
                        applications.decline(db, worker.id, local_by_code.id)
                    reply_id = send_sms(
                        db, phone, "declined", lang, {"job_code": code},
                        job_id=local_by_code.id if local_by_code is not None else None,
                    )
                else:
                    reply_id = send_sms(db, phone, "help", lang, {})
        elif latest.template == "screening_invite":
            if latest.application_id is not None:
                app_row = db.get(Application, latest.application_id)
                job = db.get(Job, app_row.job_id) if app_row else None
                emp = db.get(Employer, job.employer_id) if job else None
                bname = emp.business_name if emp else "Employer"
                if norm == "1":
                    conflict = matching.hired_conflict(db, worker, job)
                    if conflict is not None:
                        reply_id = send_sms(
                            db,
                            phone,
                            "already_hired",
                            lang,
                            {"hired_code": conflict["job_code"], "hired_title": conflict["title"]},
                            application_id=latest.application_id,
                        )
                    else:
                        applications.confirm_screening(db, latest.application_id)
                        place_part = f" ({job.village})" if getattr(job, "village", None) else ""
                        emp_phone_part = (
                            f", Contact: {emp.phone}"
                            if emp is not None and emp.verification == "verified" and emp.phone
                            else ""
                        )
                        reply_id = send_sms(
                            db,
                            phone,
                            "screening_confirmed",
                            lang,
                            {"business": bname, "place_part": place_part, "emp_phone_part": emp_phone_part},
                            application_id=latest.application_id,
                        )
                        due = (app_row.screening_at + timedelta(hours=2)) if (app_row and app_row.screening_at) else (datetime.now(timezone.utc) + timedelta(hours=2))
                        log_event(
                            db,
                            "followup",
                            "screening_checkin_scheduled",
                            {"application_id": latest.application_id, "due_at": due.isoformat()},
                            job_id=job.id if job else None,
                            worker_id=worker.id,
                        )
                else:
                    if job is not None:
                        applications.decline(db, worker.id, job.id)
                    reply_id = send_sms(
                        db, phone, "screening_declined", lang, {"business": bname},
                        application_id=latest.application_id,
                    )
            else:
                if norm == "1":
                    conflict = matching.hired_conflict(db, worker)
                    if conflict is not None:
                        reply_id = send_sms(
                            db,
                            phone,
                            "already_hired",
                            lang,
                            {"hired_code": conflict["job_code"], "hired_title": conflict["title"]},
                        )
                    else:
                        info = supabase_sync.respond_screening_in_supabase(phone, accept=True)
                        bname = (info or {}).get("business") or "Kaam Line Employer"
                        place_part = f" ({info['place']})" if info and info.get("place") else ""
                        reply_id = send_sms(
                            db, phone, "screening_confirmed", lang,
                            {"business": bname, "place_part": place_part, "emp_phone_part": ""},
                        )
                else:
                    info = supabase_sync.respond_screening_in_supabase(phone, accept=False)
                    bname = (info or {}).get("business") or "Kaam Line Employer"
                    reply_id = send_sms(db, phone, "screening_declined", lang, {"business": bname})
        elif latest.template == "screening_checkin" and latest.application_id is not None:
            if norm == "1":
                log_event(
                    db,
                    "followup",
                    "screening_checkin_ok",
                    {"application_id": latest.application_id},
                    job_id=latest.job_id,
                    worker_id=worker.id,
                )
                reply_id = send_sms(db, phone, "followup_good", lang, {}, application_id=latest.application_id)
            else:
                app_row = db.get(Application, latest.application_id)
                log_event(
                    db,
                    "followup",
                    "screening_issue_reported",
                    {"application_id": latest.application_id, "job_id": latest.job_id},
                    job_id=latest.job_id,
                    worker_id=worker.id,
                )
                if app_row is not None and app_row.status in complaints.WORKED_STATUSES:
                    complaints.record_outcome(db, latest.application_id, "job_end", "unsafe", "Screening check-in SMS reply 2")
                else:
                    already_ringing = db.scalar(
                        select(Call.id).where(Call.phone == phone, Call.status == "ringing").limit(1)
                    )
                    if already_ringing is None:
                        db.add(
                            Call(
                                phone=phone,
                                direction="out",
                                purpose="menu",
                                status="ringing",
                                step="menu_wage_issue",
                                context={
                                    "lang": lang,
                                    "worker_name": worker.name or "",
                                    "complaint_app_id": latest.application_id,
                                },
                            )
                        )
                reply_id = send_sms(db, phone, "followup_calling", lang, {}, application_id=latest.application_id)
        elif latest.template == "followup_check" and latest.application_id is not None:
            fu = db.scalar(
                select(FollowUp)
                .where(FollowUp.application_id == latest.application_id, FollowUp.answered_at.is_(None))
                .order_by(FollowUp.due_at.asc())
                .limit(1)
            )
            kind = fu.kind if fu else "day3"
            if norm == "1":
                complaints.record_outcome(db, latest.application_id, kind, "all_good", "SMS reply 1")
                if fu is not None:
                    fu.outcome = "all_good"
                    fu.answered_at = datetime.now(timezone.utc)
                reply_id = send_sms(
                    db, phone, "followup_good", lang, {}, application_id=latest.application_id
                )
            else:
                db.add(
                    Call(
                        phone=phone,
                        direction="out",
                        purpose="followup",
                        status="ringing",
                        step="followup_wage",
                        context={
                            "lang": lang,
                            "application_id": latest.application_id,
                            "kind": kind,
                            "wage": "",
                            "safety_word": worker.safety_word or "",
                        },
                    )
                )
                reply_id = send_sms(
                    db, phone, "followup_calling", lang, {}, application_id=latest.application_id
                )
        else:
            log_event(
                db,
                "followup",
                "sms_followup_reply",
                {"digit": norm, "template": latest.template, "application_id": latest.application_id},
                worker_id=worker.id,
            )
    else:
        reply_id = send_sms(db, phone, "help", lang, {})

    reply_msg = db.get(Message, reply_id) if reply_id else None
    return inbound, reply_msg
