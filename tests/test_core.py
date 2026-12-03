"""Labeled synthetic fixtures only: no fixtures are used by normal application paths."""
import asyncio
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from rangeforge.data import calendar
from rangeforge.planner import range_plan,select_contracts
from marketvault.store import Store
from marketvault.providers import DataError,RangeFile,Syncster
from marketvault.service import MarketVault
from marketvault.analytics import greeks,price,parse_occ,resample_regular,reference_backtest,replay
from marketvault.api import create_app


def daily_fixture():
    days=calendar('2024-01-01','2025-06-12').index
    close=100+np.arange(len(days))*.03
    return pd.DataFrame(dict(date=days.strftime('%Y-%m-%d'),open=close-.1,high=close+1,low=close-1,close=close,volume=1000.))

def plan_fixture():
    return range_plan(daily_fixture(),'QQQ','2025-06-10',as_of='2025-06-10T13:30:00Z',provenance={'source':'TEST FIXTURE','adjustment':'unadjusted_verified'})

def minutes_fixture():
    t=pd.date_range('2025-06-10T13:30:00Z',periods=390,freq='min')
    return pd.DataFrame(dict(ts=t,symbol='QQQ',open=100.,high=101.,low=99.,close=100.5,volume=10.))


def test_planner_excludes_future_and_calibrates_only_past():
    d=daily_fixture();a=plan_fixture();d.loc[d.date>='2025-06-10',['open','high','low','close']]=10000
    b=range_plan(d,'QQQ','2025-06-10',as_of='2025-06-10T13:30:00Z',provenance={'source':'TEST FIXTURE','adjustment':'unadjusted_verified'})
    assert a==b and a['lower']<a['anchor']<a['upper'] and a['basis']=='same_weekday'
    assert a['history_end']=='2025-06-09' and a['samples']>=20
    with pytest.raises(ValueError,match='trading session'):range_plan(d,'QQQ','2025-06-08',as_of='2025-06-08T12:00:00Z')
    with pytest.raises(ValueError,match='stale'):range_plan(d[d.date<'2025-06-09'],'QQQ','2025-06-10',as_of='2025-06-10T13:30:00Z')


def test_select_only_evidenced_nearby_contracts():
    p=plan_fixture();price=p['anchor']
    d=pd.DataFrame([dict(contract_id=str(i),underlying='QQQ',right='C',strike=k,expiry='2025-06-13',observed_at=at) for i,k,at in [(0,price,'2025-06-10T13:29:00Z'),(1,price+50,'2025-06-10T13:29:00Z'),(2,price,'2025-06-10T13:31:00Z')]])
    selected,meta=select_contracts(d,p);assert selected.contract_id.tolist()==['0'] and meta['completeness']=='observed_only'
    with pytest.raises(ValueError,match='delta unavailable'):select_contracts(d,p,require_delta=True)
    d['delta']=.6;d['greeks_at']='2025-06-10T13:31:00Z'
    assert select_contracts(d,p,require_delta=True)[0].empty


def test_store_duplicate_recovery_integrity_and_quota(tmp_path):
    s=Store(tmp_path);f=minutes_fixture();key=s.publish(f,'stocks','QQQ',{'source':'TEST FIXTURE'})
    assert key==s.publish(pd.concat([f,f]),'stocks','QQQ',{'source':'TEST FIXTURE'})
    assert len(s.coverage('QQQ'))==1 and len(s.query(key,limit=2))==2
    conflict=f.iloc[:1].copy();conflict['volume']=11
    with pytest.raises(DataError,match='Conflicting'):s.publish(pd.concat([f,conflict]),'stocks','QQQ',{})
    assert list((tmp_path/'quarantine').glob('*.json'))
    (s.files/(key+'.parquet')).write_bytes(b'corrupt')
    with pytest.raises(DataError,match='integrity'):s.query(key)
    assert s.publish(f,'stocks','QQQ',{'source':'TEST FIXTURE'})==key
    assert not s.doctor()['corrupt_snapshots']
    with pytest.raises(DataError,match='quota'):Store(tmp_path/'tiny',quota=1).publish(f,'stocks','QQQ',{})


def test_failed_job_retry_and_no_duplicate_network(tmp_path):
    class Provider:
        name='TEST FIXTURE'
        calls=0
        def stock_bars(self,*args):
            self.calls+=1
            if self.calls==1:raise ConnectionError('test interruption')
            return minutes_fixture(),{'source':'TEST FIXTURE'}
    provider=Provider();v=MarketVault(tmp_path,provider)
    with pytest.raises(ConnectionError):v.download_stocks('QQQ','2025-06-10T13:30Z','2025-06-10T20:00Z')
    assert v.store.doctor()['jobs'][0][1]=='failed'
    result=v.download_stocks('QQQ','2025-06-10T13:30Z','2025-06-10T20:00Z')
    assert v.download_stocks('QQQ','2025-06-10T13:30Z','2025-06-10T20:00Z')['cache']=='hit' and provider.calls==2
    assert len(v.store.query(result['dataset']))==390


def test_early_close_dst_aggregation_and_gaps():
    rows=[]
    for date,session in calendar('2025-11-28','2025-11-28').loc['2025-11-28':'2025-11-28'].iterrows():
        for t in pd.date_range(session['open'],session['close']-pd.Timedelta(minutes=1),freq='min'):rows.append(dict(ts=t,symbol='QQQ',open=1.,high=2.,low=.5,close=1.,volume=1.))
    f=pd.DataFrame(rows);five=resample_regular(f);assert len(five)==42 and five.complete.all()
    assert not resample_regular(f.iloc[1:]).complete.all()
    assert calendar('2025-03-10','2025-03-10').loc['2025-03-10']['open'].hour==13
    assert calendar('2025-03-07','2025-03-07').loc['2025-03-07']['open'].hour==14


