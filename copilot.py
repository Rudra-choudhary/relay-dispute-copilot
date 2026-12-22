"""Offline synthetic dispute triage. No network or monetary actions."""
import argparse
import csv
import json
import math
import re
import sqlite3
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def rows(name):
    with (ROOT / (name + ".csv")).open(newline="", encoding="utf8") as f:
        return list(csv.DictReader(f))


def database(source="transactions"):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE payments (
        id TEXT PRIMARY KEY, merchant TEXT, cents INTEGER, status TEXT,
        auth TEXT, match_id TEXT, receipt_cents INTEGER, shipping TEXT,
        refund_days INTEGER CHECK(refund_days >= 0))""")
    db.executemany("INSERT INTO payments VALUES (?,?,?,?,?,?,?,?,?)",
                   [[v or None for v in row.values()] for row in rows(source)])
    db.execute("PRAGMA query_only=ON")
    return db


def lookup_transaction(db, transaction_id):
    row = db.execute("""
        SELECT p.*, CASE WHEN p.match_id IS NULL THEN 'none'
                         ELSE m.status END AS peer,
          CASE WHEN p.receipt_cents IS NULL THEN NULL
               WHEN p.cents=p.receipt_cents THEN 'matches'
               ELSE 'differs' END AS receipt
        FROM payments p LEFT JOIN payments m ON p.match_id=m.id AND p.id<>m.id
            AND p.merchant=m.merchant AND p.cents=m.cents
        WHERE p.id=?""", (transaction_id,)).fetchone()
    return dict(row) if row else None


def load_policy():
    library = {}
    for path in sorted((ROOT / "policies").glob("*.md")):
        for line in path.read_text().splitlines():
            if re.match(r"^\| [A-Z]\d+", line):
                pid, terms, conditions, queue, quote = map(str.strip, line.strip("|").split("|"))
                if pid in library:
                    raise ValueError(pid)
                library[pid] = dict(source=path.name, terms=terms, conditions=conditions,
                                    queue=queue, quote=quote)
    return library


def tokens(s):
    return set(re.findall("[a-z]+", s.lower()))


# Shared language heuristics, available even when the policy library is disconnected.
TOPICS = {
    "access": "unauthorized stolen unrecognized unfamiliar fraud",
    "duplicate": "duplicate twice double repeated",
    "amount": "overcharged price incorrect total amount",
    "delivery": "parcel package delivery arrived shipment",
    "refund": "refund credit reversal returned",
}
DEFAULTS = dict(access="security", duplicate="billing", amount="billing",
                delivery="orders", refund="credits")


def topics(claim):
    return [k for k, words in TOPICS.items() if tokens(words) & tokens(claim)]


def check(condition, facts):
    key, op, value = re.fullmatch(r"(\w+)(>=|<|=)(\w+)", condition).groups()
    actual = (facts or {}).get(key)
    if actual is None:
        return None
    if op == "=":
        return str(actual) == value
    return actual >= int(value) if op == ">=" else actual < int(value)


def checks(p, facts):
    return [check(c, facts) for c in p["conditions"].split()]


def retrieve(claim, facts, library, k=3):
    # IDF-weighted lexical matches, reranked using structured evidence.
    index = {i: tokens(p["terms"]) for i, p in library.items()}
    freq = Counter(t for terms in index.values() for t in terms)
    scores = {}
    for i, terms in index.items():
        common = terms & tokens(claim)
        if common:
            score = sum(math.log(1 + len(index)/freq[t]) for t in sorted(common))
            tests = checks(library[i], facts)
            scores[i] = score + .35 * tests.count(True) - 3 * tests.count(False)
    return sorted(scores, key=lambda i: (-scores[i], i))[:k]


def summarize(facts):
    if not facts:
        return "No matching transaction."
    amount = facts["cents"] / 100
    parts = [f"{facts['id']} · {facts['merchant']} · ${amount:,.2f} · {facts['status']}"]
    if facts["auth"]:
        parts.append("Authentication: " + facts["auth"])
    if facts["match_id"]:
        parts.append(f"Related debit {facts['match_id']}: {facts['peer'] or 'unconfirmed'}")
    if facts["receipt_cents"] is not None:
        parts.append(f"Receipt: ${facts['receipt_cents']/100:,.2f}")
    if facts["shipping"]:
        parts.append("Shipment: " + facts["shipping"].replace("_", " "))
    if facts["refund_days"] is not None:
        parts.append(f"Refund outstanding for {facts['refund_days']} days")
    return ". ".join(parts) + "."


def draft(claim, facts, hits, library, rag):
    issues = topics(claim)
    def proposal(reason, queue="human", cite=None):
        note = f'{summarize(facts)} {reason}' + (f" [{cite}]" if cite else "")
        return dict(queue=queue, reason=reason, citation=cite, evidence=facts, note=note)
    if not facts:
        return proposal("Transaction not found. Confirm the payment reference.")
    if len(issues) != 1:
        return proposal("Separate the two allegations." if issues else "Ask what went wrong.")
    if not rag:
        return proposal("Provisional routing from the complaint category alone.", DEFAULTS[issues[0]])
    possible = [i for i in hits if tokens(TOPICS[issues[0]]) & tokens(library[i]["terms"])
                and False not in checks(library[i], facts)]
    if len(possible) == 1 and all(checks(library[possible[0]], facts)):
        i = possible[0]
        p = library[i]
        return proposal(p["quote"], p["queue"], i)
    missing = sorted({c.split("=")[0].rstrip(">").split("<")[0] for i in possible
                      for c in library[i]["conditions"].split() if check(c, facts) is None})
    return proposal("Confirm missing evidence — " + ", ".join(missing) if missing
                    else "No single supported passage. Review manually.")


def review(case, tool, proposal, hits, library):
    facts = tool["result"]
    i = proposal["citation"]
    p = library.get(i)
    issues = topics(case["claim"])
    if tool["arguments"]["transaction_id"] != case["transaction"] or (
        facts and facts["id"] != case["transaction"]) or proposal["evidence"] != facts:
        reason = "Transaction evidence mismatch."
    elif not facts or len(issues) != 1:
        reason = "Transaction unavailable or claim ambiguous."
    elif not i:
        reason = "No supporting citation."
    elif not p or i not in hits or not tokens(TOPICS[issues[0]]) & tokens(p["terms"]):
        reason = "Citation absent from retrieval or unrelated to claim."
    elif not all(checks(p, facts)) or proposal["queue"] != p["queue"] or proposal["reason"] != p["quote"]:
        reason = "Evidence or recommendation conflicts with the passage."
    elif proposal["note"] != f'{summarize(facts)} {p["quote"]} [{i}]':
        reason = "Draft contains unverified text."
    elif p["queue"] == "human":
        reason = "Policy requires specialist review."
    else:
        return dict(queue=p["queue"], human=False, reason="Evidence and citation verified.")
    return dict(queue="human", human=True, reason=reason)


def run(db, case, library, rag=True):
    args = dict(transaction_id=case["transaction"])
    facts = lookup_transaction(db, **args)
    tool = dict(name="lookup_transaction", arguments=args, result=facts)
    hits = retrieve(case["claim"], facts, library) if rag else []
    proposal = draft(case["claim"], dict(facts) if facts else None, hits, library, rag)
    verdict = review(case, tool, proposal, hits, library)
    return dict(case=case, tool=tool, retrieved={i: library[i] for i in hits},
                draft=proposal, review=verdict)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("case", nargs="?", default="D04")
    parser.add_argument("--no-rag", action="store_true")
    parser.add_argument("--claim", help="Custom claim, paired with --transaction")
    parser.add_argument("--transaction")
    a = parser.parse_args()
    if bool(a.claim) != bool(a.transaction):
        parser.error("Supply both --claim and --transaction")
    case = (dict(id="custom", claim=a.claim, transaction=a.transaction) if a.claim else
            next((c for c in rows("cases") if c["id"] == a.case), None))
    if not case:
        parser.error("Unknown case")
    print(json.dumps(run(database(), case, {} if a.no_rag else load_policy(), not a.no_rag), indent=2))
