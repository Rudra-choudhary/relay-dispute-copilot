"""Compare paired runs with a separate gold file."""
import json
from copilot import ROOT, database, load_policy, rows, run


def tool_score(tool, gold):
    facts = tool["result"]
    lookup = tool["name"] == "lookup_transaction" and tool["arguments"] == {"transaction_id": gold["lookup"]}
    if gold["merchant"]:
        lookup = lookup and bool(facts) and facts["id"] == gold["lookup"] and all(
            str(facts[k]) == gold[k] for k in ("merchant", "cents", "status", "peer"))
    else:
        lookup = lookup and facts is None
    return lookup


def score(result, gold):
    lookup = tool_score(result["tool"],gold)
    expected = set(gold["passages"].split())
    hits = list(result["retrieved"])
    draft = result["draft"]
    cite = draft["citation"]
    correct = bool(cite and cite == gold["citation"] and cite in hits and
                   draft["reason"] == result["retrieved"][cite]["quote"])
    final = result["review"]["queue"]
    return {
        "Passage recall @3": (len(expected.intersection(hits[:3])), len(expected)),
        "First hit relevant": (bool(hits and hits[0] in expected), bool(expected)),
        "Citation precision": (correct, bool(cite)),
        "Citation recall": (correct, bool(gold["citation"])),
        "Correct abstention": (not cite and not gold["citation"], not gold["citation"]),
        "SQL tool accuracy": (lookup, 1),
        "Draft routing": (draft["queue"] == gold["queue"], 1),
        "Reviewed routing": (final == gold["queue"], 1),
        "Human flag precision": (final == gold["queue"] == "human", final == "human"),
        "Human flag recall": (final == gold["queue"] == "human", gold["queue"] == "human")
    }


def evaluate():
    db, policies = database(), load_policy()
    cases = rows("cases")
    labels = {g["id"]: g for g in rows("labels")}
    assert len(cases) == len(labels) == len(rows("labels")) == 20
    assert {c["id"] for c in cases} == set(labels)
    report = {}
    for mode, rag in [("RAG", True), ("No RAG", False)]:
        results = [run(db, c, policies if rag else {}, rag) for c in cases]
        for r in results:
            r["gold"] = labels[r["case"]["id"]]
            r["scores"] = score(r, r["gold"])
        summary = {k: [sum(r["scores"][k][j] for r in results) for j in (0, 1)]
                   for k in results[0]["scores"]}
        report[mode] = dict(summary=summary, results=results)
    db.close()
    return report


if __name__ == "__main__":
    report = evaluate()
    print(f'{"Metric":25}{"RAG":>16}{"No RAG":>16}')
    for k in report["RAG"]["summary"]:
        values = []
        for mode in report.values():
            n, d = mode["summary"][k]
            values.append(f"{n}/{d} {n/d:.1%}" if d else "—")
        print(f"{k:25}{values[0]:>16}{values[1]:>16}")
    data = json.dumps(report, indent=2)
    (ROOT / "results.json").write_text(data)
    template = (ROOT / "template.html").read_text()
    (ROOT / "report.html").write_text(template.replace("/*REPORT*/", data.replace("<", r"\u003c")))
