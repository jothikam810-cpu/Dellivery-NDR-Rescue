from backend.app.integrations.tms.client import (
    get_ndr_events,
    http_client
)
def get_all_ndr_events(per_page=50, max_pages=None, statuses=("open", "closed")):
    all_records = []
    records_by_id = {}
    pages_fetched = 0
    for status in statuses:
        page = 1
        visited_pages = set()
        while page is not None:
            if page in visited_pages:
                raise RuntimeError(
                    f"Repeated pagination page detected for {status} NDRs"
                )
            visited_pages.add(page)
            result = get_ndr_events(
                page=page,
                per_page=per_page,
                status=status,
            )
            for record in result["data"]:
                identity = record.get("ndr_id")
                if identity is None:
                    all_records.append(record)
                elif identity not in records_by_id:
                    records_by_id[identity] = record
            pages_fetched += 1
            print(
                f"{status.title()} page {page} fetched. "
                f"Total collected: {len(records_by_id) + len(all_records)}"
            )
            page = result["next_page"]
            if max_pages is not None and pages_fetched >= max_pages:
                return list(records_by_id.values()) + all_records
    return list(records_by_id.values()) + all_records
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
