# Phase 3 · Offline retrieval and escalation

Open ../retrieval-report.html to explore the results. From the project root, run the following commands without keys, network or model dependencies.

```sh
python3 check_case.py D54
python3 offline_eval.py
python3 -m unittest
```

The 500 synthetic cases include the earlier 100 and 400 generated with a fixed seed from 20 scenario groups. The scenarios reuse text fragments, policy rules and generated SQL evidence. Labels are separate from inference. These are development fixtures. The public sample adds 100 historical complaints, including the original 20. It uses the first 100 matching sub-issues from the first 25 MB of the [pinned archive](https://huggingface.co/datasets/Johnade/consumer_complaints_cfpb/tree/dc9cf40b2d057a58f9168ce00106eefbed309f75). See the main README for provenance and sample limitations. Public results contain row references, family IDs, scores and ranks only. No public narrative or embedding vector is packaged.

## Experiment

The original lexical retriever uses term overlap and SQL evidence. Dense retrieval compares normalized Nomic embeddings of complaints and policy terms plus guidance. Hybrid adds 0.18 for a matching topic pattern and 0.035 per shared word up to three. Reranking adds 0.06 per confirmed condition, subtracts 0.65 per contradiction and reserves space for multiple detected topics. For the selected passage the confidence heuristic combines cosine similarity, a 0.12 cue bonus and half the margin over competing families, capped at a 0.10 margin bonus. It is not a probability.

The initial check requires a record, one unambiguous issue, agreement with detected cues, score ≥0.62 and complete policy evidence. An additional guard introduced after error inspection flags compound clauses and cases without either a cue or keyword match. The offline recommendation copies the selected policy queue. It is not an LLM prediction. Replay only vetoes saved Groq approvals when current evidence or policy selection disagrees. It cannot issue a new citation. No live hosted run was performed.

Passage recall pools expected passage IDs. First-hit accuracy excludes 25 cases with no expected passage. The public hit metric counts any top-three passage in the labeled family. Real transaction ground truth is absent. The 89 access and 11 amount complaints are a narrow, imbalanced sample. Semantic search alone scored highest there. Avoid extrapolating synthetic scores to general complaints.

The additional guard caught one missed synthetic referral. Four correct security routes still went to a human because of low confidence. D488 retained an unjustified B3 citation despite a correct human queue. The additional checks withheld two correct citations in the saved 100-case replay. Thresholds and guards require validation on independently labeled data.

## Optional rebuild

With Ollama serving nomic-embed-text locally, run python3 fixtures.py, python3 hybrid.py and python3 offline_eval.py in order. For a new mock claim run python3 check_case.py --transaction T24 --claim "I paid twice". The public sample can be recomputed separately with python3 public_retrieval.py /path/to/test_consumer_complaints.csv. Omitting the path downloads the archived sample. Rerun offline_eval.py afterward. No Groq calls occur in these scripts.

index.json contains cached synthetic similarities and SQL results. public.json contains anonymized rankings. metrics.json and decisions.csv are the reproducible summaries. The existing agents.py remains the earlier hosted experiment.
