"""Offline ETF research. Run python examples/etf_lab.py in the data directory.
Each SYMBOL.data is an ascending unadjusted daily CSV with columns
date,open,close,div,split (ex-date dividend and split multiplier, normally 0,1).
No broker or network calls. Outputs marked-to-market USD values.
"""
import numpy as np
import pandas as pd

NAMES = ['SPY','QQQ','SMH','XLK','GLD']
MODELS = {
    'SPY': [1,0,0,0,0],
    'pair': [0,0,.5,0,.5],
    'defensive': [0,0,.4,0,.6],
    'balanced': [.4,.2,.2,0,.2],
    'sector': [.25,0,.25,.25,.25],
    'barbell': [0,.3,.3,0,.4],
    'growth': [0,.25,.35,.2,.2],
}


def load():
    frames = [pd.read_csv(s+'.data', index_col='date', parse_dates=True) for s in NAMES]
    dates = frames[0].index
    for f in frames:
        if (not dates.equals(f.index) or dates.has_duplicates or not dates.is_monotonic_increasing
                or not np.isfinite(f.values).all() or (f[['open','close','split']]<=0).any().any()
                or (f['div']<0).any()):
            raise ValueError('Invalid or misaligned data')
    # Synthetic shares reinvest distributions at ex-date close, after opening trades.
    def series(key):
        return pd.concat([f[key] for f in frames], axis=1, keys=NAMES)
    closing = series('close')
    factor = (1 + series('div')/closing).cumprod()
    split = series('split').cumprod()
    return series('open')*split*factor.shift(fill_value=1), closing*split*factor


def weights(cl, model, trend):
    w = pd.DataFrame(np.tile(MODELS[model], (len(cl),1)), index=cl.index, columns=NAMES)
    if trend:
        w = w.where(cl > cl.rolling(200).mean(), 0)
    return w


def simulate(op, cl, model, trend, start, end, cost=.0005):
    target = weights(cl, model, trend).shift(1)
    idx = cl.loc[start:end].index
    if len(idx)==0 or target.loc[idx].isna().any().any():
        raise ValueError('Missing history')
    cash, units, orders = 1000., np.zeros(len(NAMES)), 0
    path = []
    prev = None
    for day, opening, closing, w in zip(idx, op.loc[idx].values, cl.loc[idx].values, target.loc[idx].values):
        if prev is None or (model!='SPY' and (day.isocalendar()[:2]!=prev.isocalendar()[:2] if trend else day.month!=prev.month)):
            value = units*opening
            delta = w*(cash+value.sum())-value
            if model != "SPY":
                delta[abs(delta)<10] = 0
            sell = np.maximum(-delta,0)
            cash += sell.sum()*(1-cost)
            buy = np.maximum(delta,0)
            if buy.sum():
                buy *= min(1., cash/(buy.sum()*(1+cost)))
            cash -= buy.sum()*(1+cost)
            units = (value-sell+buy)/opening
            orders += np.count_nonzero(buy+sell>1e-7)
            assert cash >= -1e-7 and units.min() >= -1e-7
        path.append(cash+units@closing)
        prev = day
    return pd.Series(path,index=idx),orders


def metrics(p):
    a = np.r_[1000.,p.values]
    r = a[1:]/a[:-1]-1
    years = ((p.index[-1]-p.index[0]).days+1)/365.2425
    return np.round([a[-1],100*((a[-1]/1000)**(1/years)-1) if years>=1 else np.nan,
                     100*(a/np.maximum.accumulate(a)-1).min(),
                     np.sqrt(252)*r.mean()/r.std() if r.std() else 0],2)


def validate(op,cl):
    for start,end in [('2018','2025'),('2026','2026-11'),('2018','2026-11')]:
        for cost in [.0005,.002]:
            for model in ['SPY','defensive']:
                p,n=simulate(op,cl,model,model!='SPY',start,end,cost)
                print(start,end,cost,model,*metrics(p),n)
                if start=='2018' and end=='2026-11' and cost==.0005:
                    print((p.groupby(p.index.year).last().pipe(lambda x:x/x.shift(fill_value=1000)-1)*100).round(1).tolist())

def forward(op, cl):
    """Replay frozen rules from the first session of the forward period."""
    start = '2026-12-28'
    if cl.index[-1] < pd.Timestamp(start) or cl.index[0] > pd.Timestamp('2026-02-01'):
        raise ValueError('Need warm-up and forward data')
    for fee in [.0005,.002]:
        for name in ['SPY','defensive']:
            path,n = simulate(op,cl,name,name=='defensive',start,cl.index[-1],fee)
            print(cl.index[-1],fee,name,'equity',round(path.iloc[-1],2),
                  'drawdown %',metrics(path)[2],'orders',n)
    print('Next weekly target before $10 trade threshold',
          weights(cl,'defensive',True).iloc[-1].to_dict())


if __name__=='__main__':
    import sys
    op,cl = load()
    if sys.argv[1:] == ['forward']:
        forward(op,cl)
    elif sys.argv[1:] == ['validate']:
        validate(op,cl)
    else:
        print('model trend final CAGR% drawdown% Sharpe orders')
        for name in MODELS:
            for trend in ([False] if name=='SPY' else [False,True]):
                p,n = simulate(op,cl,name,trend,*sys.argv[1:3])
                print(name, trend, *metrics(p), n)
