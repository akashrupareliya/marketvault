"""Small portable command interface; all output is JSON, failures exit nonzero."""
import argparse
import json
import sys
from .service import MarketVault
from .analytics import reference_backtest


def main():
    p=argparse.ArgumentParser(description='MarketVault — range first, options only when selectively available')
    p.add_argument('--data-dir');sub=p.add_subparsers(dest='command',required=True)
    for name in ['init','doctor','providers']:sub.add_parser(name)
    c=sub.add_parser('coverage');c.add_argument('--symbol')
    c=sub.add_parser('plan');c.add_argument('symbol');c.add_argument('--session',required=True);c.add_argument('--as-of');c.add_argument('--all-days',action='store_true');c.add_argument('--refresh',action='store_true')
    c=sub.add_parser('plan-file',help='Offline range from your daily CSV and provenance JSON')
    c.add_argument('symbol');c.add_argument('--file',required=True);c.add_argument('--provenance',required=True)
    c.add_argument('--session',required=True);c.add_argument('--as-of',required=True);c.add_argument('--all-days',action='store_true')
    c=sub.add_parser('download');c.add_argument('symbol');c.add_argument('--asset',choices=['stocks','options'],default='stocks');c.add_argument('--start',required=True);c.add_argument('--end',required=True);c.add_argument('--plan-id')
    c=sub.add_parser('query');c.add_argument('dataset');c.add_argument('--start');c.add_argument('--end');c.add_argument('--limit',type=int,default=100);c.add_argument('--timeframe',default='1m');c.add_argument('--output')
    c=sub.add_parser('chain');c.add_argument('dataset');c.add_argument('--at',required=True);c.add_argument('--plan-id',required=True);c.add_argument('--require-delta',action='store_true')
    c=sub.add_parser('backtest');c.add_argument('dataset')
    c=sub.add_parser('serve');c.add_argument('--host',default='127.0.0.1');c.add_argument('--port',type=int,default=8765)
    sub.add_parser('mcp');a=p.parse_args()
    try:
        if a.command=='serve':
            import uvicorn
            from .api import create_app
            uvicorn.run(create_app(a.data_dir,remote=a.host not in ['127.0.0.1','localhost','::1']),host=a.host,port=a.port);return
        if a.command=='mcp':
            from .mcp_server import build_server
            build_server(a.data_dir).run();return
        v=MarketVault(a.data_dir)
        if a.command=='init':result={'status':'initialized','data_dir':str(v.root)}
        elif a.command=='doctor':result=v.store.doctor()
        elif a.command=='providers':result=v.providers()
        elif a.command=='coverage':result=v.coverage(a.symbol)
        elif a.command=='plan':result=v.plan(a.symbol,a.session,a.as_of,weekday=not a.all_days,refresh=a.refresh)
        elif a.command=='plan-file':
            from pathlib import Path
            import hashlib
            import pandas as pd
            source=Path(a.file)
            raw=source.read_bytes()
            provenance=json.loads(Path(a.provenance).read_text(encoding='utf-8'))
            if not isinstance(provenance,dict) or not provenance.get('source') or not provenance.get('adjustment'):
                raise ValueError('Provenance requires source and adjustment; use unknown when unverified')
            provenance=dict(provenance,input_file_sha256=hashlib.sha256(raw).hexdigest(),access='local_file_no_network')
            from io import BytesIO
            result=v.plan_from_daily(pd.read_csv(BytesIO(raw)),a.symbol.strip().upper(),a.session,a.as_of,provenance,weekday=not a.all_days)
        elif a.command=='download':result=v.download_stocks(a.symbol,a.start,a.end) if a.asset=='stocks' else v.download_options(a.plan_id,a.start,a.end)
        elif a.command=='chain':result=v.get_option_chain(a.dataset,a.at,a.plan_id,a.require_delta)
        elif a.command=='backtest':result=reference_backtest(v.get_stock_bars(a.dataset,limit=100000,timeframe='5m'))
        elif a.command=='query':
            d=v.get_stock_bars(a.dataset,a.start,a.end,a.timeframe,a.limit)
            if a.output:
                d.to_parquet(a.output,index=False) if a.output.endswith('.parquet') else d.to_csv(a.output,index=False)
                result={'output':a.output,'rows':len(d)}
            else:result=json.loads(d.to_json(orient='records',date_format='iso'))
        print(json.dumps(result,indent=2,default=str,allow_nan=False))
    except Exception as exc:
        print(json.dumps({'error':getattr(exc,'code',type(exc).__name__),'message':str(exc),'fabricated_data':False}),file=sys.stderr);sys.exit(1)

if __name__=='__main__':main()
