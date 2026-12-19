"""Extract explicit ISO dates without inferring missing dates."""
import re


def timeline(evidence):
    events = []
    for item in evidence:
        for date in re.findall(r"\b\d{4}-\d{2}-\d{2}\b", item["text"]):
            from datetime import date as Date
            try:
                Date.fromisoformat(date)
            except ValueError:
                continue
            events.append({"date": date, "text": item["text"], "evidence_id": item["evidence_id"]})
    return sorted(events, key=lambda e: e["date"])
