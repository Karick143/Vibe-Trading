"""Offline long-only comparison. Run python blend.py beside etf_lab.py,
challenger.py and the five daily input files described in challenger.md.
Monthly sleeve budgets, weekly trend checks, combined trades at the open.
"""
import numpy as np
import pandas as pd
import etf_lab as lab
from challenger import allocate

BASE = np.array([.4, .3, .3])


def signals(cl):
    monthly = cl.groupby(cl.index.to_period('M')).last().pct_change().dropna()
    trend = lab.weights(cl, 'defensive', True).shift(1)
    core = np.array([1., 0, 0, 0, 0])
    blocks, last = [], None
    for d in cl.index:
        month = d.to_period('M')
        if month != last:
            h = monthly.loc[monthly.index < month]
            mom = allocate(h.values) if len(h) >= 12 else np.zeros(5)
            last = month
        blocks.append([mom, trend.loc[d].values, core])
    return np.array(blocks)


def budgets(op, cl, blocks):
    # Shadow indices for ranking only. Weight each open-to-open return
    # with that open's signal. At decision time use through yesterday's open.
    r = op.pct_change().fillna(0).values
    index = pd.DataFrame(np.einsum('ijk,ik->ij', blocks[:-1], r[1:]),index=cl.index[1:])
    index = (1+index).cumprod()
    score = (index.pct_change(63) - index.pct_change().rolling(63).std()*np.sqrt(63)
             + index/index.rolling(63).max()-1).shift()
    return score


def simulate(op, cl, start, mode, fee=.0005):
    blocks = signals(cl)
    scores = budgets(op,cl,blocks)
    units = np.zeros(5)
    cash, orders, path = 1000., 0, {}
    prev = None
    for i,d in enumerate(cl.index):
        if d < pd.Timestamp(start):
            continue
        month = prev is None or d.month != prev.month
        week = prev is None or d.isocalendar()[:2] != prev.isocalendar()[:2]
        if month:
            budget = BASE.copy()
            if mode == 'dynamic':
                score = scores.loc[d].values
                assert np.isfinite(score).all()
                budget[score.argmin()] -= .1
                budget[score.argmax()] += .1
        if week:
            defensive = blocks[i,1]
        if week or month:
            w = budget @ np.stack([blocks[i,0],defensive,blocks[i,2]])
            assert w.min() >= 0 and w.sum() <= 1+1e-10
            price = op.iloc[i].values
            held = units*price
            delta = (cash+held.sum())*w-held
            delta[abs(delta)<10] = 0
            sell,buy = np.maximum(-delta,0),np.maximum(delta,0)
            cash += sell.sum()*(1-fee)
            if buy.sum():
                buy *= min(1,cash/(buy.sum()*(1+fee)))
            cash -= buy.sum()*(1+fee)
            units = (held-sell+buy)/price
            assert cash>=-1e-7 and units.min()>=-1e-7
            orders += np.count_nonzero(sell+buy>1e-7)
        path[d] = cash + units@cl.iloc[i].values
        prev = d
    return pd.Series(path),orders


if __name__ == '__main__':
    op,cl = [x.loc[:'2026-11'] for x in lab.load()]
    assert list(cl.columns)==['SPY','QQQ','SMH','XLK','GLD']
    for start in ['2019-01-01','2026-01-01']:
        for fee in [.0005,.002]:
            for mode in ['SPY','fixed','dynamic']:
                if mode=='SPY':
                    p,n = lab.simulate(op,cl,'SPY',False,start,'2026-11',fee)
                else:
                    p,n = simulate(op,cl,start,mode,fee)
                    if start.startswith('2019') and fee==.0005:
                        prefix,_ = simulate(op.loc[:'2024'],cl.loc[:'2024'],start,mode,fee)
                        pd.testing.assert_series_equal(prefix,p.loc[:'2024'])
                print(start,fee,mode,lab.metrics(p),n)
