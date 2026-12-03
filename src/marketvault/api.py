"""Versioned API. Remote deployments require an explicit token for every data call."""
import hmac
import os
import threading
from pathlib import Path
from typing import Literal
from fastapi import FastAPI,HTTPException,Request
from fastapi.responses import FileResponse,JSONResponse
from pydantic import BaseModel,Field,ConfigDict
from .service import MarketVault
from .providers import DataError


class PlanRequest(BaseModel):
    model_config=ConfigDict(extra='forbid')
    symbol:str=Field(min_length=1,max_length=20,pattern=r'^[A-Za-z][A-Za-z0-9.-]*$')
    session:str=Field(pattern=r'^\d{4}-\d{2}-\d{2}$')
    as_of:str|None=None
    weekday:bool=True
    buffer_atr:float=Field(default=.15,ge=0,le=1)
    min_dte:int=Field(default=3,ge=0,le=30)
    max_dte:int=Field(default=7,ge=0,le=30)
    max_contracts:int=Field(default=24,ge=1,le=100)
    refresh:bool=False

class DownloadRequest(BaseModel):
    model_config=ConfigDict(extra='forbid')
    asset:Literal['stocks','options']
    symbol:str=Field(default='QQQ',max_length=20)
    start:str
    end:str
    plan_id:str|None=None


def create_app(root=None,token=None,remote=None,platform_protected=False):
    remote=os.environ.get('MARKETVAULT_REMOTE')=='1' if remote is None else remote
    token=token or os.environ.get('MARKETVAULT_TOKEN')
    if platform_protected and os.environ.get('VERCEL')!='1':raise RuntimeError('Platform authentication mode is only for a protected Vercel deployment')
    if remote and not platform_protected and (not token or len(token)<32):raise RuntimeError('Remote service requires MARKETVAULT_TOKEN of at least 32 characters')
    vault=MarketVault(root);app=FastAPI(title='MarketVault',version='0.1.0',docs_url=None if remote else '/docs');lock=threading.Lock()
    @app.middleware('http')
    async def guard(request,call_next):
        path=request.url.path
        if path.startswith('/v1/'):
            if platform_protected:pass
            elif token:
                if not hmac.compare_digest(request.headers.get('Authorization',''),'Bearer '+token):return JSONResponse({'error':'AUTH_REQUIRED'},401)
            elif request.client and request.client.host not in ['127.0.0.1','::1','testclient']:
                return JSONResponse({'error':'LOCAL_ONLY'},403)
            origin=request.headers.get('origin')
            if origin and origin!=str(request.base_url).rstrip('/'):
                return JSONResponse({'error':'CROSS_ORIGIN'},403)
        response=await call_next(request)
        response.headers['Cache-Control']='no-store';response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'"
        return response
    @app.exception_handler(DataError)
    async def provider_error(request,exc):return JSONResponse(dict(error=exc.code,message=str(exc),synthetic_substitution=False),422)
    @app.exception_handler(ValueError)
    async def bad_input(request,exc):return JSONResponse(dict(error='INVALID_REQUEST',message=str(exc)),422)
    @app.get('/health')
    def health():return dict(status='ok',version='0.1.0',remote=remote,storage='ephemeral instance cache' if platform_protected else 'persistent local',options_downloads='disabled in hosted range desk' if platform_protected else 'strict selective only')
    @app.get('/v1/providers')
    def providers():return vault.providers()
    @app.get('/v1/coverage')
    def coverage(symbol:str|None=None):return vault.coverage(symbol)
    @app.get('/v1/doctor')
    def doctor():return vault.store.doctor()
    @app.post('/v1/plans')
    def plan(body:PlanRequest):
        if not lock.acquire(False):raise HTTPException(409,'Another job is running')
        try:return vault.plan(**body.model_dump())
        finally:lock.release()
    @app.post('/v1/jobs/download')
    def download(body:DownloadRequest):
        if platform_protected:raise HTTPException(403,'Hosted range desk does not ingest bulk data; use the persistent worker deployment')
        if not lock.acquire(False):raise HTTPException(409,'Another job is running')
        try:
            if body.asset=='stocks':return vault.download_stocks(body.symbol,body.start,body.end)
            if not body.plan_id:raise ValueError('Range plan required before options request')
            return vault.download_options(body.plan_id,body.start,body.end)
        finally:lock.release()
    @app.get('/v1/datasets/{key}')
    def dataset(key:str,limit:int=100):
        import json
        return dict(rows=json.loads(vault.store.query(key,limit=min(limit,1000)).to_json(orient='records',date_format='iso')),limit=min(limit,1000))
    web=Path(__file__).parent/'web'
    @app.get('/')
    def index():return FileResponse(web/'index.html')
    @app.get('/app.js')
    def js():return FileResponse(web/'app.js',media_type='text/javascript')
    @app.get('/style.css')
    def css():return FileResponse(web/'style.css',media_type='text/css')
    return app
