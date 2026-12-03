"""Explicit model estimates and causal aggregation/replay helpers."""
import re
from math import exp,log,sqrt,isfinite
import numpy as np
import pandas as pd
from scipy.stats import norm
from scipy.optimize import brentq
from rangeforge.data import calendar


def parse_occ(value):
    match=re.fullmatch(r'([A-Z0-9. ]{1,6})(\d{6})([CP])(\d{8})',value)
    if not match:raise ValueError('Invalid OSI/OCC symbol')
    root,expiry,right,strike=match.groups();expiration=pd.to_datetime(expiry,format='%y%m%d').date()
    return dict(root=root.strip(),expiry=str(expiration),right=right,strike=int(strike)/1000,
                multiplier=None,deliverable=None,adjusted_status='unknown; root cannot prove standard deliverable')


def price(spot,strike,years,rate,dividend,vol,right='C',style='european',steps=300):
    if not all(isfinite(x) for x in [spot,strike,years,rate,dividend,vol]) or min(spot,strike,years,vol)<=0 or right not in ['C','P']:raise ValueError('Positive finite spot, strike, time and volatility required')
    sign=1 if right=='C' else -1
    if style=='european':
        d1=(log(spot/strike)+(rate-dividend+vol*vol/2)*years)/(vol*sqrt(years));d2=d1-vol*sqrt(years)
        return sign*(spot*exp(-dividend*years)*norm.cdf(sign*d1)-strike*exp(-rate*years)*norm.cdf(sign*d2))
    if style!='american' or not 50<=steps<=2000:raise ValueError('Unsupported model/step count')
    dt=years/steps;u=exp(vol*sqrt(dt));down=1/u;p=(exp((rate-dividend)*dt)-down)/(u-down)
    if not 0<=p<=1:raise ValueError('Unstable binomial inputs')
    spots=spot*u**np.arange(steps,-1,-1)*down**np.arange(steps+1);values=np.maximum(sign*(spots-strike),0)
    for n in range(steps-1,-1,-1):
        values=exp(-rate*dt)*(p*values[:-1]+(1-p)*values[1:]);spots=spot*u**np.arange(n,-1,-1)*down**np.arange(n+1)
        values=np.maximum(values,sign*(spots-strike))
    return float(values[0])


def greeks(*,spot,strike,at,expiry,rate,dividend,vol=None,premium=None,right='C',style='european',inputs_at=None,standard_contract=False):
    now,end=pd.Timestamp(at),pd.Timestamp(expiry)
    if now.tz is None or end.tz is None or end<=now:raise ValueError('Exact future expiry timestamp and timezone required')
    if not standard_contract:raise ValueError('Confirm standard deliverable before pricing; adjusted contracts unsupported')
    if inputs_at is None or pd.Timestamp(inputs_at).tz is None or pd.Timestamp(inputs_at)>now:raise ValueError('Point-in-time rate/dividend/volatility inputs must be dated and not future')
    years=(end-now).total_seconds()/(365*86400)
    def calc(s=spot,v=vol,t=years,r=rate):return price(s,strike,t,r,dividend,v,right,style)
    if vol is None:
        if premium is None or premium<=0:raise ValueError('Actual premium or explicit volatility required')
        try:vol=brentq(lambda v:price(spot,strike,years,rate,dividend,v,right,style)-premium,.01,5,xtol=1e-7)
        except ValueError as exc:raise ValueError('No valid IV root within [0.01,5]; bounds/model may not fit') from exc
    base=calc(v=vol);h=spot*.001;dv=.001;dr=.0001;dt=min(1/365,years/2)
    return dict(price=base,implied_volatility=vol,delta=(calc(s=spot+h,v=vol)-calc(s=spot-h,v=vol))/(2*h),gamma=(calc(s=spot+h,v=vol)-2*base+calc(s=spot-h,v=vol))/h**2,
                vega=(calc(v=vol+dv)-calc(v=vol-dv))/(2*dv)*.01,rho=(calc(v=vol,r=rate+dr)-calc(v=vol,r=rate-dr))/(2*dr)*.01,
                theta=(calc(v=vol,t=years-dt)-base)/(dt*365),status='estimated',model='BSM' if style=='european' else 'CRR-American-300',model_version='1',units='theta/day; vega and rho per percentage point',inputs_at=str(inputs_at),assumptions='Continuous dividend yield supplied explicitly; discrete ex-dividend events not modeled')


def resample_regular(frame,minutes=5):
    if minutes not in [2,3,5,10,15,30,60]:raise ValueError('Unsupported interval')
    d=frame.copy();d['ts']=pd.to_datetime(d.ts,utc=True);d['date']=d.ts.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    rows=[];schedule=calendar(d.date.min(),d.date.max());key='contract_id' if 'contract_id' in d else 'symbol'
    for date,s in schedule.iterrows():
        group=d[(d.ts>=s['open'])&(d.ts<s['close'])].copy()
        if group.empty:continue
        group['bucket']=((group.ts-s['open']).dt.total_seconds()//(minutes*60)).astype(int)
        for (instrument,bucket),bars in group.groupby([key,'bucket']):
            bars=bars.sort_values('ts');start=s['open']+pd.Timedelta(minutes=int(bucket)*minutes);end=min(start+pd.Timedelta(minutes=minutes),s['close'])
            expected=int((end-start).total_seconds()/60)
            complete=len(bars.ts.unique())==expected
            rows.append(dict(ts=end,**{key:instrument},open=bars.open.iloc[0],high=bars.high.max(),low=bars.low.min(),close=bars.close.iloc[-1],volume=bars.volume.sum(),observed_minutes=len(bars),complete=complete,execution_quality='trade_bar_estimate',timestamp_convention='bar_end'))
    return pd.DataFrame(rows)


def replay(frame,as_of):
    at=pd.Timestamp(as_of)
    if at.tz is None:raise ValueError('Timezone required')
    d=frame[frame.ts<=at].sort_values('ts')
    for row in d.to_dict('records'):yield row


def reference_backtest(frame,commission=.01):
    """Single-share causal SMA cross, next open, no profit-quality claim."""
    d=frame.sort_values('ts').copy()
    if len(d)<22:raise ValueError('At least 22 bars required')
    if 'complete' in d and not d.complete.all():raise ValueError('Reference backtest requires complete bars')
    signal=(d.close>d.close.rolling(20).mean()).shift(1).fillna(False).astype(int)
    position=0;cash=0.;trades=0
    for i,row in enumerate(d.itertuples()):
        desired=int(signal.iloc[i])
        if desired!=position:cash-=(desired-position)*row.open+commission;trades+=1;position=desired
    return dict(mark_to_market_pnl=float(cash+position*d.close.iloc[-1]),trades=trades,units='one underlying share',execution='next bar open estimate; no bid/ask or slippage data',status='integration_check_not_strategy_validation')
