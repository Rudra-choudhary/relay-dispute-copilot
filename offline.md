# Payment dispute triage copilot

Open **report.html** in a browser for the offline case explorer. Select a case, expand the SQL evidence and compare RAG with No RAG. The report is a snapshot.

## Run locally

Use Python 3.10+ with SQLite support. Tested on Python 3.14. No packages, keys or services required. From the extracted folder run

```sh
python3 copilot.py D04
python3 copilot.py D04 --no-rag
python3 copilot.py --transaction T32 --claim "Where is my refund?"
python3 evaluate.py
python3 -m unittest -v
```

The CLI emits JSON. Evaluation regenerates results.json and report.html using template.html. Keep all inputs synthetic. All policies are fictional. The application makes queue recommendations only and cannot move money, contact customers or file disputes.

## Design

- 20 complaints in cases.csv reference synthetic USD payments. transactions.csv has 19 primary rows plus three linked debits. T99 is deliberately absent. Blank fields represent unknown or inapplicable facts. A blank match_id means the fixture has no matching debit. A recorded refund age represents an outstanding confirmed refund.
- Each run seeds an in-memory SQLite database and enables query-only mode. The tool invokes a parameterized lookup and checks the linked debit against merchant and amount. Its arguments and result are recorded in the trace.
- Three Markdown documents contain 13 addressable passages. Search terms, evidence requirements, queue and quoted guidance are authored together. Retrieval scores shared words by inverse document frequency, adds 0.35 for each satisfied condition and subtracts 3 per contradiction. Unknown facts are neutral. The best three lexical matches enter the draft context.
- The deterministic triage agent builds an evidence summary and quotes a single applicable passage. Missing information, an unclear topic or multiple issues prompt a handoff. The reviewer compares the draft to the tool trace and original passage, checks applicability, and enforces explicit human referrals. It shares the rule evaluator with the drafter and cannot detect every shared error.
- The no-RAG ablation runs without loading passages into the pipeline. It uses the same complaint classifier and SQL tool, with a default queue per topic. The same reviewer requires citations, so all baseline cases reach a human. Draft accuracy measures routing before this gate. The comparison includes the effect of having structured policy rules available.

## Scoring

labels.csv is evaluation-only. Passage recall pools labeled relevant IDs found in the first three across all cases. First-hit relevance excludes the case with no relevant passage. An ambiguous claim can have multiple useful passages and no valid final citation. Citation precision divides correct retrieved IDs with exact quotes by emitted citations. Recall uses the 14 cases requiring citations. Correct abstention covers the remaining six. An empty denominator displays a dash.

Tool accuracy requires the expected tool and transaction argument plus matching ID, merchant, cents, status and peer status, or the expected missing result. Routing accuracy uses exact queue matches. Human precision and recall treat the human queue as positive. Inspect per-case numerator and denominator pairs in results.json.

These examples were authored alongside the rules. They test implementation behavior and do not estimate performance on unseen disputes. Lexical matching can miss paraphrases or misread negation. The template generator and reviewer use no language model. The report controls were checked with a simulated DOM.
