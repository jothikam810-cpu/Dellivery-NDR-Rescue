import pytest
from backend.app.workflow.intent import Action, Intent, classify_intent, decide_action
from backend.app.workflow.replies import draft_reply

@pytest.mark.parametrize("message,action", [
    ("customer not reachable", Action.SCHEDULE_REATTEMPT),
    ("வாடிக்கையாளர் கிடைக்கவில்லை", Action.SCHEDULE_REATTEMPT),
    ("incorrect address", Action.CORRECT_ADDRESS),
    ("deliver tomorrow", Action.SCHEDULE_REATTEMPT),
    ("I refuse the parcel", Action.RTO),
    ("I never ordered this", Action.RTO),
    ("cannot pay cash", Action.CONVERT_PREPAID),
    ("you idiot, deliver tomorrow", Action.CLOSE_POLITELY),
    ("STOP, you idiot", Action.OPT_OUT),
])
def test_mandatory_actions(message, action):
    assert decide_action(classify_intent(message)).action == action

@pytest.mark.parametrize("message", ["customer not reachable", "வாடிக்கையாளர் கிடைக்கவில்லை"])
def test_unavailable_reply(message):
    reply = draft_reply(classify_intent(message))
    assert reply.requires_confirmation
    assert reply.text


def test_frustration_without_abuse_escalates():
    assert decide_action(classify_intent("I am angry, deliver tomorrow")).action == Action.ESCALATE

def test_opted_out_abuse_suppressed():
    assert decide_action(classify_intent("you idiot"), opted_out=True).action == Action.NO_ACTION
