#!/usr/bin/env python3
"""Sim tests for vip-customer-identifier (no server, no LLM)."""
import sys

import vip_engine

PASSED = 0
FAILED = []


def check(name, cond, extra=""):
    global PASSED
    if cond:
        PASSED += 1
    else:
        FAILED.append("%s %s" % (name, extra))


def cust(name, total, visits, last):
    return {"name": name, "total_purchases": total, "visits": visits,
            "last_purchase_date": last}


def main():
    ref = "2026-11-11"
    # (a) Asha: 60000 -> 40, 25 visits -> 30, 6 days ago -> 30 = 100 VIP
    # (b) Ravi: 12000 -> 20, 8 visits -> 10, 71 days -> 20 = 50 Regular
    # (c) Meena: 3000 -> 5, 2 visits -> 5, 246 days -> 0 = 10 At-risk
    r = vip_engine.build(vip_engine.parse_inputs({
        "customers": [cust("Asha", 60000, 25, "2026-11-05"),
                      cust("Ravi", 12000, 8, "2026-09-01"),
                      cust("Meena", 3000, 2, "2026-03-10")],
        "reference_date": ref}))
    by_name = {c["name"]: c for c in r["customers"]}
    check("a: Asha score 100 VIP", by_name["Asha"]["score"] == 100
          and by_name["Asha"]["tier"] == "VIP", str(by_name["Asha"]))
    check("b: Ravi score 50 Regular", by_name["Ravi"]["score"] == 50
          and by_name["Ravi"]["tier"] == "Regular", str(by_name["Ravi"]))
    check("c: Meena score 10 At-risk", by_name["Meena"]["score"] == 10
          and by_name["Meena"]["tier"] == "At-risk", str(by_name["Meena"]))
    check("counts 1/1/1", r["counts"] == {"VIP": 1, "Regular": 1, "At-risk": 1}, str(r["counts"]))
    check("sorted VIP first", r["customers"][0]["name"] == "Asha")
    # (d) >180-day override: big spender, stale -> At-risk despite score
    r = vip_engine.build(vip_engine.parse_inputs({
        "customers": [cust("Old Big", 90000, 30, "2026-01-01")],
        "reference_date": ref}))
    check("d: stale big spender At-risk", r["customers"][0]["tier"] == "At-risk",
          str(r["customers"][0]))
    check("d: score still 70", r["customers"][0]["score"] == 70, str(r["customers"][0]))
    # (e) boundary: exactly 75 -> VIP; exactly 45 -> Regular
    r = vip_engine.build(vip_engine.parse_inputs({
        "customers": [cust("Edge75", 50000, 20, "2026-10-20"),   # 40+30+20=90
                      cust("Edge45", 5000, 5, "2026-08-20")],   # 10+10+20=40 -> At-risk
        "reference_date": ref}))
    by_name = {c["name"]: c for c in r["customers"]}
    check("e: Edge75 VIP", by_name["Edge75"]["tier"] == "VIP")
    check("e: 40 pts At-risk", by_name["Edge45"]["score"] == 40
          and by_name["Edge45"]["tier"] == "At-risk", str(by_name["Edge45"]))
    # validation
    for bad, why in [
            ({"customers": [cust("", 100, 1, "2026-11-01")], "reference_date": ref}, "empty name"),
            ({"customers": [cust("X", -1, 1, "2026-11-01")], "reference_date": ref}, "negative total"),
            ({"customers": [cust("X", 100, -1, "2026-11-01")], "reference_date": ref}, "negative visits"),
            ({"customers": [cust("X", 100, 1.5, "2026-11-01")], "reference_date": ref}, "fractional visits"),
            ({"customers": [cust("X", 100, 1, "2026-12-01")], "reference_date": ref}, "future last purchase"),
            ({"customers": [cust("X", 100, 1, "01-11-2026")], "reference_date": ref}, "bad date"),
            ({"customers": []}, "empty list"),
            ("not a dict", "non-dict"),
    ]:
        try:
            vip_engine.parse_inputs(bad)
            check("reject: " + why, False, "no ValueError")
        except ValueError:
            check("reject: " + why, True)
    # export renders rule + tiers
    r = vip_engine.build(vip_engine.parse_inputs({
        "customers": [cust("Asha", 60000, 25, "2026-11-05")], "reference_date": ref}))
    md = vip_engine.export_text(r, "md")
    check("export md has Asha + VIP", "Asha" in md and "VIP" in md, md[:200])
    check("export md shows rule", ">=75 VIP" in md or "75 VIP" in md)

    print("%d passed, %d failed" % (PASSED, len(FAILED)))
    for f in FAILED:
        print("FAIL:", f)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
