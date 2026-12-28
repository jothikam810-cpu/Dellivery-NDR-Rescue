import pytest

import backend.app.integrations.tms.pagination as pagination


def test_get_all_ndr_events_follows_pages_and_keeps_records_in_order(monkeypatch):
    responses = {
        1: {"data": [{"id": "ndr-test-1"}], "next_page": 2},
        2: {"data": [{"id": "ndr-test-2"}], "next_page": None},
    }
    calls = []

    def get_page(page, per_page, status):
        calls.append((page, per_page, status))
        return responses[page]

    monkeypatch.setattr(pagination, "get_ndr_events", get_page)

    records = pagination.get_all_ndr_events(per_page=25, statuses=("open",))

    assert records == [{"id": "ndr-test-1"}, {"id": "ndr-test-2"}]
    assert calls == [(1, 25, "open"), (2, 25, "open")]


def test_get_all_ndr_events_honors_max_pages(monkeypatch):
    calls = []

    def get_page(page, per_page, status):
        calls.append(page)
        return {"data": [{"id": f"ndr-test-{page}"}], "next_page": page + 1}

    monkeypatch.setattr(pagination, "get_ndr_events", get_page)

    records = pagination.get_all_ndr_events(max_pages=2, statuses=("open",))

    assert [record["id"] for record in records] == ["ndr-test-1", "ndr-test-2"]
    assert calls == [1, 2]


def test_get_all_ndr_events_rejects_repeated_page(monkeypatch):
    monkeypatch.setattr(
        pagination,
        "get_ndr_events",
        lambda page, per_page, status: {"data": [], "next_page": 1},
    )

    with pytest.raises(RuntimeError, match="Repeated pagination page"):
        pagination.get_all_ndr_events(statuses=("open",))


def test_get_all_ndr_events_fetches_both_statuses_and_deduplicates(monkeypatch):
    calls = []

    def get_page(page, per_page, status):
        calls.append((page, per_page, status))
        if status == "open":
            return {
                "data": [{"ndr_id": "shared"}, {"ndr_id": "open-only"}],
                "next_page": None,
            }
        return {
            "data": [{"ndr_id": "shared"}, {"ndr_id": "closed-only"}],
            "next_page": None,
        }

    monkeypatch.setattr(pagination, "get_ndr_events", get_page)

    records = pagination.get_all_ndr_events(per_page=100)

    assert [record["ndr_id"] for record in records] == [
        "shared", "open-only", "closed-only"
    ]
    assert calls == [(1, 100, "open"), (1, 100, "closed")]


def test_get_all_ndr_events_fetches_all_two_thousand_records(monkeypatch):
    calls = []

    def get_page(page, per_page, status):
        calls.append((page, status))
        start = (page - 1) * per_page
        records = [
            {"ndr_id": f"{status}-{start + index}", "awb": f"awb-{status}-{start + index}"}
            for index in range(per_page)
        ]
        return {
            "data": records,
            "next_page": page + 1 if page < 20 else None,
        }

    monkeypatch.setattr(pagination, "get_ndr_events", get_page)

    records = pagination.get_all_ndr_events(per_page=50)

    assert len(records) == 2000
    assert len({record["ndr_id"] for record in records}) == 2000
    assert len(calls) == 40
    assert calls[:2] == [(1, "open"), (2, "open")]
    assert calls[-1] == (20, "closed")
