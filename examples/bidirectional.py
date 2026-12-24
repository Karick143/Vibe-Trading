"""Offline bidirectional experiment. Run python bidirectional.py beside blend.py,
challenger.py and etf_lab.py. Use their five daily .data files plus IWM, SH,
PSQ and RWM in identical date,open,close,div,split format from Alpaca SIP,
2017-01 to 2026-11. Unadjusted bars, ex-date dividends, new/old share ratios.
No broker access. Assumes fractional fills, zero cash interest and no taxes.
"""
import numpy as np
import pandas as pd
import blend
import etf_lab as lab

EXTRA = ['IWM','SH','PSQ','RWM']


def data():
    op,cl = lab.load()
    for s in EXTRA:
        f = pd.read_csv(s+'.data', index_col='date', parse_dates=True)
        if (not f.index.equals(cl.index) or not np.isfinite(f.values).all()
                or (f[['open','close','split']]<=0).any().any() or (f['div']<0).any()):
            raise ValueError(s)
        split = f.split.cumprod()
        reinvest = (1+f['div']/f.close).cumprod()
        op[s] = f.open*split*reinvest.shift(fill_value=1)
        cl[s] = f.close*split*reinvest
    return op,cl


def signals(cl):
    proxy = cl[['SPY','QQQ','IWM']]
    weak = (proxy < proxy.rolling(200).mean()) & (proxy.pct_change(63)<0)
    return blend.signals(cl[lab.NAMES]),weak.shift(1,fill_value=False).to_numpy()


def replay(op,cl,sig,start,mode,fee=.0005):
    blocks,weak = sig
    cash,units,prev = 1000.,np.zeros(9),None
    inverse_days,orders,path = 0,0,{}
    for i,d in enumerate(cl.index):
        if d<pd.Timestamp(start):
            continue
        week = prev is None or d.isocalendar()[:2]!=prev.isocalendar()[:2]
        if week:
            defensive = blocks[i,1]
            flags = weak[i]
        if week or prev.month!=d.month:
            w = np.zeros(9)
            w[:5] = blend.BASE @ np.stack([blocks[i,0],defensive,blocks[i,2]])
            if flags.sum()>=2 and mode!='fixed':
                w[:4] = 0  # keep only GLD from the original blend
                if mode=='inverse':
                    w[-3:] = .20*flags/flags.sum()
            assert 0<=w.min() and w.sum()<=1.000001
            price = op.iloc[i].values
            held = units*price
            delta = (cash+held.sum())*w-held
            small = abs(delta)<10
            if mode!='fixed':
                small &= w>0  # always exit when the signal turns off
            delta[small] = 0
            sell,buy = np.maximum(-delta,0),np.maximum(delta,0)
            cash += sell.sum()*(1-fee)
            if buy.sum():
                buy *= min(1,cash/(buy.sum()*(1+fee)))
            cash -= buy.sum()*(1+fee)
            units = (held-sell+buy)/price
            assert cash>=-1e-7 and units.min()>=-1e-7
            assert not (units[-3:].sum()>1e-7 and units[:4].sum()>1e-7)
            orders += np.count_nonzero(buy+sell>1e-7)
        inverse_days += int(units[-3:].sum()>1e-7)
        path[d] = cash+units@cl.iloc[i].values
        prev = d
    return pd.Series(path),orders,inverse_days


if __name__=='__main__':
    op,cl=data()
    sig=signals(cl)
    print('start cost model end_USD CAGR_pct max_DD_pct Sharpe orders inverse_sessions')
    for start in ['2019','2026']:
        for fee in [.0005,.002]:
            for mode in ['fixed','cash','inverse']:
                p,n,days=replay(op,cl,sig,start,mode,fee)
                print(start,fee,mode,*lab.metrics(p),n,days)
                if start=='2019' and fee==.0005:
                    if mode=='fixed':
                        base,_=blend.simulate(op[lab.NAMES],cl[lab.NAMES],start,'fixed')
                        pd.testing.assert_series_equal(base,p)
                    cut=cl.loc[:'2024']
                    prefix,_,_=replay(op.loc[cut.index],cut,signals(cut),start,mode)
                    pd.testing.assert_series_equal(prefix,p.loc[:'2024'])
                    print('calendar %',((p.groupby(p.index.year).last().pipe(
                        lambda x:x/x.shift(fill_value=1000))-1)*100).round(2).to_dict())
