"""Offline bearish overlay on V1 cash protection. Run python bearish_v2.py
with bidirectional.py inputs and vix.csv (date,vix, FRED VIXCLS closes).
Research only. Rejected versus cash on 2019-01 to 2026-11 data.
No margin, live execution or short sales. All decisions use completed sessions.
"""
import numpy as np
import pandas as pd
import bidirectional as b


def indicators(cl,vix):
    x=cl[['SPY','QQQ','IWM']]
    fast=x.rolling(50).mean()
    slow=x.rolling(200).mean()
    diff=x.diff()
    up=diff.clip(lower=0).ewm(alpha=1/14,adjust=False).mean()
    down=(-diff.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    rsi=100*up/(up+down)
    macd=x.ewm(span=12,adjust=False).mean()-x.ewm(span=26,adjust=False).mean()
    momentum=(rsi<45)&(macd<macd.ewm(span=9,adjust=False).mean())
    vol=cl.iloc[:,-3:].pct_change().rolling(14).std()
    return (fast<slow).values,momentum.values,x.values,vol.values,vix.loc[cl.index].values


def schedule(op,cl,weak,ind,hold=5,window=20,minimum=20,align=True):
    trend,momentum,x,vol,vix=ind
    broken=x<pd.DataFrame(x).rolling(window).min().shift().values
    target=np.zeros_like(x)
    active=np.zeros(3)
    age=0
    events=[]
    for i,d in enumerate(cl.index):
        if d.year<2019:
            continue
        j=i-1
        if d.isocalendar()[:2]!=cl.index[j].isocalendar()[:2] or i==cl.index.searchsorted('2019'):
            flags=weak[i]
        if active.any():
            value=(cl.iloc[j,-3:].values/entry*active).sum()/active.sum()
            peak=max(peak,value)
            if (age>=hold or flags.sum()<2 or vix[j]>=40 or vix[j]<minimum
                    or value<=peak*(1-stop)):
                active=np.zeros(3)
                continue
        elif flags.sum()>=2 and minimum<=vix[j]<40:
            selected=flags & broken[j] & momentum[j]
            if align:
                selected &= trend[j]
            if selected.any():
                size=.2 if flags.all() else .1
                active=selected*size/selected.sum()
                peak=1.
                entry=op.iloc[i,-3:].values
                stop=2*vol[j,selected].mean()
                age=0
                events.append(d)
        target[i]=active
        age+=1
    return target,events


def replay(op,cl,sig,t,start='2019',fee=.0005):
    blocks,weak=sig
    cash,units,prev=1000.,np.zeros(9),None
    path={}
    for i,d in enumerate(cl.index):
        if d<pd.Timestamp(start):
            continue
        week=prev is None or d.isocalendar()[:2]!=prev.isocalendar()[:2]
        if week:
            defensive,flags=blocks[i,1],weak[i]
        normal=week or prev.month!=d.month
        if normal or not np.array_equal(t[i],t[i-1]):
            price=op.iloc[i].values
            value=units*price
            total=cash+value.sum()
            w=value/total
            if normal:
                w[:5]=b.blend.BASE @ np.stack([blocks[i,0],defensive,blocks[i,2]])
                if flags.sum()>=2:
                    w[:4]=0
            w[-3:]=t[i]
            delta=w*total-value
            delta[(abs(delta)<10)&(w>0)]=0
            buy,sell=delta.clip(min=0),(-delta).clip(min=0)
            cash+=sell.sum()*(1-fee)
            if buy.sum():
                buy*=min(1.,cash/((1+fee)*buy.sum()))
            cash-=buy.sum()*(1+fee)
            units=(value-sell+buy)/price
            assert cash>=-1e-7 and units.min()>=-1e-7
            assert not (units[-3:].sum()>1e-7 and units[:4].sum()>1e-7)
        path[d]=cash+units@cl.iloc[i].values
        prev=d
    return pd.Series(path)


if __name__=='__main__':
    op,cl=b.data()
    vix=pd.read_csv('vix.csv',index_col=0,parse_dates=True).vix.loc[cl.index]
    assert vix.gt(0).all()
    sig=b.signals(cl)
    ind=indicators(cl,vix)
    for opts in [{},{'hold':3},{'hold':10},{'window':10},{'minimum':15},{'align':False}]:
        t,events=schedule(op,cl,sig[1],ind,**opts)
        print(opts,len(events),'entries',int((t.sum(1)>0).sum()),'sessions')
        for fee in [.0005,.002]:
            cash=b.replay(op,cl,sig,'2019','cash',fee)[0]
            pd.testing.assert_series_equal(replay(op,cl,sig,t*0,fee=fee),cash)
            p=replay(op,cl,sig,t,fee=fee)
            print(fee,b.lab.metrics(p),round(p.iloc[-1]-cash.iloc[-1],2))
            if not opts and fee==.0005:
                print('entry dates',[str(d.date()) for d in events])
                gross=[]
                for d in events:
                    i=cl.index.get_loc(d)
                    j=i
                    while j<len(t) and t[j].sum():
                        j+=1
                    finish=op.iloc[j,-3:] if j<len(t) else cl.iloc[-1,-3:]
                    gross.append(((finish/op.iloc[i,-3:]-1)@t[i])/t[i].sum())
                print('Gross entry basket wins, median',sum(r>0 for r in gross),np.median(gross))
                for path in (cash,p):
                    print(((path.groupby(path.index.year).last().pipe(lambda a:a/a.shift(fill_value=1000))-1)*100).round(3).to_dict())
                print('2026',b.lab.metrics(replay(op,cl,sig,t,'2026')))
                cutoff=cl.loc[:'2024']
                short=schedule(op.loc[cutoff.index],cutoff,b.signals(cutoff)[1],indicators(cutoff,vix))[0]
                np.testing.assert_array_equal(t[:len(short)],short)
