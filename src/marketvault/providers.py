"""Verified providers with explicit capabilities and bounded transfers."""
import io
import json
import time
from pathlib import Path
import requests
import pandas as pd
from rangeforge.market_data import valid_symbol

REPO='syncster-data/historical-market-data'
REVISION='eff0dac55d843b3b83caec819efa213021a3e3e5'
REGISTRY=[
 dict(id='yahoo',stocks=True,options=False,selective_options=False,license='Personal research; no redistribution authorization',adjustment='provider-asserted split adjustment',status='verified daily downloads',url='https://github.com/ranaroussi/yfinance'),
 dict(id='syncster',stocks=True,options=True,selective_options='HF server filter only; currently unavailable (501)',license='other; research/education only; redistribution unresolved',adjustment='unknown',status='Parquet schema and HTTP ranges verified; selective options endpoint blocked',revision=REVISION,url='https://huggingface.co/datasets/'+REPO),
 dict(id='cryptospartan',stocks=True,options=False,license='MIT dataset card; upstream Alpaca rights unresolved',status='catalog verified; adapter not enabled',url='https://huggingface.co/datasets/CryptoSpartan/stocks_bars_1m'),
 dict(id='hf-data-library',stocks=True,options=False,license='Academic-only under service terms; no real-money signal use',status='not enabled; requires registration',url='https://hfdatalibrary.com/pages/terms')]


class DataError(ValueError):
    def __init__(self,code,message): super().__init__(message);self.code=code


def json_get(url,params=None,budget=2_000_000):
    for attempt in range(3):
        response=requests.get(url,params=params,timeout=25,stream=True)
        if response.status_code in (429,502,503,504) and attempt<2:
            response.close();time.sleep(.5*(2**attempt));continue
        try:
            if not response.ok: raise DataError('PROVIDER_UNAVAILABLE',f'Provider returned HTTP {response.status_code}; no bulk fallback attempted')
            content=response.raw.read(budget+1,decode_content=True)
            if len(content)>budget: raise DataError('TRANSFER_LIMIT','Provider response exceeded transfer limit')
            return json.loads(content)
        finally:response.close()


class RangeFile(io.RawIOBase):
    """Seekable HTTP file with a hard byte budget; no ignored-Range bulk fallback."""
    def __init__(self,url,size,budget=24_000_000):
        super().__init__();self.url=url;self.size=size;self.pos=0;self.bytes=0;self.budget=budget
    def readable(self):return True
    def seekable(self):return True
    def tell(self):return self.pos
    def seek(self,n,whence=0):
        position=n if whence==0 else self.pos+n if whence==1 else self.size+n
        if position<0:raise ValueError('Negative seek')
        self.pos=position;return position
    def read(self,n=-1):
        n=min(self.size-self.pos,self.size if n<0 else n)
        if n<=0:return b''
        if self.bytes+n>self.budget:raise DataError('TRANSFER_LIMIT','Selective request exceeded byte budget; whole-file fallback disabled')
        start=self.pos;end=start+n-1
        r=requests.get(self.url,headers={'Range':f'bytes={start}-{end}'},timeout=30,stream=True)
        try:
            if r.status_code!=206 or r.headers.get('Content-Range')!=f'bytes {start}-{end}/{self.size}':
                raise DataError('RANGE_UNSUPPORTED','Server did not honor exact byte range; refusing bulk download')
            content=r.raw.read(n+1)
            if len(content)!=n:raise DataError('TRUNCATED_DOWNLOAD','Unexpected range response length')
            self.pos+=n;self.bytes+=n;return content
        finally:r.close()


