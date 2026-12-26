"""Deterministic customer parameter collection; never invent address fields."""
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from backend.app.integrations.tms.schemas import ReattemptRequest, AddressRequest, RtoRequest
PARAMETER_ACTIONS = {"schedule_reattempt", "correct_address", "rto"}
def _valid_ist_dates():
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    return [
        today + timedelta(days=offset)
        for offset in range(4)
        if (today + timedelta(days=offset)).weekday() != 6
    ]
def collect(action, text, previous=None):
    data = dict(previous or {})
    lower = text.casefold()
    if action == "schedule_reattempt":
        today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
        match = re.search(r"\b\d{4}-\d{2}-\d{2}\b", text)
        if match:
            data["date"] = match.group()
        elif any(x in lower for x in ("day after tomorrow", "परसों", "நாளை மறுநாள்")):
            data["date"] = str(today + timedelta(days=2))
        elif any(x in lower for x in ("tomorrow", "कल", "நாளை")) or re.search(r"\bkal\b", lower):
            data["date"] = str(today + timedelta(days=1))
        elif any(x in lower for x in ("today", "आज", "இன்று")):
            data["date"] = str(today)
        for slot, words in {
            "morning": ("morning", "सुबह", "காலை", "subah"),
            "afternoon": ("afternoon", "दोपहर", "மதியம்", "dopahar"),
            "evening": ("evening", "शाम", "மாலை", "shaam"),
        }.items():
            if any(x in lower for x in words):
                data["slot"] = slot
        data["note"] = "Customer confirmed reattempt"
    elif action == "correct_address":
        # Extract only explicit address evidence; never guess a missing city.
        aliases = {
            "line1": "line1", "address": "line1", "house": "line1", "पता": "line1", "முகவரி": "line1",
            "landmark": "landmark", "near": "landmark", "लैंडमार्क": "landmark", "அடையாளம்": "landmark",
            "city": "city", "शहर": "city", "நகரம்": "city",
            "pincode": "pincode", "pin": "pincode", "पिनकोड": "pincode", "அஞ்சல் குறியீடு": "pincode",
        }
        pattern = "|".join(re.escape(k) for k in sorted(aliases, key=len, reverse=True))
        comma_alias_re = re.compile(r",\s*(?:" + pattern + r")\s*[:=]", re.I)
        explicit_keys = set()
        for match in re.finditer(r"(?:^|[;\n])\s*(line1|landmark|city|pincode)\s*[:=]\s*([^;\n]+)", text, re.I):
            val = match.group(2).strip()
            if not comma_alias_re.search(val):
                key = match.group(1).lower()
                data[key] = val
                explicit_keys.add(key)
        if re.fullmatch(r"[0-9]+", text.strip()):
            data["pincode"] = text.strip()
        for match in re.finditer(r"(?:^|[;,\n])\s*(" + pattern + r")\s*[:=]\s*([^;,\n]+)", text, re.I):
            key = aliases[match.group(1).casefold()]
            if key not in explicit_keys:
                data[key] = match.group(2).strip()
        # A conservative comma-delimited natural address: house, [area,] landmark, city PIN.
        parts = [part.strip() for part in text.split(",")]
        if len(parts) >= 3:
            tail = re.fullmatch(r"([^:;\d]+?)\s+([1-9][0-9]{5})\.?", parts[-1])
            landmark_re = re.compile(r"(?:near|opposite|beside|पास|அருகில்)\s+(.+)", re.I)
            landmark_idx = None
            landmark_match = None
            for idx in range(len(parts) - 2, 0, -1):
                candidate = landmark_re.fullmatch(parts[idx])
                if candidate:
                    landmark_idx = idx
                    landmark_match = candidate
                    break
            if tail and landmark_match is not None:
                house_parts = parts[:landmark_idx] + parts[landmark_idx + 1 : -1]
                house = re.sub(
                    r"^(?:my new address is|new address is|address is|new address:)\s*",
                    "",
                    ", ".join(house_parts),
                    flags=re.I,
                ).strip()
                if house and re.search(r"[0-9]", house) and ":" not in house:
                    data.update(
                        line1=house,
                        landmark=landmark_match.group(1).strip(),
                        city=tail.group(1).strip(),
                        pincode=tail.group(2),
                    )
        pin = re.fullmatch(r"(?:pincode|pin|पिनकोड|அஞ்சல் குறியீடு)\s*(?:is|है|[:=])?\s*([0-9]+)", text.strip(), re.I)
        if pin:
            data["pincode"] = pin.group(1)
    elif action == "rto":
        data.setdefault("reason", "Customer requested return or disputed order")
    return data
def validate(action, data):
    model = {"schedule_reattempt": ReattemptRequest, "correct_address": AddressRequest, "rto": RtoRequest}.get(action)
    if model:
        return model.model_validate(data).model_dump(mode="json")
    if data:
        raise ValueError("Unexpected parameters")
    return {}
