import pytest
from backend.app.workflow.parameters import collect, validate, prompt

@pytest.mark.parametrize("message", [
    "My new address is Flat 12, MG Road, near the park, Bengaluru 560001",
    "Flat 12, MG Road, near the park, Bengaluru 560001",
])
def test_natural_address(message):
    result = collect("correct_address", message)
    assert validate("correct_address", result) == dict(line1="Flat 12, MG Road", landmark="the park", city="Bengaluru", pincode="560001")

@pytest.mark.parametrize("message", [
    "पता: 12 MG Road; लैंडमार्क: Park; शहर: Pune; पिनकोड: 411001",
    "முகவரி: 12 MG Road; அடையாளம்: Park; நகரம்: Pune; அஞ்சல் குறியீடு: 411001",
    "address: 12 MG Road; landmark: Park; city: Pune; pin: 411001",
])
def test_multilingual_labels(message):
    assert validate("correct_address", collect("correct_address", message))["pincode"] == "411001"

def test_pin_correction_preserves_fields():
    previous = dict(line1="12 Road", landmark="Park", city="Pune", pincode="000000")
    assert "pincode" in prompt("correct_address", previous, "en")
    updated = collect("correct_address", "PIN is 411001", previous)
    assert validate("correct_address", updated) == {**previous, "pincode": "411001"}

def test_no_invented_address():
    result = collect("correct_address", "Please change my address")
    assert result == {}
    with pytest.raises(ValueError): validate("correct_address", result)


def test_missing_house_number_has_clear_follow_up():
    data = {
        "line1": "MG Road",
        "landmark": "Near park",
        "city": "Pune",
        "pincode": "411001",
    }
    reply = prompt("correct_address", data, "en")
    assert "house/flat number" in reply
