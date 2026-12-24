"""Offline Portfolio C. No broker, network, credentials or order routing.
Run python portfolio_c.py PTA_DIRECTORY YYYY-MM-DD YYYY-MM
Also requires monthly.csv, stocks.csv and growth.csv per long_only.md.
Use only a snapshot verifiably captured by the cutoff. See portfolio_c.md.
"""
import json
from pathlib import Path
import sys
import math
import numpy as np
import pandas as pd
import long_only as base
from forward_pair import replay, weights


def number(x):
    return type(x) in (float,int) and math.isfinite(x)


def signals(root, cutoff):
    root=Path(root).resolve()
    cutoff=pd.Timestamp(cutoff, tz='UTC')+pd.Timedelta(days=1)-pd.Timedelta(nanoseconds=1)

    def read(name):
        path=(root/name).resolve()
        if not path.is_relative_to(root):
            raise ValueError('Unsafe path')
        if not path.exists():
            return {}
        return json.loads(path.read_text(encoding='utf8'))

    def fresh(x,days):
        if not isinstance(x,str) or not x.strip():
            return False
        try:
            stamp=pd.Timestamp(x)
            if stamp.tzinfo is None:
                stamp=stamp.tz_localize('UTC')
            return pd.Timedelta(0)<=cutoff-stamp<=pd.Timedelta(days=days)
        except (ValueError,TypeError,OverflowError):
            return False

    picks=read('propicks.json')
    screens=picks.get('screens',{})
    valid_picks=(fresh(picks.get('lastUpdated') or picks.get('updated'),45) and isinstance(screens,dict)
                 and any(isinstance(v,list) and v for v in screens.values()))
    research=read('pro-research.json').get('tickers',{})
    insider=read('cache/quiver-insider.json')
    flow=read('cache/options-flow.json').get('flows',{})
    s=pd.DataFrame(np.nan,index=base.STOCKS,
                   columns=['revisions','quality','insider','institutions','picks','flow'])
    if fresh(insider.get('scrapedAt'),2):
        for row in insider.get('buys',[]):
            name=row.get('ticker')
            # PTA's normalized reportDate can fall back to transaction date.
            # Require verified raw filing metadata, not just the normalized field.
            if (name in s.index and row.get('isOfficer') is True
                    and fresh(row.get('fileDate'),30) and number(row.get('value'))
                    and row['value']>=10000):
                s.loc[name,'insider']=1 if row['value']>=100000 else .75
    for name in s.index:
        if valid_picks:
            count=sum(name in v for v in screens.values() if isinstance(v,list))
            s.loc[name,'picks']=min(1,count/2)
        r=research.get(name,{})
        if fresh(r.get('extractedAt'),45):
            up,down=r.get('epsRevisionsUp'),r.get('epsRevisionsDown')
            if all(number(x) and x>=0 for x in [up,down]) and up+down>0:
                s.loc[name,'revisions']=up/(up+down)
            vals=[r.get(k+'Rating') for k in ('growth','profitability','cashFlow')]
            upside=r.get('fairValueUpside')
            if number(upside) and all(number(x) and 0<=x<=10 for x in vals):
                s.loc[name,'quality']=.5*np.mean(vals)/10+.5*np.clip(.5+upside/100,0,1)
        d=read('cache/13f-deltas/'+name+'.json')
        if fresh(d.get('scrapedAt'),30):
            funds={}
            for row in d.get('entries',[]):
                if (row.get('fundName') and fresh(row.get('reportPeriod'),160)
                        and number(row.get('deltaShares'))):
                    funds[row['fundName']]=np.sign(row['deltaShares'])
            if len(funds)>=2:
                s.loc[name,'institutions']=.5+.5*np.mean(list(funds.values()))
        f=flow.get(name,{})
        if fresh(f.get('timestamp'),1):
            v=[f.get(k) for k in ('otmVolOIRatio','callPutPremiumRatio','callPutVolumeRatio','highVolOIContracts')]
            if all(number(n) and n>=0 for n in v):
                oi,prem,vol,n=v
                s.loc[name,'flow']=1 if oi>5 or prem>3 or n>=5 else .75 if oi>3 or prem>2 or vol>2 else .5
    if not (s.revisions.notna().any() or s.quality.notna().any()
            or s.insider.notna().any() or s.institutions.notna().any() or s.picks.gt(0).any()):
        raise ValueError('No eligible dated paid signals for this universe')
    return s


def choose(month, cutoff, returns, q, s):
    d=pd.Period(month,'M')
    if pd.Timestamp(cutoff).to_period('M')>=d and not (str(d)=='2026-12' and pd.Timestamp(cutoff)<pd.Timestamp('2026-12-28')):
        raise ValueError('Cutoff must precede allocation')
    r=returns.loc[pd.period_range(d-13,d-2,freq='M'),base.NAMES]
    q=q.loc[q.period<=d-4].sort_values(['ticker','period'])
    if (not np.isfinite(r.values).all() or (r<=-1).any().any()
            or q.duplicated(['ticker','period']).any() or set(q.ticker)!=set(base.STOCKS)
            or (q.groupby('ticker').size()<2).any()):
        raise ValueError('Incomplete base data')
    r=r.reindex(pd.period_range(d-13,d,freq='M'))
    mom,earn,_,_,gold,corr=base.features(r,q)[d]
    # Missing inputs contribute neutral points, not a false negative.
    extra=s.fillna(.5).dot(pd.Series(dict(revisions=15,quality=10,insider=10,
                                         institutions=10,picks=5,flow=5)))
    score=25*mom.rank(pct=True)+20*earn[mom.index].astype(float)+extra[mom.index]
    chosen=[]
    for name in score.sort_values(ascending=False,kind='stable').index:
        group=next(g.split() for g in base.GROUPS if name in g.split())
        if mom[name]<=0 or len(set(chosen)&set(group))>=2:
            continue
        if any(not corr.loc[name,t]<=.8 for t in chosen):
            continue
        chosen.append(name)
        if len(chosen)==4:
            break
    return ' '.join(chosen),int(gold)


def paper(op,cl,book,fee=.0005):
    if not op.index.equals(cl.index) or not op.columns.equals(cl.columns):
        raise ValueError('Unaligned prices')
    for x in (op,cl):
        if not np.isfinite(x.values).all() or (x<=0).any().any():
            raise ValueError('Bad prices')
    for m in op.loc['2026-12-28':].index.strftime('%Y-%m').unique():
        if not set(weights(m,book))<=set(op.columns):
            raise ValueError('Missing holdings')
    return replay(op,cl,book,fee)


if __name__=='__main__':
    root,cutoff,month=sys.argv[1:]
    s=signals(root,cutoff)
    print('Coverage of 37',s.count().to_dict())
    ret=pd.concat([pd.read_csv(x,index_col=0) for x in ('monthly.csv','stocks.csv')],axis=1)/100
    ret.index=pd.PeriodIndex(ret.index,freq='M')
    q=pd.read_csv('growth.csv')
    q.period=pd.PeriodIndex(q.period,freq='M')
    selected=choose(month,cutoff,ret,q,s)
    print('Paper targets',weights(month,{month:selected}))
