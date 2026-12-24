"""Local-only PTA snapshot archive and long-only paper screen. See portfolio_sync.md."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np
import pandas as pd
import portfolio_c as c
from forward_pair import next_target

SYMBOL = re.compile('[A-Z]{1,5}')
EXTRA = dict(BE=3, ON=0, GDDY=0, NBIS=0, GD=3, SMCI=0, KMI=5, NFLX=0)


def capture(root, archive, refresh=False):
    """Keep observations separate from vendor dates. Never write into PTA."""
    root, archive = Path(root).resolve(), Path(archive).resolve()
    if archive.is_relative_to(root) or archive.is_relative_to(Path(__file__).resolve().parent):
        raise ValueError('Use a private archive outside the code directories')
    archive.mkdir(mode=0o700,parents=True,exist_ok=True)
    if archive.stat().st_mode & 0o077:
        raise ValueError('Archive must be private (0700)')
    cache=(root/'cache').resolve()  # PTA can mount cache on a separate volume
    with tempfile.TemporaryDirectory(dir=archive) as tmp:
        stage=Path(tmp)/'data'
        stage.mkdir(mode=0o700)
        sources=[root/'propicks.json',root/'pro-research.json',
                 cache/'quiver-insider.json',cache/'options-flow.json']
        deltas=cache/'13f-deltas'
        if deltas.is_symlink():
            raise ValueError('Unexpected symlink')
        sources.extend(p for p in deltas.glob('*.json') if SYMBOL.fullmatch(p.stem))
        count=0
        for p in sources:
            if p.is_symlink():
                raise ValueError('Unexpected symlink')
            if not p.is_file():
                continue
            rel=p.name if p.parent==root else Path('cache')/p.relative_to(cache)
            dest=stage/rel
            dest.parent.mkdir(parents=True,exist_ok=True)
            raw=p.read_bytes()
            if not isinstance(json.loads(raw),dict):
                raise ValueError('Bad snapshot file')
            dest.write_bytes(raw)
            count+=1
        if refresh:
            # Carry over locally refreshed deltas, never reset their source dates.
            past=sorted(p for p in archive.glob('20*') if (p/'manifest.json').is_file())
            if past:
                for src in (past[-1]/'cache/13f-deltas').glob('*.json'):
                    if not SYMBOL.fullmatch(src.stem) or src.is_symlink():
                        continue
                    dest=stage/'cache/13f-deltas'/src.name
                    def stamp_of(p):
                        return json.loads(p.read_text()).get('scrapedAt','') if p.exists() else ''
                    if stamp_of(src)>stamp_of(dest):
                        dest.parent.mkdir(parents=True,exist_ok=True)
                        dest.write_bytes(src.read_bytes())
            tickers=set(c.base.STOCKS)
            tickers.update(p.stem for p in (stage/'cache/13f-deltas').glob('*.json')
                           if SYMBOL.fullmatch(p.stem) and p.stem!='ZZZZZ')
            (stage/'watch.json').write_text(json.dumps(sorted(tickers)))
            refreshed=subprocess.run(['node',str(Path(__file__).with_name('refresh_quiver.cjs')),
                            str(root),str(stage)],check=False,timeout=900).returncode==0
        if not count and not (refresh and refreshed):
            raise ValueError('Empty capture')
        stamp=datetime.now(timezone.utc).isoformat(timespec='microseconds')
        (stage/'manifest.json').write_text(json.dumps(dict(observed=stamp,refresh=refresh and refreshed)))
        saved=archive/stamp.replace(':','-')
        if saved.exists():
            raise FileExistsError(saved)
        stage.rename(saved)
        if refresh and not refreshed:
            raise RuntimeError('Refresh incomplete. Partial snapshot retained, no ranking.')
        return saved


def discover(root,day):
    manifest=json.loads((root/'manifest.json').read_text())
    if pd.Timestamp(manifest['observed']).date()>pd.Timestamp(day).date():
        raise ValueError('Snapshot did not exist on this date')
    def read(p):
        return json.loads(p.read_text()) if p.exists() else {}
    cache=root/'cache'
    names=set(c.base.STOCKS)
    for items in read(root/'propicks.json').get('screens',{}).values():
        names.update(items)
    names.update(read(root/'pro-research.json').get('tickers',{}))
    names.update(p.stem for p in (cache/'13f-deltas').glob('*.json'))
    names.update(x.get('ticker') for x in read(cache/'quiver-insider.json').get('buys',[]))
    universe=sorted(n for n in names if isinstance(n,str) and SYMBOL.fullmatch(n) and n not in ('SPY','GLD'))
    old=c.base.STOCKS
    try:
        c.base.STOCKS=universe
        scores=c.signals(root,day)
    finally:
        c.base.STOCKS=old
    mask=(scores.picks.gt(0)|scores.revisions.gt(.5)|scores.insider.ge(1)|scores.institutions.gt(.5))
    return scores,sorted(set(scores.index[mask])-set(old))


def screen(root,inputs,day,month):
    scores,candidates=discover(root,day)
    print('Candidate count',len(candidates))
    def files(names,axis):
        parts=[pd.read_csv(inputs/n,index_col=0 if axis else None) for n in names if (inputs/n).exists()]
        return pd.concat(parts,axis=axis)
    prices=files(['monthly.csv','stocks.csv','extra.csv'],1)/100
    prices.index=pd.PeriodIndex(prices.index,freq='M')
    q=files(['growth.csv','extra_growth.csv'],0)
    q.period=pd.PeriodIndex(q.period,freq='M')
    d=pd.Period(month,'M')
    q=q[q.period<=d-4].sort_values(['ticker','period'])
    r=prices.reindex(pd.period_range(d-13,d-2,freq='M'))
    base=c.base
    if prices.columns.has_duplicates or q.duplicated(['ticker','period']).any():
        raise ValueError('Duplicate data')
    groups=EXTRA.copy()
    if (inputs/'groups.json').exists():
        groups.update(json.loads((inputs/'groups.json').read_text()))
    eligible=[]
    for n in candidates:
        recent=q[q.ticker==n].tail(2)
        if (n in groups and groups[n] in range(len(base.GROUPS)) and n in r
                and np.isfinite(r[n]).all() and (r[n]>-1).all() and r[n].std()>0
                and len(recent)==2 and recent.period.iloc[-1]>=d-7):
            eligible.append(n)
    print('Eligible count',len(eligible))
    print('Deferred count',len(candidates)-len(eligible))
    old=base.STOCKS,base.NAMES,base.GROUPS
    stocks=base.STOCKS+eligible
    s=scores.loc[stocks]
    if not (s[['revisions','quality','insider','institutions']].notna().any().any() or s.picks.gt(0).any()):
        raise ValueError('No qualifying data after screening')
    control=next_target(month,prices,q[q.ticker.isin(base.STOCKS)])
    qs=q[q.ticker.isin(stocks)]
    if not np.isfinite(r[stocks].corr().values).all():
        raise ValueError('Undefined correlation')
    try:
        # Isolated CLI only. Restore the original A/B universe on every exit.
        base.STOCKS=stocks
        base.NAMES=['SPY','GLD']+stocks
        base.GROUPS=[g+' '+' '.join(n for n in eligible if groups[n]==i) for i,g in enumerate(old[2])]
        paid=c.choose(month,day,prices,qs,s)
        neutral=c.choose(month,day,prices,qs,s*np.nan)
    finally:
        base.STOCKS,base.NAMES,base.GROUPS=old
    return dict(month=month,cutoff=day,universe=len(stocks),coverage=s.count().to_dict(),
                eligible=eligible,deferred=sorted(set(candidates)-set(eligible)),
                B=control,neutral=neutral,C=paid)


if __name__=='__main__':
    os.umask(0o077)
    cli=argparse.ArgumentParser()
    cli.add_argument('pta',type=Path)
    cli.add_argument('archive',type=Path)
    cli.add_argument('--refresh',action='store_true')
    cli.add_argument('--inputs',type=Path)
    args=cli.parse_args()
    root=capture(args.pta,args.archive,args.refresh)
    print('Archived',root)
    today=datetime.now(timezone.utc).date().isoformat()
    if args.inputs:
        result=screen(root,args.inputs,today,str(pd.Period(today,'M')+1))
        out=root/'paper.json'
        with out.open('x') as f:
            json.dump(result,f,indent=2)
        print("Paper ranking saved locally")
    else:
        print('Candidate count',len(discover(root,today)[1]))
