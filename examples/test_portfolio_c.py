"""Synthetic tests only. No actual subscriber files needed."""
import unittest
from tempfile import TemporaryDirectory
from portfolio_c import *


class TestC(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.day='2026-12-23'

    def save(self,name,v):
        p=self.root/name
        p.parent.mkdir(exist_ok=True,parents=True)
        p.write_text(json.dumps(v))

    def test_missing(self):
        for stamp in [None,'2025-10-01','2026-12-24']:
            self.save('propicks.json',dict(lastUpdated=stamp,screens={'one':['AAPL']}))
            with self.assertRaises(ValueError):
                signals(self.root,self.day)

    def test_inputs(self):
        self.save('propicks.json',dict(lastUpdated=self.day,screens={'one':['AAPL']}))
        self.save('pro-research.json',dict(tickers={'AAPL':dict(extractedAt=self.day,
            epsRevisionsUp=3,epsRevisionsDown=1,fairValueUpside=20,
            growthRating=9,profitabilityRating=7,cashFlowRating=8)}))
        self.save('cache/quiver-insider.json',dict(scrapedAt=self.day,buys=[
            dict(ticker='AAPL',isOfficer=True,value=150000,reportDate=self.day),
            dict(ticker='MSFT',isOfficer=True,value=150000,fileDate=self.day)]))
        self.save('cache/13f-deltas/AAPL.json',dict(scrapedAt=self.day,entries=[
            dict(fundName=i,deltaShares=2,reportPeriod='2026-09-30') for i in ['a','b']]))
        self.save('cache/options-flow.json',dict(flows={'AAPL':dict(timestamp=self.day,
            otmVolOIRatio=6,callPutPremiumRatio=0,callPutVolumeRatio=0,highVolOIContracts=0)}))
        s=signals(self.root,self.day)
        self.assertTrue(pd.isna(s.insider.AAPL))
        self.assertEqual(s.insider.MSFT,1)
        np.testing.assert_allclose(s.loc['AAPL'].dropna(),[.75,.75,1,.5,1])
        rng=np.random.default_rng(10)
        r=pd.DataFrame(rng.uniform(.01,.1,(12,len(base.NAMES))),columns=base.NAMES,
                       index=pd.period_range('2025-11','2026-10',freq='M'))
        q=pd.DataFrame([(n,p,2,3) for n in base.STOCKS for p in pd.period_range('2026-05','2026-08',freq='M')],
                       columns=['ticker','period','revenue','eps'])
        m='2026-12'
        sel=choose(m,self.day,r,q,s)
        w=weights(m,{m:sel})
        self.assertEqual(len(sel[0].split()),4)
        self.assertLessEqual(sum(w.values()),1.000001)
        with self.assertRaises(ValueError):
            choose(m,'2026-12-28',r,q,s)

    def test_replay(self):
        p=pd.DataFrame(100.,index=pd.to_datetime(['2026-12-28','2027-01-04']),columns=['SPY','GLD','AAPL'])
        book={'2026-12':('AAPL',0),'2027-01':('AAPL',0)}
        self.assertAlmostEqual(paper(p,p,book,0).iloc[-1],1000)
        self.assertLess(paper(p,p,book).iloc[-1],1000)
        with self.assertRaises(ValueError):
            paper(p[['SPY']],p[['SPY']],book)


if __name__=='__main__':
    unittest.main()
