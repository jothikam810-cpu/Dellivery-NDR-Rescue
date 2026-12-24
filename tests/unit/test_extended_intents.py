
import pytest
from backend.app.workflow.intent import Intent, classify_intent

@pytest.mark.parametrize("message,expected", [
    ("I never placed this order", Intent.REFUSAL),
    ("Not my order", Intent.REFUSAL),
    ("Order nahi kiya", Intent.REFUSAL),
    ("मैंने ऑर्डर नहीं किया", Intent.REFUSAL),
    ("நான் ஆர்டர் செய்யவில்லை", Intent.REFUSAL),
    ("Incorrect address", Intent.ADDRESS_CORRECTION),
    ("Galat address", Intent.ADDRESS_CORRECTION),
    ("गलत पता", Intent.ADDRESS_CORRECTION),
    ("தவறான முகவரி", Intent.ADDRESS_CORRECTION),
    ("Not at home", Intent.RESCHEDULE),
    ("Ghar par nahi", Intent.RESCHEDULE),
    ("घर पर नहीं", Intent.RESCHEDULE),
    ("வீட்டில் இல்லை", Intent.RESCHEDULE),
    ("No cash", Intent.PREPAID),
    ("Cash nahi hai", Intent.PREPAID),
    ("नकद नहीं है", Intent.PREPAID),
    ("பணம் இல்லை", Intent.PREPAID),
    ("Speak to someone", Intent.HUMAN),
    ("Message mat karo", Intent.STOP),
    ("संदेश मत भेजो", Intent.STOP),
    ("செய்தி அனுப்ப வேண்டாம்", Intent.STOP),
    ("STOP and deliver tomorrow", Intent.STOP),
    ("Unstoppable service", Intent.UNKNOWN),
    ("Yesterday was wonderful", Intent.UNKNOWN),
    ("The calendar is open", Intent.UNKNOWN),
    ("An agentless system", Intent.UNKNOWN),
])
def test_extended_customer_intents(message, expected):
    assert classify_intent(message).intent is expected
