#!/usr/bin/env python3
"""Explicit fresh-install Linux/WSL acceptance; creates isolated course test data."""
from pathlib import Path
import hashlib,json,os,platform,secrets,subprocess,sys,time,urllib.parse
from http_client import Client,wait

ROOT=Path(__file__).resolve().parents[1]
if platform.system()!='Linux' or not (ROOT/'.windows-installation.json').is_file():
    raise SystemExit('Run only inside an isolated Linux installation of the Windows package.')
sys.path.insert(0,str(ROOT/'scripts'))
from service import ready
OUT=ROOT/'docs/evidence/windows';OUT.mkdir(parents=True,exist_ok=True)
checks=[]
started=time.strftime('%Y-%m-%dT%H:%M:%S%z')


def passed(name,details=None):
    checks.append({'case':name,'result':'PASS','details':details})
    print('PASS '+name,flush=True)
    (OUT/'linux-functional.json').write_text(json.dumps({'startedAt':started,
        'environment':platform.platform(),'machine':platform.machine(),
        'scope':os.environ.get('TRUSTLEDGER_TEST_CONTEXT','Local Linux/WSL functional test; host integration is assessed separately.'),
        'checks':checks},ensure_ascii=False,indent=2))


def check_downloads(client,run):
    results={}
    for kind,field in [('spdx','spdx_hash'),('cyclonedx','cdx_hash'),('report','report_hash')]:
        url='http://127.0.0.1:4192/api/analyses/'+run['id']+'/files/'+kind
        with client.opener.open(url,timeout=120) as response:
            raw=response.read()
        assert hashlib.sha256(raw).hexdigest()==run[field]
        data=json.loads(raw)
        if kind=='spdx': assert data['spdxVersion']=='SPDX-2.3'
        if kind=='cyclonedx': assert data['bomFormat']=='CycloneDX' and data['specVersion']=='1.7'
        if kind=='report': assert isinstance(data['matches'],list)
        results[kind]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    return results


print('Waiting for the local application HTTP endpoint...',flush=True)
wait(ready,bool,1800)
a=Client();credentials=ROOT/'runtime/acceptance-credentials.json'
if a.request('/api/session')['setupRequired']:
    c={role:{'username':'windows_'+role,'password':secrets.token_urlsafe(24)} for role in ('admin','reviewer')}
    credentials.write_text(json.dumps(c));credentials.chmod(0o600)
    a.request('/api/setup','POST',dict(c['admin'],organization='Windows 移植验收组织'))
    passed('Fresh database initializes an administrator without bundled passwords')
elif not credentials.exists():
    raise SystemExit('Existing installation has no acceptance credentials; will not change its accounts.')
c=json.loads(credentials.read_text())
a.login(c['admin']['username'],c['admin']['password'])
wait(lambda:a.request('/api/session'),lambda x:x['user']['chainStatus']=='CONFIRMED',600)
users=a.request('/api/users')
if not any(u['username']==c['reviewer']['username'] for u in users):
    a.request('/api/users','POST',dict(c['reviewer'],role='REVIEWER'))
r=Client();r.login(c['reviewer']['username'],c['reviewer']['password'])
wait(lambda:r.request('/api/session'),lambda x:x['user']['chainStatus']=='CONFIRMED',600)
passed('Administrator and independent reviewer have confirmed chain accounts')
overview=a.request('/api/overview');(OUT/'linux-overview.json').write_text(json.dumps(overview,ensure_ascii=False,indent=2))
passed('Authenticated dashboard reads real platform data')
stamp=str(int(time.time()))
software=a.request('/api/software','POST',{'name':'Windows 本机验收 '+stamp,'slug':'windows-'+stamp,
    'ecosystem':'Node.js','description':'Linux x64 dual-chain acceptance'})
sid=software['id']
identity=wait(lambda:a.request('/api/identities/'+sid),lambda x:x['state']=='ACTIVE' and not x.get('pending_operation'),600)
did=a.request('/api/identities/resolve?did='+urllib.parse.quote(identity['did']))
assert did['didDocumentMetadata']['versionId']=='1'
assert did['didDocumentMetadata']['chainVerification']=='MATCH'
passed('DID is confirmed on Fabric and FISCO with a string versionId',{'software':sid,'did':identity['did']})
print('Waiting for the public vulnerability database download/import...',flush=True)
status=wait(lambda:a.request('/api/vulnerabilities/status'),lambda x:x.get('active') is not None,2400)
passed('Public vulnerability database becomes available',status.get('active'))
source=(ROOT/'tests/fixtures/node-sample.zip').read_bytes()
upload=a.upload('/api/software/'+sid+'/versions',source,'source.zip',{'version':'1.0.0','kind':'ZIP'})
runid=upload['analysis']['id']
run=wait(lambda:a.request('/api/analyses/'+runid),lambda x:x['state'] in ('RECORDED','FAILED'),1200)
assert run['state']=='RECORDED',run.get('error')
passed('Node.js ZIP produces two SBOM formats, vulnerability findings and confirmed evidence',
    {'analysis':runid,'components':run['component_count'],'vulnerabilityIds':run['vulnerability_count']})
