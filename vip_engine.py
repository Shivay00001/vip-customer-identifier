#!/usr/bin/env python3
"""VIP Customer Identifier — item #84.

TOOL-DEFINED scoring rule (not a law, not an industry standard —
shown transparently on every result so the user can judge it):
  Value (0–40 pts) from lifetime purchases: >=50,000 -> 40;
    >=20,000 -> 30; >=10,000 -> 20; >=5,000 -> 10; else 5.
  Frequency (0–30 pts) from visits: >=20 -> 30; >=10 -> 20;
    >=5 -> 10; else 5.
  Recency (0–30 pts) from days since last purchase: <=30 -> 30;
    <=90 -> 20; <=180 -> 10; else 0.
  Total 0–100. Tiers: >=75 VIP; 45–74 Regular; <45 At-risk.
  Override: a customer whose last purchase was >180 days ago is
  flagged at-risk even if the score is higher, because recency
  is the churn signal. All thresholds are the tool's own rule.
"""
import datetime

MAX_CUSTOMERS = 5000


def _parse_date(value, field):
    if not isinstance(value, str):
        raise ValueError("%s must be a YYYY-MM-DD date string" % field)
    try:
        return datetime.date.fromisoformat(value.strip())
    except ValueError:
        raise ValueError("%s must be a valid YYYY-MM-DD date" % field)


def _num(value, field, minimum=None):
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise ValueError("%s must be a number" % field)
    if n != n or n in (float("inf"), float("-inf")):
        raise ValueError("%s must be a finite number" % field)
    if minimum is not None and n < minimum:
        raise ValueError("%s must be >= %s" % (field, minimum))
    return n


def _value_points(total):
    if total >= 50000:
        return 40
    if total >= 20000:
        return 30
    if total >= 10000:
        return 20
    if total >= 5000:
        return 10
    return 5


def _freq_points(visits):
    if visits >= 20:
        return 30
    if visits >= 10:
        return 20
    if visits >= 5:
        return 10
    return 5


def _recency_points(days):
    if days <= 30:
        return 30
    if days <= 90:
        return 20
    if days <= 180:
        return 10
    return 0


def parse_inputs(payload):
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    raw = payload.get("customers", payload.get("entries", []))
    if isinstance(raw, dict):
        raw = [raw]
    if not isinstance(raw, list) or not raw:
        raise ValueError("customers must be a non-empty list")
    if len(raw) > MAX_CUSTOMERS:
        raise ValueError("too many customers (max %d)" % MAX_CUSTOMERS)
    ref = payload.get("reference_date", payload.get("as_of", ""))
    ref_date = _parse_date(ref, "reference_date") if str(ref or "").strip() else datetime.date.today()
    customers = []
    for c in raw:
        if not isinstance(c, dict):
            raise ValueError("each customer must be an object")
        name = str(c.get("name", "") or "").strip()
        if not name:
            raise ValueError("name is required for every customer")
        total = _num(c.get("total_purchases", c.get("total")), "total_purchases", minimum=0)
        visits = _num(c.get("visits"), "visits", minimum=0)
        if visits != int(visits):
            raise ValueError("visits must be a whole number")
        last = _parse_date(c.get("last_purchase_date", c.get("last_purchase")), "last_purchase_date")
        if last > ref_date:
            raise ValueError("last_purchase_date for %s is after the reference date" % name)
        customers.append({"name": name[:200], "total_purchases": round(total, 2),
                          "visits": int(visits), "last_purchase_date": last.isoformat()})
    return {"customers": customers, "reference_date": ref_date}


def score_customer(c, ref_date):
    last = datetime.date.fromisoformat(c["last_purchase_date"])
    days = (ref_date - last).days
    v, f, r = _value_points(c["total_purchases"]), _freq_points(c["visits"]), _recency_points(days)
    total = v + f + r
    if days > 180:
        tier = "At-risk"
    elif total >= 75:
        tier = "VIP"
    elif total >= 45:
        tier = "Regular"
    else:
        tier = "At-risk"
    return {"name": c["name"], "total_purchases": c["total_purchases"],
            "visits": c["visits"], "last_purchase_date": c["last_purchase_date"],
            "days_since_last_purchase": days,
            "points": {"value": v, "frequency": f, "recency": r},
            "score": total, "tier": tier}


def build(inp):
    ref = inp["reference_date"]
    scored = sorted((score_customer(c, ref) for c in inp["customers"]),
                    key=lambda s: (-s["score"], s["name"]))
    counts = {"VIP": 0, "Regular": 0, "At-risk": 0}
    for s in scored:
        counts[s["tier"]] += 1
    return {
        "title": "VIP check — %d customer(s): %d VIP, %d Regular, %d At-risk"
                 % (len(scored), counts["VIP"], counts["Regular"], counts["At-risk"]),
        "reference_date": ref.isoformat(),
        "customers": scored,
        "counts": counts,
        "scoring_rule": {
            "value_points": "lifetime purchases >=50000:40, >=20000:30, >=10000:20, >=5000:10, else 5",
            "frequency_points": "visits >=20:30, >=10:20, >=5:10, else 5",
            "recency_points": "last purchase <=30 days:30, <=90:20, <=180:10, else 0",
            "tiers": "score >=75 VIP; 45–74 Regular; <45 At-risk; last purchase >180 days ago forces At-risk",
        },
        "summary": [
            "%d customer(s) scored as of %s." % (len(scored), ref.isoformat()),
            "%d VIP, %d Regular, %d At-risk." % (counts["VIP"], counts["Regular"], counts["At-risk"]),
        ],
        "footnotes": [
            "Scoring rule is this tool's own transparent rule (see scoring_rule) — not a law or industry standard. Adjust thresholds in your head before acting on a tier.",
            "At-risk means re-engage soon: last purchase over 180 days ago, or a low combined score.",
        ],
    }


def _inr(n):
    return "{:,.2f}".format(n)


def export_text(result, fmt):
    lines = []
    if fmt == "md":
        lines.append("# " + result["title"])
        lines.append("")
        lines.append("**Reference date:** %s" % result["reference_date"])
        lines.append("")
        lines.append("## Scoring rule")
        for k, v in result["scoring_rule"].items():
            lines.append("- **%s:** %s" % (k, v))
        lines.append("")
        lines.append("## Customers")
        for c in result["customers"]:
            lines.append("- %s — score %d (%s), Rs %s, %d visit(s), last %s (%d days ago)"
                         % (c["name"], c["score"], c["tier"], _inr(c["total_purchases"]),
                            c["visits"], c["last_purchase_date"], c["days_since_last_purchase"]))
    else:
        lines.append(result["title"])
        lines.append("Reference date: %s" % result["reference_date"])
        lines.append("")
        for c in result["customers"]:
            lines.append("%s — score %d (%s), Rs %s, %d visit(s), last %s (%d days ago)"
                         % (c["name"], c["score"], c["tier"], _inr(c["total_purchases"]),
                            c["visits"], c["last_purchase_date"], c["days_since_last_purchase"]))
    lines.append("")
    for f in result["footnotes"]:
        lines.append("- " + f)
    return "\n".join(lines) + "\n"
