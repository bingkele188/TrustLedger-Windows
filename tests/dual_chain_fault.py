#!/usr/bin/env python3
"""Temporarily pause two owned FISCO validators; always resume in finally."""
from pathlib import Path
import json,os,signal,subprocess,hashlib,time
from http_client import Client,wait
R=Path(__file__).resolve().parents[1];creds=json.loads((R/'runtime/acceptance-credentials.json').read_text())['admin'];c=Client();c.login(creds['username'],creds['password'])
pids=json.loads((R/'runtime/node-pids.json').read_text())[3:5]
for pid in pids:
 command=subprocess.check_output(['ps','-p',str(pid),'-o','command='],text=True).strip()
 assert str(R/'tools/bin/fisco-bcos') in command,'Unowned process; no signal sent'
stamp=str(int(time.time()));paused=[];result={'scope':'Local crash-stop simulation; pause two of five FISCO validators while Fabric remains available. Does not measure distributed host recovery or normal latency.'}
def read(id):
 p=subprocess.run([str(R/'fabric/bin/gateway'),str(R/'runtime/fabric/gateway.json')],input=json.dumps({'function':'Read','args':[hashlib.sha256(id.encode()).hexdigest()],'actor':'admin','submit':False}),text=True,capture_output=True,timeout=10,check=True)
 return json.loads(p.stdout)['result']
try:
 for pid in pids:os.kill(pid,signal.SIGSTOP);paused.append(pid)
 sw=c.request('/api/software','POST',{'name':'双链恢复验收 '+stamp,'slug':'relay-'+stamp,'ecosystem':'Node.js','description':'Fault injection; own two validators paused'})
 id=sw['id'];result['identity']=id
 deadline=time.monotonic()+90;record=None
 while time.monotonic()<deadline:
  record=read(id)
  if record:break
  time.sleep(.4)
 if not record:raise AssertionError('Fabric did not commit within fault observation window')
 result['fabricBeforeRecovery']=record
 r=c.request('/api/identities/'+id);assert r['state']=='PENDING' and r.get('document_hash') is None,r
 result['unconfirmedHttpState']=r['state'];print('PASS Fabric committed while HTTP identity remains PENDING',flush=True)
finally:
 for pid in paused:os.kill(pid,signal.SIGCONT)
if record:
 t=time.monotonic();r=wait(lambda:c.request('/api/identities/'+id),lambda x:x['state']=='ACTIVE' and not x.get('pending_operation'),180)
 after=read(id);assert after['revision']==1 and after['lastTransactionId']==record['lastTransactionId']
 result.update(result='PASS',recoverySeconds=round(time.monotonic()-t,4),fabricAfterRecovery=after,checkedAt=time.strftime('%Y-%m-%dT%H:%M:%S%z'))
 (R/'docs/evidence/dual-chain-recovery.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print('PASS mirror recovered without repeating Fabric revision or transaction',result['recoverySeconds'],flush=True)
c.request('/api/logout','POST',expected=204)
