import unittest
import json
import numpy as np
import pandas as pd
import run as m


class EngineTests(unittest.TestCase):
    def test_prefix_rank_matches_original(self):
        rng=np.random.default_rng(9); visible=(rng.random((40,7))<.35).astype(float)
        target=np.array([next((j for j in range(7) if not row[j]),-1) for row in visible]);target[-1]=-1
        counts=np.array([10,10,4,3,3,2,1.])
        keys=[(0,),(1,),(0,1),(2,)]
        ants=np.array([0,1,2,3,0]);cons=np.array([3,4,5,6,4]);order=np.arange(5)
        cf=np.array([.4,.5,.6,.7,.5]);base=np.array([.2,.6,.1,.3,.6])
        weights=np.array([[cf,np.maximum(cf-base,0)]]*2)
        pool=pd.DataFrame(dict(a=[json.dumps(keys[a]) for a in ants],c=cons,confidence=cf,base_rate=base,
                              joint_count=[20,30,30,40,30],lift=[2,1,6,2,1],rule_id=list('abcde')))
        sorted_ids=pool.sort_values(['confidence','joint_count','lift','rule_id'],ascending=[False,False,False,True]).index.to_numpy()
        priorities=np.empty(5);priorities[sorted_ids]=np.arange(5,0,-1)
        offsets,active=m.trigger_csr(visible,keys);budgets=np.array([1,3,5])
        result=m.evaluate(order,ants,cons,offsets,active,visible,target,counts,weights,np.array([priorities]*2),budgets)
        for b,strategy,rec in m.cap.rule_predictions_at_budgets(pool,visible,counts,set(budgets)):
            r=result[list(budgets).index(b),0,m.cap.STRATEGIES.index(strategy)]
            expected=m.core.per_order(rec,target)
            np.testing.assert_array_equal(r<=5,expected['hit_at_5'])
            np.testing.assert_allclose(np.where(r<=5,1/np.log2(r+1),0),expected['ndcg_at_5'])
            np.testing.assert_allclose(m.scores_of_ranks(r),[expected['hit_at_5'].mean(),expected['ndcg_at_5'].mean()],atol=1e-14,rtol=0)

    def test_nested_and_dedup(self):
        ranks=(np.array([0,1,2]),np.array([1,3]),np.array([0,4])); sizes=np.array([1,1,1]);joints=np.array([0,0,1,2,3])
        d=m.nested(ranks,sizes,joints,False);c=m.nested(ranks,sizes,joints,True)
        self.assertEqual(set(d),set(range(5)));self.assertEqual(len(c),4);self.assertEqual(len(set(joints[c])),4)

    def test_selection(self):
        f=pd.DataFrame([dict(mode='local_max',actual_units=20,hit_at_5=.4,ndcg_at_5=.3,grid_order=0),
                        dict(mode='local_max',actual_units=10,hit_at_5=.4,ndcg_at_5=.3,grid_order=1)])
        self.assertTrue((m.choose(f).actual_units==10).all())

    def test_empty(self):
        visible=np.zeros((2,3));target=np.array([0,-1]);counts=np.array([2.,1.,1.])
        result=m.evaluate(np.array([],dtype=np.int64),np.array([],dtype=np.int64),np.array([],dtype=np.int64),np.array([0]),np.array([],dtype=np.int32),visible,target,counts,np.zeros((2,2,0)),np.zeros((2,0)),np.array([0]))
        self.assertEqual(result[0,0,0,0],1);self.assertEqual(result[0,0,0,1],1000)

if __name__=='__main__': unittest.main()
