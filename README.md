# Relay · Payment dispute triage

[Open the hosted demo](https://relay-dispute-copilot.onrender.com) · Reviewer sign-in required.

A React and FastAPI workspace for investigating synthetic payment disputes. Compare the complaint with SQL transaction evidence, inspect the cited mock policies, then approve a route or refer it for human review. Optional Groq inference checks one dispute at a time.

[Setup and deployment](app/README.md) · [Offline evaluation](phase3/README.md) · [Deterministic prototype](offline.md)

## Quick start

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python server.py
```

Open [the local inbox](http://127.0.0.1:8765) and create a reviewer password. Start with D04 for a duplicate charge, D54 for multiple allegations or D18 for missing evidence. Use Activity → Export history to retain review decisions and model runs.

## Results

| Experiment | Result |
| --- | --- |
| 100 synthetic disputes · no retrieval | 39/100 correct routes |
| Same disputes · Groq with retrieval | 88/100 correct routes |
| Same disputes · Groq with retrieval and review | 88/100 correct routes, 49/53 correct citations |
| Saved decisions replayed through extra checks | 91/100 correct routes, 59/59 required referrals |
| 500 synthetic cases · offline reranked retrieval | 670/672 relevant passages in the top three |
| 100 public complaints · embedding search | 91/100 correct policy families in the top three |

The public sample lacks transaction evidence. Synthetic cases include repeated templates and development examples. These results do not estimate production accuracy.

## Reproduce without API calls

```sh
python3 benchmark.py
python3 offline_eval.py
python3 evaluate.py
python3 -m unittest
```

These commands generate hosted-report.html, retrieval-report.html and report.html from the included data. Open the files locally to explore the individual cases.

## Optional hosted benchmark

For an extracted ZIP without an existing .env, copy .env.example to .env and set GROQ_API_KEY in that private file. An environment variable also works. The default model is openai/gpt-oss-120b. Use only mock inputs. Running agents.py uses hosted quota unless --local is supplied.

```sh
# One synthetic case, using three model calls
python3 agents.py --case D04

# Full experiment, 30 successful model calls at the default batch size
python3 agents.py
python3 benchmark.py

# Rebuild metrics and the report from saved responses without inference
python3 benchmark.py
python3 -m unittest -v
```

The full run replaces lab/hosted.json after all batches complete. Use --limit 10 for a separate sample output. --batch 1 isolates cases at higher request volume. The default batch of ten shares a union of policy passages within a prompt, with a per-row allowlist enforced after generation. This can introduce cross-case effects. The benchmark is exploratory.

For optional local runs, start Ollama with qwen3.5:9b available and use python3 agents.py --local followed by python3 benchmark.py --local. The earlier local trial predates an explicit output-format example added for Groq. Model and prompt both differ. Local response format failures made those results unreliable for model comparisons.

## Workflow and evaluation

- lab/cases.csv and lab/transactions.csv contain the 20 initial cases plus 80 new complaints, including paraphrases, unclear requests, simultaneous issues and missing facts. The synthetic labels in lab/labels.csv are read by the scorer only. The additional cases are hand-authored using the same rules. They are not an independently labeled validation cohort.
- The orchestrator calls a parameterized, read-only SQLite tool once per case. All modes share its result. Tool accuracy checks the argument and selected result fields against labels, including absent rows. It does not test a model's choice of tool.
- No RAG receives the claim and SQL only. RAG adds the top three or fewer lexical passages reranked with SQL conditions. The model selects a queue, citation and fact. Python renders the note using the verified transaction fields and the verbatim retrieved passage. A draft can contain a wrong recommendation.
- Review reuses the RAG draft. A second call to the same model checks topic, evidence and uncertainty. A deterministic check also requires an allowed passage, matching SQL conditions, matching route and a fact present in the SQL output. Rejections become human referrals with the draft citation withheld. The reviewer can miss conflicting intents. No payment or account actions are taken.
- Output parsing normalizes swapped fact and citation fields, omitted blank baseline citations and repeated baseline facts. Malformed or duplicate rows default to human. lab/hosted.json preserves the initial parse and raw matched lines. benchmark.py reparses those lines for the final report and metrics.
- Passage recall pools all relevant passage IDs. Citation precision uses emitted IDs and recall uses cases requiring a unique citation. Unsupported claims counts cases with an incorrect or unretrieved citation or a fact absent from SQL. This narrow hallucination proxy cannot measure every reasoning error. Silence does not count as a fabricated claim. Human recall measures required escalations captured. Human precision measures how often escalations were required.
- Latency is mean request time experienced by each batched case, including rate-limit waits, excluding other modes. Request ordering can skew this comparison. Review includes both calls. Token costs are shared equally within each batch. Estimated standard USD per million tokens are 0.15 input and 0.60 output for the selected hosted model, per [Groq](https://console.groq.com/docs/models). These figures are not a billing statement.

## Public complaint check

See lab/public.json for row references and results. The [CFPB database](https://www.consumerfinance.gov/data-research/consumer-complaints/) is the original source. The [historical third-party CSV](https://huggingface.co/datasets/Johnade/consumer_complaints_cfpb) provides narratives and sub-issues. The sample uses the first 20 matching rows within the first 4 MB at the pinned revision, comprising 17 unrecognized purchases and three overcharges. It is small and unrepresentative. The script removes numbers and email-like strings and uses up to 600 characters per complaint. Only row numbers and evaluation fields are saved. Narratives are excluded from the project and Groq prompts.

Run python3 public_check.py to fetch the sample and repeat the check locally with Ollama. The two sub-issues map to access passages A1–A3 and amount passages B4–B5. Top-three family hit rate measures the presence of any mapped passage. No verified transaction linkage exists, so the only supported action is a human referral. No real-world routing accuracy is inferred.

## Earlier deterministic prototype

See offline.md and report.html for the separate 20-case reference implementation. Its tests and data remain available. Its no-RAG baseline has a mandatory citation gate, unlike the unreviewed LLM baseline here.
