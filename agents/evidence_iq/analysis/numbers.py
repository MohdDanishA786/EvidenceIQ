"""Deterministic decimal arithmetic and conservative financial extraction."""
from decimal import Decimal, InvalidOperation
import re

FACTORS = {"crore": Decimal(10000000), "lakh": Decimal(100000),
           "million": Decimal(1000000), "billion": Decimal(1000000000),
           "thousand": Decimal(1000), "unit": Decimal(1)}


def decimal(value):
    d = Decimal(str(value).replace(",", ""))
    if not d.is_finite() or abs(d) > Decimal("1e30"):
        raise ValueError("Number outside supported range")
    return d


def normalize(value, unit):
    if unit.lower() not in FACTORS:
        raise ValueError("Unsupported unit")
    return decimal(value) * FACTORS[unit.lower()]


def calculate(operation, values, reported=None, references=None):
    nums = [decimal(v) for v in values]
    if not nums or len(nums) > 1000:
        raise ValueError("Provide between 1 and 1000 values")
    if operation == "add":
        result = sum(nums, Decimal(0))
    elif operation == "multiply":
        result = Decimal(1)
        for n in nums:
            result *= n
    elif operation in {"subtract", "divide", "growth", "percent_difference"} and len(nums) == 2:
        a, b = nums
        if operation == "subtract":
            result = a - b
        elif operation == "divide":
            result = a / b
        elif operation == "growth":
            result = (b - a) / a * 100
        else:
            result = abs(a - b) / ((abs(a) + abs(b)) / 2) * 100
    else:
        raise ValueError("Unsupported operation or operand count")
    difference = result - decimal(reported) if reported is not None else None
    return {"operation": operation, "original_values": [str(n) for n in nums],
            "calculated_result": str(result), "reported_result": str(reported) if reported is not None else None,
            "difference": str(difference) if difference is not None else None,
            "source_references": references or [],
            "status": "conflicting" if difference else "supported" if difference == 0 else "calculated"}


MONEY = re.compile(r"(?i)\b(?:INR|Rs\.?|₹)\s*([\d,]+(?:\.\d+)?)\s*(crore|lakh|million|billion|thousand)?\b")
METRIC = re.compile(r"(?i)\b(revenue|profit|expenses?|income|sales)\b")


def financial_facts(evidence):
    """Only compare recognized metrics, periods and currencies. Unknown scope stays explicit."""
    facts = []
    document_text = {}
    for item in evidence:
        document_text[item["document_id"]] = document_text.get(item["document_id"], "") + " " + item["text"]
    entities = {}
    for doc_id, text in document_text.items():
        match = re.search(r"(?:Fictional )?([A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+){0,3}) (?:Annual Report|company policy|policy version)", text)
        explicit = re.search(r"(?im)^\s*(?:entity|company):\s*([^\n|]+)", text)
        entities[doc_id] = (explicit.group(1) if explicit else match.group(1) if match else "").strip().lower()
    for e in evidence:
        text = e["text"]
        context = e.get("context", "")
        scope = text + " " + context
        metric = METRIC.search(scope)
        if not metric:
            continue
        period = re.search(r"(?i)\b(annual|yearly|Q[1-4]|FY\s*\d{4}|\d{4})\b", scope)
        if not period:
            continue
        match = MONEY.search(text)
        if match:
            value, unit = match.group(1), match.group(2) or "unit"
        else:
            # Spreadsheet metric | value | unit, or quarterly CSV with a unit-bearing header.
            parts = [p.strip() for p in text.split("|")]
            number = next((p for p in parts if re.fullmatch(r"[\d,]+(?:\.\d+)?", p)), None)
            unit_match = re.search(r"(?i)\b(crore|lakh|million|billion|thousand)\b", scope)
            if number is None or not unit_match or not re.search(r"(?i)INR|rupee|₹", scope):
                continue
            value, unit = number, unit_match.group(1)
        p = period.group(1).upper()
        if p == "YEARLY":
            p = "ANNUAL"
        facts.append({"metric": metric.group(1).lower(), "period": p, "currency": "INR",
                      "value": value, "unit": unit.lower(), "normalized": str(normalize(value, unit)),
                      "entity": entities[e["document_id"]],
                      "evidence_id": e["evidence_id"], "document_id": e["document_id"]})
    return facts


def discrepancies(facts):
    findings = []
    for i, a in enumerate(facts):
        for b in facts[i + 1:]:
            if a["document_id"] == b["document_id"] or any(a[k] != b[k] for k in ("metric", "period", "currency")):
                continue
            if a.get("entity") and b.get("entity") and a["entity"] != b["entity"]:
                continue
            delta = abs(decimal(a["normalized"]) - decimal(b["normalized"]))
            if delta:
                findings.append({"description": f"Different {a['period'].lower()} {a['metric']} values",
                    "values": [f"{a['value']} {a['unit']}", f"{b['value']} {b['unit']}"],
                    "difference_inr": str(delta), "evidence_ids": [a["evidence_id"], b["evidence_id"]],
                    "severity": "review", "explanation": "Comparable metric and period labels differ. Entity and scope require confirmation.",
                    "recommendation": "Reconcile the underlying records and confirm entity, period and accounting scope."})
    return findings
