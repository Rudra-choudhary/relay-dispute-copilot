# Relay · Dispute review workspace

Relay uses synthetic disputes and fictional policies. No payment actions or external messages are possible.

## Local setup

From the project root with Python 3.11 or later, run

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python server.py
```

Open [Relay](http://127.0.0.1:8765) without signing in. Guest decisions stay in the current tab and never enter the shared database. Set RELAY_PUBLIC_DEMO=0 and restart to require sign-in again. For shared history and live inference choose Reviewer and set a local password of at least 15 characters on first use. This creates a local .reviewer file containing a salted password hash. Sessions expire after eight hours or a server restart. Sign out from the header. Use the app on loopback only unless configured for managed HTTPS hosting.

Review D04 for duplicate evidence, D54 for a compound claim or D18 for a missing record. The offline decision is computed from cached Nomic similarities, current synthetic SQL facts and policy checks. Expand “How this was checked” for the match score and model details. Find earlier drafts in History. Match scores are heuristic. Live inference is optional. Set GROQ_API_KEY in the process environment or local .env file, then restart. Run live Groq requests confirmation before sending the synthetic claim, SQL facts and retrieved passages to Groq. A second call checks the draft. A mismatch or uncertain result requires human review. API errors leave the existing recommendation in place.

Approval records the current recommendation. Rejection requires a reason and refers to a human. Reopening preserves history. Use Activity → Export history to save a JSON snapshot. History is stored in reviews.sqlite3 locally or PostgreSQL when DATABASE_URL is set.

## Render

The render.yaml blueprint requests one free Python web service and one free PostgreSQL database. Use a single process. Render generates the RELAY_PASSWORD secret. Retrieve it privately from the service environment. Configure GROQ_API_KEY there to enable live calls. Never commit either secret. The free database expires 30 days after creation. Export records before expiry. [Render free plan](https://render.com/docs/free)

This single-reviewer demo is for synthetic data only. Do not use it for actual customer disputes. The React build is included. Rebuild with npm ci and npm run build inside app/. API tests require httpx. The browser test expects a disposable instance on port 8766 with RELAY_PASSWORD in the environment.
