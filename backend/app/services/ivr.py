"""Server-side IVR state machine for registration (B3), Sarvam audio (B4), and returning menu (B5)."""
import re
from datetime import datetime, timezone

import httpx
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.auth import ApiError
from app.core.config import settings
from app.core.events import log_event
from app.models import AgentEvent, Application, Call, Complaint, ConsentLog, Employer, FollowUp, FraudReport, Job, JobAlert, Message, Pincode, Worker
from app.services import ai_agent, applications, complaints, ivr_guard, listing_check, matching, nlu, pincode_places, sarvam, schemes, shield, sms, supabase_sync
from app.services.templates import normalize_digits

# Four languages, each offered in its own language (2026-12-14, A by agreement): no "*" for more.
LANG_MAP = {
    "1": "hi-IN",
    "2": "en-IN",
    "3": "pa-IN",
    "4": "kn-IN",
}
LANGUAGE_MENU = [
    ("अपनी भाषा चुनें। हिंदी के लिए 1 दबाएँ।", "hi-IN"),
    ("For English, press 2.", "en-IN"),
    ("ਪੰਜਾਬੀ ਲਈ 3 ਦਬਾਓ।", "pa-IN"),
    ("ಕನ್ನಡಕ್ಕಾಗಿ 4 ಒತ್ತಿ.", "kn-IN"),
]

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

DAILY_HOURS_MAP = {
    "1": 4,
    "2": 6,
    "3": 8,
    "4": 10,
}

WEEKLY_DAYS_MAP = {
    "1": 5,
    "2": 6,
    "3": 7,
}

