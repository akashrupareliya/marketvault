"""Immutable Parquet snapshots, transactional catalog, and parameterized reads."""
import hashlib
import json
import os
import shutil
import sqlite3
import uuid
from datetime import datetime,timezone
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
from .providers import DataError


def validate(frame,asset):
    d=frame.copy();required={'ts','open','high','low','close','volume'}
    required|={'symbol'} if asset=='stocks' else {'underlying','expiry','right','strike'}
    if not required<=set(d):raise DataError('SCHEMA','Missing required columns')
    if any(pd.Timestamp(value).tz is None for value in d.ts):raise DataError('TIMESTAMP','Timezone-aware timestamps required; naive times are not assumed UTC')
    d['ts']=pd.to_datetime(d.ts,utc=True,errors='raise')
    if d.ts.isna().any():raise DataError('TIMESTAMP','Missing timestamp')
    numeric=['open','high','low','close','volume']
    if not np.isfinite(d[numeric].to_numpy(dtype=float)).all():raise DataError('PRICE','Non-finite values')
    if (d[numeric]<0).any().any() or (d.high<d[['open','low','close']].max(axis=1)).any() or (d.low>d[['open','high','close']].min(axis=1)).any():raise DataError('OHLC','Invalid OHLCV relationships')
    if asset=='options':
        d['expiry']=pd.to_datetime(d.expiry).dt.strftime('%Y-%m-%d')
        if not d.right.isin(['C','P']).all() or not np.isfinite(d.strike).all() or (d.strike<=0).any():raise DataError('CONTRACT','Invalid strike/right')
        if (pd.to_datetime(d.expiry).dt.date<d.ts.dt.tz_convert('America/New_York').dt.date).any():raise DataError('EXPIRY','Observation after expiry')
        d['contract_id']=d.apply(lambda r:f'{r.underlying}:{r.expiry}:{r.right}:{r.strike:.3f}',axis=1)
        # Tuple identity is not an OCC master; deliverables/multiplier remain unknown.
        for col in ['bid','ask','open_interest','delta','gamma','theta','vega','rho','multiplier']:
            if col not in d:d[col]=None
        if {'bid','ask'}<=set(d):
            both=d.bid.notna()&d.ask.notna()
            if (pd.to_numeric(d.loc[both,'bid'])>pd.to_numeric(d.loc[both,'ask'])).any():raise DataError('QUOTE','Crossed quotes')
        keys=['contract_id','ts']
    else:keys=['symbol','ts']
    duplicated=d[d.duplicated(keys,keep=False)]
    if not duplicated.empty and len(duplicated.drop_duplicates())!=len(duplicated.drop_duplicates(keys)):
        raise DataError('CONFLICT','Conflicting duplicate observations; reconciliation required')
    return d.drop_duplicates(keys).sort_values(keys).reset_index(drop=True)


