from unittest import TestCase
from unittest.mock import patch
import agents as a
from benchmark import metrics


class AgentTests(TestCase):
    def setUp(self):
        self.db=a.database('lab/transactions')
        self.addCleanup(self.db.close)
        self.lib=a.load_policy()
        self.cases=a.rows('lab/cases')
        self.r=a.prepare(self.db,self.cases[3],self.lib)

    def test_datasets(self):
        labels=a.rows('lab/labels')
        self.assertEqual(100,len(set(x['id'] for x in self.cases)))
        self.assertEqual(self.cases[:20],a.rows('cases'))
        self.assertEqual([x['id'] for x in labels],[x['id'] for x in self.cases])
        for g,c in zip(labels,self.cases):
            self.assertEqual(g['lookup'],c['transaction'])
            self.assertTrue(set(g['passages'].split())<=self.lib.keys())
            if g['citation']:
                p=self.lib[g['citation']]
                self.assertEqual(g['queue'],p['queue'])
                facts=a.lookup_transaction(self.db,c['transaction'])
                self.assertTrue(all(a.checks(p,facts)),g['id'])

    def test_no_rag(self):
        prompt=a.prompt_for([self.r],self.lib,'plain')
        self.assertNotIn('allowed',prompt)
        self.assertNotIn('B1',prompt)
        self.assertIn('peer=posted',prompt)

    def test_reject_untrusted(self):
        for raw in ['D04|billing|B2|peer=pending','D04|billing|B1|peer=pending',
                    'D04|billing|A1|peer=posted','D04|billing|B1|-','D04|billing|Z1|peer=posted']:
            d=a.parse(raw,'D04','rag')
            self.assertFalse(a.supported(self.r,d,self.lib))

    def test_normalization(self):
        for raw in ['D04|billing|peer=posted','D04|billing|peer=posted|-',
                    'D04|billing|peer=posted|peer=posted']:
            d=a.parse(raw,'D04','plain')
            self.assertEqual(d['fact'],'peer=posted')
            self.assertIsNone(d['citation'])

    def test_duplicate_output(self):
        line='D04|billing|B1|peer=posted'
        self.assertTrue(a.parse(line+'\n'+line,'D04','rag')['invalid'])

    def test_review_veto(self):
        r=self.r
        r['plain']=a.parse('D04|billing|-|peer=posted','D04','plain')
        r['rag']=a.parse('D04|billing|B1|peer=posted','D04','rag')
        for verdict,queue in [('uncertain','human'),('ok','billing'),('unknown','human')]:
            r['review']=a.parse('D04|'+verdict,'D04','review')
            a.finish(r,self.lib)
            self.assertEqual(r['final'],queue)
            self.assertEqual('[B1]' in r['final_note'],queue=='billing')

    def test_missing_record(self):
        r=a.prepare(self.db,self.cases[17],self.lib)
        self.assertFalse(a.supported(r,dict(citation='B1'),self.lib))

    def test_missing_key(self):
        with patch.dict(a.os.environ,{},clear=True),patch('urllib.request.urlopen') as call:
            with self.assertRaises(SystemExit):
                a.chat('test',False,'test')
            call.assert_not_called()
