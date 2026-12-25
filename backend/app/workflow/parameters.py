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
        # Extract only explicit address evidence; never guess a missing city.
        aliases = {"line1": "line1", "address": "line1", "house": "line1", "पता": "line1", "முகவரி": "line1", "landmark": "landmark", "near": "landmark", "लैंडमार्क": "landmark", "அடையாளம்": "landmark", "city": "city", "शहर": "city", "நகரம்": "city", "pincode": "pincode", "pin": "pincode", "पिनकोड": "pincode", "அஞ்சல் குறியீடு": "pincode"}
        pattern = "|".join(re.escape(k) for k in sorted(aliases, key=len, reverse=True))
        for match in re.finditer(r"(?:^|[;,\n])\s*(" + pattern + r")\s*[:=]\s*([^;,\n]+)", text, re.I):
            data[aliases[match.group(1).casefold()]] = match.group(2).strip()
        # A conservative comma-delimited natural address: house, landmark, city PIN.
        parts = [part.strip() for part in text.split(",")]
        if len(parts) >= 3:
            tail = re.fullmatch(r"([^:;\d]+?)\s+([1-9][0-9]{5})", parts[-1])
            landmark = re.fullmatch(r"(?:near|opposite|beside|पास|அருகில்)\s+(.+)", parts[-2], re.I)
            house = re.sub(r"^(?:my new address is|new address is|address is|new address:)\s*", "", ", ".join(parts[:-2]), flags=re.I)
            if tail and landmark and re.search(r"[0-9]", house) and ":" not in house:
                data.update(line1=house, landmark=landmark.group(1), city=tail.group(1).strip(), pincode=tail.group(2))
        pin = re.fullmatch(r"(?:pincode|pin|पिनकोड|அஞ்சல் குறியீடு)\s*(?:is|है|[:=])?\s*([0-9]+)", text.strip(), re.I)
        if pin: data["pincode"] = pin.group(1)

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
        if action == "correct_address":
            missing = [key for key in ("line1", "landmark", "city") if not str(data.get(key, "")).strip()]
            if not re.fullmatch(r"[1-9][0-9]{5}", str(data.get("pincode", ""))): missing.append("pincode")
            line1 = str(data.get("line1", "")).strip()
            house_indicator = re.compile(
                r"\b(?:flat|apt|apartment|house|home|door|plot)\b"
                r"|(?:^|\s)[#]?\d+[a-z]?(?:[/\-]\d+[a-z]?)?(?:\s|,|$)"
                r"|(?:^|\s)[A-Za-z][/-]\d+(?:[/\-][A-Za-z0-9]+)?(?:\s|,|$)"
                r"|(?:मकान|घर|फ्लैट|नम्बर|नंबर)\s*(?:नं\.?|नं|#)?\s*\d+"
                r"|(?:வீடு|பிளாட்|எண்)\s*(?:எண்)?\s*\d+", re.I
            )
            if line1 and not house_indicator.search(line1):
                missing.append("house/flat number")
            fields = ", ".join(missing) or "line1, landmark, city, pincode"
            prefix = {"hi": "कृपया सही जानकारी दें: ", "ta": "சரியான விவரங்களை வழங்கவும்: ", "hinglish": "Sahi details batayein: "}.get(language, "Please provide or correct: ")
            return prefix + fields + " (field: value; PIN: 6 digits)."
        return "Please provide the required action details."
    summary = "; ".join(f"{k}: {v}" for k,v in clean.items())
    prefix = {"hi":"कृपया पुष्टि करें: ","ta":"உறுதிப்படுத்தவும்: ","hinglish":"Please confirm karein: "}.get(language,"Please confirm: ")
    return prefix + summary
