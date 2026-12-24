"""Paper only. Run python forward_pair.py alongside etf_lab.py and long_only.py.
Use etf_lab's five .data inputs from Jan 2026 and each direct holding's
.data over at least the forward range. Later B targets in targets.csv:
month,stocks,gold (YYYY-MM, space-separated tickers, 0 or 1)."""
import numpy as np
import pandas as pd
import etf_lab as a
import long_only as b

START='2026-12-28'
FROZEN={'2026-12':('CSCO AMGN MRK XOM',0),'2027-01':('AMGN TRV PG VZ',0)}


def next_target(month, returns, quarters):
    """As-of data only. Monthly returns are decimal, quarterly growth in %.
    Supply long_only.NAMES and quarterly schema from long_only.md."""
    d=pd.Period(month,'M')
    r=returns.loc[pd.period_range(d-13,d-2,freq='M'),b.NAMES].copy()
    q=quarters.loc[quarters.period<=d-4].sort_values(['ticker','period'])
    if not np.isfinite(r.values).all() or (r<=-1).any().any() or q.duplicated(['ticker','period']).any():
        raise ValueError('Invalid signal data')
    if set(q.ticker)!=set(b.STOCKS) or (q.groupby('ticker').size()<2).any():
        raise ValueError('Incomplete growth history')
    # The feature function excludes both trailing calendar slots.
    r=r.reindex(pd.period_range(d-13,d,freq='M'))
    w=b.targets(b.features(r,q)[d],'capped_earnings')
    return ' '.join(s for s in b.STOCKS if w[s]>0),int(w.GLD>0)


def weights(month,book):
    names,gold=book[month]
    names=names.split()
    if (len(names)>4 or len(set(names))!=len(names) or not set(names)<=set(b.STOCKS)
            or gold not in (0,1) or any(len(set(names)&set(g.split()))>2 for g in b.GROUPS)):
        raise ValueError('Invalid monthly targets')
    return {'SPY':.5,'GLD':.1*gold,**dict.fromkeys(names,.1)}


def replay(op,cl,book,fee):
    dates=cl.loc[START:].index
    if not len(dates) or dates[0]!=pd.Timestamp(START):
        raise ValueError('Missing first session')
    cash=1000.
    units=np.zeros(len(op.columns))
    prev=None
    path=[]
    for day in dates:
        month=day.strftime('%Y-%m')
        if month!=prev:
            w=pd.Series(weights(month,book)).reindex(op.columns,fill_value=0).values
            price=op.loc[day].values
            held=units*price
            change=w*(cash+held.sum())-held
            buy,sell=change.clip(min=0),(-change).clip(min=0)
            cash+=sell.sum()*(1-fee)
            if buy.sum():
                buy*=min(1,cash/(buy.sum()*(1+fee)))
            cash-=buy.sum()*(1+fee)
            units=(held+buy-sell)/price
            assert cash>=-1e-7 and units.min()>=-1e-7
        prev=month
        path.append(cash+units@cl.loc[day].values)
    return pd.Series(path,index=dates)


def main():
    op,cl=a.load()
    dates=cl.loc[START:].index
    if dates.empty or len(cl.loc[:START])<201:
        raise ValueError('Insufficient history')
    book=FROZEN.copy()
    if dates[-1]>=pd.Timestamp('2027-02-01'):
        for row in pd.read_csv('targets.csv',keep_default_na=False).itertuples():
            if row.month in book:
                raise ValueError('Never overwrite frozen targets')
            book[row.month]=(row.stocks,row.gold)
    stocks=set().union(*(weights(m,book) for m in dates.strftime('%Y-%m').unique()))
    bo,bc=op.loc[dates,['SPY','GLD']].copy(),cl.loc[dates,['SPY','GLD']].copy()
    for s in sorted(stocks-set(bo.columns)):
        f=pd.read_csv(s+'.data',index_col='date',parse_dates=True).loc[START:]
        if (not f.index.equals(dates) or not np.isfinite(f.values).all()
                or (f[['open','close','split']]<=0).any().any() or (f['div']<0).any()):
            raise ValueError('Invalid data for '+s)
        split=f.split.cumprod()
        factor=(1+f['div']/f.close).cumprod()
        bo[s]=f.open*split*factor.shift(fill_value=1)
        bc[s]=f.close*split*factor
    for fee in (.0005,.002):
        spy=a.simulate(op,cl,'SPY',False,START,dates[-1],fee)[0]
        pa=a.simulate(op,cl,'defensive',True,START,dates[-1],fee)[0]
        pb=replay(bo,bc,book,fee)
        for label,p in [('SPY',spy),('A',pa),('B',pb)]:
            print(dates[-1].date(),fee,label,'USD CAGR% DD% Sharpe',a.metrics(p),
                  'excess_pp',round((p.iloc[-1]-spy.iloc[-1])/10,3))
    print('A next weekly review',a.weights(cl,'defensive',True).iloc[-1].to_dict())
    print('B last rebalance targets',weights(dates[-1].strftime('%Y-%m'),book))


if __name__=='__main__':
    main()