def prompt(action, data, language):
    try:
        clean = validate(action, data)
    except ValueError:
        if action == "schedule_reattempt":
            valid_dates = _valid_ist_dates()
            date_options = ", ".join(d.strftime("%Y-%m-%d (%a)") for d in valid_dates)
            example_date = valid_dates[0].isoformat() if valid_dates else ""
            raw_date = str(data.get("date", "")).strip()
            raw_slot = str(data.get("slot", "")).strip()
            issues = []
            date_ok = False
            if not raw_date:
                issues.append({
                    "hi": "तारीख (YYYY-MM-DD) चाहिए",
                    "ta": "தேதி (YYYY-MM-DD) தேவை",
                    "hinglish": "Date (YYYY-MM-DD) chahiye",
                }.get(language, "Date (YYYY-MM-DD) is required"))
            else:
                try:
                    parsed = datetime.strptime(raw_date, "%Y-%m-%d").date()
                except ValueError:
                    issues.append({
                        "hi": f"'{raw_date}' मान्य तारीख नहीं है",
                        "ta": f"'{raw_date}' சரியான தேதி அல்ல",
                        "hinglish": f"'{raw_date}' valid date nahi hai",
                    }.get(language, f"'{raw_date}' is not a valid YYYY-MM-DD date"))
                else:
                    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
                    if parsed.weekday() == 6:
                        issues.append({
                            "hi": f"{raw_date} रविवार है (उपलब्ध नहीं)",
                            "ta": f"{raw_date} ஞாயிற்றுக்கிழமை (கிடையாது)",
                            "hinglish": f"{raw_date} Sunday hai (available nahi)",
                        }.get(language, f"{raw_date} is a Sunday (unavailable)"))
                    elif not today <= parsed <= today + timedelta(days=3):
                        issues.append({
                            "hi": f"{raw_date} अगले 3 दिनों की सीमा से बाहर है",
                            "ta": f"{raw_date} அடுத்த 3 நாட்களுக்கு வெளியே உள்ளது",
                            "hinglish": f"{raw_date} aaj se 3 din ke window ke bahar hai",
                        }.get(language, f"{raw_date} is outside today through three days ahead (IST)"))
                    else:
                        date_ok = True
            slot_ok = raw_slot in {"morning", "afternoon", "evening"}
            if not slot_ok:
                issues.append({
                    "hi": "समय (सुबह/दोपहर/शाम) चाहिए",
                    "ta": "நேரம் (காலை/மதியம்/மாலை) தேவை",
                    "hinglish": "Slot (morning/afternoon/evening) chahiye",
                }.get(language, "Slot (morning, afternoon, or evening) is required"))
            saved = []
            if date_ok:
                saved.append(f"date={raw_date}")
            if slot_ok:
                saved.append(f"slot={raw_slot}")
            reason_text = "; ".join(issues)
            saved_text = f" Saved: {', '.join(saved)}." if saved else ""
            if language == "hi":
                return f"{reason_text}. कृपया सही तारीख (YYYY-MM-DD) और समय (सुबह/दोपहर/शाम) बताएं। रविवार नहीं। उपलब्ध: {date_options}. उदाहरण: {example_date} morning.{saved_text}"
            if language == "ta":
                return f"{reason_text}. தேதி (YYYY-MM-DD), காலை/மதியம்/மாலை தெரிவிக்கவும். ஞாயிறு இல்லை. கிடைக்கும்: {date_options}. உதாரணம்: {example_date} morning.{saved_text}"
            if language == "hinglish":
                return f"{reason_text}. Valid date (YYYY-MM-DD) aur morning/afternoon/evening batayein. Sunday nahi. Available: {date_options}. Example: {example_date} morning.{saved_text}"
            return f"{reason_text}. Please provide a valid date (YYYY-MM-DD, today through three days ahead, excluding Sunday) and morning, afternoon or evening. Available dates: {date_options}. Example: {example_date} morning.{saved_text}"
        if action == "correct_address":
            missing = [key for key in ("line1", "landmark", "city") if not str(data.get(key, "")).strip()]
            if not re.fullmatch(r"[1-9][0-9]{5}", str(data.get("pincode", ""))):
                missing.append("pincode")
            line1 = str(data.get("line1", "")).strip()
            house_indicator = re.compile(
                r"\b(?:flat|apt|apartment|house|home|h\s*[.#]?\s*no|door|plot)\b"
                r"|(?:^|\s)[#]?\d+[a-z]?(?:[/\-]\d+[a-z]?)?(?:\s|,|$)"
                r"|(?:^|\s)[A-Za-z][/-]\d+(?:[/\-][A-Za-z0-9]+)?(?:\s|,|$)"
                r"|(?:\b(?:no|number)\b\s*\.?\s*\d+)"
                r"|(?:मकान|घर|फ्लैट|नम्बर|नंबर)\s*(?:नं\.?|नं|#)?\s*\d+"
                r"|(?:வீடு|பிளாட்|எண்)\s*(?:எண்)?\s*\d+",
                re.I,
            )
            if line1 and not house_indicator.search(line1):
                missing.append("house/flat number")
            fields = ", ".join(missing) or "line1, landmark, city, pincode"
            prefix = {
                "hi": "कृपया सही जानकारी दें: ",
                "ta": "சரியான விவரங்களை வழங்கவும்: ",
                "hinglish": "Sahi details batayein: ",
            }.get(language, "Please provide or correct: ")
            return prefix + fields + " (field: value; PIN: 6 digits). Example: line1: Flat 4B; landmark: Near Metro Gate 2; city: Bengaluru; pincode: 560038."
        return "Please provide the required action details."
    summary = "; ".join(f"{k}: {v}" for k, v in clean.items())
    prefix = {
        "hi": "कृपया पुष्टि करें: ",
        "ta": "உறுதிப்படுத்தவும்: ",
        "hinglish": "Please confirm karein: ",
    }.get(language, "Please confirm: ")
    hint = {
        "hi": " (पुष्टि के लिए 'confirm' या बदलने के लिए 'cancel' लिखें)",
        "ta": " (உறுதிப்படுத்த 'confirm' அல்லது மாற்ற 'cancel' என பதிலளிக்கவும்)",
        "hinglish": " (confirm karne ke liye 'confirm' ya change ke liye 'cancel' likhein)",
    }.get(language, " (reply 'confirm' or 'cancel')")
    return prefix + summary + hint