passed('Node.js report downloads match recorded hashes and declared formats',check_downloads(a,run))
a.request('/api/analyses/'+runid+'/review','POST',{'approved':True,'note':'Self-review must be rejected'},expected=403)
passed('Administrator cannot self-review')
r.request('/api/analyses/'+runid+'/review','POST',{'approved':True,'note':'Port acceptance only; not a software safety endorsement'})
wait(lambda:a.request('/api/analyses/'+runid),lambda x:x['state']=='APPROVED',600)
publication=a.request('/api/analyses/'+runid+'/publish','POST');pid=publication['id']
wait(lambda:a.request('/api/publications'),lambda rows:any(x['id']==pid and x['state']=='ACTIVE' for x in rows),600)
verified=a.upload('/api/publications/'+pid+'/verify',source)
assert verified['result']=='VERIFIED',verified
passed('Independent review, signed release and original-file verification complete',verified)
tampered=a.upload('/api/publications/'+pid+'/verify',source+b'changed')
assert tampered['result']=='INVALID',tampered
passed('Tampered file is rejected',tampered)
for action in ('document','rotate'):
    old=identity['revision']
    a.request('/api/identities/'+sid+'/'+action,'POST',{'revision':old,'description':'Windows acceptance '+action})
    identity=wait(lambda:a.request('/api/identities/'+sid),lambda x:x['state']=='ACTIVE' and not x.get('pending_operation'),600)
    assert identity['revision']==old+1
    resolved=a.request('/api/identities/resolve?did='+urllib.parse.quote(identity['did']))
    assert resolved['didDocumentMetadata']['versionId']==str(identity['revision'])
    assert resolved['didDocumentMetadata']['chainVerification']=='MATCH'
    passed('Identity '+action+' is confirmed on both ledgers',{'revision':identity['revision']})
assert a.upload('/api/publications/'+pid+'/verify',source)['result']=='VERIFIED'
passed('Historical release remains verifiable after key rotation')
java=a.request('/api/software','POST',{'name':'Windows Java 验收 '+stamp,'slug':'windows-java-'+stamp,
    'ecosystem':'Java','description':'Linux x64 Java scan and identity deactivation acceptance'})
jid=java['id']
ji=wait(lambda:a.request('/api/identities/'+jid),lambda x:x['state']=='ACTIVE' and not x.get('pending_operation'),600)
ju=a.upload('/api/software/'+jid+'/versions',(ROOT/'tests/fixtures/java-sample.zip').read_bytes(),
    'java-source.zip',{'version':'1.0.0','kind':'ZIP'})
jrun=wait(lambda:a.request('/api/analyses/'+ju['analysis']['id']),lambda x:x['state'] in ('RECORDED','FAILED'),1200)
assert jrun['state']=='RECORDED',jrun.get('error')
passed('Java ZIP scan and report downloads complete',{'components':jrun['component_count'],
    'vulnerabilityIds':jrun['vulnerability_count'],'downloads':check_downloads(a,jrun)})
a.request('/api/identities/'+jid+'/deactivate','POST',{'revision':ji['revision'],'description':''})
ji=wait(lambda:a.request('/api/identities/'+jid),lambda x:x['state']=='DEACTIVATED' and not x.get('pending_operation'),600)
jd=a.request('/api/identities/resolve?did='+urllib.parse.quote(ji['did']))
assert jd['didDocumentMetadata']['deactivated'] is True
assert jd['didDocumentMetadata']['versionId']==str(ji['revision'])
assert jd['didDocumentMetadata']['chainVerification']=='MATCH'
passed('Identity deactivation is confirmed on Fabric and FISCO',{'software':jid,'revision':ji['revision']})
state={'software':sid,'analysis':runid,'publication':pid,'identityRevision':identity['revision']}
(ROOT/'runtime/windows-smoke-state.json').write_text(json.dumps(state))
passed('Reusable state saved for cold stop and restart verification',state)
a.request('/api/logout','POST',expected=204);r.request('/api/logout','POST',expected=204)
print('PASS Windows portability functional sequence',flush=True)
