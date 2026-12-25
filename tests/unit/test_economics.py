import pytest

from backend.app.economics import estimated_cost_per_rescue


def test_estimated_cost_per_rescue_net_formula():
    result = estimated_cost_per_rescue(
        rescued_count=10,
        messaging_cost=50,
        agent_cost=100,
        reattempt_cost=25,
        rto_cost_saved=300,
    )
    assert result == pytest.approx(-12.5)


def test_estimated_cost_per_rescue_positive_net():
    result = estimated_cost_per_rescue(
        rescued_count=4,
        messaging_cost=20,
        agent_cost=40,
        reattempt_cost=10,
    )
    assert result == pytest.approx(17.5)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"rescued_count": 0},
        {"rescued_count": -1},
        {"rescued_count": 2, "messaging_cost": -1},
        {"rescued_count": 2, "agent_cost": float("inf")},
    ],
)
def test_estimated_cost_per_rescue_rejects_invalid_inputs(kwargs):
    with pytest.raises(ValueError):
        estimated_cost_per_rescue(**kwargs)
