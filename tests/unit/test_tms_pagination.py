import pytest

import backend.app.integrations.tms.pagination as pagination


def test_get_all_ndr_events_follows_pages_and_keeps_records_in_order(monkeypatch):
    responses = {
        1: {"data": [{"id": "ndr-test-1"}], "next_page": 2},
        2: {"data": [{"id": "ndr-test-2"}], "next_page": None},
    }
    calls = []

    def get_page(page, per_page):
        calls.append((page, per_page))
        return responses[page]

    monkeypatch.setattr(pagination, "get_ndr_events", get_page)

    records = pagination.get_all_ndr_events(per_page=25)

    assert records == [{"id": "ndr-test-1"}, {"id": "ndr-test-2"}]
    assert calls == [(1, 25), (2, 25)]


def test_get_all_ndr_events_honors_max_pages(monkeypatch):
    calls = []

    def get_page(page, per_page):
        calls.append(page)
        return {"data": [{"id": f"ndr-test-{page}"}], "next_page": page + 1}

    monkeypatch.setattr(pagination, "get_ndr_events", get_page)

    records = pagination.get_all_ndr_events(max_pages=2)

    assert [record["id"] for record in records] == ["ndr-test-1", "ndr-test-2"]
    assert calls == [1, 2]


def test_get_all_ndr_events_rejects_repeated_page(monkeypatch):
    monkeypatch.setattr(
        pagination,
        "get_ndr_events",
        lambda page, per_page: {"data": [], "next_page": 1},
    )

    with pytest.raises(RuntimeError, match="Repeated pagination page"):
        pagination.get_all_ndr_events()
