"""Bounded multilingual response drafts; this module never sends messages."""

from __future__ import annotations

from dataclasses import dataclass

from backend.app.config.brands import get_brand_config
from backend.app.workflow.intent import Intent, IntentResult


@dataclass(frozen=True)
class ReplyDraft:
    text: str | None
    requires_confirmation: bool
    outbound_suppressed: bool


_POLITE_CLOSE = {
    "en": "I’m sorry this has been frustrating. I’ll end this chat now. Please contact support again if you need help.",
    "hi": "आपको परेशानी हुई, इसके लिए खेद है। मैं अभी यह बातचीत समाप्त कर रहा हूँ। मदद चाहिए तो सहायता टीम से संपर्क करें।",
    "hinglish": "Sorry, aapko frustration hua. Main abhi ye chat yahin end kar raha hoon. Zaroorat ho to support se contact kar sakte hain.",
    "ta": "இந்த அனுபவம் உங்களுக்கு சிரமமாக இருந்ததற்கு மன்னிக்கவும். இந்த உரையாடலை இப்போது முடிக்கிறேன். உதவி தேவைப்பட்டால் ஆதரவு குழுவைத் தொடர்புகொள்ளுங்கள்.",
}


def polite_close_reply(language: str) -> str:
    return _POLITE_CLOSE.get(language, _POLITE_CLOSE["en"])


_TEMPLATES = {
    "en": {
        Intent.UNKNOWN: "I can help with your delivery. Would you like to reschedule, correct the address, or change the payment method?",
        Intent.REFUSAL: "I understand. Please confirm whether you want us to return this shipment to the seller.",
        Intent.ADDRESS_CORRECTION: "Please share the house or flat number, landmark, city, and pincode so we can check serviceability.",
        Intent.RESCHEDULE: "Please confirm a delivery date within the next three days and choose morning, afternoon, or evening. Sundays are unavailable.",
        Intent.PREPAID: "Would you like to switch this cash-on-delivery shipment to prepaid? We can share the TMS payment link after you confirm.",
        Intent.HUMAN: "I’ll ask an operations team member to help with this delivery.",
    },
    "hi": {
        Intent.UNKNOWN: "मैं आपकी डिलीवरी में मदद कर सकता हूँ। क्या आप समय बदलना, पता सुधारना या भुगतान का तरीका बदलना चाहते हैं?",
        Intent.REFUSAL: "समझ गया। कृपया पुष्टि करें कि आप इस पार्सल को विक्रेता के पास वापस भेजना चाहते हैं।",
        Intent.ADDRESS_CORRECTION: "कृपया मकान नंबर, नज़दीकी पहचान, शहर और पिनकोड भेजें ताकि सेवा उपलब्धता जाँची जा सके।",
        Intent.RESCHEDULE: "कृपया अगले तीन दिनों में डिलीवरी की तारीख और सुबह, दोपहर या शाम का समय चुनकर पुष्टि करें। रविवार उपलब्ध नहीं है।",
        Intent.PREPAID: "क्या आप कैश ऑन डिलीवरी को प्रीपेड में बदलना चाहते हैं? पुष्टि के बाद TMS भुगतान लिंक साझा किया जाएगा।",
        Intent.HUMAN: "मैं आपकी मदद के लिए ऑपरेशन्स टीम के सदस्य से संपर्क करवाता हूँ।",
    },
    "hinglish": {
        Intent.UNKNOWN: "Delivery mein help kar sakte hain. Kya aap slot reschedule, address correct, ya payment mode change karna chahenge?",
        Intent.REFUSAL: "Samajh gaye. Confirm karein: kya aap shipment seller ko return karna chahte hain?",
        Intent.ADDRESS_CORRECTION: "Serviceability check ke liye house number, landmark, city aur pincode bhej dein.",
        Intent.RESCHEDULE: "Agale teen din mein date aur morning, afternoon ya evening slot choose karke confirm karein. Sunday available nahi hai.",
        Intent.PREPAID: "Kya aap COD ko prepaid mein badalna chahenge? Aapki confirmation ke baad TMS payment link share hoga.",
        Intent.HUMAN: "Main operations team ke member se aapki help karwata hoon.",
    },
    "ta": {
        Intent.UNKNOWN: "உங்கள் டெலிவரிக்கு உதவுகிறோம். நேரத்தை மாற்றவா, முகவரியைத் திருத்தவா, அல்லது கட்டண முறையை மாற்றவா?",
        Intent.REFUSAL: "புரிகிறது. இந்தப் பொருளை விற்பனையாளரிடம் திருப்பி அனுப்ப விரும்புகிறீர்களா என்பதை உறுதிப்படுத்தவும்.",
        Intent.ADDRESS_CORRECTION: "சேவை கிடைப்பதைச் சரிபார்க்க வீட்டு எண், அடையாளம், நகரம், அஞ்சல் குறியீடு ஆகியவற்றை அனுப்பவும்.",
        Intent.RESCHEDULE: "அடுத்த மூன்று நாட்களுக்குள் தேதியையும் காலை, பிற்பகல் அல்லது மாலை நேரத்தையும் உறுதிப்படுத்தவும். ஞாயிற்றுக்கிழமை கிடையாது.",
        Intent.PREPAID: "COD-ஐ முன்பணம் செலுத்தும் முறைக்கு மாற்ற விரும்புகிறீர்களா? உறுதிப்படுத்தியதும் TMS கட்டண இணைப்பு பகிரப்படும்.",
        Intent.HUMAN: "உதவிக்காக எங்கள் செயல்பாட்டுக் குழுவினரை தொடர்பு கொள்ளச் செய்கிறேன்.",
    },
}


def draft_reply(result: IntentResult, brand: str | None = None) -> ReplyDraft:
    if result.intent is Intent.STOP:
        return ReplyDraft(None, False, True)
    language = result.language if result.language in _TEMPLATES else "en"
    intent = Intent.HUMAN if result.frustrated else result.intent
    if intent is Intent.CUSTOMER_UNAVAILABLE:
        intent = Intent.RESCHEDULE
    config = get_brand_config(brand)
    template = _TEMPLATES[language].get(intent, _TEMPLATES[language][Intent.UNKNOWN])
    if config.display_name != "Delivery Support":
        template = f"{config.display_name}: {template}"
    if config.support_contact:
        template = f"{template} Support: {config.support_contact}"
    if config.policy_overrides:
        policies = " ".join(str(value) for value in config.policy_overrides.values())
        if policies:
            template = f"{template} {policies}"
    requires_confirmation = result.intent in {
        Intent.REFUSAL,
        Intent.ADDRESS_CORRECTION,
        Intent.RESCHEDULE,
        Intent.CUSTOMER_UNAVAILABLE,
        Intent.PREPAID,
    }
    return ReplyDraft(template, requires_confirmation, False)
