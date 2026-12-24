"""Long-only monthly research. See long_only.md for data and assumptions."""
import numpy as np
import pandas as pd

GROUPS = [
    'AAPL CRM CSCO IBM INTC MSFT NVDA AMZN GOOGL META AVGO',
    'AMGN JNJ MRK UNH LLY', 'AXP GS JPM TRV V', 'BA CAT HON MMM DOW',
    'CVX XOM', 'DIS HD KO MCD NKE PG WMT COST', 'VZ']
STOCKS = ' '.join(GROUPS).split()
NAMES = ['SPY','GLD']+STOCKS
MODES = ['SPY','momentum','earnings','breakout','combined','no_limits','no_cash','full','capped_earnings','guarded_earnings']


def load():
    data=pd.concat([pd.read_csv(f,index_col=0) for f in ('monthly.csv','stocks.csv')],axis=1)[NAMES]/100
    data.index=pd.PeriodIndex(data.index,freq='M')
    if not data.index.equals(pd.period_range('2021-01','2026-11',freq='M')) or not np.isfinite(data.values).all() or (data<=-1).any().any():
        raise ValueError('Check monthly inputs')
    q=pd.read_csv('growth.csv')
    q.period=pd.PeriodIndex(q.period,freq='M')
    if q.duplicated(['ticker','period']).any() or set(q.ticker)!=set(STOCKS):
        raise ValueError('Check earnings coverage')
    return data,q.sort_values(['ticker','period'])


def features(data,q,lag=3):
    nav=(1+data).cumprod()
    # Both year-on-year rates must be positive and improve from last quarter.
    growth=q[['revenue','eps']]
    strong=(growth.gt(0)&growth.gt(growth.groupby(q.ticker).shift())).all(axis=1)
    quality=pd.Series(strong.values,index=pd.MultiIndex.from_frame(q[['period','ticker']])).unstack()
    grid=pd.period_range(data.index[0],data.index[-1],freq='M')
    quality=quality.astype("boolean").reindex(grid).ffill(limit=3).fillna(False).astype(bool)
    out={}
    for i in range(13,len(data)):
        d=data.index[i]
        h=nav.iloc[:i-1]
        price=h.iloc[-1]
        # Twelve completed returns ending one full month before entry.
        annual=(1+data.iloc[i-13:i-1]).prod()-1
        half=price/h.iloc[-7]-1
        mom=(annual+half)/2
        relative=h.div(h.SPY,axis=0)
        breakout=(relative.iloc[-1]>relative.iloc[-7:-1].max())&(price>h.iloc[-7:-1].max())
        breadth=(price[STOCKS]>h[STOCKS].tail(10).mean()).mean()
        trend=price>h.tail(10).mean()
        risk=(int(trend.SPY)+int(breadth>=.5))/2
        corr=data.iloc[i-13:i-1][STOCKS].corr()
        out[d]=(mom[STOCKS].sort_values(ascending=False),quality.loc[d-1-lag],
                breakout,risk,trend.GLD,corr)
    return out


def targets(f,mode,exclude=()):
    mom,earn,br,risk,gold,corr=f
    w=pd.Series(0.,index=NAMES)
    if mode=='SPY':
        w.SPY=1
        return w
    if mode not in ('full','no_limits','guarded_earnings'):
        risk=1
    w.SPY=.5*risk
    w.GLD=.1*gold
    mom=mom.drop(list(exclude))
    rank=mom.rank(pct=True)
    if mode in ('earnings','combined','no_cash','no_limits','full','capped_earnings','guarded_earnings'):
        rank+=.4*earn[mom.index]
    if mode in ('breakout','combined','no_cash','no_limits','full'):
        rank+=.4*br[mom.index]
    chosen=[]
    for s in rank.sort_values(ascending=False,kind='stable').index:
        if len(chosen)>=4:
            break
        if mom[s]<=0:
            continue
        if mode in ('no_cash','full','capped_earnings','guarded_earnings'):
            group=next(g.split() for g in GROUPS if s in g.split())
            if len(set(chosen)&set(group))>=2 or (chosen and corr.loc[s,chosen].max()>.8):
                continue
        chosen.append(s)
        w[s]=.1*risk
    assert w.min()>=0 and w.sum()<=1.000001
    return w


