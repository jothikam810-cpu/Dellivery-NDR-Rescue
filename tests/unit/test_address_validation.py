import pytest
from pydantic import ValidationError
from backend.app.integrations.tms.schemas import AddressRequest
@pytest.mark.parametrize(
    "pincode",
    ["560001", "600001", "110001", "400001"],
)
def test_valid_indian_pincode_format(pincode):
    request = AddressRequest(
        line1="Flat 12, Example Street",
        landmark="Near park",
        city="Example City",
        pincode=pincode,
    )
    assert request.pincode == pincode
@pytest.mark.parametrize(
    "pincode",
    [
        "",
        "abc",
        "12345",
        "1234567",
        "000000",
        "012345",
        "56A001",
        "560 001",
        "560001.0",
        "-560001",
    ],
)
def test_invalid_indian_pincode_format(pincode):
    with pytest.raises(ValidationError):
        AddressRequest(
            line1="Flat 12, Example Street",
            landmark="Near park",
            city="Example City",
            pincode=pincode,
        )
