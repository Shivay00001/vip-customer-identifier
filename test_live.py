#!/usr/bin/env python3
"""Live-server tests for vip-customer-identifier.

Run: python3 test_live.py
Starts app.py on a scratch port, exercises the real HTTP endpoints
(calc / save / list / open / export / delete / status / 400s),
then shuts the server down. No LLM key needed (rule mode).
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
PORT = 8954
URL = "http://127.0.0.1:%d" % PORT

PASSED = 0
FAILED = []


def check(name, cond, extra=""):
    global PASSED
    if cond:
        PASSED += 1
    else:
        FAILED.append("%s %s" % (name, extra))


def req(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    r = urllib.request.Request(URL + path, data=data, method=method,
                               headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


CALC_PAYLOAD = {"customers": [{"name": "Asha", "total_purchases": 60000, "visits": 25, "last_purchase_date": "2026-11-05"}], "reference_date": "2026-11-11"}
BAD_PAYLOAD = {"customers": []}


def main():
    env = dict(os.environ, PORT=str(PORT))
    proc = subprocess.Popen([sys.executable, "app.py"], cwd=BASE, env=env,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                status, _ = req("GET", "/api/status")
                if status == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            check("server boots", False, "no /api/status after 5s")
            return 1
        check("status ok", status == 200)
        status, body = req("GET", "/")
        check("index serves", status == 200 and b"<form" in body)
        status, body = req("POST", "/api/calc", CALC_PAYLOAD)
        check("calc 200", status == 200, str(status) + " " + body[:200].decode(errors="replace"))
        j = json.loads(body)
        check("calc key check", j["result"]["customers"][0]["tier"] == "VIP" and j["result"]["customers"][0]["score"] == 100)
        status, body = req("POST", "/api/calc", BAD_PAYLOAD)
        check("bad input 400s", status == 400, str(status))
        status, body = req("POST", "/api/save", {"result": j["result"]})
        check("save 200", status == 200, str(status))
        eid = json.loads(body)["id"]
        status, body = req("GET", "/api/items")
        check("list shows saved", status == 200 and eid.encode() in body)
        status, body = req("GET", "/api/item/" + eid)
        check("open saved", status == 200 and eid.encode() in body)
        status, body = req("GET", "/api/export/" + eid + "?fmt=md")
        check("export md", status == 200 and len(body) > 20)
        status, body = req("GET", "/api/export/" + eid + "?fmt=json")
        check("export json", status == 200)
        status, body = req("GET", "/api/export/" + eid + "?fmt=zzz")
        check("export bad fmt 400s", status == 400)
        status, body = req("POST", "/api/delete", {"id": eid})
        check("delete ok", status == 200)
        status, body = req("GET", "/api/item/" + eid)
        check("deleted gone", status == 404)
        status, body = req("POST", "/api/calc", "not a dict")
        check("non-dict body 400s", status == 400)

    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
    print("%d passed, %d failed" % (PASSED, len(FAILED)))
    for f in FAILED:
        print("FAIL:", f)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
