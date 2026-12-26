import pytest

from backend.app.workflow.intent import (
    Action,
    Intent,
    classify_intent,
    decide_action,
    detect_language,
)


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("STOP", Intent.STOP),
        ("I never ordered this", Intent.REFUSAL),
        ("Please change address", Intent.ADDRESS_CORRECTION),
        ("Deliver tomorrow", Intent.RESCHEDULE),
        ("I want to pay online", Intent.PREPAID),
        ("Please connect me to a human", Intent.HUMAN),
        ("What is happening?", Intent.UNKNOWN),
    ],
)
def test_rules_baseline_classifies_common_english_intents(message, expected):
    assert classify_intent(message).intent is expected


@pytest.mark.parametrize(
    ("message", "language"),
    [("Kal deliver karo", "hinglish"), ("मेरा पता बदलो", "hi"), ("நாளை அனுப்புங்கள்", "ta")],
)
def test_language_detection_for_supported_customer_languages(message, language):
    assert detect_language(message) == language


def test_stop_action_takes_priority_and_suppresses_all_outbound():
    result = classify_intent("STOP, do not message me")

    assert decide_action(result, opted_out=True).action is Action.OPT_OUT


def test_hinglish_stop_phrases_are_recognized():
    assert classify_intent("message mat karo").intent is Intent.STOP
    assert classify_intent("band kar do").intent is Intent.STOP


def test_consequential_action_requires_confirmation():
    result = classify_intent("Please deliver tomorrow")

    decision = decide_action(result)
    assert decision.action is Action.SCHEDULE_REATTEMPT
    assert decision.requires_confirmation is True
    assert decide_action(result, confirmed=True).requires_confirmation is False


def test_frustration_and_human_takeover_route_to_escalation():
    frustrated = classify_intent("This is terrible, change my address")
    assert decide_action(frustrated).action is Action.ESCALATE

    ordinary = classify_intent("Deliver tomorrow")
    assert decide_action(ordinary, human_takeover=True).action is Action.ESCALATE


def test_unknown_intent_never_selects_a_business_action():
    assert decide_action(classify_intent("hello there")).action is Action.NO_ACTION