PROMPTS: dict[str, dict[str, str]] = {
    "language": {
        "hi-IN": " ".join(t for t, _ in LANGUAGE_MENU),
        "en-IN": " ".join(t for t, _ in LANGUAGE_MENU),
    },
    "language_more": {
        "hi-IN": "ਪੰਜਾਬੀ ਲਈ 1, ଓଡ଼ିଆ ପାଇଁ 2, वापस जाने के लिए 0 दबाएँ।",
        "en-IN": "For Punjabi press 1, Odia press 2, press 0 to go back.",
    },
    "consent": {
        "hi-IN": "काम लाइन कभी भी आपसे पैसे, OTP, या बैंक विवरण की मांग नहीं करता है। किसी भी सवाल को दोबारा सुनने के लिए * दबाएँ। पंजीकरण के लिए 1 दबाएँ।",
        "en-IN": "Kaam Line never asks you for money, OTP, or bank details. Press * any time to repeat a question. To register for jobs press 1.",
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
        "hi-IN": "आपने {value} बताया है। अगर यह सही है तो 1 दबाएँ, या दोबारा बोलने के लिए 2 दबाएँ।",
        "en-IN": "You said {value}. Press 1 if that is correct, or 2 to say it again.",
    },
    "address": {
        "hi-IN": "बीप के बाद अपने गाँव या इलाके और जिले का नाम बताइए।",
        "en-IN": "After the beep, please tell me your village or area and district.",
    },
    "address_confirm": {
        "hi-IN": "आपने {value} बताया है। सही होने पर 1 दबाएँ, या बदलने के लिए 2 दबाएँ।",
        "en-IN": "You said {value}. Press 1 to confirm, or 2 to say it again.",
    },
    "pincode": {
        "hi-IN": "अपना 6 अंकों का पिन कोड दर्ज करें। गलत अंक होने पर * दबाकर सुधारें।",
        "en-IN": "Enter your 6-digit PIN code. Press * to erase a wrong digit.",
    },
    "pincode_invalid": {
        "hi-IN": "यह पिन कोड नहीं मिला। कृपया 6 अंकों का सही पिन कोड दर्ज करें। गलत अंक होने पर * दबाएँ।",
        "en-IN": "PIN code not found. Please enter a valid 6-digit PIN code. Press * to erase a wrong digit.",
    },
    "pincode_confirm": {
        "hi-IN": "आपने पिन कोड {value} दर्ज किया है। सही होने पर 1 दबाएँ, या बदलने के लिए 2 दबाएँ।",
        "en-IN": "You entered PIN code {value}. Press 1 to confirm, or 2 to change it.",
    },
    "pincode_confirm_mismatch": {
        "hi-IN": "ध्यान दें: पिन कोड {value} आपके बताए पते से अलग लगता है। अगर यही सही है तो 1 दबाएँ, या सही पिन कोड डालने के लिए 2 दबाएँ।",
        "en-IN": "Note: PIN code {value} looks different from the area you said. Press 1 if this PIN is right, or 2 to enter it again.",
    },
    "work": {
        "hi-IN": "बीप के बाद बताइए कि आप किस तरह का काम करना चाहते हैं, जैसे प्लंबिंग, फैक्ट्री, दुकान या डिलीवरी।",
        "en-IN": "After the beep, please tell me what kind of work you want, such as plumbing, factory, shop, or delivery.",
    },
    "work_voice_confirm": {
        "hi-IN": "आपने {value} का काम चुना है। अगर यह सही है तो 1 दबाएँ, या दोबारा बोलने के लिए 2 दबाएँ।",
        "en-IN": "You chose {value}. Press 1 if that is correct, or 2 to say it again.",
    },
    "work_groups": {
        "hi-IN": "निर्माण के काम के लिए 1 दबाएँ। खेती के लिए 2 दबाएँ। गाड़ी और डिलीवरी के लिए 3 दबाएँ। मरम्मत और ITI के लिए 4 दबाएँ। फ़ैक्टरी के लिए 5 दबाएँ। दुकान और ऑफ़िस के लिए 6 दबाएँ। ब्यूटी, सिलाई और घर के काम के लिए 7 दबाएँ। होटल, अस्पताल और सुरक्षा के लिए 8 दबाएँ। पूरी सूची SMS पर पाने के लिए 9 दबाएँ।",
        "en-IN": "For construction, press 1. For farming, press 2. For driving and delivery, press 3. For repair and ITI, press 4. For factory, press 5. For shop and office, press 6. For beauty, tailoring and home, press 7. For hotel, health and security, press 8. To get the list by SMS, press 9.",
    },
    "work_groups_guided": {
        "hi-IN": "आपकी जानकारी के हिसाब से ये काम सही रहेंगे। {value}। पूरी सूची SMS पर पाने के लिए 9 दबाएँ।",
        "en-IN": "Based on what you shared, these work groups fit best. {value}. To get the list by SMS, press 9.",
    },
    "work_youth": {
        "hi-IN": "{value}नए लोगों के लिए तीन आसान काम हैं, जिनमें काम सिखाया जाता है। दुकान, कैशियर या कंप्यूटर के काम के लिए 1 दबाएँ। फ़ैक्टरी में पैकिंग या हेल्पर के लिए 2 दबाएँ। होटल या सुरक्षा गार्ड के लिए 3 दबाएँ। दूसरे काम सुनने के लिए 9 दबाएँ।",
        "en-IN": "{value}Here are three easy jobs where the work is taught. Press 1 for shop, cashier or computer work. Press 2 for factory packing or helper. Press 3 for hotel or security guard. Press 9 to hear other work.",
    },
    "work_role_confirm": {
        "hi-IN": "आपने {value} चुना है। अगर यह सही है तो 1 दबाएँ। बदलने के लिए 2 दबाएँ।",
        "en-IN": "You chose {value}. If that is right, press 1. To change it, press 2.",
    },
    "work_group_roles": {
        "hi-IN": "{value}। समूह बदलने के लिए 0 दबाएँ।",
        "en-IN": "{value}. To change the group, press 0.",
    },
    "work_groups_sms_sent": {
        "hi-IN": "काम के सभी 8 समूह आपके SMS पर भेज दिए गए हैं। अब आप कॉल काटकर SMS में काम देख लें और फिर से 1800 1800 पर कॉल करके वहीं से पंजीकरण पूरा करें। धन्यवाद।",
        "en-IN": "All 8 work groups have been sent to you by SMS. Please check the SMS and call 1800 1800 again to continue your registration from here. Thank you.",
    },
    "work_guidance_sms_sent": {
        "hi-IN": "आपकी जानकारी के हिसाब से सही काम के विकल्प आपके SMS पर भेज दिए गए हैं। अब आप कॉल काटकर SMS देख लें और फिर 1800 1800 पर कॉल करके वहीं से अपना काम चुनें। धन्यवाद।",
        "en-IN": "Suitable work options for you have been sent by SMS. Please check the SMS and call 1800 1800 again to pick your work and finish registration. Thank you.",
    },
    "work_more": {
        "hi-IN": "आगे बढ़ने के लिए 1 दबाएँ, या एक और काम जोड़ने के लिए 2 दबाएँ।",
        "en-IN": "Press 1 to continue, or press 2 to add another type of work.",
    },
    "distance": {
        "hi-IN": "बीप के बाद बताइए कि आप घर से कितने किलोमीटर दूर तक काम करने जा सकते हैं?",
        "en-IN": "After the beep, please tell me how many kilometres from home you can travel for work.",
    },
    "distance_confirm": {
        "hi-IN": "आपने {value} किलोमीटर तक जाने का विकल्प बताया है। सही है तो 1 दबाएँ, या दोबारा बोलने के लिए 2 दबाएँ।",
        "en-IN": "You said up to {value} kilometres. Press 1 to confirm, or 2 to say it again.",
    },
    "wage": {
        "hi-IN": "कम से कम प्रतिदिन मजदूरी दर्ज करें, फिर # दबाएँ।",
        "en-IN": "Enter the lowest daily wage you will accept, then #.",
    },
    "daily_hours": {
        "hi-IN": "बीप के बाद बताइए कि आप एक दिन में कितने घंटे काम कर सकते हैं, जैसे 6, 8 या 10 घंटे।",
        "en-IN": "After the beep, please tell me how many hours a day you can work, such as 6, 8, or 10 hours.",
    },
    "resume_reg_prefix": {
        "hi-IN": "नमस्ते {value} जी, आपका पंजीकरण अभी पूरा नहीं हुआ है, कृपया इसे पूरा करें। ",
        "en-IN": "Hello {value}, your registration is not complete yet, please complete it. ",
    },
    "daily_hours_confirm": {
        "hi-IN": "आपने रोज़ {value} घंटे काम करने का विकल्प चुना है। सही है तो 1 दबाएँ, बदलने के लिए 2 दबाएँ।",
        "en-IN": "You chose {value} hours per day. Press 1 to confirm, or 2 to change.",
    },
    "weekly_days": {
        "hi-IN": "आप हफ्ते में कितने दिन काम करना चाहेंगे? 5 दिन के लिए 1, 6 दिन के लिए 2, या पूरे 7 दिन के लिए 3 दबाएँ।",
        "en-IN": "How many days a week would you like to work? Press 1 for 5 days, 2 for 6 days, or 3 for all 7 days.",
    },
    "weekly_days_confirm": {
        "hi-IN": "आपने हफ्ते में {value} दिन काम करने का विकल्प चुना है। सही है तो 1 दबाएँ, बदलने के लिए 2 दबाएँ।",
        "en-IN": "You chose {value} days per week. Press 1 to confirm, or 2 to change.",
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
        "hi-IN": "धन्यवाद {value} जी! पंजीकरण हो गया है, काम के SMS इसी नंबर पर आएँगे। जरूरत हो तो 1800 1800 पर कॉल करें।",
        "en-IN": "Thank you {value}! Registration is complete and job alerts will arrive by SMS on this number. Call 1800 1800 anytime if needed.",
    },
    "ended_polite": {
        "hi-IN": "ठीक है। जरूरत होने पर 1800 1800 पर कॉल करें। धन्यवाद।",
        "en-IN": "Okay. Call 1800 1800 anytime you need help. Goodbye.",
    },
    "under_18": {
        "hi-IN": "काम लाइन केवल 18 वर्ष और उससे अधिक उम्र के लोगों के लिए है। धन्यवाद।",
        "en-IN": "Kaam Line is only for workers aged 18 or older. Goodbye.",
    },
    "menu_verify_secret": {
        "hi-IN": "नमस्ते {value} जी, काम लाइन में आपका स्वागत है। सुरक्षा के लिए, कृपया बीप के बाद अपना गुप्त शब्द बताइए।",
        "en-IN": "Namaste {value}, welcome to Kaam Line. For security, please say your secret word after the beep.",
    },
    "menu_verify_secret_retry": {
        "hi-IN": "यह गुप्त शब्द मेल नहीं खाया। कृपया बीप के बाद अपना गुप्त शब्द दोबारा बताइए।",
        "en-IN": "That secret word did not match. Please say your secret word again after the beep.",
    },
    "menu_verified": {
        "hi-IN": "आपकी पहचान सत्यापित हो गई है, {value} जी। काम लाइन कभी पैसे या OTP नहीं मांगती, और सिर्फ़ 1800 1800 से ही कॉल करती है। नए काम देखने के लिए 1 दबाएँ, शिकायत करने के लिए 2 दबाएँ, अपनी जानकारी बदलने के लिए 3 दबाएँ, जॉब कोड से आवेदन करने के लिए 4 दबाएँ, शिकायत का जवाब जानने के लिए 5 दबाएँ, अपने आवेदनों का स्टेटस जानने के लिए 6 दबाएँ, सरकारी योजनाओं के लिए 7 दबाएँ, या किसी नकली कॉल या SMS की शिकायत के लिए 8 दबाएँ। दोबारा सुनने के लिए * दबाएँ।",
        "en-IN": "Verified, {value}. Kaam Line never asks for money or an OTP, and only calls from 1800 1800. Press 1 for new jobs near you, 2 to file a complaint, 3 to update your details, 4 to apply by job code, 5 to check a complaint reply, 6 to check your applications, 7 for government schemes, or 8 to report a fake call or SMS. Press * any time to repeat.",
    },
    "menu": {
        "hi-IN": "नमस्ते {value} जी। काम लाइन कभी पैसे या OTP नहीं मांगती, और सिर्फ़ 1800 1800 से ही कॉल करती है। नए काम देखने के लिए 1 दबाएँ, शिकायत करने के लिए 2 दबाएँ, अपनी जानकारी बदलने के लिए 3 दबाएँ, जॉब कोड से आवेदन करने के लिए 4 दबाएँ, शिकायत का जवाब जानने के लिए 5 दबाएँ, अपने पुराने आवेदनों का स्टेटस जानने के लिए 6 दबाएँ, सरकारी योजनाओं के लिए 7 दबाएँ, या किसी नकली कॉल या SMS की शिकायत के लिए 8 दबाएँ। दोबारा सुनने के लिए * दबाएँ।",
        "en-IN": "Namaste {value}. Kaam Line never asks for money or an OTP, and only calls from 1800 1800. Press 1 for new jobs near you, 2 to file a complaint, 3 to update your details, 4 to apply by job code, 5 to check a complaint reply, 6 to check your applications, 7 for government schemes, or 8 to report a fake call or SMS. Press * any time to repeat.",
    },
    "menu_edit": {
        "hi-IN": "आप क्या बदलना चाहते हैं? पता बदलने के लिए 1 दबाएँ, पिन कोड के लिए 2, दूरी के लिए 3, काम बदलने के लिए 4, दिहाड़ी के लिए 5, या मुख्य मेनू के लिए 0 दबाएँ।",
        "en-IN": "What would you like to update? Press 1 for address, 2 for PIN code, 3 for distance, 4 for work type, 5 for minimum wage, or 0 for the main menu.",
    },
    "menu_edit_distance": {
        "hi-IN": "बीप के बाद बताइए कि आप अब कितने किलोमीटर दूर तक काम करने जा सकते हैं?",
        "en-IN": "After the beep, tell me how many kilometres you can travel for work now.",
    },
    "menu_check_complaint": {
        "hi-IN": "अपनी शिकायत का 4 अंकों का कोड कीपैड से दबाएँ। मुख्य मेनू के लिए 0 दबाएँ।",
        "en-IN": "Enter your 4-digit complaint code on the keypad, or press 0 for the main menu.",
    },
    "menu_complaint_result": {
        "hi-IN": "{value}। मुख्य मेनू के लिए 0 दबाएँ।",
        "en-IN": "{value}. Press 0 for the main menu.",
    },
    "menu_edit_name": {
        "hi-IN": "बीप के बाद अपना नया नाम बोलिए।",
        "en-IN": "Please say your new name after the beep.",
    },
    "menu_edit_address": {
        "hi-IN": "बीप के बाद अपना नया गाँव या इलाका और जिला बताइए।",
        "en-IN": "Please say your new village or area and district after the beep.",
    },
    "menu_edit_pincode": {
        "hi-IN": "अपना नया 6 अंकों का पिन कोड दर्ज करें। गलत अंक होने पर * दबाकर सुधारें।",
        "en-IN": "Enter your new 6-digit PIN code. Press * to erase a wrong digit.",
    },
    "menu_edit_work": {
        "hi-IN": "बीप के बाद बताइए कि आप अब किस तरह का काम करना चाहते हैं?",
        "en-IN": "After the beep, tell me what kind of work you want now.",
    },
    "menu_edit_wage": {
        "hi-IN": "अपनी नई कम से कम प्रतिदिन मजदूरी दर्ज करें, फिर # दबाएँ।",
        "en-IN": "Enter your new minimum daily wage, then press #.",
    },
    "menu_edit_saved": {
        "hi-IN": "आपकी जानकारी सफलतापूर्वक अपडेट कर दी गई है। एक और जानकारी बदलने के लिए 1 दबाएँ, या मुख्य मेनू पर लौटने के लिए 0 दबाएँ।",
        "en-IN": "Your details have been updated successfully. Press 1 to update another detail, or press 0 to return to the main menu.",
    },
    "menu_no_jobs": {
        "hi-IN": "अभी आपके क्षेत्र में कोई नया काम उपलब्ध नहीं है। मुख्य मेनू के लिए 0 दबाएँ।",
        "en-IN": "There are no new matching jobs right now. Press 0 for the main menu.",
    },
    "menu_no_more_jobs": {
        "hi-IN": "अभी और कोई नया काम उपलब्ध नहीं है। मुख्य मेनू के लिए 0 दबाएँ।",
        "en-IN": "There are no more jobs to show right now. Press 0 for the main menu.",
    },
    "menu_job_item": {
        "hi-IN": "{value} आवेदन करने के लिए 1 दबाएँ, अगला काम सुनने के लिए 2 दबाएँ, जानकारी SMS पर पाने के लिए 3 दबाएँ, या मुख्य मेनू के लिए 0 दबाएँ।",
        "en-IN": "{value} Press 1 to apply, 2 for the next job, 3 to get details by SMS, or 0 for the main menu.",
    },
    "menu_sms_sent": {
        "hi-IN": "इस काम की पूरी जानकारी आपके SMS पर भेज दी गई है। आप मुख्य मेनू के लिए 0 दबा सकते हैं, या मेनू में 4 दबाकर जॉब कोड से आवेदन कर सकते हैं।",
        "en-IN": "Details of this job have been sent to your SMS inbox. Press 0 to return to the main menu, or press 4 in the menu to apply using the job code.",
    },
    "menu_applied": {
        "hi-IN": "आवेदन हो गया! विवरण SMS से भेज दिया गया है। मेनू के लिए 0 दबाएँ।",
        "en-IN": "Applied! Details sent by SMS. Press 0 for main menu.",
    },
    "menu_already_applied": {
        "hi-IN": "आप इस काम के लिए पहले ही आवेदन कर चुके हैं। मुख्य मेनू के लिए 0 दबाएँ।",
        "en-IN": "You have already applied for this job. Press 0 for the main menu.",
    },
    "menu_already_hired": {
        "hi-IN": "आप पहले से काम {value} पर नियुक्त हैं। यह काम खत्म होने के बाद ही आप दूसरे काम के लिए आवेदन कर सकती हैं। मुख्य मेनू के लिए 0 दबाएँ।",
        "en-IN": "You are already hired for job {value}. You can apply for another job only after finishing that work. Press 0 for the main menu.",
    },
    "menu_job_full": {
        "hi-IN": "माफ कीजिए, इस काम की सभी जगह भर चुकी हैं। मेनू के लिए 0 दबाएँ।",
        "en-IN": "Sorry, all openings for this job are already filled. Press 0 for the main menu.",
    },
    "menu_apps": {
        "hi-IN": "आपके आवेदन: {value}। मेनू के लिए 0 दबाएँ।",
        "en-IN": "Your applications: {value}. Press 0 for main menu.",
    },
    "menu_scheme_item": {
        "hi-IN": "{value} पूरी जानकारी SMS पर भेज दी गई है। अगली योजना सुनने के लिए 1 दबाएँ, या मुख्य मेनू के लिए 0 दबाएँ।",
        "en-IN": "{value} Full details have been sent to your SMS. Press 1 for the next scheme, or 0 for the main menu.",
    },
    "menu_no_schemes": {
        "hi-IN": "अभी आपकी जानकारी के अनुसार और कोई सरकारी योजना उपलब्ध नहीं है। मुख्य मेनू के लिए 0 दबाएँ।",
        "en-IN": "There are no more matching government schemes right now. Press 0 for the main menu.",
    },
    "menu_scheme_sms_sent": {
        "hi-IN": "इस सरकारी योजना की जानकारी और पास के साइबर कैफ़े या CSC केंद्र से आवेदन का तरीका SMS पर भेज दिया गया है। मुख्य मेनू के लिए 0 दबाएँ।",
        "en-IN": "Details of this government scheme and how to apply at a nearby Cyber Cafe or CSC have been sent by SMS. Press 0 for the main menu.",
    },
    "menu_check_code": {
        "hi-IN": "जांचने के लिए 4 अंकों का जॉब कोड दर्ज करें।",
        "en-IN": "Enter the 4-digit job code to verify.",
    },
    "menu_code_result": {
        "hi-IN": "{value}। यदि आप इस काम के लिए आवेदन करना चाहते हैं तो 1 दबाएँ, या मना करने के लिए 2 दबाएँ।",
        "en-IN": "{value}. Press 1 if you would like to apply for this job, or press 2 to decline.",
    },
    "menu_applied_end": {
        "hi-IN": "धन्यवाद! आपका आवेदन पूरा हो गया है और विवरण SMS पर भेज दिया गया है। नमस्ते।",
        "en-IN": "Thank you! Your application is submitted and details have been sent by SMS. Goodbye.",
    },
    "job_reminder": {
        "hi-IN": "{value}",
        "en-IN": "{value}",
    },
    "job_reminder_declined": {
        "hi-IN": "विकल्प चुनने के लिए धन्यवाद। नमस्ते।",
        "en-IN": "Thank you for letting us know. Goodbye.",
    },
    "job_reminder_no": {
        "hi-IN": "ठीक है। क्या आप मुख्य मेनू पर जाना चाहते हैं? मेनू के लिए 1 दबाएँ, या कॉल काटने के लिए 2 दबाएँ।",
        "en-IN": "Okay. Would you like to go to the main menu? Press 1 for the menu, or 2 to end the call.",
    },
    "menu_wage_issue": {
        "hi-IN": "कृपया बीप के बाद अपनी समस्या विस्तार से बताइए, या नंबर दबाएँ: कम पैसे मिलने के लिए 1 दबाएँ, पैसे न मिलने के लिए 2 दबाएँ, या असुरक्षित काम के लिए 3 दबाएँ।",
        "en-IN": "Please describe your problem after the beep, or press 1 if you were paid less, press 2 if you were not paid, or press 3 for unsafe work or another issue.",
    },
    "menu_complaint_job": {
        "hi-IN": "यह शिकायत किस काम के बारे में है? {value} सामान्य शिकायत के लिए 0 दबाएँ।",
        "en-IN": "Which job is this complaint about? {value} Press 0 for a general complaint.",
    },
    "menu_issue_saved": {
        "hi-IN": "{value}",
        "en-IN": "{value}",
    },
    "menu_report_scam": {
        "hi-IN": "जिस नंबर से नकली कॉल या SMS आया, उसके 10 अंक दबाएँ।",
        "en-IN": "Key in the 10-digit number the fake call or SMS came from.",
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
        "hi-IN": "आपकी प्रोफ़ाइल और संदेश हटा दिए गए हैं। धन्यवाद।",
        "en-IN": "Your profile and message history have been deleted or anonymized. Goodbye.",
    },
    "followup_wage": {
        "hi-IN": "{value}क्या आपको वादे के अनुसार पूरा वेतन मिला? हाँ के लिए 1 दबाएँ, कम पैसे मिले हों तो 2, पैसे न मिले हों तो 3, या किसी और समस्या के लिए 4 दबाएँ।",
        "en-IN": "{value}Did you receive the promised pay? Press 1 for yes, 2 if paid less, 3 if not paid, or 4 for unsafe work or another issue.",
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
        # A fraudster from an unknown number pretending to be Kaam Line (2026-12-19, A by agreement). Kaam Line
        # cannot hear or interrupt this call, so it offers no keys: the worker hangs up, then reports it.
        "hi-IN": "हैलो, मैं काम लाइन ऑफिस से बोल रहा हूँ। आपकी नौकरी पक्की हो गई है। बस अभी 500 रुपये रजिस्ट्रेशन फीस UPI पर भेज दीजिए, या अपने आधार पर आया OTP बता दीजिए, वरना यह नौकरी किसी और को दे दी जाएगी।",
        "en-IN": "Hello, I'm calling from the Kaam Line office. Your job is confirmed. Just send the Rs 500 registration fee on UPI right now, or tell me the OTP you got on your Aadhaar, or the job goes to someone else.",
    },
    "scam_caught": {
        "hi-IN": "शाबाश! इस कॉल में कोई गुप्त शब्द नहीं था और पैसे मांगे गए। धोखाधड़ी दर्ज हुई। Chakshu (sancharsaathi.gov.in) या 1930 पर भी बताएं।",
        "en-IN": "Good catch! This call had NO safety word and asked for money. Scam reported. Also report on Chakshu (sancharsaathi.gov.in) or 1930.",
    },
    "scam_warning_demo": {
        "hi-IN": "सावधान! काम लाइन कभी पैसे या OTP नहीं मांगती। शक होने पर कॉल काटें और 1800 1800 पर मिस कॉल दें।",
        "en-IN": "Warning! Kaam Line NEVER asks for money or OTP. Hang up and give a missed call to 1800 1800 yourself.",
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
    "pincode_confirm": ("dtmf", 1, 0),
    "work": ("speech", 0, 10),
    "work_voice_confirm": ("dtmf", 1, 0),
    "work_groups": ("dtmf", 1, 0),
    "work_group_roles": ("dtmf", 1, 0),
    "work_youth": ("dtmf", 1, 0),
    "work_role_confirm": ("dtmf", 1, 0),
    "work_more": ("dtmf", 1, 0),
    "distance": ("speech", 0, 10),
    "distance_confirm": ("dtmf", 1, 0),
    "wage": ("dtmf", 5, 0),
    "daily_hours": ("speech", 0, 10),
    "daily_hours_confirm": ("dtmf", 1, 0),
    "weekly_days": ("dtmf", 1, 0),
    "weekly_days_confirm": ("dtmf", 1, 0),
    "safety_word": ("speech", 0, 10),
    "safety_word_confirm": ("dtmf", 1, 0),
    "menu_verify_secret": ("speech", 0, 10),
    "menu": ("dtmf", 1, 0),
    "menu_edit": ("dtmf", 1, 0),
    "menu_edit_name": ("speech", 0, 10),
    "menu_edit_address": ("speech", 0, 10),
    "menu_edit_pincode": ("dtmf", 6, 0),
    "menu_edit_distance": ("speech", 0, 10),
    "menu_edit_work": ("speech", 0, 10),
    "menu_edit_wage": ("dtmf", 5, 0),
    "menu_edit_saved": ("dtmf", 1, 0),
    "menu_check_complaint": ("dtmf", 4, 0),
    "menu_complaint_result": ("dtmf", 1, 0),
    "menu_jobs": ("dtmf", 1, 0),
    "menu_schemes": ("dtmf", 1, 0),
    "menu_apps": ("dtmf", 1, 0),
    "menu_check_code": ("dtmf", 4, 0),
    "menu_code_result": ("dtmf", 1, 0),
    "menu_complaint_job": ("dtmf", 1, 0),
    "menu_wage_issue": ("speech", 0, 10),
    "menu_report_scam": ("dtmf", 10, 0),
    "delete_confirm_1": ("dtmf", 1, 0),
    "delete_confirm_2": ("dtmf", 1, 0),
    "followup_wage": ("dtmf", 1, 0),
    "job_reminder": ("dtmf", 1, 0),
    "job_reminder_no": ("dtmf", 1, 0),
    "scam_1": ("none", 0, 0),          # only the fraudster talks; the worker hangs up
    "ai_chat": ("speech", 0, 10),
}


def _prompt(key: str, lang: str, value: str = "") -> str:
    variants = PROMPTS.get(key, {})
    fmt = variants.get(lang) or variants.get("en-IN") or ""
    return fmt.format(value=value)


def _looks_like_question(text: str) -> bool:
    low = text.lower()
    if "?" in low:
        return True
    q_words = ("kya", "kaise", "kyun", "paise", "free", "what", "how", "why", "pay", "help", "क्या", "कैसे", "पैसे", "फ्री")
    return any(w in low.split() for w in q_words)


def _clean_for_tts(text: str, lang: str) -> str:
    """Make symbols and toll-free numbers pronounce cleanly in TTS."""
    out = text.replace("1800 1800", "1 8 0 0, 1 8 0 0").replace("18001800", "1 8 0 0, 1 8 0 0")
    if lang == "hi-IN":
        out = out.replace("#", " हैश ").replace("*", " स्टार ")
    else:
        out = out.replace("#", " hash ").replace("*", " star ")
    return " ".join(out.split())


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
    ctx_map = dict(call.context or {})
    if ctx_map.pop("fraud_warn", False):
        call.context = ctx_map
        warn = (
            "काम लाइन कभी पैसे नहीं मांगती। रिपोर्ट करने के लिए 0 दबाएँ। "
            if lang == "hi-IN"
            else "Kaam Line never asks for money. Press 0 to report this. "
        )
        prompt_text = warn + prompt_text
    spoken_text = _clean_for_tts(prompt_text, lang)
    audio_url = (sarvam.tts_joined([(_clean_for_tts(t, l), l) for t, l in LANGUAGE_MENU])
                 if key == "language" and prompt_text == _prompt("language", lang) else None)
    return {
        "call_id": call.id,
        "step": call.step,
        "language": lang,
        "prompt_text": prompt_text,
        "audio_url": audio_url or sarvam.tts(spoken_text, lang),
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


WORK_GROUP_ROLES: dict[str, dict[str, tuple[str, str, str]]] = {
    "1": {
        "1": ("construction", "राजमिस्त्री", "Mason"),
        "2": ("construction", "पेंटर", "Painter"),
        "3": ("construction", "बढ़ई", "Carpenter"),
        "4": ("construction", "वेल्डर", "Welder"),
        "5": ("construction", "टाइल मिस्त्री", "Tile fitter"),
    },
    "2": {
        "1": ("farm", "खेत मज़दूर", "Farm worker"),
        "2": ("farm", "फ़सल कटाई", "Harvest"),
        "3": ("farm", "डेयरी", "Dairy"),
        "4": ("farm", "मुर्गी पालन", "Poultry"),
        "5": ("farm", "ट्रैक्टर चालक", "Tractor driver"),
    },
    "3": {
        "1": ("driving", "ड्राइवर", "Driver"),
        "2": ("driving", "ट्रक चालक", "Truck driver"),
        "3": ("driving", "ई-रिक्शा", "E-rickshaw"),
        "4": ("delivery", "डिलीवरी", "Delivery"),
        "5": ("delivery", "लोडिंग", "Loader"),
    },
    "4": {
        "1": ("electrical", "बिजली मिस्त्री", "Electrician"),
        "2": ("plumbing", "प्लंबर", "Plumber"),
        "3": ("electrical", "मोबाइल रिपेयर", "Mobile repair"),
        "4": ("electrical", "AC रिपेयर", "AC repair"),
        "5": ("plumbing", "बाइक मैकेनिक", "Bike mechanic"),
    },
    "5": {
        "1": ("factory", "मशीन ऑपरेटर", "Machine operator"),
        "2": ("factory", "पैकिंग", "Packing"),
        "3": ("factory", "फ़ैक्टरी हेल्पर", "Factory helper"),
        "4": ("factory", "फ़िटर", "Fitter"),
        "5": ("factory", "गोदाम", "Warehouse"),
    },
    "6": {
        "1": ("shop", "दुकान सेल्स", "Shop sales"),
        "2": ("shop", "कैशियर", "Cashier"),
        "3": ("shop", "कंप्यूटर ऑपरेटर", "Computer operator"),
        "4": ("shop", "बैंक मित्र", "Bank mitra"),
        "5": ("shop", "टेलीकॉलर", "Telecaller"),
    },
    "7": {
        "1": ("tailoring", "ब्यूटी पार्लर", "Beauty parlour"),
        "2": ("tailoring", "सिलाई", "Tailor"),
        "3": ("domestic", "रसोइया", "Cook"),
        "4": ("domestic", "घरेलू काम", "House help"),
        "5": ("domestic", "सफ़ाई", "Cleaning"),
    },
    "8": {
        "1": ("other", "होटल हेल्पर", "Hotel helper"),
        "2": ("other", "वेटर", "Waiter"),
        "3": ("other", "वार्ड हेल्पर", "Ward helper"),
        "4": ("other", "सुरक्षा गार्ड", "Security guard"),
    },
}

# Young first-timers (A, by agreement): three easy jobs that are taught on the job, instead of all 8 groups.
YOUTH_CHOICES: dict[str, tuple[str, str, str]] = {
    "1": ("shop", "दुकान, कैशियर या कंप्यूटर", "Shop, cashier or computer"),
    "2": ("factory", "फ़ैक्टरी पैकिंग या हेल्पर", "Factory packing or helper"),
    "3": ("other", "होटल या सुरक्षा गार्ड", "Hotel or security guard"),
}
_LEARN_WORDS = (
    "नहीं आता", "नही आता", "सीखना", "सीखूँगा", "पता नहीं", "नहीं पता", "नया हूँ", "पहली नौकरी", "कुछ नहीं आता",
    "seekhna", "sikhna", "learn", "fresher", "koi kaam nahi", "kuch nahi aata", "pata nahi", "nahi aata",
    "don't know", "dont know", "first job",
)
_EDU_PATTERNS = (
    ("graduate", re.compile(r"graduat|ग्रेजुएट|स्नातक|\bb\.?a\b|बी\.?\s?ए", re.I)),
    ("12th", re.compile(r"\b12\s*(th|वीं|वी|वां|वा)|\b12\s*(pass|पास|class|कक्षा)|बारहवीं|बारहवी|twelfth|intermediate", re.I)),
    ("10th", re.compile(r"\b10\s*(th|वीं|वी|वां|वा)|\b10\s*(pass|पास|class|कक्षा)|दसवीं|दसवी|tenth|matric|मैट्रिक", re.I)),
    ("8th", re.compile(r"\b8\s*(th|वीं|वी|वां|वा)|\b8\s*(pass|पास|class|कक्षा)|आठवीं|आठवी|eighth", re.I)),
)


def _youth_signal(spoken: str) -> tuple[bool, str | None]:
    """(says they know no work / want to learn, schooling they mention)."""
    low = spoken.lower()
    learn = any(k in low for k in _LEARN_WORDS)
    edu = next((name for name, rx in _EDU_PATTERNS if rx.search(spoken)), None)
    return learn, edu


def _confirm_role(db: Session, call: Call, ctx: dict, lang: str, pick: tuple[str, str, str], back: str) -> dict:
    """Say the chosen work back and ask 1 (right) or 2 (change) before saving it."""
    cat, name_hi, name_en = pick
    name = name_hi if lang == "hi-IN" else name_en
    ctx["pending_role"] = {"cat": cat, "name": name, "back": back}
    call.context = ctx
    call.step = "work_role_confirm"
    db.flush()
    return make_step(call, value=name)


def _youth_step(db: Session, call: Call, ctx: dict, lang: str, spoken: str) -> dict:
    ctx["wants_to_learn"] = True
    ctx["retries"] = 0
    if not ctx.get("youth_sms_sent"):
        names = "; ".join(v[1] if lang == "hi-IN" else v[2] for v in YOUTH_CHOICES.values())
        body = (
            f"काम लाइन: आपके लिए आसान काम, जिनमें काम सिखाया जाता है — {names}। कॉल पर इनमें से एक चुनें।"
            if lang == "hi-IN"
            else f"Kaam Line: Suitable jobs for you, where the work is taught — {names}. Pick one on the call."
        )
        sms.send_sms(db, call.phone, "raw", lang, {"body": body})
        ctx["youth_sms_sent"] = True
    call.context = ctx
    call.step = "work_youth"
    db.flush()
    intro = "कोई बात नहीं, शुरुआत सबकी होती है। " if lang == "hi-IN" else "No problem, everyone starts somewhere. "
    return make_step(call, value=intro, transcript=spoken)


def _is_noise(spoken: str, step: str, lang: str) -> bool:
    """Nothing heard, or the phone's own prompt picked up again (echo)."""
    words = [w for w in re.split(r"[\s,।.?!]+", spoken.lower()) if w]
    if not words:
        return True
    if len(words) < 5:
        return False
    prompt_words = set(re.split(r"[\s,।.?!]+", _prompt(step, lang).lower()))
    return sum(w in prompt_words for w in words) / len(words) >= 0.8


_PIN_LOCALITIES: dict[str, list[str]] | None = None


def _localities_for_pin(pin: str) -> list[str]:
    """Return all locality names for `pin` from the GeoNames dataset (`pincodes_in.tsv.gz`)."""
    global _PIN_LOCALITIES
    if _PIN_LOCALITIES is None:
        idx: dict[str, list[str]] = {}
        try:
            for p in pincode_places.places():
                idx.setdefault(p.pincode, []).append(p.place)
        except Exception:
            idx = {}
        _PIN_LOCALITIES = idx
    return _PIN_LOCALITIES.get(pin, [])


def _matched_locality(address_text: str | None, pin: str) -> str | None:
    """If worker's address matches one of `pin`'s localities, return that exact locality name."""
    if not address_text:
        return None
    ignore = {"demo", "india", "unknown", "area", "district", "state", "village", "city", "nagar", "road", "pura", "colony"}
    addr_lower = address_text.lower()
    addr_tokens = [w for w in re.findall(r"[a-zA-Z\u0900-\u097f]{3,}", addr_lower) if w not in ignore]
    for loc in _localities_for_pin(pin):
        loc_lower = loc.lower()
        if loc_lower in addr_lower:
            return loc
        loc_tokens = [w for w in re.findall(r"[a-zA-Z\u0900-\u097f]{3,}", loc_lower) if w not in ignore]
        if loc_tokens and any(t in addr_lower for t in loc_tokens):
            return loc
        if addr_tokens and any(t in loc_lower for t in addr_tokens):
            return loc
    return None


def _pincode_matches_address(address_text: str | None, pin_row: Pincode | None) -> bool:
    """Return False if worker's spoken address clearly disagrees with all localities/district/state of `pin_row`."""
    if not address_text or pin_row is None:
        return True
    if _matched_locality(address_text, pin_row.pincode) is not None:
        return True
    ignore = {"demo", "india", "unknown", "area", "district", "state", "village", "city", "nagar", "road"}
    place_parts = [pin_row.village or "", pin_row.district or "", pin_row.state or "", *_localities_for_pin(pin_row.pincode)]
    place_text = " ".join(place_parts).lower()
    place_tokens = [w for w in re.findall(r"[a-zA-Z\u0900-\u097f]{3,}", place_text) if w not in ignore]
    addr_lower = address_text.lower()
    addr_tokens = [w for w in re.findall(r"[a-zA-Z\u0900-\u097f]{3,}", addr_lower) if w not in ignore]
    if not place_tokens or not addr_tokens:
        return True
    if any(t in addr_lower for t in place_tokens) or any(t in place_text for t in addr_tokens):
        return True
    return False


def _format_pin_label(pin: str, pin_row: Pincode | None, address_text: str | None = None) -> str:
    spaced = " ".join(pin)
    if pin_row is None:
        return spaced
    primary_place = _matched_locality(address_text, pin) or pin_row.village
    parts = []
    for p in (primary_place, pin_row.district):
        val = (p or "").strip()
        if val and val.lower() not in {"demo", "india", "unknown"} and val not in parts and not val.lower().startswith("area "):
            parts.append(val)
    return f"{spaced} ({', '.join(parts)})" if parts else spaced


def _resume_step_for_worker(db: Session, worker: Worker) -> str:
    """Pick the step to resume an incomplete registration after name & address are saved."""
    last_call = db.scalar(
        select(Call)
        .where(Call.phone == worker.phone, Call.purpose == "register")
        .order_by(Call.id.desc())
        .limit(1)
    )
    step_remap = {
        "pincode": "pincode",
        "pincode_confirm": "pincode",
        "work_guidance_sms_sent": "work",
        "work": "work",
        "work_voice_confirm": "work",
        "work_groups": "work_groups",
        "work_group_roles": "work_groups",
        "work_youth": "work_youth",
        "work_role_confirm": "work_groups",
        "work_more": "work_more",
        "distance": "distance",
        "distance_confirm": "distance",
        "daily_hours": "daily_hours",
        "daily_hours_confirm": "daily_hours",
        "weekly_days": "weekly_days",
        "weekly_days_confirm": "weekly_days",
        "safety_word": "safety_word",
        "safety_word_confirm": "safety_word",
    }
    if last_call and last_call.step in step_remap:
        mapped = step_remap[last_call.step]
        return "weekly_days" if mapped == "safety_word" else mapped
    if not (worker.pincode or "").strip():
        return "pincode"
    if not (worker.categories or []):
        return "work"
    return "weekly_days"


def start_call(
    db: Session,
    from_phone: str,
    to_number: str,
    *,
    mode: str | None = None,
) -> tuple[Call | None, str]:
    """Handle `POST /calls`. Returns `(call, behaviour)`."""
    if "".join(to_number.split()) != "".join(settings.KAAMLINE_NUMBER.split()):
        return None, "unknown_number"

    block = ivr_guard.blocked(db, from_phone)
    if block:
        known = db.scalar(select(Worker).where(Worker.phone == from_phone))
        call = Call(
            phone=from_phone,
            direction="in",
            purpose="menu",
            status="active",
            step="blocked",
            context={"lang": known.language if known and known.language else "hi-IN", "block": block},
        )
        db.add(call)
        db.flush()
        log_event(db, "fraud_shield", "blocked_call", {"call_id": call.id, "block": block})
        return call, "connect"

    worker = db.scalar(select(Worker).where(Worker.phone == from_phone))
    if mode == "ai":
        if worker is not None and worker.status == "deleted":
            worker.status = "registering"
        lang = worker.language if worker and worker.language else "hi-IN"
        is_new = worker is None or worker.status == "registering"
        call = Call(
            phone=from_phone,
            direction="out" if is_new else "in",
            purpose="register",
            status="ringing" if is_new else "active",
            step="language",
            context={"lang": lang, "ai_mode": True},
        )
        db.add(call)
        db.flush()
        return call, ("callback" if is_new else "connect")

    if worker is None or worker.status in ("registering", "deleted"):
        if worker is not None and worker.status == "deleted":
            worker.status = "registering"
        is_resuming = (
            worker is not None
            and worker.status == "registering"
            and bool((worker.name or "").strip())
            and bool((worker.address_text or "").strip())
        )
        initial_reg_step = _resume_step_for_worker(db, worker) if is_resuming else "language"
        ctx = {"lang": worker.language if worker and worker.language else "hi-IN"}
        if is_resuming:
            ctx["worker_name"] = worker.name or ""
            ctx["resume_notice"] = True
        call = Call(
            phone=from_phone,
            direction="out",
            purpose="register",
            status="ringing",
            step=initial_reg_step,
            context=ctx,
        )
        db.add(call)
        db.flush()
        log_event(
            db,
            "signup",
            "missed_call_callback",
            {"call_id": call.id},
            worker_id=worker.id if worker else None,
        )
        return call, "callback"

    ctx = {"lang": worker.language, "worker_name": worker.name or ""}
    if worker.status == "paused":
        worker.status = "active"
        ctx["resumed_notice"] = True
        log_event(db, "matching", "worker_resumed_call", {"worker_id": worker.id}, worker_id=worker.id)

    initial_step = "menu"
    call = Call(
        phone=from_phone,
        direction="in",
        purpose="menu",
        status="active",
        step=initial_step,
        context=ctx,
    )
    db.add(call)
    db.flush()
    return call, "connect"


def answer_call(db: Session, call: Call) -> dict:
    if call.status in ("completed", "dropped", "missed"):
        return make_step(call, ended=True)
    call.status = "active"
    db.flush()
    ctx = call.context or {}
    if call.step == "scheme_call":
        return schemes.call_step(call, sarvam.tts, _clean_for_tts)
    if call.step == "blocked":
        msg = ivr_guard.text(ctx.get("block", "blocked_for_now"), ctx.get("lang", "hi-IN"))
        call.status, call.ended_at = "completed", datetime.now(timezone.utc)
        return make_step(call, ended=True) | {"prompt_text": msg, "audio_url": sarvam.tts(msg, ctx.get("lang", "hi-IN"))}
    if call.step == "ai_chat":
        lang = ctx.get("lang", "hi-IN")
        return {
            "call_id": call.id,
            "step": "ai_chat",
            "language": lang,
            "prompt_text": ai_agent.WELCOME_PROMPT,
            "audio_url": sarvam.tts(_clean_for_tts(ai_agent.WELCOME_PROMPT, lang), lang),
            "expect": "speech",
            "max_digits": 0,
            "max_seconds": 10,
            "transcript": None,
            "ended": False,
        }
    val = ""
    if call.step == "name_confirm":
        val = ctx.get("pending_name", "")
    elif call.step == "address_confirm":
        val = ctx.get("pending_address", "")
    elif call.step == "safety_word_confirm":
        val = ctx.get("pending_safety_word", "")
    elif call.step in ("menu_verify_secret", "menu"):
        lang = ctx.get("lang", "hi-IN")
        val = ctx.get("worker_name") or ("दोस्त" if lang == "hi-IN" else "Friend")
    elif call.step == "job_reminder":
        val = ctx.get("reminder_prompt", "")
    elif call.step == "followup_wage":
        sw = ctx.get("safety_word", "")
        lang = ctx.get("lang", "hi-IN")
        if sw:
            val = f"आपका गुप्त शब्द: {sw}। " if lang == "hi-IN" else f"Your safety word is {sw}. "
    res = make_step(call, value=val)
    if ctx.get("resumed_notice") and call.step == "menu":
        lang = ctx.get("lang", "hi-IN")
        resume_txt = "आपके काम के SMS फिर से चालू कर दिए गए हैं। " if lang == "hi-IN" else "Your job alerts are active again. "
        ctx = dict(ctx)
        ctx["resumed_notice"] = False
        call.context = ctx
        db.flush()
        full_prompt = resume_txt + res["prompt_text"]
        res["prompt_text"] = full_prompt
        res["audio_url"] = sarvam.tts(_clean_for_tts(full_prompt, lang), lang)
    if ctx.get("resume_notice"):
        lang = ctx.get("lang", "hi-IN")
        wname = ctx.get("worker_name") or ("दोस्त" if lang == "hi-IN" else "Friend")
        prefix = _prompt("resume_reg_prefix", lang, value=wname)
        ctx = dict(ctx)
        ctx["resume_notice"] = False
        call.context = ctx
        db.flush()
        full_prompt = prefix + res["prompt_text"]
        res["prompt_text"] = full_prompt
        res["audio_url"] = sarvam.tts(_clean_for_tts(full_prompt, lang), lang)
    remember_prompt(call, res)
    db.flush()
    return res


def hangup_call(db: Session, call: Call) -> str:
    if call.status not in ("completed", "missed"):
        call.status = "completed" if call.step == "done" else "dropped"
    call.ended_at = datetime.now(timezone.utc)
    db.flush()
    return call.status


def _press_list(items: list[tuple[str, str]], lang: str) -> str:
    """'होटल हेल्पर के लिए 1 दबाएँ। वेटर के लिए 2 दबाएँ' — the name first, then the key."""
    if lang == "hi-IN":
        return "। ".join(f"{name} के लिए {key} दबाएँ" for key, name in items)
    return ". ".join(f"For {name}, press {key}" for key, name in items)


SILENCE_TEXT = {
    "hi-IN": (
        "आपने कोई जवाब नहीं दिया। सवाल फिर से सुनिए, दोबारा सुनने के लिए कभी भी स्टार दबाएँ। ",
        "कृपया अपना जवाब दें, वरना यह कॉल अपने आप समाप्त हो जाएगी। ",
        "आपने कोई जवाब नहीं दिया, इसलिए यह कॉल समाप्त की जा रही है। आप कभी भी 1800 1800 पर दोबारा कॉल कर सकते हैं। धन्यवाद।",
    ),
    "en-IN": (
        "We did not hear an answer. Here is the question again; press star any time to hear it again. ",
        "Please answer, or this call will end on its own. ",
        "We did not hear an answer, so this call is ending. You can call 1800 1800 again any time. Thank you.",
    ),
}
_REMEMBER = ("step", "language", "prompt_text", "audio_url", "expect", "max_digits", "max_seconds")


def remember_prompt(call: Call, step: dict) -> None:
    """Keep the last question asked, so star (or silence) can play it again exactly."""
    if not isinstance(step, dict) or step.get("ended") or step.get("ignored") or not step.get("prompt_text"):
        return
    ctx = dict(call.context or {})
    ctx["last_prompt"] = {k: step.get(k) for k in _REMEMBER}
    call.context = ctx


def handle_input(
    db: Session,
    call: Call,
    *,
    digit: str | None = None,
    text: str | None = None,
    silence: bool = False,
) -> dict:
    """One worker turn. Star repeats the last question; silence repeats it, then warns, then ends the call."""
    if call.status in ("completed", "dropped", "missed"):
        return make_step(call, ended=True)
    ctx = dict(call.context or {})
    lang = ctx.get("lang", "hi-IN")
    last = ctx.get("last_prompt") if (ctx.get("last_prompt") or {}).get("step") == call.step else None
    d = (digit or "").strip()
    if last and (silence or (d == "*" and not (text or "").strip())):
        if d == "*":
            return {**last, "call_id": call.id, "transcript": None, "ended": False}
        n = int(ctx.get("silence", 0)) + 1
        texts = SILENCE_TEXT.get(lang, SILENCE_TEXT["en-IN"])
        if n >= 3:
            ctx["silence"] = 0
            call.context = ctx
            log_event(db, "signup", "call_ended_silence", {"step": call.step})
            res = _end_call(call, "ended_polite")
            return res | {"prompt_text": texts[2], "audio_url": sarvam.tts(_clean_for_tts(texts[2], lang), lang)}
        ctx["silence"] = n
        call.context = ctx
        db.flush()
        combined = texts[n - 1] + last["prompt_text"]
        return {**last, "call_id": call.id, "transcript": None, "ended": False,
                "prompt_text": combined, "audio_url": sarvam.tts(_clean_for_tts(combined, lang), lang)}
    if silence:
        return make_step(call)
    if ctx.pop("silence", None) is not None:
        call.context = ctx
    step = _handle_turn(db, call, digit=digit, text=text)
    remember_prompt(call, step)
    return step


def _handle_turn(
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
    if spoken:
        try:
            scan = listing_check.scan_text(spoken, lang, use_llm=False)
            level = str(scan.get("level") or "safe")
            log_event(db, "fraud_shield", "transcript_scanned", {"level": level, "step": call.step})
            if level == "danger":
                ctx["fraud_warn"] = True
        except Exception:
            pass

    if call.step == "scheme_call":
        return schemes.handle_call_input(db, call, d, sarvam.tts, _clean_for_tts)

    # Unclear voice or echo: say nothing and listen again (twice), so noise never moves the call on.
    if not d and STEP_EXPECT.get(call.step, ("none",))[0] == "speech" and _is_noise(spoken, call.step, lang):
        noise = int(ctx.get("noise", 0)) + 1
        if noise <= 2:
            ctx["noise"] = noise
            call.context = ctx
            db.flush()
            log_event(db, "signup", "voice_unclear", {"step": call.step})
            return make_step(call) | {"prompt_text": "", "audio_url": None, "ignored": True}
        ctx["noise"] = 0
        call.context = ctx
        spoken = ""
    elif spoken:
        ctx.pop("noise", None)

    if spoken and not d and call.step in ("work", "menu_edit_work"):
        learn, edu = _youth_signal(spoken)
        if edu:
            ctx["education"] = edu
            call.context = ctx
        if call.step == "work" and learn:
            return _youth_step(db, call, ctx, lang, spoken)
        if edu:
            ctx["skip_guard"] = True

    if spoken and not d and call.step in GUARDED_STEPS and not ctx.pop("skip_guard", False):
        kind, reply = ivr_guard.judge(spoken, lang, call.step)
        if kind == "answer" and call.step in ("work", "menu_edit_work"):
            kind = "step"
        if kind != "step":
            return _guarded_reply(db, call, ctx, lang, spoken, kind, reply)

    if call.step == "ai_chat":
        call.step = "ai_chat"
        user_msg = spoken or d
        if not user_msg:
            return {
                "call_id": call.id,
                "step": "ai_chat",
                "language": lang,
                "prompt_text": ai_agent.WELCOME_PROMPT,
                "audio_url": sarvam.tts(_clean_for_tts(ai_agent.WELCOME_PROMPT, lang), lang),
                "expect": "speech",
                "max_digits": 0,
                "max_seconds": 10,
                "transcript": None,
                "ended": False,
            }
        reply, next_lang, ended = ai_agent.process_ai_turn(db, call, user_msg)
        if ended:
            call.status = "completed"
            call.ended_at = datetime.now(timezone.utc)
        return {
            "call_id": call.id,
            "step": "ai_chat",
            "language": next_lang,
            "prompt_text": reply,
            "audio_url": sarvam.tts(_clean_for_tts(reply, next_lang), next_lang),
            "expect": "none" if ended else "speech",
            "max_digits": 0,
            "max_seconds": 10,
            "transcript": user_msg,
            "ended": ended,
        }

    if call.purpose == "register":
        return _handle_register_input(db, call, ctx, lang, d, spoken)
    if call.step in ("job_reminder", "job_reminder_no"):
        return _handle_job_reminder_input(db, call, ctx, lang, d)
    if call.purpose == "followup":
        return _handle_followup_input(db, call, ctx, d)
    if call.purpose == "scam_demo":
        return _handle_scam_demo_input(db, call, ctx, d)

    return _handle_menu_input(db, call, ctx, lang, d, spoken)


GUARDED_STEPS = {
    "name", "address", "work", "distance", "daily_hours",
    "menu_edit_name", "menu_edit_address", "menu_edit_distance", "menu_edit_work",
}


def _guarded_reply(db: Session, call: Call, ctx: dict, lang: str, spoken: str, kind: str, reply: str | None) -> dict:
    """Answer a Kaam Line question, or handle an off-topic one (redirect, warn, end), then repeat the step."""
    if kind == "answer":
        lead = reply or ""
        log_event(db, "fraud_shield", "question_answered", {"step": call.step})
    else:
        outcome = ivr_guard.strike(db, call, ctx)
        if outcome == "end":
            msg = ivr_guard.text("end", lang)
            res = _end_call(call, call.step, transcript=spoken)
            return res | {"prompt_text": msg, "audio_url": sarvam.tts(msg, lang)}
        lead = ivr_guard.text(outcome, lang)
    db.flush()
    res = make_step(call, transcript=spoken)
    combined = f"{lead} {res['prompt_text']}".strip()
    return res | {"prompt_text": combined, "audio_url": sarvam.tts(_clean_for_tts(combined, lang), lang)}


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
        chosen = LANG_MAP.get(d)
        if chosen is None:
            return make_step(call)  # any other key: the four choices again
        ctx["lang"] = chosen
        w = _get_or_create_registering_worker(db, call.phone)
        w.language = chosen
        call.context = ctx
        if ctx.get("ai_mode"):
            call.step = "ai_chat"
            db.flush()
            wp = ai_agent.welcome_prompt(chosen)
            return {
                "call_id": call.id,
                "step": "ai_chat",
                "language": chosen,
                "prompt_text": wp,
                "audio_url": sarvam.tts(_clean_for_tts(wp, chosen), chosen),
                "expect": "speech",
                "max_digits": 0,
                "max_seconds": 10,
                "transcript": None,
                "ended": False,
            }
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
        if ctx.get("ai_mode"):
            call.step = "ai_chat"
            db.flush()
            wp = ai_agent.welcome_prompt(chosen)
            return {
                "call_id": call.id,
                "step": "ai_chat",
                "language": chosen,
                "prompt_text": wp,
                "audio_url": sarvam.tts(_clean_for_tts(wp, chosen), chosen),
                "expect": "speech",
                "max_digits": 0,
                "max_seconds": 10,
                "transcript": None,
                "ended": False,
            }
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
        if _looks_like_question(spoken):
            ans = nlu.answer_worker_question(spoken, lang, "name")
            if ans:
                return make_step(call, value="", transcript=spoken) | {
                    "prompt_text": f"{ans} {_prompt('name', lang)}",
                    "audio_url": sarvam.tts(_clean_for_tts(f"{ans} {_prompt('name', lang)}", lang), lang),
                }
        extracted_name = nlu.extract_field_value(spoken, "name", lang)
        ctx["retries"] = 0
        ctx["pending_name"] = extracted_name
        call.context = ctx
        call.step = "name_confirm"
        db.flush()
        return make_step(call, value=extracted_name, transcript=spoken)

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
        if _looks_like_question(spoken):
            ans = nlu.answer_worker_question(spoken, lang, "address")
            if ans:
                combined = f"{ans} {_prompt('address', lang)}"
                return make_step(call, transcript=spoken) | {
                    "prompt_text": combined,
                    "audio_url": sarvam.tts(_clean_for_tts(combined, lang), lang),
                }
        extracted_addr = nlu.extract_field_value(spoken, "address_text", lang)
        ctx["retries"] = 0
        ctx["pending_address"] = extracted_addr
        call.context = ctx
        call.step = "address_confirm"
        db.flush()
        return make_step(call, value=extracted_addr, transcript=spoken)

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
        if not _ensure_pincode(db, pin):
            return make_step(call, "pincode_invalid")
        pin_row = db.get(Pincode, pin)
        w = _get_or_create_registering_worker(db, call.phone)
        addr = w.address_text or ctx.get("pending_address") or ""
        ctx["pending_pincode"] = pin
        call.context = ctx
        call.step = "pincode_confirm"
        db.flush()
        label = _format_pin_label(pin, pin_row, addr)
        prompt_key = "pincode_confirm" if _pincode_matches_address(addr, pin_row) else "pincode_confirm_mismatch"
        return make_step(call, prompt_key, value=label)

    if step == "pincode_confirm":
        if d == "1":
            w = _get_or_create_registering_worker(db, call.phone)
            w.pincode = ctx.get("pending_pincode", "")
            call.step = "work"
            db.flush()
            return make_step(call)
        call.step = "pincode"
        db.flush()
        return make_step(call)

    if step == "work":
        if d == "9":
            sms.send_sms(db, call.phone, "job_groups", lang, {})
            call.step = "work_groups"
            db.flush()
            return _end_call(call, "work_groups_sms_sent")
        if not spoken:
            retries = ctx.get("retries", 0) + 1
            if retries >= 2:
                ctx["retries"] = 0
                call.context = ctx
                call.step = "work_groups"
                db.flush()
                return make_step(call)
            ctx["retries"] = retries
            call.context = ctx
            return make_step(call)
        low = spoken.lower()
        if any(k in low for k in ("कौन-कौन", "kaun kaun", "list", "options", "समूह")):
            ctx["retries"] = 0
            call.context = ctx
            call.step = "work_groups"
            db.flush()
            return make_step(call)
        prefs = nlu.extract_work_preferences(spoken, lang)
        if prefs.get("education") and not ctx.get("education"):
            ctx["education"] = prefs["education"]
        cats = prefs.get("categories") or []
        if prefs.get("wants_to_learn") or (ctx.get("education") and not cats):
            return _youth_step(db, call, ctx, lang, spoken)
        if prefs.get("needs_guidance") or not cats:
            suggested = prefs.get("suggested_groups") or ["6", "5", "3", "8"]
            group_roles_hi = {
                "1": "राजमिस्त्री, पेंटर, बढ़ई, वेल्डर",
                "2": "खेत मज़दूर, डेयरी, मुर्गी पालन, ट्रैक्टर चालक",
                "3": "ड्राइवर, डिलीवरी, ई-रिक्शा, लोडिंग",
                "4": "बिजली मिस्त्री, प्लंबर, मोबाइल/AC रिपेयर, बाइक मैकेनिक",
                "5": "फ़ैक्टरी पैकिंग, मशीन ऑपरेटर, फ़ैक्टरी हेल्पर, गोदाम",
                "6": "दुकान सेल्स, कैशियर, कंप्यूटर ऑपरेटर, टेलीकॉलर, फ़ील्ड सेल्स",
                "7": "ब्यूटी पार्लर, सिलाई, रसोइया, घरेलू काम, सफ़ाई",
                "8": "होटल हेल्पर, वेटर, वार्ड हेल्पर, सुरक्षा गार्ड",
            }
            group_roles_en = {
                "1": "Mason, Painter, Carpenter, Welder",
                "2": "Farm worker, Dairy, Poultry, Tractor driver",
                "3": "Driver, Delivery, E-rickshaw, Loader",
                "4": "Electrician, Plumber, Mobile/AC repair, Bike mechanic",
                "5": "Factory packing, Machine operator, Factory helper, Warehouse",
                "6": "Shop sales, Cashier, Computer operator, Telecaller, Field sales",
                "7": "Beauty parlour, Tailor, Cook, House help, Cleaning",
                "8": "Hotel helper, Waiter, Ward helper, Security guard",
            }
            roles_map = group_roles_hi if lang == "hi-IN" else group_roles_en
            picked = ", ".join(roles_map[g] for g in suggested if g in roles_map)
            body = (
                f"काम लाइन: आपके लिए उपयुक्त काम — {picked}। अब 1800 1800 पर दोबारा कॉल करें और इनमें से जो काम करना है उनका नाम बोल दें।"
                if lang == "hi-IN"
                else f"Kaam Line: Suitable jobs for you — {picked}. Call 1800 1800 again and simply say the job names you want to do."
            )
            sms.send_sms(db, call.phone, "raw", lang, {"body": body})
            ctx["retries"] = 0
            call.context = ctx
            call.step = "work_groups"
            db.flush()
            group_titles_hi = {
                "1": "निर्माण", "2": "खेती", "3": "गाड़ी और डिलीवरी", "4": "मरम्मत और ITI",
                "5": "फ़ैक्टरी", "6": "दुकान और ऑफ़िस", "7": "ब्यूटी, सिलाई और घर", "8": "होटल, अस्पताल और सुरक्षा",
            }
            group_titles_en = {
                "1": "Construction", "2": "Farming", "3": "Driving and delivery", "4": "Repair and ITI",
                "5": "Factory", "6": "Shop and office", "7": "Beauty, tailoring and home", "8": "Hotel, health and security",
            }
            gmap = group_titles_hi if lang == "hi-IN" else group_titles_en
            guided_label = _press_list([(g, gmap[g]) for g in suggested if g in gmap], lang)
            return make_step(call, "work_groups_guided", value=guided_label, transcript=spoken)
        ctx["retries"] = 0
        ctx["pending_work_cats"] = cats
        call.context = ctx
        call.step = "work_voice_confirm"
        db.flush()
        cat_labels_hi = {
            "construction": "निर्माण",
            "farm": "खेती",
            "driving": "ड्राइविंग",
            "delivery": "डिलीवरी",
            "electrical": "बिजली का काम",
            "plumbing": "प्लंबिंग",
            "factory": "फ़ैक्टरी",
            "shop": "दुकान और ऑफ़िस",
            "tailoring": "सिलाई या ब्यूटी पार्लर",
            "domestic": "घरेलू काम",
            "other": "होटल या सुरक्षा",
        }
        work_label = ", ".join(cat_labels_hi.get(c, c) for c in cats) if lang == "hi-IN" else ", ".join(cats)
        return make_step(call, value=work_label, transcript=spoken)

    if step == "work_youth":
        if d == "9":
            call.step = "work_groups"
            db.flush()
            return make_step(call)
        pick = YOUTH_CHOICES.get(d)
        if not pick:
            return make_step(call)
        return _confirm_role(db, call, ctx, lang, pick, back="work_youth")

    if step == "work_groups":
        if d == "9":
            sms.send_sms(db, call.phone, "job_groups", lang, {})
            call.step = "work_groups"
            db.flush()
            return _end_call(call, "work_groups_sms_sent")
        roles = WORK_GROUP_ROLES.get(d)
        if not roles:
            return make_step(call)
        ctx["pending_group"] = d
        call.context = ctx
        call.step = "work_group_roles"
        db.flush()
        idx = 1 if lang == "hi-IN" else 2
        label = _press_list([(k, v[idx]) for k, v in roles.items()], lang)
        return make_step(call, value=label)

    if step == "work_group_roles":
        if d == "0":
            call.step = "work_groups"
            db.flush()
            return make_step(call)
        roles = WORK_GROUP_ROLES.get(str(ctx.get("pending_group") or ""), {})
        picked = roles.get(d)
        if not picked:
            return make_step(call)
        return _confirm_role(db, call, ctx, lang, picked, back="work_groups")

    if step == "work_role_confirm":
        pending = ctx.get("pending_role") or {}
        if d == "1" and pending:
            w = _get_or_create_registering_worker(db, call.phone)
            merged = list(dict.fromkeys([*(w.categories or []), pending["cat"]]))[:3]
            w.categories = merged
            sel = list(ctx.get("selected_roles") or [])
            sel.append(pending["name"])
            ctx["selected_roles"] = sel[:3]
            ctx.pop("pending_role", None)
            call.context = ctx
            call.step = "distance" if len(merged) >= 3 else "work_more"
            db.flush()
            return make_step(call)
        if d == "2":
            back = pending.get("back") or "work_groups"
            ctx.pop("pending_role", None)
            call.context = ctx
            call.step = back
            db.flush()
            if back == "work_youth":
                return make_step(call, value="")
            return make_step(call)
        return make_step(call, value=str(pending.get("name") or ""))

    if step == "work_voice_confirm":
        if d == "1":
            w = _get_or_create_registering_worker(db, call.phone)
            existing = list(w.categories or [])
            new_cats = ctx.get("pending_work_cats") or ["other"]
            merged = list(dict.fromkeys([*existing, *new_cats]))[:3]
            w.categories = merged
            call.step = "distance" if len(merged) >= 3 else "work_more"
            db.flush()
            return make_step(call)
        call.step = "work"
        db.flush()
        return make_step(call)

    if step == "work_more":
        if d == "2":
            call.step = "work"
            db.flush()
            return make_step(call)
        call.step = "distance"
        db.flush()
        return make_step(call)

    if step == "distance":
        if not spoken:
            retries = ctx.get("retries", 0) + 1
            if retries >= 3:
                return _end_call(call, "ended_polite")
            ctx["retries"] = retries
            call.context = ctx
            return make_step(call)
        km = nlu.extract_distance_km(spoken, lang)
        if not km:
            return make_step(call)
        ctx["retries"] = 0
        ctx["pending_distance_km"] = km
        call.context = ctx
        call.step = "distance_confirm"
        db.flush()
        return make_step(call, value=str(km), transcript=spoken)

    if step == "distance_confirm":
        if d == "1":
            w = _get_or_create_registering_worker(db, call.phone)
            w.max_km = int(ctx.get("pending_distance_km", 10))
            call.step = "daily_hours"
            db.flush()
            return make_step(call)
        call.step = "distance"
        db.flush()
        return make_step(call)

    if step == "daily_hours":
        if not spoken:
            retries = ctx.get("retries", 0) + 1
            if retries >= 3:
                return _end_call(call, "ended_polite")
            ctx["retries"] = retries
            call.context = ctx
            return make_step(call)
        hours = nlu.extract_daily_hours(spoken, lang)
        if not hours:
            return make_step(call)
        ctx["retries"] = 0
        ctx["pending_daily_hours"] = hours
        call.context = ctx
        call.step = "daily_hours_confirm"
        db.flush()
        return make_step(call, value=str(hours), transcript=spoken)

    if step == "daily_hours_confirm":
        if d == "1":
            ctx["daily_hours"] = ctx.get("pending_daily_hours", 8)
            call.context = ctx
            call.step = "weekly_days"
            db.flush()
            return make_step(call)
        call.step = "daily_hours"
        db.flush()
        return make_step(call)

    if step == "weekly_days":
        days = WEEKLY_DAYS_MAP.get(d)
        if not days:
            return make_step(call)
        ctx["pending_weekly_days"] = days
        call.context = ctx
        call.step = "weekly_days_confirm"
        db.flush()
        return make_step(call, value=str(days))

    if step == "weekly_days_confirm":
        if d == "1":
            ctx["weekly_days"] = ctx.get("pending_weekly_days", 6)
            call.context = ctx
            w = _get_or_create_registering_worker(db, call.phone)
            return _complete_registration(db, call, w, ctx)
        call.step = "weekly_days"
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
            return _complete_registration(db, call, w, ctx)
        call.step = "safety_word"
        db.flush()
        return make_step(call)

    return _end_call(call, "ended_polite")


def _alert_new_worker_matching_jobs(db: Session, w: Worker) -> int:
    """Alert a newly active worker about up to 3 open matching jobs across local DB and Supabase."""
    import os
    from datetime import timedelta

    total_sent = 0
    try:
        total_sent += matching.alert_worker(db, w.id)
    except Exception:
        pass

    if "PYTEST_CURRENT_TEST" in os.environ or total_sent >= 3:
        return total_sent

    try:
        supa_jobs = supabase_sync.fetch_published_jobs(w.categories or None, w.min_daily_wage or 0, limit=8)
    except Exception:
        supa_jobs = []
    if not supa_jobs:
        return total_sent

    existing_bodies = db.scalars(
        select(Message.body).where(Message.phone == w.phone, Message.template == "job_alert")
    ).all()
    today_ist = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    max_km = w.max_km or 10
    candidates: list[tuple[float, int, dict]] = []
    for sj in supa_jobs:
        jcode = str(sj.get("job_code") or "")
        if not jcode or int(sj.get("openings") or 0) <= 0:
            continue
        if any(jcode in (b or "") for b in existing_bodies):
            continue
        ab_raw = sj.get("apply_by")
        if ab_raw:
            try:
                if datetime.fromisoformat(str(ab_raw)[:10]).date() < today_ist:
                    continue
            except ValueError:
                pass
        if matching.hired_conflict(db, w, sj) is not None:
            continue
        dist = _haversine_km(db, w.pincode, sj.get("pincode"))
        if dist is None or float(dist) > max_km:
            continue
        candidates.append((float(dist), -int(sj.get("id") or 0), sj))

    candidates.sort(key=lambda item: (item[0], item[1]))
    lang = w.language or "hi-IN"
    for dist_km, _, sj in candidates[: max(0, 3 - total_sent)]:
        jcode = str(sj.get("job_code") or "")
        sms.send_sms(
            db,
            w.phone,
            "job_alert",
            lang,
            {
                "job_code": jcode,
                "title": str(sj.get("title") or "Job"),
                "category": str(sj.get("category") or ""),
                "wage": int(sj.get("daily_wage") or 0),
                "pay_unit": str(sj.get("pay_unit") or "day"),
                "monthly_salary": sj.get("monthly_salary"),
                "hours": f"{float(sj.get('hours_per_day') or 8):g}",
                "days": int(sj.get("days_per_week") or 6),
                "village": str(sj.get("place") or w.address_text or w.pincode or "Near you"),
                "km": f"{round(dist_km, 1):g}",
                "job_length": str(sj.get("job_length") or "short"),
                "training_given": bool(sj.get("training_given", False)),
            },
        )
        total_sent += 1
    db.flush()
    return total_sent


def _complete_registration(db: Session, call: Call, w: Worker, ctx: dict) -> dict:
    """Finalize worker registration, send welcome/job-alert SMS, and end call."""
    w.status = "active"
    call.step = "done"
    log_event(
        db,
        "signup",
        "worker_registered",
        {
            "phone": w.phone,
            "pincode": w.pincode,
            "categories": w.categories,
            "daily_hours": ctx.get("daily_hours"),
            "weekly_days": ctx.get("weekly_days"),
            "wants_to_learn": bool(ctx.get("wants_to_learn")),
        },
        worker_id=w.id,
    )
    sms.send_sms(db, w.phone, "registered", w.language, {"name": w.name or "Friend"})
    supabase_sync.push_worker(w)
    db.flush()
    _alert_new_worker_matching_jobs(db, w)
    return _end_call(call, "done", value=w.name or "")


def _ensure_pincode(db: Session, pin: str | None) -> bool:
    """Verify a 6-digit Indian pincode and cache its village/district/geo in `pincodes`."""
    p = str(pin or "").strip()[:6]
    if not re.fullmatch(r"\d{6}", p):
        return False
    if db.get(Pincode, p) is not None:
        return True
    if not re.fullmatch(r"[1-9]\d{5}", p):
        return False
    try:
        m = pincode_places.main_place(p)
        if m is not None:
            db.execute(
                text(
                    "INSERT INTO pincodes (pincode, village, district, state, geo) "
                    "VALUES (:p, :v, :d, :s, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography) "
                    "ON CONFLICT (pincode) DO NOTHING"
                ),
                {"p": p, "v": m.place, "d": m.district, "s": m.state, "lat": m.lat, "lng": m.lng},
            )
            db.flush()
            return True
    except Exception:
        pass

    village, district, state = f"Area {p}", "India", "India"
    try:
        resp = httpx.get(f"https://api.postalpincode.in/pincode/{p}", timeout=2.5)
        if resp.status_code == 200:
            payload = resp.json()
            if isinstance(payload, list) and payload:
                entry = payload[0]
                if entry.get("Status") == "Error":
                    return False
                offices = entry.get("PostOffice") or []
                if offices:
                    po = offices[0]
                    village = po.get("Name") or po.get("Block") or village
                    district = po.get("District") or district
                    state = po.get("State") or state
    except Exception:
        pass

    lat, lng = 28.6139, 77.2090
    headers = {"User-Agent": "KaamLine/1.0"}
    try:
        geo_resp = httpx.get(
            "https://nominatim.openstreetmap.org/search",
            params={"postalcode": p, "country": "India", "format": "json", "limit": 1},
            headers=headers,
            timeout=2.5,
        )
        hits = geo_resp.json() if geo_resp.status_code == 200 else []
        if not hits and district != "India":
            geo_resp = httpx.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": f"{district}, {state}, India", "format": "json", "limit": 1},
                headers=headers,
                timeout=2.5,
            )
            hits = geo_resp.json() if geo_resp.status_code == 200 else []
        if hits:
            lat = float(hits[0]["lat"])
            lng = float(hits[0]["lon"])
    except Exception:
        pass

    db.execute(
        text(
            "INSERT INTO pincodes (pincode, village, district, state, geo) "
            "VALUES (:p, :v, :d, :s, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography) "
            "ON CONFLICT (pincode) DO NOTHING"
        ),
        {"p": p, "v": village, "d": district, "s": state, "lat": lat, "lng": lng},
    )
    db.flush()
    return True


def _haversine_km(db: Session, pin1: str | None, pin2: str | None) -> float | None:
    """Compute distance in km between two 6-digit pincodes using PostGIS `pincodes.geo`."""
    if not pin1 or not pin2:
        return None
    if pin1 == pin2:
        return 0.0
    if not (_ensure_pincode(db, pin1) and _ensure_pincode(db, pin2)):
        return None
    try:
        dist = db.execute(
            text(
                "SELECT round((ST_Distance(p1.geo, p2.geo) / 1000)::numeric, 1) "
                "FROM pincodes p1, pincodes p2 "
                "WHERE p1.pincode = :p1 AND p2.pincode = :p2"
            ),
            {"p1": str(pin1).strip()[:6], "p2": str(pin2).strip()[:6]},
        ).scalar()
        return float(dist) if dist is not None else None
    except Exception:
        return None


def _ensure_alert_before_apply(db: Session, worker: Worker, job: Job) -> None:
    """Create a JobAlert row if missing so applications.apply() succeeds for voice-menu applies."""
    existing = db.scalar(
        select(JobAlert.id).where(JobAlert.job_id == job.id, JobAlert.worker_id == worker.id).limit(1)
    )
    if existing is None:
        dist = _haversine_km(db, worker.pincode, job.pincode) or 0.0
        db.add(
            JobAlert(
                job_id=job.id,
                worker_id=worker.id,
                distance_km=dist,
                match_reason="Applied via Kaam Line voice menu",
            )
        )
        db.flush()


def _send_applied_sms_if_missing(
    db: Session,
    worker: Worker,
    job_id: int,
    job_code: str,
    business: str,
    lang: str,
    job_params: dict | None = None,
) -> None:
    """Avoid sending a duplicate `applied` SMS when applications.apply() already sent one."""
    existing = db.scalar(
        select(Message.id)
        .where(
            Message.phone == worker.phone,
            Message.template == "applied",
            Message.job_id == job_id,
        )
        .limit(1)
    )
    if existing is None:
        params = {"job_code": job_code, "business": business}
        if job_params:
            params.update(job_params)
        sms.send_sms(
            db,
            worker.phone,
            "applied",
            lang,
            params,
            job_id=job_id,
        )


def _applied_job_params(job_or_dict, business: str, fallback_place: str = "") -> dict:
    """Build rich job parameters for the `applied` SMS template from a Job ORM row or dict."""
    if isinstance(job_or_dict, dict):
        return {
            "business": business,
            "title": str(job_or_dict.get("title") or "").strip(),
            "place": str(job_or_dict.get("place") or job_or_dict.get("village") or fallback_place or "").strip(),
            "wage": int(job_or_dict.get("daily_wage") or 0),
            "pay_unit": str(job_or_dict.get("pay_unit") or "day"),
            "monthly_salary": job_or_dict.get("monthly_salary"),
            "hours": float(job_or_dict.get("hours_per_day") or 8),
            "days": int(job_or_dict.get("days_per_week") or 6),
        }
    return {
        "business": business,
        "title": str(getattr(job_or_dict, "title", "") or "").strip(),
        "place": str(getattr(job_or_dict, "place", None) or getattr(job_or_dict, "village", None) or fallback_place or "").strip(),
        "wage": int(getattr(job_or_dict, "daily_wage", 0) or 0),
        "pay_unit": str(getattr(job_or_dict, "pay_unit", "day") or "day"),
        "monthly_salary": getattr(job_or_dict, "monthly_salary", None),
        "hours": float(getattr(job_or_dict, "hours_per_day", 8) or 8),
        "days": int(getattr(job_or_dict, "days_per_week", 6) or 6),
    }


def _applied_job_keys(db: Session, worker_id: int) -> tuple[set[int], set[str]]:
    """Return `(applied_job_ids, applied_job_codes)` across local DB and Supabase events."""
    rows = db.execute(
        select(Application.job_id, Job.job_code)
        .join(Job, Job.id == Application.job_id)
        .where(Application.worker_id == worker_id)
    ).all()
    applied_ids = {int(r[0]) for r in rows}
    applied_codes = {str(r[1]) for r in rows if r[1]}
    events = db.scalars(
        select(AgentEvent).where(
            AgentEvent.worker_id == worker_id,
            AgentEvent.action.in_(["call_apply_supabase", "sms_apply_supabase"]),
        )
    ).all()
    for ev in events:
        code = str((ev.detail or {}).get("job_code") or "")
        if code:
            applied_codes.add(code)
    w = db.get(Worker, worker_id)
    if w is not None and w.phone:
        for sr in supabase_sync.fetch_worker_applications(w.phone, limit=20):
            jinfo = sr.get("jobs") or {}
            scode = str(jinfo.get("job_code") or "")
            if scode:
                applied_codes.add(scode)
    return applied_ids, applied_codes


def _job_summary(item, lang: str = "hi-IN") -> tuple[int, str, str]:
    if isinstance(item, dict):
        jid = int(item.get("id") or item.get("job_id") or 0)
        code = str(item.get("job_code", ""))
        pitch = str(item.get("ai_pitch") or "").strip() or nlu.format_job_pitch(item, lang)
        return jid, code, pitch
    job_dict = {
        "id": item.id,
        "job_code": item.job_code,
        "title": item.title,
        "daily_wage": item.daily_wage,
        "pay_unit": getattr(item, "pay_unit", "day"),
        "monthly_salary": getattr(item, "monthly_salary", None),
        "job_length": getattr(item, "job_length", "short"),
        "training_given": getattr(item, "training_given", False),
        "pay_cycle": getattr(item, "pay_cycle", "daily"),
    }
    return int(item.id), str(item.job_code), nlu.format_job_pitch(job_dict, lang)


def _handle_menu_input(
    db: Session,
    call: Call,
    ctx: dict,
    lang: str,
    d: str,
    spoken: str = "",
) -> dict:
    worker = db.scalar(select(Worker).where(Worker.phone == call.phone, Worker.status != "deleted"))
    if worker is None:
        return _end_call(call, "ended_polite")

    step = call.step
    worker_name = worker.name or ("दोस्त" if lang == "hi-IN" else "Friend")

    if step == "menu_verify_secret":
        expected = (worker.safety_word or "").strip().lower()
        attempt = spoken.strip().lower()
        if not expected or (attempt and (attempt == expected or expected in attempt)):
            ctx["secret_retries"] = 0
            call.context = ctx
            call.step = "menu"
            db.flush()
            return make_step(call, "menu_verified", value=worker_name, transcript=spoken or None)
        retries = int(ctx.get("secret_retries", 0)) + 1
        if retries >= 3:
            return _end_call(call, "ended_polite", transcript=spoken or None)
        ctx["secret_retries"] = retries
        call.context = ctx
        db.flush()
        return make_step(call, "menu_verify_secret_retry", transcript=spoken or None)

    if d == "0" and step != "menu":
        call.step = "menu"
        db.flush()
        return make_step(call, value=worker_name)

    if step == "menu":
        if d == "1":
            applied_ids, applied_codes = _applied_job_keys(db, worker.id)
            jobs = matching.jobs_for_worker(db, worker.id, limit=10)
            if not jobs:
                local_q = select(Job).where(
                    Job.status == "published",
                    Job.openings > 0,
                    Job.daily_wage >= (worker.min_daily_wage or 0),
                )
                if worker.categories:
                    local_q = local_q.where(Job.category.in_(worker.categories))
                jobs = list(db.scalars(local_q.order_by(Job.daily_wage.desc()).limit(10)).all())
            supa_jobs = supabase_sync.fetch_published_jobs(worker.categories, worker.min_daily_wage, limit=10)
            seen_codes = {
                str(j.get("job_code") if isinstance(j, dict) else getattr(j, "job_code", "") or "")
                for j in jobs
            }
            for sj in supa_jobs:
                sc = str(sj.get("job_code") or "")
                if not sc or sc not in seen_codes:
                    jobs.append(sj)
                    if sc:
                        seen_codes.add(sc)
            hired_list = matching.active_hired_jobs(db, worker)
            job_dicts = []
            max_km = worker.max_km or 10
            for j in jobs:
                if isinstance(j, dict):
                    jid = int(j.get("id") or j.get("job_id") or 0)
                    jcode = str(j.get("job_code") or "")
                    if (jid and jid in applied_ids) or (jcode and jcode in applied_codes):
                        continue
                    if matching.hired_conflict(db, worker, j, cached_hired=hired_list) is not None:
                        continue
                    dist = j.get("distance_km")
                    if dist is None:
                        dist = _haversine_km(db, worker.pincode, j.get("pincode"))
                    if dist is not None and float(dist) > max_km:
                        continue
                    row_dict = dict(j)
                    if dist is not None:
                        row_dict["distance_km"] = round(float(dist), 1)
                    job_dicts.append(row_dict)
                else:
                    if j.id in applied_ids or (j.job_code and j.job_code in applied_codes):
                        continue
                    if matching.hired_conflict(db, worker, j, cached_hired=hired_list) is not None:
                        continue
                    dist = _haversine_km(db, worker.pincode, j.pincode)
                    if dist is not None and dist > max_km:
                        continue
                    job_dicts.append(
                        {
                            "id": j.id,
                            "job_code": j.job_code,
                            "title": j.title,
                            "category": j.category,
                            "place": getattr(j, "place", None) or matching.place_name(db, j),
                            "daily_wage": j.daily_wage,
                            "pay_unit": getattr(j, "pay_unit", "day"),
                            "monthly_salary": getattr(j, "monthly_salary", None),
                            "job_length": getattr(j, "job_length", "short"),
                            "training_given": getattr(j, "training_given", False),
                            "distance_km": dist,
                            "hours_per_day": float(getattr(j, "hours_per_day", 8)),
                            "days_per_week": int(getattr(j, "days_per_week", 6)),
                            "pay_cycle": getattr(j, "pay_cycle", "daily"),
                        }
                    )
            if not job_dicts:
                call.step = "menu_apps"
                db.flush()
                if hired_list:
                    h0 = hired_list[0]
                    h_label = f"{h0.get('job_code', '')} ({h0.get('title', 'Job')})".strip()
                    return make_step(call, "menu_already_hired", value=h_label)
                return make_step(call, "menu_no_jobs")
            reg_ev = db.scalar(
                select(AgentEvent)
                .where(AgentEvent.worker_id == worker.id, AgentEvent.action == "worker_registered")
                .order_by(AgentEvent.id.desc())
                .limit(1)
            )
            wants_to_learn = bool((reg_ev.detail or {}).get("wants_to_learn")) if reg_ev else False
            if wants_to_learn:
                job_dicts.sort(key=lambda j: (0 if j.get("training_given") else 1, j.get("distance_km") or 999))
            worker_profile = {
                "categories": worker.categories or [],
                "min_daily_wage": worker.min_daily_wage,
                "max_km": max_km,
                "wants_to_learn": wants_to_learn,
                "address_text": worker.address_text or "",
                "pincode": worker.pincode or "",
            }
            ranked_jobs = nlu.rank_jobs_for_worker(job_dicts, worker_profile, lang)
            serialized = []
            seen_codes: set[str] = set()
            for j in ranked_jobs:
                jid, code, desc = _job_summary(j, lang)
                if code and code in seen_codes:
                    continue
                if code:
                    seen_codes.add(code)
                serialized.append(
                    {
                        "id": jid,
                        "job_code": code,
                        "desc": desc,
                        "title": j.get("title", "Helper") if isinstance(j, dict) else j.title,
                        "category": j.get("category", "") if isinstance(j, dict) else getattr(j, "category", ""),
                        "place": (
                            (j.get("place") or j.get("village") or "")
                            if isinstance(j, dict)
                            else (getattr(j, "place", None) or "")
                        ),
                        "distance_km": (
                            j.get("distance_km") if isinstance(j, dict) else getattr(j, "distance_km", None)
                        ),
                        "daily_wage": int((j.get("daily_wage") if isinstance(j, dict) else j.daily_wage) or 0),
                        "pay_unit": str((j.get("pay_unit") if isinstance(j, dict) else getattr(j, "pay_unit", "day")) or "day"),
                        "monthly_salary": j.get("monthly_salary") if isinstance(j, dict) else getattr(j, "monthly_salary", None),
                        "job_length": str((j.get("job_length") if isinstance(j, dict) else getattr(j, "job_length", "short")) or "short"),
                        "training_given": bool(j.get("training_given") if isinstance(j, dict) else getattr(j, "training_given", False)),
                        "employer_id": j.get("employer_id") if isinstance(j, dict) else getattr(j, "employer_id", None),
                        "trust_score": j.get("trust_score") if isinstance(j, dict) else None,
                        "hours_per_day": float((j.get("hours_per_day") if isinstance(j, dict) else getattr(j, "hours_per_day", 8)) or 8),
                        "days_per_week": int((j.get("days_per_week") if isinstance(j, dict) else getattr(j, "days_per_week", 6)) or 6),
                    }
                )
            ctx["jobs"] = serialized
            ctx["job_idx"] = 0
            call.context = ctx
            call.step = "menu_jobs"
            db.flush()
            return make_step(call, "menu_job_item", value=serialized[0]["desc"])

        if d == "2":
            app_rows = db.execute(
                select(Application, Job)
                .join(Job, Job.id == Application.job_id)
                .where(Application.worker_id == worker.id)
                .order_by(Application.created_at.desc(), Application.id.desc())
                .limit(3)
            ).all()
            ctx.pop("complaint_app_id", None)
            ctx.pop("complaint_job_code", None)
            comp_choices: list[dict] = [
                {"app_id": a.id, "job_code": j.job_code, "title": j.title}
                for a, j in app_rows
            ]
            seen_comp_codes = {c["job_code"] for c in comp_choices if c.get("job_code")}
            for sr in supabase_sync.fetch_worker_applications(worker.phone, limit=3):
                jinfo = sr.get("jobs") or {}
                scode = str(jinfo.get("job_code") or "")
                if scode and scode not in seen_comp_codes:
                    seen_comp_codes.add(scode)
                    comp_choices.append(
                        {"app_id": None, "job_code": scode, "title": str(jinfo.get("title") or "Job")}
                    )
            comp_choices = comp_choices[:3]
            if len(comp_choices) > 1:
                ctx["complaint_apps"] = comp_choices
                call.context = ctx
                call.step = "menu_complaint_job"
                db.flush()
                items = [
                    (str(i + 1), f"{c['title']} ({c['job_code']})")
                    for i, c in enumerate(comp_choices)
                ]
                return make_step(call, "menu_complaint_job", value=_press_list(items, lang))
            if len(comp_choices) == 1:
                if comp_choices[0]["app_id"]:
                    ctx["complaint_app_id"] = comp_choices[0]["app_id"]
                if comp_choices[0].get("job_code"):
                    ctx["complaint_job_code"] = comp_choices[0]["job_code"]
                call.context = ctx
            call.step = "menu_wage_issue"
            db.flush()
            return make_step(call)

        if d == "3":
            call.step = "menu_edit"
            db.flush()
            return make_step(call)

        if d == "4":
            call.step = "menu_check_code"
            db.flush()
            return make_step(call)

        if d == "5":
            call.step = "menu_check_complaint"
            db.flush()
            return make_step(call)

        if d == "6":
            status_hi = {
                "applied": "अभी नियोक्ता की समीक्षा में है (स्वीकृति बाकी है)",
                "screening": "स्क्रीनिंग के लिए चुना गया है",
                "hired": "स्वीकृत हो गया है (नौकरी पक्की)",
                "rejected": "अस्वीकृत हो गया है",
                "completed": "पूरा हो चुका है",
            }
            status_en = {
                "applied": "pending employer review",
                "screening": "shortlisted for screening",
                "hired": "approved (hired)",
                "rejected": "not selected",
                "completed": "completed",
            }
            s_map = status_hi if lang == "hi-IN" else status_en
            items: list[str] = []
            seen_codes: set[str] = set()
            for r in supabase_sync.fetch_worker_applications(worker.phone, limit=5):
                jinfo = r.get("jobs") or {}
                code = str(jinfo.get("job_code") or "")
                title = str(jinfo.get("title") or "Job")
                st = str(r.get("status") or "applied")
                if code:
                    seen_codes.add(code)
                items.append(f"{title} ({code}): {s_map.get(st, st)}")
            rows = db.execute(
                select(Application, Job)
                .join(Job, Job.id == Application.job_id)
                .where(Application.worker_id == worker.id)
                .order_by(Application.created_at.desc())
                .limit(5)
            ).all()
            for a, j in rows:
                if j.job_code in seen_codes:
                    continue
                seen_codes.add(j.job_code)
                items.append(f"{j.title} ({j.job_code}): {s_map.get(a.status, a.status)}")
            summary = (
                ", ".join(items[:5])
                if items
                else ("आपने अभी तक किसी काम के लिए आवेदन नहीं किया है" if lang == "hi-IN" else "you have not applied to any jobs yet")
            )
            call.step = "menu_apps"
            db.flush()
            return make_step(call, "menu_apps", value=summary)

        if d == "8":                                  # report a fake call or SMS (2026-12-19, A by agreement)
            call.step = "menu_report_scam"
            db.flush()
            return make_step(call)
        if d == "7":
            matched = schemes.evaluated_for_worker(db, worker, lang, limit=5)
            if not matched:
                call.step = "menu_apps"
                db.flush()
                return make_step(call, "menu_no_schemes")
            serialized_schemes = []
            for s in matched:
                cond_txt = str(s.get("condition_note") or "").strip() or schemes._l(s.get("eligibility") or {}, lang).strip()
                elig_note = schemes.condition_prefix(lang, cond_txt)
                serialized_schemes.append(
                    {
                        "id": s["id"],
                        "desc": schemes.voice_description(s, lang),
                        "scheme": schemes._l(s.get("name") or {}, lang),
                        "summary": schemes._l(s.get("summary") or {}, lang),
                        "eligibility_note": elig_note,
                        "where": schemes._l(s.get("where") or {}, lang),
                    }
                )
            ctx["schemes"] = serialized_schemes
            ctx["scheme_idx"] = 0
            call.context = ctx
            call.step = "menu_schemes"
            schemes.send_scheme_detail_sms(db, worker, serialized_schemes[0], lang)
            db.flush()
            return make_step(call, "menu_scheme_item", value=serialized_schemes[0]["desc"])

        return make_step(call, "menu", value=worker_name)

    if step == "menu_schemes":
        items = ctx.get("schemes") or []
        idx = int(ctx.get("scheme_idx", 0))
        if d == "1":
            if idx + 1 < len(items):
                new_ctx = dict(ctx)
                new_ctx["scheme_idx"] = idx + 1
                call.context = new_ctx
                schemes.send_scheme_detail_sms(db, worker, items[idx + 1], lang)
                db.flush()
                return make_step(call, "menu_scheme_item", value=items[idx + 1]["desc"])
            call.step = "menu_apps"
            db.flush()
            return make_step(call, "menu_no_schemes")
        if d == "2" and idx < len(items):
            schemes.send_scheme_detail_sms(db, worker, items[idx], lang)
            call.step = "menu_apps"
            db.flush()
            return make_step(call, "menu_scheme_sms_sent")
        call.step = "menu"
        db.flush()
        return make_step(call, value=worker_name)

    if step == "menu_edit":
        edit_map = {
            "1": "menu_edit_address",
            "2": "menu_edit_pincode",
            "3": "menu_edit_distance",
            "4": "menu_edit_work",
            "5": "menu_edit_wage",
        }
        next_step = edit_map.get(d)
        if next_step:
            call.step = next_step
            db.flush()
            return make_step(call)
        return make_step(call)

    if step == "menu_edit_name":
        if not spoken:
            return make_step(call)
        clean_name = nlu.extract_field_value(spoken, "name", lang) or spoken
        worker.name = clean_name
        ctx["worker_name"] = clean_name
        call.context = ctx
        call.step = "menu_edit_saved"
        db.flush()
        supabase_sync.push_worker(worker)
        return make_step(call, transcript=spoken)

    if step == "menu_edit_address":
        if not spoken:
            return make_step(call)
        clean_addr = nlu.extract_field_value(spoken, "address_text", lang) or spoken
        worker.address_text = clean_addr
        call.step = "menu_edit_saved"
        db.flush()
        supabase_sync.push_worker(worker)
        return make_step(call, transcript=spoken)

    if step == "menu_edit_pincode":
        pin = d[:6]
        if not _ensure_pincode(db, pin):
            return make_step(call, "pincode_invalid")
        worker.pincode = pin
        call.step = "menu_edit_saved"
        db.flush()
        supabase_sync.push_worker(worker)
        return make_step(call)

    if step == "menu_edit_distance":
        if not spoken:
            return make_step(call)
        km = nlu.extract_distance_km(spoken, lang)
        if not km:
            return make_step(call)
        worker.max_km = km
        call.step = "menu_edit_saved"
        db.flush()
        supabase_sync.push_worker(worker)
        return make_step(call, transcript=spoken)

    if step == "menu_edit_work":
        if not spoken:
            return make_step(call)
        prefs = nlu.extract_work_preferences(spoken, lang)
        cats = prefs.get("categories") or []
        if not cats:
            return make_step(call)
        worker.categories = cats
        call.step = "menu_edit_saved"
        db.flush()
        supabase_sync.push_worker(worker)
        return make_step(call, transcript=spoken)

    if step == "menu_edit_wage":
        digits_only = "".join(ch for ch in d if ch.isdigit())
        if not digits_only:
            return make_step(call)
        worker.min_daily_wage = int(digits_only)
        call.step = "menu_edit_saved"
        db.flush()
        supabase_sync.push_worker(worker)
        return make_step(call)

    if step == "menu_edit_saved":
        if d == "1":
            call.step = "menu_edit"
            db.flush()
            return make_step(call)
        call.step = "menu"
        db.flush()
        return make_step(call, value=worker_name)

    if step == "menu_jobs":
        jobs = ctx.get("jobs") or []
        idx = int(ctx.get("job_idx", 0))
        if d == "1" and idx < len(jobs):
            jid = int(jobs[idx]["id"])
            jcode = str(jobs[idx].get("job_code") or "")
            applied_ids, applied_codes = _applied_job_keys(db, worker.id)
            if (jcode and jcode in applied_codes) or (not jcode and jid and jid in applied_ids):
                call.step = "menu_apps"
                db.flush()
                return make_step(call, "menu_already_applied")
            job = db.scalar(select(Job).where(Job.job_code == jcode)) if jcode else db.get(Job, jid)
            if job is not None:
                jid = job.id
                if job.status != "published" or (job.openings or 0) <= 0:
                    call.step = "menu_apps"
                    db.flush()
                    return make_step(call, "menu_job_full")
                conflict = matching.hired_conflict(db, worker, job)
                if conflict is not None:
                    call.step = "menu_apps"
                    db.flush()
                    return make_step(call, "menu_already_hired", value=f"{conflict['job_code']} ({conflict['title']})")
                emp = db.get(Employer, job.employer_id)
                _ensure_alert_before_apply(db, worker, job)
                applications.apply(db, worker.id, jid, "call")
                db.flush()
                supabase_sync.push_application(worker, job.job_code, "call")
                log_event(
                    db,
                    "consent",
                    "call_apply",
                    {"job_id": jid, "remaining_openings": job.openings},
                    job_id=jid,
                    worker_id=worker.id,
                )
                bname = emp.business_name if emp else "Employer"
                _send_applied_sms_if_missing(
                    db,
                    worker,
                    jid,
                    job.job_code,
                    bname,
                    lang,
                    job_params=_applied_job_params(job, bname, matching.place_name(db, job)),
                )
            else:
                supa_job = supabase_sync.find_job_by_code(jcode) if jcode else None
                if supa_job is not None and int(supa_job.get("openings") or 0) <= 0:
                    call.step = "menu_apps"
                    db.flush()
                    return make_step(call, "menu_job_full")
                conflict = matching.hired_conflict(db, worker, supa_job or jobs[idx])
                if conflict is not None:
                    call.step = "menu_apps"
                    db.flush()
                    return make_step(call, "menu_already_hired", value=f"{conflict['job_code']} ({conflict['title']})")
                supabase_sync.decrement_job_openings(jcode)
                supabase_sync.push_application(worker, jcode, "call")
                log_event(db, "consent", "call_apply_supabase", {"job_code": jcode}, worker_id=worker.id)
                job_src = supa_job or jobs[idx]
                bname = supabase_sync.get_employer_name(job_src.get("employer_id"))
                sms.send_sms(
                    db,
                    worker.phone,
                    "applied",
                    lang,
                    {"job_code": jcode, **_applied_job_params(job_src, bname, worker.address_text or "")},
                )
            call.step = "menu_apps"
            db.flush()
            return make_step(call, "menu_applied")
        if d == "2":
            if idx + 1 < len(jobs):
                new_ctx = dict(ctx)
                new_ctx["job_idx"] = idx + 1
                call.context = new_ctx
                db.flush()
                return make_step(call, "menu_job_item", value=jobs[idx + 1]["desc"])
            call.step = "menu_apps"
            db.flush()
            return make_step(call, "menu_no_more_jobs")
        if d == "3" and idx < len(jobs):
            cur = jobs[idx]
            jid = int(cur.get("id") or 0)
            jcode = str(cur.get("job_code") or "")
            local_job = db.scalar(select(Job).where(Job.job_code == jcode)) if jcode else (db.get(Job, jid) if jid else None)
            if local_job is not None:
                emp = db.get(Employer, local_job.employer_id)
                dist = _haversine_km(db, worker.pincode, local_job.pincode)
                km_val = f"{round(float(dist), 1):g}" if dist is not None else f"{round(float(cur.get('distance_km') or 2), 1):g}"
                sms.send_sms(
                    db,
                    worker.phone,
                    "job_alert",
                    lang,
                    {
                        "job_code": local_job.job_code,
                        "title": local_job.title,
                        "category": local_job.category,
                        "wage": local_job.daily_wage,
                        "pay_unit": getattr(local_job, "pay_unit", "day"),
                        "monthly_salary": getattr(local_job, "monthly_salary", None),
                        "pay": matching.pay_words(local_job, lang),
                        "hours": f"{float(local_job.hours_per_day):g}",
                        "days": int(local_job.days_per_week),
                        "village": matching.place_name(db, local_job),
                        "km": km_val,
                        "trust": emp.trust_score if emp else 80,
                        "trust_note": matching.trust_sentence(emp.trust_score if emp else 80, lang),
                        "job_length": getattr(local_job, "job_length", "short"),
                        "training_given": getattr(local_job, "training_given", False),
                    },
                    job_id=local_job.id,
                )
            else:
                km_raw = cur.get("distance_km")
                km_val = f"{round(float(km_raw), 1):g}" if km_raw is not None else "2"
                sms.send_sms(
                    db,
                    worker.phone,
                    "job_alert",
                    lang,
                    {
                        "job_code": jcode,
                        "title": cur.get("title", "Helper"),
                        "category": cur.get("category", ""),
                        "wage": int(cur.get("daily_wage") or 0),
                        "pay_unit": cur.get("pay_unit", "day"),
                        "monthly_salary": cur.get("monthly_salary"),
                        "hours": f"{float(cur.get('hours_per_day') or 8):g}",
                        "days": int(cur.get("days_per_week") or 6),
                        "village": cur.get("place") or worker.address_text or worker.pincode or "Near you",
                        "km": km_val,
                        "job_length": cur.get("job_length", "short"),
                        "training_given": bool(cur.get("training_given", False)),
                    },
                )
            call.step = "menu_apps"
            db.flush()
            return make_step(call, "menu_sms_sent")
        call.step = "menu"
        db.flush()
        return make_step(call, value=worker_name)

    if step == "menu_check_code":
        code = d[:6]
        job = db.scalar(select(Job).where(Job.job_code == code))
        checked: dict | None = None
        if job is None:
            sb_job = supabase_sync.find_job_by_code(code)
            if sb_job is not None:
                pay_str = (
                    f"Rs {sb_job.get('monthly_salary')}/month"
                    if sb_job.get("pay_unit") == "month" and sb_job.get("monthly_salary")
                    else f"Rs {sb_job.get('daily_wage')}/day"
                )
                msg = f"Job {code} ({sb_job.get('title')}) is real, status {sb_job.get('status')}, {pay_str}"
                checked = {"id": int(sb_job.get("id") or 0), "job_code": code}
            else:
                msg = f"Job code {code} is NOT a real Kaam Line job"
        else:
            alerted = db.scalar(
                select(JobAlert).where(JobAlert.job_id == job.id, JobAlert.worker_id == worker.id)
            )
            pay_str = (
                f"Rs {job.monthly_salary}/month"
                if getattr(job, "pay_unit", "day") == "month" and getattr(job, "monthly_salary", None)
                else f"Rs {job.daily_wage}/day"
            )
            extras = []
            if getattr(job, "job_length", "short") == "long_term":
                extras.append("long-term")
            elif getattr(job, "job_length", "short") == "seasonal":
                extras.append("seasonal")
            if getattr(job, "training_given", False):
                extras.append("training given")
            extra_str = (", " + ", ".join(extras)) if extras else ""
            alert_txt = "and was sent to your number" if alerted else "but was not sent to your number"
            msg = f"Job {code} ({job.title}, {pay_str}{extra_str}) is real, status {job.status}, {alert_txt}"
            checked = {"id": job.id, "job_code": code}
        if checked:
            conflict = matching.hired_conflict(db, worker, job if job is not None else sb_job)
            if conflict is not None:
                msg += (
                    f". ध्यान दें: आप पहले से काम {conflict['job_code']} ({conflict['title']}) पर नियुक्त हैं"
                    if lang == "hi-IN"
                    else f". Note: you are already hired for job {conflict['job_code']} ({conflict['title']})"
                )
        ctx["checked_job"] = checked
        call.context = ctx
        call.step = "menu_code_result"
        db.flush()
        return make_step(call, "menu_code_result", value=msg)

    if step == "menu_code_result":
        checked = ctx.get("checked_job")
        if d == "1" and isinstance(checked, dict) and checked.get("job_code"):
            jid = int(checked.get("id") or 0)
            jcode = str(checked.get("job_code") or "")
            applied_ids, applied_codes = _applied_job_keys(db, worker.id)
            if (jcode and jcode in applied_codes) or (not jcode and jid and jid in applied_ids):
                call.step = "menu_apps"
                db.flush()
                return make_step(call, "menu_already_applied")
            job = db.scalar(select(Job).where(Job.job_code == jcode)) if jcode else db.get(Job, jid)
            if job is not None:
                jid = job.id
                if job.status != "published" or (job.openings or 0) <= 0:
                    call.step = "menu_apps"
                    db.flush()
                    return make_step(call, "menu_job_full")
                conflict = matching.hired_conflict(db, worker, job)
                if conflict is not None:
                    call.step = "menu_apps"
                    db.flush()
                    return make_step(call, "menu_already_hired", value=f"{conflict['job_code']} ({conflict['title']})")
                emp = db.get(Employer, job.employer_id)
                _ensure_alert_before_apply(db, worker, job)
                applications.apply(db, worker.id, jid, "call")
                db.flush()
                supabase_sync.push_application(worker, job.job_code, "call")
                bname = emp.business_name if emp else "Employer"
                _send_applied_sms_if_missing(
                    db,
                    worker,
                    jid,
                    job.job_code,
                    bname,
                    lang,
                    job_params=_applied_job_params(job, bname, matching.place_name(db, job)),
                )
            else:
                supa_job = supabase_sync.find_job_by_code(jcode)
                if supa_job is None:
                    call.step = "menu"
                    db.flush()
                    return make_step(call, value=worker_name)
                if supa_job.get("status") != "published" or int(supa_job.get("openings") or 0) <= 0:
                    call.step = "menu_apps"
                    db.flush()
                    return make_step(call, "menu_job_full")
                conflict = matching.hired_conflict(db, worker, supa_job)
                if conflict is not None:
                    call.step = "menu_apps"
                    db.flush()
                    return make_step(call, "menu_already_hired", value=f"{conflict['job_code']} ({conflict['title']})")
                supabase_sync.decrement_job_openings(jcode)
                supabase_sync.push_application(worker, jcode, "call")
                log_event(db, "consent", "call_apply_supabase", {"job_code": jcode}, worker_id=worker.id)
                bname = supabase_sync.get_employer_name(supa_job.get("employer_id"))
                sms.send_sms(
                    db,
                    worker.phone,
                    "applied",
                    lang,
                    {"job_code": jcode, **_applied_job_params(supa_job, bname, worker.address_text or "")},
                )
            call.step = "menu_apps"
            db.flush()
            return make_step(call, "menu_applied")
        call.step = "menu"
        db.flush()
        return make_step(call, value=worker_name)

    if step == "menu_complaint_job":
        choices = ctx.get("complaint_apps") or []
        if d == "0":
            ctx.pop("complaint_app_id", None)
            ctx.pop("complaint_job_code", None)
            call.context = ctx
            call.step = "menu_wage_issue"
            db.flush()
            return make_step(call)
        if d.isdigit() and 1 <= int(d) <= len(choices):
            picked = choices[int(d) - 1]
            if picked.get("app_id"):
                ctx["complaint_app_id"] = int(picked["app_id"])
            else:
                ctx.pop("complaint_app_id", None)
            if picked.get("job_code"):
                ctx["complaint_job_code"] = str(picked["job_code"])
            call.context = ctx
            call.step = "menu_wage_issue"
            db.flush()
            return make_step(call)
        items = [(str(i + 1), f"{c['title']} ({c['job_code']})") for i, c in enumerate(choices)]
        return make_step(call, "menu_complaint_job", value=_press_list(items, lang))

    if step == "menu_wage_issue":
        import random

        if not spoken and d not in {"1", "2", "3"}:
            return make_step(call, "menu_wage_issue")

        if spoken and d not in {"1", "2", "3"}:
            classified = nlu.classify_complaint(spoken, lang)
            outcome = classified["outcome"]
            summary = classified["summary"]
            reply_msg = classified["reply"]
        else:
            outcome_map = {"1": "paid_less", "2": "not_paid", "3": "unsafe"}
            outcome = outcome_map.get(d, "other")
            summary = f"Reported via IVR menu ({outcome})"
            reply_msg = (
                "आपकी शिकायत दर्ज हो गई है।"
                if lang == "hi-IN"
                else "Your complaint has been recorded."
            )
        comp_code = str(random.randint(1000, 9999))
        selected_app_id = ctx.get("complaint_app_id")
        selected_job_code = ctx.get("complaint_job_code")
        app_row = (
            db.scalar(
                select(Application).where(
                    Application.id == int(selected_app_id),
                    Application.worker_id == worker.id,
                )
            )
            if selected_app_id
            else db.scalar(
                select(Application)
                .where(Application.worker_id == worker.id)
                .order_by(Application.created_at.desc())
                .limit(1)
            )
        )
        complaint_id: int | None = None
        pre_hire = False
        if app_row is not None:
            asked_money = any(k in spoken.lower() for k in ("paise", "money", "fee", "deposit", "पैसे", "रुपये मांग"))
            comp_kind = "asked_money" if asked_money else outcome
            if app_row.status in complaints.WORKED_STATUSES:
                try:
                    if asked_money:
                        c = complaints.file_complaint(db, app_row.id, "asked_money", summary)
                        complaint_id = c.id if c else None
                    else:
                        complaints.record_outcome(db, app_row.id, "job_end", outcome, summary)
                    if complaint_id is None:
                        c_existing = db.scalar(
                            select(Complaint.id)
                            .where(Complaint.application_id == app_row.id, Complaint.kind == comp_kind)
                            .order_by(Complaint.id.desc())
                            .limit(1)
                        )
                        complaint_id = c_existing
                except ApiError:
                    pre_hire = True
            else:
                pre_hire = True
                log_event(
                    db,
                    "fraud_shield",
                    "prehire_complaint",
                    {"complaint_code": comp_code, "application_id": app_row.id, "kind": comp_kind, "summary": summary},
                    job_id=app_row.job_id,
                    worker_id=worker.id,
                )
        log_event(
            db,
            "followup",
            "ivr_wage_issue",
            {
                "complaint_code": comp_code,
                "complaint_id": complaint_id,
                "application_id": app_row.id if app_row is not None else None,
                "job_code": selected_job_code,
                "pre_hire": pre_hire,
                "outcome": outcome,
                "summary": summary,
                "status": "open",
            },
            job_id=app_row.job_id if app_row is not None else None,
            worker_id=worker.id,
        )
        sms_body = (
            f"Kaam Line: आपकी शिकायत दर्ज हो गई है। शिकायत कोड: {comp_code}। जवाब जानने के लिए 18001800 पर कॉल करके 5 दबाएँ।"
            if lang == "hi-IN"
            else f"Kaam Line: Complaint recorded. Complaint code: {comp_code}. Call 18001800 and press 5 to check reply."
        )
        db.add(Message(phone=worker.phone, direction="out", sender=settings.SMS_SENDER_ID, template="complaint_code", body=sms_body))
        full_reply = (
            f"{reply_msg} आपका शिकायत कोड {comp_code} है, जो SMS पर भी भेज दिया गया है।"
            if lang == "hi-IN"
            else f"{reply_msg} Your complaint code is {comp_code}, also sent by SMS."
        )
        call.step = "menu_apps"
        db.flush()
        return make_step(call, "menu_issue_saved", value=full_reply, transcript=spoken or None)

    if step == "menu_check_complaint":
        raw_code = "".join(ch for ch in (d or spoken or "") if ch.isdigit())
        if len(raw_code) < 4:
            return make_step(call, "menu_check_complaint")
        code = raw_code[:4]
        matched_ev = None
        for row in db.scalars(
            select(AgentEvent)
            .where(AgentEvent.worker_id == worker.id, AgentEvent.action == "ivr_wage_issue")
            .order_by(AgentEvent.id.desc())
        ).all():
            if str((row.detail or {}).get("complaint_code") or "") == code:
                matched_ev = row
                break
        if matched_ev is None:
            msg = (
                f"शिकायत कोड {code} नहीं मिला"
                if lang == "hi-IN"
                else f"Complaint code {code} was not found"
            )
        else:
            det = matched_ev.detail or {}
            comp_row = None
            comp_id = det.get("complaint_id")
            if comp_id:
                comp_row = db.get(Complaint, int(comp_id))
            elif det.get("application_id"):
                comp_row = db.scalar(
                    select(Complaint)
                    .where(Complaint.application_id == int(det["application_id"]))
                    .order_by(Complaint.id.desc())
                    .limit(1)
                )
            supa_comp = supabase_sync.fetch_latest_complaint_reply(worker.phone) if comp_row is None else None
            status_txt = (
                comp_row.status
                if comp_row is not None
                else str((supa_comp or {}).get("status") or det.get("status") or "open")
            )
            emp_reply = (
                comp_row.employer_reply
                if comp_row and comp_row.employer_reply
                else (supa_comp.get("employer_reply") if supa_comp else None)
            )
            if emp_reply:
                msg = (
                    f"शिकायत कोड {code} की स्थिति {status_txt} है। जवाब: {emp_reply}"
                    if lang == "hi-IN"
                    else f"Complaint {code} status is {status_txt}. Reply: {emp_reply}"
                )
            else:
                msg = (
                    f"शिकायत कोड {code} ({det.get('outcome', 'other')}) अभी {status_txt} है, नियोक्ता के जवाब की प्रतीक्षा है"
                    if lang == "hi-IN"
                    else f"Complaint {code} ({det.get('outcome', 'other')}) is currently {status_txt}, awaiting employer reply"
                )
        call.step = "menu_complaint_result"
        db.flush()
        return make_step(call, "menu_complaint_result", value=msg)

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
        return make_step(call, value=worker_name)

    if step == "delete_confirm_2":
        if d == "1":
            db.add(ConsentLog(worker_id=worker.id, purpose="delete_data", channel="call"))
            worker.name = None
            worker.address_text = None
            worker.pincode = None
            worker.safety_word = None
            worker.categories = []
            worker.max_km = 10
            worker.min_daily_wage = 0
            worker.is_adult = False
            worker.iti_verified = False
            worker.status = "deleted"
            for prev_call in db.scalars(select(Call).where(Call.phone == worker.phone)).all():
                prev_ctx = dict(prev_call.context or {})
                prev_call.context = {"lang": prev_ctx.get("lang", lang)}
            for msg_row in db.scalars(select(Message).where(Message.phone == worker.phone)).all():
                msg_row.body = "[deleted by user]"
            for ev_row in db.scalars(select(AgentEvent).where(AgentEvent.worker_id == worker.id)).all():
                if isinstance(ev_row.detail, dict) and "phone" in ev_row.detail:
                    cleaned = dict(ev_row.detail)
                    cleaned.pop("phone", None)
                    ev_row.detail = cleaned
            supabase_sync.push_worker(worker)
            log_event(db, "consent", "worker_deleted_data", {"worker_id": worker.id}, worker_id=worker.id)
            return _end_call(call, "deleted_done")
        call.step = "menu"
        db.flush()
        return make_step(call, value=worker_name)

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
        try:
            complaints.record_outcome(db, app_id_int, kind, outcome, "Reported on follow-up call")
        except ApiError:
            log_event(
                db,
                "followup",
                "followup_outcome_unhired",
                {"application_id": app_id_int, "kind": kind, "outcome": outcome},
            )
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


def _handle_job_reminder_input(db: Session, call: Call, ctx: dict, lang: str, d: str) -> dict:
    worker = db.scalar(select(Worker).where(Worker.phone == call.phone, Worker.status != "deleted"))
    if worker is None:
        return _end_call(call, "ended_polite")
    if call.step == "job_reminder_no":
        if d == "1":
            call.purpose = "menu"
            call.step = "menu"
            ctx["worker_name"] = worker.name or ""
            call.context = ctx
            db.flush()
            return make_step(call, "menu", value=worker.name or ("दोस्त" if lang == "hi-IN" else "Friend"))
        return _end_call(call, "ended_polite")
    jcode = str(ctx.get("job_code") or "")
    jid = int(ctx.get("job_id") or 0)
    if d == "1" and jcode:
        applied_ids, applied_codes = _applied_job_keys(db, worker.id)
        if (jid and jid in applied_ids) or (jcode in applied_codes):
            return _end_call(call, "menu_already_applied")
        job = db.get(Job, jid) if jid else db.scalar(select(Job).where(Job.job_code == jcode))
        if job is not None:
            if job.status != "published" or (job.openings or 0) <= 0:
                return _end_call(call, "menu_job_full")
            conflict = matching.hired_conflict(db, worker, job)
            if conflict is not None:
                return _end_call(call, "menu_already_hired", value=f"{conflict['job_code']} ({conflict['title']})")
            emp = db.get(Employer, job.employer_id)
            _ensure_alert_before_apply(db, worker, job)
            applications.apply(db, worker.id, job.id, "call")
            db.flush()
            supabase_sync.push_application(worker, job.job_code, "call")
            bname = emp.business_name if emp else "Employer"
            _send_applied_sms_if_missing(
                db,
                worker,
                job.id,
                job.job_code,
                bname,
                lang,
                job_params=_applied_job_params(job, bname, matching.place_name(db, job)),
            )
            return _end_call(call, "menu_applied_end")
        supa_job = supabase_sync.find_job_by_code(jcode)
        if supa_job is None or supa_job.get("status") != "published" or int(supa_job.get("openings") or 0) <= 0:
            return _end_call(call, "menu_job_full")
        conflict = matching.hired_conflict(db, worker, supa_job)
        if conflict is not None:
            return _end_call(call, "menu_already_hired", value=f"{conflict['job_code']} ({conflict['title']})")
        supabase_sync.decrement_job_openings(jcode)
        supabase_sync.push_application(worker, jcode, "call")
        log_event(db, "consent", "call_apply_supabase", {"job_code": jcode}, worker_id=worker.id)
        bname = supabase_sync.get_employer_name(supa_job.get("employer_id"))
        sms.send_sms(
            db,
            worker.phone,
            "applied",
            lang,
            {"job_code": jcode, **_applied_job_params(supa_job, bname, worker.address_text or "")},
        )
        return _end_call(call, "menu_applied_end")
    if d == "2":
        job = db.get(Job, jid) if jid else (db.scalar(select(Job).where(Job.job_code == jcode)) if jcode else None)
        if job is not None:
            applications.decline(db, worker.id, job.id)
        log_event(db, "consent", "reminder_declined", {"job_code": jcode}, job_id=job.id if job else None, worker_id=worker.id)
        return _end_call(call, "job_reminder_declined")
    return make_step(call, value=str(ctx.get("reminder_prompt", "")))


def trigger_job_reminders(db: Session, delay_seconds: int = 3600, phone: str | None = None) -> int:
    """Place a reminder call for unanswered `job_alert` SMS messages older than `delay_seconds`."""
    import re
    from datetime import timedelta

    cutoff = datetime.now(timezone.utc) - timedelta(seconds=max(0, delay_seconds))
    q = (
        select(Message)
        .where(
            Message.direction == "out",
            Message.template == "job_alert",
            Message.created_at <= cutoff,
        )
        .order_by(Message.created_at.desc(), Message.id.desc())
    )
    if phone:
        q = q.where(Message.phone == phone)
    alerts = db.scalars(q.limit(20)).all()
    triggered = 0
    seen_phones: set[str] = set()
    for msg in alerts:
        if msg.phone in seen_phones:
            continue
        worker = db.scalar(select(Worker).where(Worker.phone == msg.phone, Worker.status == "active"))
        if worker is None:
            continue
        # Skip if worker already has a ringing reminder call
        existing_ring = db.scalar(
            select(Call).where(Call.phone == worker.phone, Call.step == "job_reminder", Call.status == "ringing")
        )
        if existing_ring is not None:
            continue
        alert_job = db.get(Job, msg.job_id) if msg.job_id else None
        m = re.search(r"(\d{4,6})-01", msg.body or "") or re.search(r"\b(\d{4,6})\b", msg.body or "")
        code = alert_job.job_code if alert_job is not None else (m.group(1) if m else "")
        if not code:
            continue
        # Skip only if the worker answered THIS job (A, 2026-12-19). Before, any SMS the worker sent after the
        # alert (a reply to a scam SMS, a scheme SMS, anything) silently cancelled the job's reminder call.
        if alert_job is not None:
            ja = db.scalar(select(JobAlert).where(JobAlert.job_id == alert_job.id, JobAlert.worker_id == worker.id))
            if ja is not None and ja.response is not None:          # declined (2) or otherwise answered
                continue
        answered = db.scalar(
            select(Message.id).where(
                Message.phone == worker.phone,
                Message.direction == "in",
                Message.created_at >= msg.created_at,
                Message.body.contains(code),                       # e.g. "2727-01" / "2727-02" / "1 2727"
            ).limit(1)
        )
        if answered is not None:
            continue
        applied_ids, applied_codes = _applied_job_keys(db, worker.id)
        if (msg.job_id and msg.job_id in applied_ids) or (code in applied_codes):
            continue
        title = "Helper"
        wage = 500
        if msg.job_id:
            j = db.get(Job, msg.job_id)
            if j is not None:
                title, wage = j.title, j.daily_wage
            sb = None
        else:
            sb = supabase_sync.find_job_by_code(code)
            if sb:
                title = str(sb.get("title") or "Helper")
                wage = int(sb.get("daily_wage") or 500)
        if matching.hired_conflict(db, worker, alert_job or sb) is not None:
            continue
        lang = worker.language or "hi-IN"
        name = worker.name or ("दोस्त" if lang == "hi-IN" else "Friend")
        if alert_job is not None:
            emp = db.get(Employer, alert_job.employer_id)
            place = matching.place_name(db, alert_job)
            pay_part = matching.pay_words(alert_job, lang)
            trust = matching.trust_words(emp.trust_score, lang) if emp else ""
            hours = f"{float(alert_job.hours_per_day):g}"
            prompt = (
                f"नमस्ते {name} जी। काम लाइन कभी पैसे या OTP नहीं मांगती, और सिर्फ़ 1800 1800 से ही कॉल करती है। आपको काम कोड {code} से एक काम मिला है: {title}, {place}। "
                f"{pay_part}, रोज़ {hours} घंटे, हफ़्ते में {alert_job.days_per_week} दिन। {trust}। "
                "अगर आप यह काम लेना चाहते हैं तो 1 दबाएँ। अगर नहीं चाहते तो 2 दबाएँ।"
                if lang == "hi-IN"
                else f"Namaste {name}. Kaam Line never asks for money or an OTP, and only calls from 1800 1800. Kaam Line has a job for you, code {code}: {title}, {place}. "
                f"{pay_part}, {hours} hours a day, {alert_job.days_per_week} days a week. {trust}. "
                "If you want this job, press 1. If not, press 2."
            )
        else:
            prompt = (
                f"नमस्ते {name} जी। आपको काम कोड {code} से एक काम मिला है: {title}, {wage} रुपये रोज़। "
                "अगर आप यह काम लेना चाहते हैं तो 1 दबाएँ। अगर नहीं चाहते तो 2 दबाएँ।"
                if lang == "hi-IN"
                else f"Namaste {name}. Kaam Line has a job for you, code {code}: {title}, Rs {wage} a day. "
                "If you want this job, press 1. If not, press 2."
            )
        db.add(
            Call(
                phone=worker.phone,
                direction="out",
                purpose="followup",
                status="ringing",
                step="job_reminder",
                context={
                    "lang": lang,
                    "job_code": code,
                    "job_id": msg.job_id or 0,
                    "reminder_prompt": prompt,
                },
            )
        )
        seen_phones.add(worker.phone)
        triggered += 1
    db.flush()
    return triggered
