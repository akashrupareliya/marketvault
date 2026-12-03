"""Shared SDK used by CLI, HTTP, dashboard and MCP."""
import json
import os
from pathlib import Path
import pandas as pd
from rangeforge.market_data import MarketCache,valid_symbol
from rangeforge.planner import range_plan,select_contracts
from .store import Store
from .providers import Syncster,DataError,REGISTRY


class MarketVault:
    def __init__(self,root=None,provider=None):
        self.root=Path(root or os.environ.get('MARKETVAULT_DATA_DIR','data/marketvault')).resolve()
        self.store=Store(self.root);self.provider=provider or Syncster()
    def plan_from_daily(self,bars,symbol,session,as_of,provenance,**settings):
        result=range_plan(bars,symbol,session,as_of=as_of,provenance=provenance,**settings)
        plans=self.root/'plans';plans.mkdir(exist_ok=True)
        (plans/(result['plan_id']+'.json')).write_text(json.dumps(result,default=str))
        return result
    def plan(self,symbol,session,as_of=None,weekday=True,buffer_atr=.15,min_dte=3,max_dte=7,max_contracts=24,refresh=False):
        symbol=symbol.strip().upper()
        if not valid_symbol(symbol):raise ValueError('Invalid US ticker')
        target=pd.Timestamp(session)
        if target.tz is not None or target!=target.normalize():raise ValueError('Use a session date YYYY-MM-DD')
        now=pd.Timestamp.now('UTC')
        if target>now.tz_convert('America/New_York').tz_localize(None).normalize()+pd.Timedelta(days=7):raise ValueError('Plan at most one week ahead')
        cutoff=pd.Timestamp(as_of) if as_of else min(now,target.tz_localize('America/New_York')+pd.Timedelta(hours=9,minutes=30))
        if cutoff.tz is None or cutoff>now:raise ValueError('Decision time must be timezone-aware and not in the future')
        # Provider download may include later history; range_plan excludes it before calculation.
        frame,meta,status=MarketCache(self.root/'daily').get(symbol,'1d',(target-pd.Timedelta(days=600)).date(),refresh)
        result=range_plan(frame,symbol,session,as_of=cutoff,weekday=weekday,buffer_atr=buffer_atr,min_dte=min_dte,max_dte=max_dte,max_contracts=max_contracts,provenance=meta)
        result['data_status']=status;result['historical_adjustment_warning']='Yahoo history is retrospectively split-adjusted; not a vintage execution-price source. Match adjustment bases before selecting historical strikes.'
        plans=self.root/'plans';plans.mkdir(exist_ok=True);(plans/(result['plan_id']+'.json')).write_text(json.dumps(result,default=str))
        return result
    def load_plan(self,key):
        if len(key)!=64 or any(c not in '0123456789abcdef' for c in key):raise ValueError('Invalid plan handle')
        file=self.root/'plans'/(key+'.json')
        if not file.exists():raise DataError('MISSING_PLAN','Run range planning first')
        return json.loads(file.read_text())
    def download_stocks(self,symbol,start,end):
        if not valid_symbol(symbol):raise ValueError('Invalid ticker')
        request=dict(asset='stocks',symbol=symbol,start=start,end=end,provider=self.provider.name)
        return self._download(request,lambda:self.provider.stock_bars(symbol,start,end))
    def download_options(self,plan_id,start,end):
        plan=self.load_plan(plan_id)
        if pd.Timestamp(start)<pd.Timestamp(plan['as_of']):raise ValueError('Options retrieval window cannot precede the plan decision')
        if pd.Timestamp(start).tz_convert('America/New_York').date()!=pd.Timestamp(plan['session']).date():raise ValueError('Options request must match plan session')
        # Price-basis compatibility cannot be inferred from two provider names.
        if plan['provenance'].get('adjustment')!='unadjusted_verified':
            raise DataError('ADJUSTMENT_UNVERIFIED','Historical strike download requires a verified unadjusted underlying plan; current Yahoo split-adjusted prices cannot silently select historical raw strikes. Import verified daily history to create the plan.')
        request=dict(asset='options',symbol=plan['symbol'],plan_id=plan_id,start=start,end=end,provider=self.provider.name)
        return self._download(request,lambda:self.provider.option_bars(plan,start,end))
    def _download(self,request,fetch):
        # Exact completed requests reuse immutable datasets. Failed jobs are retryable.
        with self.store.db() as db:
            existing=db.execute('SELECT detail FROM jobs WHERE request=? AND state=?',(json.dumps(request),'completed')).fetchone()
        if existing:
            self.store.query(existing[0],limit=1)
            return dict(dataset=existing[0],cache='hit',request=request)
        job=self.store.job(request)
        try:
            frame,meta=fetch();meta['request']=request
            key=self.store.publish(frame,request['asset'],request['symbol'],meta);self.store.finish(job,'completed',key)
            return dict(dataset=key,rows=len(frame),cache='downloaded',provenance=meta,job=job)
        except Exception as exc:
            self.store.finish(job,'failed',f'{type(exc).__name__}: {exc}');raise
    def get_stock_bars(self,dataset,start=None,end=None,timeframe='1m',limit=5000):
        frame=self.store.query(dataset,start,end,limit)
        if timeframe!='1m':
            from .analytics import resample_regular
            frame=resample_regular(frame,int(timeframe.removesuffix('m')))
        return frame
    def get_option_chain(self,dataset,timestamp,plan_id,require_delta=False):
        plan=self.load_plan(plan_id);at=pd.Timestamp(timestamp)
        if at.tz is None or at<pd.Timestamp(plan['as_of']):raise ValueError('Chain time cannot precede plan decision')
        d=self.store.query(dataset,end=(at-pd.Timedelta(minutes=1)+pd.Timedelta(microseconds=1)).isoformat(),limit=100000)
        if len(d)>=100000:raise DataError('ROW_LIMIT','Narrow the dataset before reconstructing a historical chain')
        if 'contract_id' not in d:raise ValueError('Options dataset required')
        # Source bars start at ts; only completed minute bars are known at this clock.
        d=d.sort_values('ts').drop_duplicates('contract_id',keep='last');d['observed_at']=d.ts+pd.Timedelta(minutes=1)
        selected,metadata=select_contracts(d,dict(plan,as_of=at.isoformat()),require_delta=require_delta)
        return dict(contracts=json.loads(selected.to_json(orient='records',date_format='iso')),metadata=dict(metadata,listing_status='trade-observed; not a complete listed chain',quote_status='unavailable',greeks_status='unavailable unless explicitly supplied',staleness_seconds=[float((at-v).total_seconds()) for v in selected.observed_at]))
    def providers(self):return REGISTRY
    def coverage(self,symbol=None):return self.store.coverage(symbol)

