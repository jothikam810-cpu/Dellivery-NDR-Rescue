import re


PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)")
EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
ADDRESS_LABEL = re.compile(
    r"(?i)\b(?:address|addr|house|flat|apartment|pincode|pin code|landmark)\b\s*[:=-]?\s*[^,\n;]{3,80}"
)
RAW_ADDRESS = re.compile(
    r"(?i)(?<![A-Za-z0-9])(?:house\s*)?[A-Za-z]?\d+[A-Za-z]?(?:[/\-]\d+[A-Za-z]?)?,\s*[^;\n]{8,160}"
)
PIN_ADDRESS = re.compile(r"(?i)[^\n;]{8,160}[1-9]\d{5}(?!\d)[^\n;]{0,40}")
PINCODE = re.compile(r"(?<!\d)[1-9]\d{5}(?!\d)")


def mask_pii(text: object) -> str:
    value = "" if text is None else str(text)
    value = PHONE.sub("[PHONE_MASKED]", value)
    value = EMAIL.sub("[EMAIL_MASKED]", value)
    value = ADDRESS_LABEL.sub("[ADDRESS_MASKED]", value)
    value = RAW_ADDRESS.sub("[ADDRESS_MASKED]", value)
    value = PIN_ADDRESS.sub("[ADDRESS_MASKED]", value)
    value = PINCODE.sub("[PIN_MASKED]", value)
    return value


def mask_context(context: object) -> object:
    if isinstance(context, list):
        masked = []
        for item in context:
            if isinstance(item, dict):
                masked.append({key: mask_pii(value) for key, value in item.items()})
            else:
                masked.append(mask_pii(item))
        return masked
    if isinstance(context, dict):
        return {key: mask_pii(value) for key, value in context.items()}
    return mask_pii(context)