def run(data,plan,mode,start='2022-02',cost=.0005,exclude=()):
    cash=1000.
    holdings=np.zeros(len(NAMES))
    log=[]
    for d,r in data.loc[start:].iterrows():
        w=targets(plan[d],mode,exclude)
        delta=w.values*(cash+holdings.sum())-holdings
        if mode=='SPY' and log:
            delta[:]=0
        sell,buy=(-delta).clip(min=0),delta.clip(min=0)
        cash+=sell.sum()*(1-cost)
        if buy.sum():
            buy*=min(1,cash/(buy.sum()*(1+cost)))
        cash-=buy.sum()*(1+cost)
        holdings+=buy-sell
        assert cash>=-1e-7 and holdings.min()>=-1e-7
        idle=cash/(cash+holdings.sum())
        holdings*=1+r.values
        log.append((d,cash+holdings.sum(),idle,(sell+buy).sum()*cost))
    return pd.DataFrame(log,columns=['month','value','cash','fees']).set_index('month')


def stats(log):
    a=np.r_[1000,log.value]
    r=a[1:]/a[:-1]-1
    return np.round([a[-1],100*((a[-1]/1000)**(12/len(log))-1),
        100*(a/np.maximum.accumulate(a)-1).min(),np.sqrt(12)*r.mean()/r.std(),
        100*log.cash.mean(),log.fees.sum()],2)


if __name__=='__main__':
    data,q=load()
    f=features(data,q)
    print('model USD CAGR% DD% Sharpe cash% feesUSD 2026freshUSD')
    for m in MODES:
        log=run(data,f,m)
        print(m,*stats(log),round(run(data,f,m,'2026-01').value.iloc[-1],2))
        if m in ('SPY','full','earnings','guarded_earnings','capped_earnings'):
            print(((log.value.groupby(log.index.year).last().pipe(lambda x:x/x.shift(fill_value=1000))-1)*100).round(2).to_dict())
    for lag in (3,5):
        plan=features(data,q,lag)
        for fee in (.0005,.002):
            for m in ['SPY','full','momentum','earnings','capped_earnings','guarded_earnings']:
                print(lag,fee,m,*stats(run(data,plan,m,cost=fee)))
    cut=data.loc[:'2024-12']
    early=features(cut,q[q.period<=cut.index[-1]])
    pd.testing.assert_frame_equal(run(cut,early,'full'),run(data,f,'full').loc[:'2024-12'])
    print('Prefix test passed')
    for plan in f.values():
        for m in ['capped_earnings','guarded_earnings','full']:
            w=targets(plan,m)
            names=w[STOCKS][w[STOCKS]>0].index
            assert w[STOCKS].max()<=.1 and len(names)<=4
            assert all(w[g.split()].sum()<=.2 for g in GROUPS)
            assert all(plan[-1].loc[s,t]<=.8 for s in names for t in names if s!=t)
    print('Direct position, group and correlation checks passed')
    for m in ['momentum','earnings','capped_earnings','guarded_earnings','full']:
        base=run(data,f,m)
        pd.testing.assert_frame_equal(run(cut,early,m),base.loc[:'2024-12'])
        narrower=run(data,f,m,exclude='NVDA AMZN GOOGL META AVGO LLY COST XOM'.split())
        bench=run(data,f,'SPY')
        def relative(p):
            return p.value/p.value.shift(fill_value=1000)
        excess=np.log(relative(base)/relative(bench))
        print(m,'narrower USD',round(narrower.value.iloc[-1],2),
              'rolling 36m wins',round(100*(excess.rolling(36).sum().dropna()>0).mean(),1),
              'ex 2025 USD',round(1000*relative(base)[base.index.year!=2025].prod(),2))
