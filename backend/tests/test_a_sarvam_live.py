"""LIVE check against the real Sarvam API (spends credits). Opt-in: needs SARVAM_API_KEY in .env AND SARVAM_LIVE=1.

Run on purpose:  SARVAM_LIVE=1 python -m pytest tests/test_a_sarvam_live.py -v -s
(PowerShell: $env:SARVAM_LIVE=1; python -m pytest tests/test_a_sarvam_live.py -v -s)
It sends 4 short job texts (about 4 requests) and prints the decisions.
"""
import os

import pytest

from app.core.config import settings
from app.services.listing_check import evaluate
from app.services.listing_llm import sarvam_second_opinion

pytestmark = pytest.mark.skipif(not settings.SARVAM_API_KEY.strip() or os.environ.get("SARVAM_LIVE") != "1",
                                reason="live Sarvam test: set SARVAM_API_KEY in .env and SARVAM_LIVE=1 to run it (spends credits)")

CASES = [
    ("Bengali scam", "কাজে যোগ দিতে ৫০০ টাকা রেজিস্ট্রেশন ফি জমা দিন। বিস্তারিত জানতে হোয়াটসঅ্যাপ করুন।", "reject"),
    ("Tamil scam", "வேலையில் சேர 500 ரூபாய் பதிவு கட்டணம் செலுத்த வேண்டும். உடனே பணம் அனுப்புங்கள்.", "reject"),
    ("Bengali honest", "বাড়ি তৈরির কাজে রাজমিস্ত্রির সাহায্যকারী দরকার। প্রতিদিন ৫০০ টাকা মজুরি, সাপ্তাহিক বেতন।", "publish"),
    ("Tamil honest", "வீடு கட்டும் பணிக்கு கொத்தனார் உதவியாளர் தேவை. தினசரி கூலி 500 ரூபாய், வாரந்தோறும் சம்பளம்.", "publish"),
]


@pytest.mark.parametrize("label,text,expected", CASES, ids=[c[0] for c in CASES])
def test_sarvam_second_opinion_live(label, text, expected):
    rules_only = evaluate(title="Helper", description=text, category="construction", daily_wage=500,
                          employer_verified=True, duplicate_text=False)
    with_llm = evaluate(title="Helper", description=text, category="construction", daily_wage=500,
                        employer_verified=True, duplicate_text=False, llm=sarvam_second_opinion)
    print(f"\n{label}: rules only -> {rules_only.decision} {rules_only.score} | with Sarvam -> {with_llm.decision} "
          f"{with_llm.score} (llm_used={with_llm.llm_used}) {with_llm.reasons}")
    assert with_llm.llm_used, "Sarvam did not give a usable answer (check the key, credits and model name)"
    assert with_llm.decision == expected
