# Relay · Payment dispute triage copilot

[Live app](https://relay-dispute-copilot.onrender.com) · [16-second walkthrough](docs/walkthrough.mp4) · [Architecture](docs/architecture.svg) · [Setup guide](app/README.md)

Relay helps a reviewer answer two questions. **Where should this dispute go, and what evidence supports that route?** It pairs the customer’s claim with payment records and a cited policy. A reviewer can approve, reject or reopen a recommendation. The demo uses synthetic payments and fictional policies. No money moves.

## Architecture

![A React inbox calls FastAPI. SQLite facts and policy passages feed hybrid search. The optional Groq draft and review pass through evidence checks before a human decides. PostgreSQL stores the history.](docs/architecture.svg)

| Component | Responsibility |
| --- | --- |
| [React workspace](app/main.jsx) | Search 500 cases, compare charges, inspect citations and export decision history. |
| [FastAPI](server.py) and [SQLite](copilot.py) | Protect shared actions, look up the payment with parameterized SQL and check any linked debit. |
| [Hybrid retrieval](hybrid.py) | Combine lexical matches and cached Nomic embedding similarities, then rerank passages using transaction facts. |
| [Live inference](live.py) | On request, call GPT-OSS 120B twice through Groq. The first call drafts a route with evidence. The second checks it. |
| [Review history](storage.py) | Store decisions and model runs in PostgreSQL on Render or SQLite locally. Reject stale approvals. |

**When does Relay escalate?** A missing payment, multiple issues or weak policy match can trigger manual review. In live mode, Relay also checks the suggested queue, citation and fact against the retrieved policies and SQL record. If those checks fail, Relay withholds the citation and refers the case to a person.

## Follow a dispute

For **D04**, the customer reports one purchase. Two $21.50 debits posted at Oak Market. [Policy B1](policies/billing.md) supports a Billing investigation. A reviewer still needs to establish whether both charges came from one purchase.

![Illustrated walkthrough of D04 from complaint through two matching SQL records to policy B1 and human review](docs/walkthrough.gif)

Other useful cases include **D05**, where the second debit is pending, **D18**, where the transaction is missing, and **D54**, where the complaint combines an overcharge with a missing refund.

## Evaluation

### Routing and citations · 100 synthetic disputes

All three runs used the same SQL evidence. The saved Groq benchmark used keyword retrieval with SQL reranking. The expanded hybrid experiment below was evaluated separately.

| Configuration | Correct routes | Correct citations / citations issued | Required referrals caught |
| --- | ---: | ---: | ---: |
| No retrieval | 39/100 | 0/8 | 13/59 |
| Retrieval-augmented generation (RAG) | 88/100 | 54/77 | 51/59 |
| RAG + reviewer + evidence checks | 88/100 | 49/53 | 56/59 |

Retrieval improved routing accuracy by **49 percentage points**. Review raised citation precision from **70.1% to 92.5%** while reducing citation recall from 54/66 to 49/66. Routing accuracy stayed at 88%. [Inspect the case-level decisions](lab/hosted-decisions.csv).

### Retrieval · 500 synthetic disputes and 100 public complaints

| Search method | Synthetic passage recall@3 | Public policy-family hit rate@3 |
| --- | ---: | ---: |
| Keyword + SQL | 465/672 | 77/100 |
| Embeddings | 595/672 | **91/100** |
| Hybrid | 651/672 | 87/100 |
| Hybrid + reranking | **670/672** | 88/100 |

The synthetic set includes the original 100 cases and 400 template-based variations. Some cases have multiple relevant passages. The [public CFPB sample](phase3/README.md) contains 89 unrecognized purchases and 11 overcharges without linked payment records. Its score counts complaints with at least one relevant policy family among the first three results. It cannot measure real-world routing accuracy.

The rules were refined on these examples. Treat the results as development benchmarks. [Metrics](phase3/metrics.json) · [Scoring and limitations](docs/evaluation.md)

## Run locally

Use Python 3.11 or newer. The React build is included. The default workflow requires no model service or API key.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python server.py
```

Open [the local inbox](http://127.0.0.1:8765) to try the demo without signing in. Guest decisions stay in your tab. Choose **Reviewer** to access shared history or live inference. To enable optional live inference, set `GROQ_API_KEY` privately as described in the [setup guide](app/README.md). Never commit credentials.

### Reproduce the saved results without API calls

```sh
python3 benchmark.py
python3 offline_eval.py
python3 evaluate.py
python3 -m unittest
```

Open the generated `hosted-report.html`, `retrieval-report.html` and `report.html` locally. See the [experiment guide](docs/evaluation.md) to run fresh inference or the [Render blueprint](render.yaml) to deploy.