class Store:
    def __init__(self,root,quota=2_000_000_000):
        self.root=Path(root).resolve();self.root.mkdir(parents=True,exist_ok=True);self.quota=quota
        self.files=self.root/'snapshots';self.files.mkdir(exist_ok=True)
        with self.db() as db:
            db.executescript('CREATE TABLE IF NOT EXISTS snapshots(id TEXT PRIMARY KEY, asset TEXT, symbol TEXT, path TEXT, digest TEXT, rows INTEGER, start TEXT, end TEXT, metadata TEXT); CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, request TEXT, state TEXT, updated TEXT, detail TEXT);')
    def db(self):return sqlite3.connect(self.root/'catalog.sqlite',timeout=15)
    def job(self,request):
        key=hashlib.sha256(json.dumps(request,sort_keys=True).encode()).hexdigest()
        with self.db() as db:db.execute('INSERT OR REPLACE INTO jobs VALUES(?,?,?,?,?)',(key,json.dumps(request),'running',datetime.now(timezone.utc).isoformat(),''))
        return key
    def finish(self,key,state,detail):
        with self.db() as db:db.execute('UPDATE jobs SET state=?,updated=?,detail=? WHERE id=?',(state,datetime.now(timezone.utc).isoformat(),str(detail)[:800],key))
    def publish(self,frame,asset,symbol,metadata):
        if asset not in ['stocks','options']:raise ValueError('Unsupported asset')
        if frame.empty:raise DataError('MISSING_DATA','Empty data cannot be published as successful research')
        try:d=validate(frame,asset)
        except Exception as exc:
            quarantine=self.root/'quarantine';quarantine.mkdir(exist_ok=True)
            (quarantine/(uuid.uuid4().hex+'.json')).write_text(json.dumps(dict(error=str(exc),rows=len(frame),metadata=metadata),default=str))
            raise
        symbol_col='symbol' if asset=='stocks' else 'underlying'
        if not d[symbol_col].eq(symbol).all():raise DataError('SYMBOL','Mixed or mismatched symbols')
        identity=json.dumps(metadata,sort_keys=True,default=str)+d.to_json(orient='records',date_format='iso')
        key=hashlib.sha256(identity.encode()).hexdigest();destination=self.files/(key+'.parquet')
        with self.db() as db:
            existing=db.execute('SELECT digest FROM snapshots WHERE id=?',(key,)).fetchone()
        if existing and destination.exists() and hashlib.sha256(destination.read_bytes()).hexdigest()==existing[0]:return key
        usage=sum(p.stat().st_size for p in self.files.glob('*.parquet'))
        estimated=int(d.memory_usage(deep=True).sum())
        if usage+estimated>self.quota or shutil.disk_usage(self.root).free<estimated+50_000_000:raise DataError('DISK_QUOTA','Insufficient configured quota or disk space')
        tmp=self.files/(uuid.uuid4().hex+'.tmp');d.to_parquet(tmp,index=False,compression='zstd')
        digest=hashlib.sha256(tmp.read_bytes()).hexdigest();os.replace(tmp,destination)
        with self.db() as db:db.execute('INSERT OR REPLACE INTO snapshots VALUES(?,?,?,?,?,?,?,?,?)',(key,asset,symbol,destination.name,digest,len(d),d.ts.min().isoformat(),d.ts.max().isoformat(),json.dumps(metadata,default=str)))
        return key
    def coverage(self,symbol=None):
        with self.db() as db:
            db.row_factory=sqlite3.Row
            rows=db.execute('SELECT * FROM snapshots WHERE symbol=? ORDER BY start',(symbol,)).fetchall() if symbol else db.execute('SELECT * FROM snapshots ORDER BY symbol,start LIMIT 500').fetchall()
        return [dict(r,metadata=json.loads(r['metadata'])) for r in rows]
    def query(self,key,start=None,end=None,limit=5000):
        if not 1<=limit<=100000:raise ValueError('Bounded row limit required')
        with self.db() as db:r=db.execute('SELECT path,digest FROM snapshots WHERE id=?',(key,)).fetchone()
        if not r:raise DataError('MISSING_DATA','Unknown dataset handle')
        path=self.files/r[0]
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest()!=r[1]:raise DataError('CORRUPT','Snapshot integrity check failed; re-ingest exact source')
        where=[];params=[str(path)]
        for op,value in [('>=',start),('<',end)]:
            if value is not None:
                stamp=pd.Timestamp(value)
                if stamp.tz is None:raise ValueError('Query timestamps must have timezone')
                where.append('ts '+op+' ?');params.append(stamp.to_pydatetime())
        params.append(limit)
        with duckdb.connect() as db:return db.execute('SELECT * FROM read_parquet(?)'+(' WHERE '+' AND '.join(where) if where else '')+' ORDER BY ts LIMIT ?',params).fetchdf()
    def doctor(self):
        corrupt=[]
        for row in self.coverage():
            p=self.files/row['path']
            if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=row['digest']:corrupt.append(row['id'])
        with self.db() as db:
            integrity=db.execute('PRAGMA integrity_check').fetchone()[0];jobs=db.execute('SELECT id,state,updated,detail FROM jobs ORDER BY updated DESC LIMIT 20').fetchall()
        return dict(catalog=integrity,corrupt_snapshots=corrupt,bytes=sum(p.stat().st_size for p in self.files.glob('*.parquet')),free_bytes=shutil.disk_usage(self.root).free,jobs=jobs,network_checked=False)
