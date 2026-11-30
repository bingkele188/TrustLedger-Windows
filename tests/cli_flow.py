#!/usr/bin/env python3
"""Exercise the three delivered CLI tools through real services."""
from pathlib import Path
import subprocess,sys,os,json,time,threading
from http_client import Client,wait
R=Path(__file__).resolve().parents[1];creds=json.loads((R/'runtime/acceptance-credentials.json').read_text());cookie=R/'runtime/cli-acceptance.cookies';args=[sys.executable,str(R/'cli/trustledger.py'),'--cookies',str(cookie)];env=dict(os.environ,TRUSTLEDGER_PASSWORD=creds['admin']['password'])
def cli(*parts):return json.loads(subprocess.check_output([*args,*parts],cwd=R,env=env,text=True))
cli('login','--username',creds['admin']['username']);c=Client();c.login(creds['admin']['username'],creds['admin']['password']);stamp=str(int(time.time()));s=cli('identity','create','--name','CLI 工具演示项目','--slug','cli-'+stamp,'--ecosystem','Java','--description','三类命令行工具的真实集成验收');wait(lambda:c.request('/api/software/'+s['id']),lambda x:x['state']=='ACTIVE');d=cli('identity','query','--did',s['did']);assert d['didDocumentMetadata']['chainVerification']=='MATCH'
out=R/'runtime'/('cli-sbom-'+stamp);sbom=cli('sbom','generate','--file',str(R/'tests/fixtures/java-sample.zip'),'--out',str(out));assert sbom['officialSchemas']=='PASS'
# Sum RSS for this application's services and child tools while the real CLI scan runs.
samples=[];done=False
roots={int((R/'runtime/backend.pid').read_text()),int((R/'runtime/mysql.pid').read_text()),*json.loads((R/'runtime/node-pids.json').read_text())}
def sampler():
 while not done:
  lines=subprocess.check_output(['ps','-axo','pid=,ppid=,rss='],text=True).splitlines();rows=[tuple(map(int,line.split())) for line in lines if len(line.split())==3];owned=set(roots)
  for _ in range(5):owned.update(pid for pid,ppid,rss in rows if ppid in owned)
  samples.append(sum(rss for pid,ppid,rss in rows if pid in owned));time.sleep(.1)
thread=threading.Thread(target=sampler);thread.start()
try:scan=cli('scan','analyze','--software',s['id'],'--version','1.0.0','--file',str(out/'spdx.json'),'--kind','SBOM','--wait')
finally:done=True;thread.join()
assert scan['state']=='RECORDED' and scan['component_count']>=2;report=cli('scan','report','--id',scan['id']);assert report['report_hash']==scan['report_hash'];cli('logout')
result={'identity':'PASS','standaloneSbom':sbom,'scan':{'result':'PASS','run':scan['id'],'components':scan['component_count'],'summary':scan['summary']},'report':'PASS','logout':'PASS','memory':{'samples':len(samples),'peakAggregateRssMiB':round(max(samples)/1024,2),'method':'Sum of RSS for owned MySQL, backend, five nodes and their child tools sampled every 0.1s during this CLI analysis. Shared pages may be counted more than once; this is not an exhaustive all-workload peak.'}}
result['standaloneSbom']['output']='runtime/cli-sbom-output';(R/'docs/evidence/cli-and-memory.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print('PASS three CLI tools; sampled aggregate RSS MiB',result['memory']['peakAggregateRssMiB'])
