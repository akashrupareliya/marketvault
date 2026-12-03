'use strict';
const $=id=>document.getElementById(id);let plan;
$('session').value=new Intl.DateTimeFormat('en-CA',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
$('planner').addEventListener('submit',async event=>{event.preventDefault();$('run').disabled=true;$('error').hidden=true;$('result').hidden=true;$('status').textContent='Checking cached daily history and calculating the range…';try{
 const headers={'Content-Type':'application/json'};if($('token').value)headers.Authorization='Bearer '+$('token').value;
 const response=await fetch('/v1/plans',{method:'POST',headers,body:JSON.stringify({symbol:$('symbol').value.trim().toUpperCase(),session:$('session').value,weekday:$('basis').value==='weekday',buffer_atr:Number($('buffer').value),min_dte:Number($('min').value),max_dte:Number($('max').value)})});
 const data=await response.json();if(!response.ok)throw Error(data.message||JSON.stringify(data.detail||data.error));plan=data;
 $('title').textContent=`${data.symbol} · ${data.session}`;$('sample').textContent=`${data.samples} prior observations · ${data.basis.replaceAll('_',' ')} · ${data.min_dte}–${data.max_dte} DTE`;
 for(const [id,key] of [['low','lower'],['anchor','anchor'],['high','upper']])$(id).textContent='$'+data[key].toFixed(2);
 $('metrics').textContent=`ATR14 $${data.atr14.toFixed(2)} · ADR20 $${data.adr20.toFixed(2)} · maximum ${data.max_contracts} evidenced contracts`;
 $('provenance').textContent=JSON.stringify(data,null,2);$('result').hidden=false;$('status').textContent='Range ready. No options prices downloaded.';
 }catch(e){$('error').textContent=e.message;$('error').hidden=false;$('status').textContent='Research unavailable; no replacement data used.';}finally{$('run').disabled=false;}});
$('export').addEventListener('click',()=>{if(!plan)return;const url=URL.createObjectURL(new Blob([JSON.stringify(plan,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=plan.symbol+'-range-plan.json';a.click();URL.revokeObjectURL(url);});