def test_estimated_pricing_and_input_guards():
    expected=10.450583572185565
    assert price(100,100,1,.05,0,.2)==pytest.approx(expected,abs=1e-9)
    assert price(100,100,1,.05,0,.2,style='american')==pytest.approx(expected,abs=.015)
    args=dict(spot=100,strike=100,at='2025-01-01T00:00Z',expiry='2026-01-01T00:00Z',rate=.05,dividend=0,inputs_at='2025-01-01T00:00Z',standard_contract=True)
    g=greeks(**args,premium=expected);assert g['implied_volatility']==pytest.approx(.2,abs=1e-6) and g['status']=='estimated'
    assert g['delta']==pytest.approx(.63683,abs=1e-4)
    with pytest.raises(ValueError,match='Point-in-time'):greeks(**dict(args,inputs_at='2026-01-01T00:00Z'),vol=.2)
    with pytest.raises(ValueError,match='deliverable'):greeks(**dict(args,standard_contract=False),vol=.2)
    assert parse_occ('QQQ   250613C00500000')['strike']==500


def test_replay_never_exposes_future_and_reference_next_open():
    f=resample_regular(minutes_fixture());cut=f.ts.iloc[4]
    assert len(list(replay(f,cut)))==5
    assert reference_backtest(f)['status']=='integration_check_not_strategy_validation'
    with pytest.raises(ValueError):list(replay(f,'2025-06-10'))


def test_remote_auth_and_bounded_api(tmp_path):
    with pytest.raises(RuntimeError,match='token|TOKEN'):create_app(tmp_path,remote=True)
    client=TestClient(create_app(tmp_path,token='a'*32,remote=True))
    assert client.get('/health').status_code==200
    assert client.get('/v1/providers').status_code==401
    assert client.get('/v1/providers',headers={'Authorization':'Bearer '+'a'*32}).status_code==200
    assert client.get('/v1/providers',headers={'Authorization':'Bearer '+'a'*32,'Origin':'https://evil.invalid'}).status_code==403
    response=client.post('/v1/plans',headers={'Authorization':'Bearer '+'a'*32},json={'symbol':'../bad','session':'2025-06-10'})
    assert response.status_code==422
    assert client.get('/').status_code==200


def test_no_bulk_fallback_or_far_strike_fetch(monkeypatch):
    class Response:
        status_code=200
        headers={}
        def close(self):pass
    monkeypatch.setattr('marketvault.providers.requests.get',lambda *a,**kw:Response())
    with pytest.raises(DataError,match='refusing bulk'):RangeFile('https://example.invalid',100).read(10)
    called=[]
    def unavailable(*a,**kw):called.append(a);raise DataError('PROVIDER_UNAVAILABLE','501')
    monkeypatch.setattr('marketvault.providers.json_get',unavailable)
    with pytest.raises(DataError):Syncster().option_bars(plan_fixture(),'2025-06-10T13:30Z','2025-06-10T14:00Z')
    assert len(called)==1 and '/filter' in called[0][0]


def test_adjustment_blocks_silent_cross_provider_selection(tmp_path):
    v=MarketVault(tmp_path);p=v.plan_from_daily(daily_fixture(),'QQQ','2025-06-10','2025-06-10T13:30Z',{'adjustment':'split_adjusted_ohlcv'})
    with pytest.raises(DataError,match='unadjusted'):v.download_options(p['plan_id'],'2025-06-10T13:30Z','2025-06-10T14:00Z')


def test_mcp_readonly_registration(tmp_path):
    from marketvault.mcp_server import build_server
    server=build_server(tmp_path);tools=asyncio.run(server.list_tools())
    assert {t.name for t in tools}=={'list_providers','check_data_coverage','get_dataset_sample','get_range_plan','get_historical_option_chain'}
    assert all('download' not in t.name for t in tools)


def test_offline_cli_uses_only_local_history(tmp_path, monkeypatch, capsys):
    import sys
    from marketvault.cli import main
    source=tmp_path/'daily.csv';daily_fixture().to_csv(source,index=False)
    provenance=tmp_path/'provenance.json'
    provenance.write_text(json.dumps({'source':'TEST FIXTURE','adjustment':'unknown'}))
    def forbidden(*args,**kwargs):raise AssertionError('Offline planning attempted provider access')
    monkeypatch.setattr('requests.sessions.Session.request',forbidden)
    monkeypatch.setattr('rangeforge.market_data.MarketCache.get',forbidden)
    args=['marketvault','--data-dir',str(tmp_path/'empty-store'),'plan-file','qqq','--file',str(source),'--provenance',str(provenance),'--session','2025-06-10','--as-of','2025-06-10T13:30:00Z']
    monkeypatch.setattr(sys,'argv',args);main()
    result=json.loads(capsys.readouterr().out)
    assert result['symbol']=='QQQ' and result['history_end']=='2025-06-09'
    assert result['provenance']['access']=='local_file_no_network'
    assert MarketVault(tmp_path/'empty-store').load_plan(result['plan_id'])==result
    provenance.write_text('{}')
    with pytest.raises(SystemExit) as failure:main()
    assert failure.value.code==1 and 'Provenance requires' in capsys.readouterr().err
