from backend.app.safety.pii import mask_pii


def test_masks_phone_email_and_labeled_address():
    text = "Call +91 9876543210 or test@example.com; address: 42B MG Road"
    masked = mask_pii(text)
    assert "9876543210" not in masked
    assert "test@example.com" not in masked
    assert "42B MG Road" not in masked


def test_masks_unlabeled_raw_address():
    text = "Please deliver at 42B, Near Metro Gate 2, Indiranagar, Bengaluru 560038"
    masked = mask_pii(text)
    assert "42B" not in masked
    assert "560038" not in masked
    assert "[ADDRESS_MASKED]" in masked