class Syncster:
    name='syncster'
    def stock_bars(self,symbol,start,end):
        import pyarrow.parquet as pq
        if not valid_symbol(symbol):raise ValueError('Invalid symbol')
        start,end=pd.Timestamp(start),pd.Timestamp(end)
        if start.tz is None or end.tz is None or not start<end:raise ValueError('Use ordered timezone-aware dates')
        if end-start>pd.Timedelta(days=32):raise ValueError('Intraday request limited to 32 calendar days')
        path=f'data/stocks/1m/{symbol[0]}/{symbol}.parquet'
        listing=json_get(f'https://huggingface.co/api/datasets/{REPO}/tree/{REVISION}/data/stocks/1m/{symbol[0]}')
        entry=next((v for v in listing if v['path']==path),None)
        if entry is None:raise DataError('MISSING_DATA','Ticker not present in verified provider listing')
        source=RangeFile(f'https://huggingface.co/datasets/{REPO}/resolve/{REVISION}/{path}',entry['size'])
        parquet=pq.ParquetFile(source);groups=[]
        for i in range(parquet.num_row_groups):
            stat=parquet.metadata.row_group(i).column(0).statistics
            if stat and stat.has_min_max and (pd.Timestamp(stat.max)<start or pd.Timestamp(stat.min)>=end):continue
            groups.append(i)
        estimate=sum(parquet.metadata.row_group(i).total_byte_size for i in groups)
        if estimate>160_000_000:raise DataError('MEMORY_LIMIT','Selected row groups exceed bounded memory allowance')
        frames=[]
        for i in groups:
            frame=parquet.read_row_group(i).to_pandas();frame=frame[(frame.ts>=start)&(frame.ts<end)]
            frames.append(frame)
        if not frames or not any(len(f) for f in frames):raise DataError('MISSING_DATA','No observations for exact requested dates')
        frame=pd.concat(frames,ignore_index=True)
        return frame,dict(provider=self.name,revision=REVISION,source_file=path,bytes_downloaded=source.bytes,
                         file_bytes=entry['size'],row_groups_read=len(groups),adjustment='unknown',feed='provider historical trade bars',timestamp_convention='bar_start',public_redistribution=False)

    def option_bars(self,plan,start,end):
        """Strict server-side strike filter. No yfinance chain or full Parquet fallback."""
        symbol=plan['symbol']
        if not valid_symbol(symbol):raise ValueError('Invalid symbol')
        start,end=pd.Timestamp(start),pd.Timestamp(end)
        if start.tz is None or end.tz is None or not start<end or end-start>pd.Timedelta(days=1):raise ValueError('Options window must be timezone-aware and at most one day')
        day=pd.Timestamp(plan['session']);first=(day+pd.Timedelta(days=plan['min_dte'])).date();last=(day+pd.Timedelta(days=plan['max_dte'])).date()
        where=(f'"underlying" = \'{symbol}\' AND "strike" >= {float(plan["lower"])} AND "strike" <= {float(plan["upper"])} '
               f'AND "expiry" >= \'{first}\' AND "expiry" <= \'{last}\' AND "ts" >= \'{start.isoformat()}\' AND "ts" < \'{end.isoformat()}\'')
        rows=[];total=None
        for offset in range(0,5000,100):
            body=json_get('https://datasets-server.huggingface.co/filter',dict(dataset=REPO,config='options',split='train',where=where,offset=offset,length=100,orderby='"ts" ASC'),budget=250_000)
            total=body.get('num_rows_total')
            if total is None or total>5000:raise DataError('ROW_LIMIT','Narrow the options time window; maximum 5000 observations per request')
            page=[r['row'] for r in body.get('rows',[])];rows.extend(page)
            if len(rows)>=total:break
            if not page:raise DataError('INCOMPLETE_RESPONSE','Provider returned an incomplete page')
        if not rows:raise DataError('MISSING_DATA','No trade-observed options in the exact range; chain completeness unknown')
        frame=pd.DataFrame(rows);frame['ts']=pd.to_datetime(frame.ts,utc=True);frame['expiry']=pd.to_datetime(frame.expiry).dt.date
        if not ((frame.underlying==symbol)&frame.strike.between(plan['lower'],plan['upper'])&(frame.ts>=start)&(frame.ts<end)&frame.expiry.between(first,last)).all():
            raise DataError('FILTER_VIOLATION','Provider ignored requested filters; response rejected')
        return frame,dict(provider=self.name,revision='viewer-current; independently unversioned',chain_completeness='trade_observed_only',adjustment='unknown',timestamp_convention='bar_start',public_redistribution=False,selection='server_side_strike_expiry_time',rows_downloaded=len(frame))
