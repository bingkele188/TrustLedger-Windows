#!/usr/bin/env python3
"""Real HTTP/Fabric/FISCO lifecycle checks. Creates only isolated acceptance assets."""
import json,time,urllib.parse,subprocess,hashlib,uuid
from pathlib import Path
from http_client import Client,wait
R=Path(__file__).resolve().parents[1];C=json.loads((R/'runtime/acceptance-credentials.json').read_text());stamp=str(int(time.time()));checks=[]
def client(role):
 c=Client();x=C[role];c.login(x['username'],x['password']);return c
def passed(name,details=None):
 checks.append({'case':name,'result':'PASS','details':details});print('PASS',name,flush=True)
 (R/'docs/evidence/dual-chain-flow.json').write_text(json.dumps({'checkedAt':time.strftime('%Y-%m-%dT%H:%M:%S%z'),'checks':checks},ensure_ascii=False,indent=2))
def ready(id,state='ACTIVE'):
 return wait(lambda:a.request('/api/identities/'+id),lambda x:x['state']==state and not x.get('pending_operation'))
def resolve(did):return a.request('/api/identities/resolve?did='+urllib.parse.quote(did))
def ledger(f,arg):
 p=subprocess.run([str(R/'fabric/bin/gateway'),str(R/'runtime/fabric/gateway.json')],input=json.dumps({'function':f,'args':[arg],'actor':'admin','submit':False}),capture_output=True,text=True,timeout=40,check=True);return json.loads(p.stdout)['result']
a=client('admin');reviewer=client('reviewer')
try:
 old=json.loads((R/'docs/evidence/first-real-flow.json').read_text());r=a.request('/api/identities/'+old['software']);before=resolve(r['did'])
 assert r['ledgerEvidence']['importedFromFisco'] and isinstance(before['didDocumentMetadata']['versionId'],str)
 passed('Legacy DID preserved and verified against migrated Fabric and FISCO mirror',{'did':r['did'],'ledger':r['ledgerEvidence'],'metadata':before['didDocumentMetadata']})
 for did,code in [('bad','invalidDid'),('did:example:abc','methodNotSupported'),('did:trustledger:'+'a'*64+':identity:'+str(uuid.uuid4()),'notFound')]:
  x=resolve(did);assert x['didResolutionMetadata']['error']==code and x['didDocument'] is None and x['didDocumentMetadata']=={}
 passed('Invalid unsupported and unknown DID return standard error envelopes')
 start=time.perf_counter();sw=a.request('/api/software','POST',{'name':'双链验收 '+stamp,'slug':'dual-'+stamp,'ecosystem':'Node.js','description':'Fabric identity; FISCO evidence and releases'});id=sw['id'];r=ready(id)
 assert ':identity:' in r['did'] and not r['ledgerEvidence']['importedFromFisco']
 x=resolve(r['did']);assert x['didDocumentMetadata']['versionId']=='1' and 'contentType' not in x['didResolutionMetadata']
 passed('New DID confirmed on both ledgers with string versionId',{'id':id,'seconds':round(time.perf_counter()-start,4),'metadata':x['didDocumentMetadata']})
 h=hashlib.sha256(id.encode()).hexdigest();f=ledger('Read',h);assert f['revision']==1 and f['document']==r['document_hash']
 passed('Independent Fabric Gateway read matches HTTP document and transaction',{'record':f})
 src=(R/'tests/fixtures/node-sample.zip').read_bytes();u=a.upload('/api/software/'+id+'/versions',src,'source.zip',{'version':'dual-test-1','kind':'ZIP'});run=u['analysis']['id']
 scan=wait(lambda:a.request('/api/analyses/'+run),lambda x:x['state'] in ('RECORDED','FAILED'),300);assert scan['state']=='RECORDED',scan
 reviewer.request('/api/analyses/'+run+'/review','POST',{'approved':True,'note':'Dual-chain acceptance'})
 wait(lambda:a.request('/api/analyses/'+run),lambda x:x['state']=='APPROVED')
 p=a.request('/api/analyses/'+run+'/publish','POST');pub=p['id'];wait(lambda:a.request('/api/publications'),lambda rows:any(x['id']==pub and x['state']=='ACTIVE' for x in rows))
 v=a.upload('/api/publications/'+pub+'/verify',src);assert v['result']=='VERIFIED',v
 passed('Full scan review publication and original-file verification on FISCO',{'analysis':run,'publication':pub,'verification':v})
 for action in ['document','rotate']:
  olddoc=r['document_hash'];oldkey=r['key_revision'];revision=r['revision']
  a.request('/api/identities/'+id+'/'+action,'POST',{'revision':revision,'description':'Dual chain '+action});r=ready(id)
  assert r['revision']==revision+1 and r['document_hash']!=olddoc
  if action=='rotate':assert r['key_revision']==oldkey+1
  x=resolve(r['did']);assert x['didDocumentMetadata']['versionId']==str(r['revision']) and x['didDocumentMetadata']['chainVerification']=='MATCH'
  f=ledger('Read',h);assert f['revision']==r['revision'] and f['document']==r['document_hash'] and olddoc in f['documents'].values()
  passed('Fabric and mirror '+action+' preserve history',{'revision':r['revision'],'keyRevision':r['key_revision'],'fabricTx':f['lastTransactionId']})
 a.request('/api/identities/'+id+'/document','POST',{'revision':1,'description':'stale'},expected=409);passed('Stale revision rejected')
 v=a.upload('/api/publications/'+pub+'/verify',src);assert v['result']=='VERIFIED',v
 passed('Historical release verifies after Fabric key rotation',v)
 a.request('/api/identities/'+id+'/deactivate','POST',{'revision':r['revision'],'description':''});r=ready(id,'DEACTIVATED');x=resolve(r['did']);assert x['didDocumentMetadata']['deactivated'] is True and x['didDocumentMetadata']['versionId']==str(r['revision'])
 v=a.upload('/api/publications/'+pub+'/verify',src);assert v['checks']['currentIdentity']=='DEACTIVATED'
 passed('Deactivation confirmed on both chains and historical verification reports inactive identity',{'metadata':x['didDocumentMetadata'],'verification':v})
finally:
 a.request('/api/logout','POST',expected=204);reviewer.request('/api/logout','POST',expected=204)
