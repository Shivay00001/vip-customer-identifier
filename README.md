# VIP Customer Identifier

Built by [VisionQuantech](https://visionquantech.com) — AI agents, apps & tools for small businesses.

Paste customer purchase data (name, total purchases, visits, last purchase date) -> a transparent score (value + frequency + recency, 0-100) and a VIP / Regular / At-risk tier, with the scoring rule shown on every result.

## Run

```bash
python3 app.py            # http://localhost:8000
PORT=9001 python3 app.py  # custom port
```

Stdlib only. No keys, no sign-in, nothing uploaded.

## Tests

```bash
python3 test_sim.py    # engine tests, no server
python3 test_live.py   # live-server HTTP tests
```

## Scoring rule (this tool's own rule — not a law or industry standard)

- Value (0-40 pts) from lifetime purchases: >= Rs 50,000: 40; >= 20,000: 30; >= 10,000: 20; >= 5,000: 10; else 5.
- Frequency (0-30 pts) from visits: >= 20: 30; >= 10: 20; >= 5: 10; else 5.
- Recency (0-30 pts) from days since last purchase: <= 30 days: 30; <= 90: 20; <= 180: 10; else 0.
- Tiers: score >= 75 VIP; 45-74 Regular; < 45 At-risk. Last purchase > 180 days ago forces At-risk (churn signal).