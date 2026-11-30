#!/usr/bin/env python3
"""Restart only an isolated install previously created by windows_smoke.py."""
from pathlib import Path
import argparse,hashlib,json,os,platform,socket,subprocess,sys,time
from http_client import Client

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--confirm-owned-test-install',action='store_true')
if not p.parse_args().confirm_owned_test_install:
    raise SystemExit('This test stops its own project. Pass --confirm-owned-test-install only in the isolated acceptance installation.')
if not (ROOT/'.windows-installation.json').is_file():
    raise SystemExit('Not a Windows package installation')
state=json.loads((ROOT/'runtime/windows-smoke-state.json').read_text())
credentials=json.loads((ROOT/'runtime/acceptance-credentials.json').read_text())
checks=[]

def ledger_identity():
    files=['runtime/deployment.json','runtime/fabric/identity.block','runtime/fabric/deployed.json']
    files += ['runtime/nodes/127.0.0.1/node'+str(i)+'/config.genesis' for i in range(5)]
    return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in files}

before=ledger_identity()
subprocess.run([sys.executable,str(ROOT/'scripts/service.py'),'stop'],cwd=ROOT,check=True)
ports=[4192,13316,*range(21200,21205),*range(31300,31305),*range(27050,27055),27151,27161,27999]
for port in ports:
    with socket.socket() as sock:
        sock.settimeout(.3)
        assert sock.connect_ex(('127.0.0.1',port))!=0,('Port still open',port)
checks.append({'case':'Controlled stop releases database, web and both networks','result':'PASS'})
print('PASS controlled stop',flush=True)
subprocess.run([sys.executable,str(ROOT/'scripts/service.py'),'start'],cwd=ROOT,check=True)
assert ledger_identity()==before
checks.append({'case':'Restart preserves both genesis configurations and deployed contracts','result':'PASS'})
a=Client();a.login(credentials['admin']['username'],credentials['admin']['password'])
identity=a.request('/api/identities/'+state['software'])
assert identity['state']=='ACTIVE' and identity['revision']==state['identityRevision']
assert a.request('/api/analyses/'+state['analysis'])['state']=='APPROVED'
assert any(x['id']==state['publication'] and x['state']=='ACTIVE' for x in a.request('/api/publications'))
checks.append({'case':'Existing account, identity, analysis and publication survive restart','result':'PASS'})
verified=a.upload('/api/publications/'+state['publication']+'/verify',(ROOT/'tests/fixtures/node-sample.zip').read_bytes())
assert verified['result']=='VERIFIED',verified
checks.append({'case':'Original file is still verified against saved release after restart','result':'PASS'})
a.request('/api/logout','POST',expected=204)
out=ROOT/'docs/evidence/windows/linux-restart.json'
out.write_text(json.dumps({'at':time.strftime('%Y-%m-%dT%H:%M:%S%z'),'environment':platform.platform(),
    'scope':os.environ.get('TRUSTLEDGER_TEST_CONTEXT','Local Linux/WSL restart; Windows host not assessed'),
    'checks':checks,'ledgerIdentitySha256':before},ensure_ascii=False,indent=2))
print('PASS restart persistence and verification',flush=True)
