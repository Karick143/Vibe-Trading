"""Offline challenger. Run python challenger.py beside etf_lab.py and its
five SYMBOL.data files plus monthly.csv (YYYY-MM, ticker columns, returns in
percentage points from PortfoliosLab monthly tables, Jan 2021-Nov 2026).
No trade submission. No external dependencies beyond pandas and NumPy.
"""
import numpy as np
import pandas as pd
import etf_lab as lab

UNIVERSE = 'SPY QQQ GLD SMH XLK IWM DIA XLP XLU XLV DBC USO EFA EEM TLT IEF XLF XLI XLY XLB XLRE XBI VNQ HYG LQD TIP VWO VEA IYR GDX KRE ITA'.split()


def allocate(history, k=4, vol=.15, look=12):
    # Completed monthly total returns only. Keep unfilled slots in cash.
    a = history[-look:]
    score = ((1+a).prod(0)+(1+a[-(look//2):]).prod(0))/2-1
    sd = a.std(0, ddof=1)
    eligible = np.flatnonzero((score>0) & (sd>1e-8))
    chosen = eligible[np.argsort(-score[eligible],kind='stable')[:k]]
    w = np.zeros(len(score))
    if len(chosen):
        inv = 1/sd[chosen]
        w[chosen] = np.minimum(.4, inv/inv.sum()*len(chosen)/k)
        annual = (a@w).std(ddof=1)*np.sqrt(12)
        w *= min(1,vol/max(annual,1e-9))
    assert w.min()>=0 and w.sum()<=1.0000001
    return w


def replay(op, cl, hist, start, broad=False, fee=.0005, delay=0,
           miss=False, passive=False, **params):
    cash, units = 1000., np.zeros(cl.shape[1])
    values, orders = {}, 0
    dates = cl.loc[start:].index
    for i,d in enumerate(dates):
        p = op.loc[d].values
        j = i-delay
        if j>=0 and (j==0 or (not passive and dates[j].month!=dates[j-1].month)):
            reb = dates[j]
            # Monthly proxies execute at previous month end using signals
            # through the month before that, avoiding same-close execution.
            h = hist[hist.index < reb.to_period('M')-int(broad)]
            if len(h)<params.get('look',12):
                raise ValueError('Incomplete lookback')
            w = np.zeros(len(units))
            if passive:
                w[0]=1
            else:
                w = allocate(h.values,**params)
            if not (miss and reb.month in (6,12)):
                amount = units*p
                delta = w*(cash+amount.sum())-amount
                delta[abs(delta)<10] = 0
                sell,buy = np.maximum(-delta,0),np.maximum(delta,0)
                cash += sell.sum()*(1-fee)
                if buy.sum():
                    buy *= min(1,cash/((1+fee)*buy.sum()))
                cash -= buy.sum()*(1+fee)
                units = (amount-sell+buy)/p
                orders += int((buy+sell>1e-6).sum())
                assert cash>=-1e-6 and units.min()>=-1e-6
        values[d]=cash+units@cl.loc[d].values
    return pd.Series(values),orders


def months(p):
    m = p.groupby(p.index.to_period('M')).last()
    return m/m.shift(fill_value=1000)-1


def compare(p,b,annual):
    a = np.r_[1000,p.values]
    r = a[1:]/a[:-1]-1
    m,base = months(p),months(b)
    print('compounded excluding 2025 %',round(((1+m[m.index.year!=2025]).prod()-1)*100,2))
    excess = np.log1p(m)-np.log1p(base)
    win = excess.rolling(36).sum().dropna()
    print('USD CAGR% DD% Sharpe Sortino rolling36win%',np.round([
        a[-1],100*((a[-1]/1000)**(12/len(m))-1),
        100*(a/np.maximum.accumulate(a)-1).min(),
        np.sqrt(annual)*r.mean()/r.std(),
        np.sqrt(annual)*r.mean()/np.sqrt(np.mean(np.minimum(r,0)**2)),
        100*(win>0).mean()],2))
    # Paired circular 3-month block bootstrap, descriptive only.
    rng = np.random.default_rng(42)
    starts = rng.integers(len(m),size=(10000,(len(m)+2)//3,1))
    idx = ((starts+np.arange(3))%len(m)).reshape(10000,-1)[:,:len(m)]
    gap = np.expm1(np.log1p(m.values)[idx].mean(1)*12)-np.expm1(
        np.log1p(base.values)[idx].mean(1)*12)
    print('resampled CAGR gap pp 5/50/95',np.round(np.percentile(gap,[5,50,95])*100,2))
    print('calendar returns %',((1+m).groupby(m.index.year).prod()*100-100).round(2).to_dict())


def evaluate(op,cl,hist,start,broad):
    def run(**kw):
        return replay(op,cl,hist,start,broad,**kw)
    if broad:
        bench=run(passive=True)[0]
    else:
        bench=lab.simulate(op,cl,'SPY',False,start,'2026-11')[0]
    paths={'SPY':bench}
    if not broad:
        paths['SMH_GLD']=lab.simulate(op,cl,'defensive',True,start,'2026-11')[0]
    paths['momentum'],orders=run()
    print('challenger orders',orders)
    for label,p in paths.items():
        print(label)
        compare(p,bench,12 if broad else 252)
    # Future bars must leave prior values unchanged.
    cut=pd.Timestamp('2024-12-31')
    past,_=replay(op.loc[:cut],cl.loc[:cut],hist.loc[:'2024-12'],start,broad)
    pd.testing.assert_series_equal(past,paths['momentum'].loc[:cut])
    stress,_=run(passive=True,fee=.002)
    print('20 bp SPY',round(stress.iloc[-1],2))
    for kw in [dict(fee=.002),dict(delay=1),dict(miss=True),dict(k=3),
               dict(k=5),dict(vol=.12),dict(vol=.18),dict(look=9)]:
        p,_=run(**kw)
        print(kw,round(p.iloc[-1],2))


if __name__=='__main__':
    op,cl=lab.load()
    op,cl=op.loc[:'2026-11'],cl.loc[:'2026-11']
    h=cl.groupby(cl.index.to_period('M')).last().pct_change().dropna()
    evaluate(op,cl,h,'2019',False)
    data=pd.read_csv('monthly.csv',index_col=0)[UNIVERSE]/100
    data.index=pd.PeriodIndex(data.index,freq='M')
    if not data.index.equals(pd.period_range('2021-01','2026-11',freq='M')) or not np.isfinite(data.values).all() or (data<=-1).any().any():
        raise ValueError('Missing or invalid monthly returns')
    prices=(1+data).cumprod()
    prices.index=prices.index.to_timestamp()
    evaluate(prices.shift(),prices,data,'2022-02',True)
    reduced,_=replay(prices[lab.NAMES].shift(),prices[lab.NAMES],
                     data[lab.NAMES],'2022-02',True)
    print('five ETFs on same monthly data',round(reduced.iloc[-1],2))
    for n in [3,4,5]:
        assert not allocate(np.full((12,5),-.01),n).any()
    print('Prefix and all-negative signal checks passed')
