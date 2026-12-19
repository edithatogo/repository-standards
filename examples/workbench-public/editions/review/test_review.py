# SPDX-License-Identifier: Apache-2.0
import csv
import io
import unittest
from replay import run,read,trace

class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results=run()
    def rows(self,name):
        return list(csv.DictReader(io.StringIO(self.results[name+'.csv'])))
    def test_queue(self):
        rows=self.rows('maintenance')
        self.assertEqual(len(rows),106)
        self.assertEqual(len(set((r['repo'],r['index'])for r in rows)),73)
        self.assertEqual(sum(r['repo']=='repository-standards' and r['days']=='30' and r['reference_prs']=='0' for r in rows),25)
    def test_external(self):
        rows=self.rows('counts')[2:]
        self.assertEqual([(int(r['later_line_edit']),int(r['with_both']))for r in rows],[(6,2),(9,2),(2,0),(2,0)])
        self.assertEqual([r['shared_commits']for r in self.rows('git-groups')],['0']*3)
    def test_deletion_only(self):
        self.assertEqual({r['index'] for r in self.rows('maintenance') if r['screen']=='no_added_lines'},{'90','109','114'})
    def test_same_index(self):
        positive=[r for r in self.rows('maintenance') if r['functional_followup']=='corrective_evidence']
        self.assertEqual([(r['index'],r['days'])for r in positive],[('35','30'),('35','90')])
        self.assertTrue(all(r['reference_prs']=='0' for r in positive))
    def test_line_shift(self):
        fake=dict(indices=[[0,30,'','a']],history=[['a',0,[1],[[1,[[0,0,1,3]]]]],['b',1,[1],[[1,[[0,0,1,2],[2,1,4,1]]]]],['c',2,[1],[[1,[[1,5,0,0]]]]]])
        starts,hits=trace(fake)
        self.assertEqual(starts['a'],3)
        self.assertEqual(dict(hits['a']),{'b':1,'c':2})
    def test_scope(self):
        c=self.rows('commit-review')
        self.assertEqual(len(c),54)
        self.assertEqual(sum(r['screening_reading']=='unclear' for r in c),11)
        self.assertEqual(len(self.rows('line-edits')),95)
    def test_clinical(self):
        r=self.rows('clinical-pairs')
        self.assertEqual(len(r),10)
        self.assertEqual([a['pair'] for a in r if a['full_source']=='distinct'],['DE'])
        self.assertTrue(all(a['full_source']=='hold' for a in r if a['brief_workbench']=='D'))
        self.assertEqual([a['pair'] for a in r if a['full_source']=='shared'],['AB'])
    def test_denominators(self):
        r=read('studies')
        self.assertEqual([r[k]['n'] for k in 'CDEF'],[49,47,367,None])
        self.assertEqual(47+17+2,66)
        self.assertEqual(199+168,r['E']['n'])
    def test_no_human_review(self):
        self.assertTrue(all(not r['reviewer'] and not r['decision'] for r in self.rows('unlabelled-review')))
        self.assertTrue(all(r['independent_decision']=='pending' for r in self.rows('maintenance')))
if __name__=='__main__':
    unittest.main()
