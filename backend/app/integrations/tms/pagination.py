from backend.app.integrations.tms.client import (
    get_ndr_events,
    http_client
)
def get_all_ndr_events(per_page=50, max_pages=None):
    page = 1
    all_records = []
    pages_fetched = 0
    visited_pages = set()
    while page is not None:
        if page in visited_pages:
            raise RuntimeError(
                "Repeated pagination page detected"
            )
        visited_pages.add(page)
        result = get_ndr_events(
            page=page,
            per_page=per_page
        )
        all_records.extend(result["data"])
        pages_fetched += 1
        print(
            f"Page {page} fetched. "
            f"Total collected: {len(all_records)}"
        )
        page = result["next_page"]
        if max_pages is not None:
            if pages_fetched >= max_pages:
                break
    return all_records
if __name__ == "__main__":
    try:
        records = get_all_ndr_events(
            per_page=50,
            max_pages=3
        )
        print(
            "Total records retrieved:",
            len(records)
        )
    finally:
        http_client.close()
