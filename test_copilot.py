import sqlite3
import unittest
from unittest.mock import patch
from copilot import database, load_policy, lookup_transaction, review, rows, run
from evaluate import evaluate, score


class Tests(unittest.TestCase):
    def setUp(self):
        self.db = database()
        self.addCleanup(self.db.close)
        self.policies = load_policy()
        self.case = rows("cases")[3]

    def test_reference_set(self):
        report = evaluate()
        for k, v in report["RAG"]["summary"].items():
            self.assertEqual(v[0], v[1], k)
        self.assertEqual(report["No RAG"]["summary"]["SQL tool accuracy"], [20, 20])
        self.assertEqual(report["No RAG"]["summary"]["Citation precision"], [0, 0])

    def test_disconnected(self):
        with patch("copilot.retrieve", side_effect=AssertionError):
            r = run(self.db, self.case, {}, False)
        self.assertTrue(r["review"]["human"])
        self.assertFalse(r["retrieved"])

    def test_read_only(self):
        with self.assertRaises(sqlite3.OperationalError):
            self.db.execute("DELETE FROM payments")

    def test_counterfactual(self):
        changed = dict(self.case, transaction="T25")
        r = run(self.db, changed, self.policies)
        self.assertEqual(r["draft"]["citation"], "B2")
        self.assertEqual(r["review"]["queue"], "monitor")
        self.assertFalse(score(r, rows("labels")[3])["SQL tool accuracy"][0])

    def test_tampering(self):
        r = run(self.db, self.case, self.policies)
        for change in [dict(citation="B2"), dict(citation="Z9"), dict(queue="orders"),
                       dict(note="Unsupported conclusion"), dict(evidence={}), dict(citation=None)]:
            v = review(self.case, r["tool"], dict(r["draft"], **change),
                       r["retrieved"], self.policies)
            self.assertTrue(v["human"], change)

    def test_missing_passage(self):
        del self.policies["B1"]
        r = run(self.db, self.case, self.policies)
        self.assertIsNone(r["draft"]["citation"])
        self.assertTrue(r["review"]["human"])

    def test_boundary(self):
        for tx, cite in [("T32", "F4"), ("T33", "F5"), ("T37", None)]:
            r = run(self.db, dict(transaction=tx, claim="Where is my refund?"), self.policies)
            self.assertEqual(r["draft"]["citation"], cite)

    def test_missing_transaction(self):
        self.assertIsNone(lookup_transaction(self.db, "T99"))
        self.assertTrue(run(self.db, dict(self.case, transaction="T99"), self.policies)["review"]["human"])


if __name__ == "__main__":
    unittest.main()
