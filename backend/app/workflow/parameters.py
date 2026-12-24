"""Deterministic customer parameter collection; never invent address fields."""
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from backend.app.integrations.tms.schemas import ReattemptRequest, AddressRequest, RtoRequest

PARAMETER_ACTIONS = {"schedule_reattempt", "correct_address", "rto"}

def collect(action, text, previous=None):
    data = dict(previous or {})
    lower = text.casefold()
    if action == "schedule_reattempt":
        today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
        match = re.search(r"\b\d{4}-\d{2}-\d{2}\b", text)
        if match: data["date"] = match.group()
        elif any(x in lower for x in ("day after tomorrow", "परसों", "நாளை மறுநாள்")): data["date"] = str(today + timedelta(days=2))
        elif any(x in lower for x in ("tomorrow", "कल", "நாளை")) or re.search(r"\bkal\b", lower): data["date"] = str(today + timedelta(days=1))
        elif any(x in lower for x in ("today", "आज", "இன்று")): data["date"] = str(today)
        for slot, words in {"morning":("morning","सुबह","காலை","subah"),"afternoon":("afternoon","दोपहर","மதியம்","dopahar"),"evening":("evening","शाम","மாலை","shaam")}.items():
            if any(x in lower for x in words): data["slot"] = slot
        data["note"] = "Customer confirmed reattempt"
    elif action == "correct_address":
        for match in re.finditer(r"(?:^|[;\n])\s*(line1|landmark|city|pincode)\s*[:=]\s*([^;\n]+)", text, re.I):
            data[match.group(1).lower()] = match.group(2).strip()
        if re.fullmatch(r"[0-9]+", text.strip()): data["pincode"] = text.strip()
    elif action == "rto":
        data.setdefault("reason", "Customer requested return or disputed order")
    return data

def validate(action, data):
    model = {"schedule_reattempt": ReattemptRequest, "correct_address": AddressRequest, "rto": RtoRequest}.get(action)
    if model: return model.model_validate(data).model_dump(mode="json")
    if data: raise ValueError("Unexpected parameters")
    return {}

def prompt(action, data, language):
    try:
        clean = validate(action, data)
    except ValueError:
        if action == "schedule_reattempt":
            return {"hi":"कृपया सही तारीख (YYYY-MM-DD) और समय (सुबह/दोपहर/शाम) बताएं। रविवार नहीं।", "ta":"தேதி (YYYY-MM-DD), காலை/மதியம்/மாலை தெரிவிக்கவும். ஞாயிறு இல்லை.", "hinglish":"Valid date (YYYY-MM-DD) aur morning/afternoon/evening batayein. Sunday nahi."}.get(language,"Please provide a valid date (YYYY-MM-DD, today through three days ahead, excluding Sunday) and morning, afternoon or evening.")
        return "Please provide line1: house/street; landmark: nearby place; city: city; pincode: valid six-digit PIN."
    summary = "; ".join(f"{k}: {v}" for k,v in clean.items())
    prefix = {"hi":"कृपया पुष्टि करें: ","ta":"உறுதிப்படுத்தவும்: ","hinglish":"Please confirm karein: "}.get(language,"Please confirm: ")
    return prefix + summary
