import unittest,json
from hybrid import OUT,guard,rank,load_policy,recommend
from offline_eval import evaluate


class HybridTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s,cls.rows=evaluate()
        cls.index=json.loads((OUT/'index.json').read_text())

    def test_sql(self):
        self.assertEqual(self.s['all']['sql'],[500,500])

    def test_mixed(self):
        for cid in ['D54','D78','D88']:
            x=self.index[cid]
            self.assertEqual(recommend(x,load_policy())['queue'],'human')
            self.assertGreater(len(x['cues']),1)

    def test_guard(self):
        x=dict(gate='supported',cues=['duplicate'],keyword=['B1'])
        self.assertEqual(guard('An unknown person used my account and I paid twice',x),'compound complaint')
        self.assertEqual(guard('I paid twice',dict(x,gate='low confidence')),'low confidence')

    def test_missing(self):
        r=self.index['D18']
        self.assertIsNone(r['facts'])
        self.assertEqual(recommend(r,load_policy())['citation'],'')

    def test_public(self):
        samples=json.loads((OUT/'public.json').read_text())
        self.assertEqual(len(samples),100)
        self.assertTrue(all('claim' not in s and s['gate']=='missing transaction' for s in samples))

    def test_replay_only_vetoes(self):
        for r in self.rows[:100]:
            self.assertIn(r['replay'],[r['saved'],'human'])
            self.assertIn(r['replay_cite'],[r['saved_cite'],''])

    def test_coverage(self):
        self.assertEqual(len({x['claim'] for x in self.rows}),500)
        for x in self.rows:
            self.assertEqual(len(set(x['reranked'])),3)
            self.assertIn(x['guarded_cite'],['']+x['reranked'])
