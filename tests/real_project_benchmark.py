#!/usr/bin/env python3
"""End-to-end timing of pinned real releases; never execute uploaded applications."""
from pathlib import Path
import concurrent.futures,datetime,hashlib,json,os,platform,subprocess,sys,time
from http_client import Client

R=Path(__file__).resolve().parents[1]
E=R/'docs/evidence'
F=R/'tests/real-projects'
CREDENTIALS=json.loads((R/'runtime/acceptance-credentials.json').read_text())
STAMP=datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
OUT=R/'runtime/real-benchmark'/STAMP;OUT.mkdir(parents=True)
RESULT={'startedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Four pinned real applications; local '+platform.system()+'; ordinary healthy dual-chain operation. No claim about arbitrary software or failed-node timing.',
 'measurement':{'identity':'HTTP create start to ACTIVE observed by HTTP, including Fabric confirmation and FISCO mirror; polling 0.2 s',
 'sbom':'Full CLI process wall time including startup, ZIP validation/extraction, Syft, both official schema validations, output writing and process exit',
 'analysis':'HTTP multipart upload start through queue, snapshot verification, extraction, generation, matching, schema validation, database writes, FISCO confirmation and downloading all three final JSON files',
 'cache':'First and two subsequent measured invocations; no OS cache flush. Vulnerability database prepared before timing; download/import excluded as setup.'},
 'environment':{'system':platform.platform(),'processor':next((line.split(':',1)[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines() if line.startswith('model name')),platform.machine()),'memoryBytes':os.sysconf('SC_PHYS_PAGES')*os.sysconf('SC_PAGE_SIZE'),
 'applicationJarSha256':hashlib.sha256((R/'release/trustledger-2.0.0.jar').read_bytes()).hexdigest()},'projects':[],'concurrent':[]}

def login():
 c=Client();x=CREDENTIALS['admin'];c.login(x['username'],x['password']);return c

def poll(c,path,terminal,limit):
 deadline=time.monotonic()+limit
 while True:
  r=c.request(path)
  if r['state']=='FAILED':raise RuntimeError(r.get('error','operation failed'))
  if r['state'] in terminal:return r
  if time.monotonic()>deadline:raise TimeoutError('operation did not complete in '+str(limit)+' seconds')
  time.sleep(.2)

def save():
 (E/'real-project-performance.json').write_text(json.dumps(RESULT,ensure_ascii=False,indent=2))

def create(c,project,suffix):
 start=time.perf_counter()
 s=c.request('/api/software','POST',{'name':project['name']+' 验收 '+suffix,'slug':'real-'+STAMP+'-'+suffix,'ecosystem':project['ecosystem'],'description':'Fixed upstream release '+project['version']+'; see real-project manifest'})
 poll(c,'/api/software/'+s['id'],{'ACTIVE'},120)
 return s,round(time.perf_counter()-start,4)

def analyze(c,project,software,label):
 raw=(F/project['file']).read_bytes()
 start=time.perf_counter()
 u=c.upload('/api/software/'+software['id']+'/versions',raw,project['file'],{'version':label,'kind':'ZIP'})
 upload_time=time.perf_counter()-start
 runid=u['analysis']['id']
 run=poll(c,'/api/analyses/'+runid,{'RECORDED'},600)
 confirmed=time.perf_counter()-start
 downloaded={}
 for kind,field in [('spdx','spdx_hash'),('cyclonedx','cdx_hash'),('report','report_hash')]:
  with c.opener.open('http://127.0.0.1:4192/api/analyses/'+runid+'/files/'+kind,timeout=120) as response: data=response.read()
  digest=hashlib.sha256(data).hexdigest()
  if digest!=run[field]:raise AssertionError('downloaded bytes differ from stored hash')
  parsed=json.loads(data)
  if kind=='spdx' and parsed.get('spdxVersion')!='SPDX-2.3':raise AssertionError('SPDX missing')
  if kind=='cyclonedx' and parsed.get('bomFormat')!='CycloneDX':raise AssertionError('CycloneDX missing')
  if kind=='report' and 'matches' not in parsed:raise AssertionError('Grype report missing')
  downloaded[kind]={'bytes':len(data),'sha256':digest}
 elapsed=time.perf_counter()-start
 return {'runId':runid,'state':run['state'],'uploadAcceptedSeconds':round(upload_time,4),'chainConfirmedSeconds':round(confirmed,4),'fullAnalysisSeconds':round(elapsed,4),
 'components':run['component_count'],'vulnerabilityIds':run['vulnerability_count'],'sbomEngineMillis':run.get('sbom_millis'),'scanEngineMillis':run.get('scan_millis'),'snapshotDigest':run['snapshot']['digest'],'downloads':downloaded,'under300Seconds':elapsed<300}

c=login();summary=c.request('/api/overview');RESULT['environment']['chain']=summary['chain'];RESULT['environment']['vulnerabilitySnapshot']={k:summary['vulnerability']['active'].get(k) for k in ['digest','built','record_count','cve_count']}
projects=json.loads((F/'manifest.json').read_text())
try:
 for index,project in enumerate(projects):
  assert hashlib.sha256((F/project['file']).read_bytes()).hexdigest()==project['sha256']
  row=dict(project,iterations=[]);RESULT['projects'].append(row)
  s,seconds=create(c,project,str(index));row['identity']={'id':s['id'],'seconds':seconds,'under10Seconds':seconds<10}
  print(project['name'],'identity',seconds,flush=True)
  for iteration in range(3):
   output=OUT/(str(index)+'-'+str(iteration))
   start=time.perf_counter()
   p=subprocess.run([sys.executable,str(R/'cli/trustledger.py'),'sbom','generate','--file',str(F/project['file']),'--out',str(output)],cwd=R,capture_output=True,text=True,timeout=180)
   elapsed=time.perf_counter()-start
   if p.returncode:raise RuntimeError(p.stderr[-2000:])
   count=len(json.loads((output/'syft.json').read_text())['artifacts'])
   r={'iteration':iteration,'fullSbomSeconds':round(elapsed,4),'sbomComponents':count,'under30Seconds':elapsed<30,'schemaValidation':'PASS'}
   row['iterations'].append(r);save()
   r['analysis']=analyze(c,project,s,'benchmark-'+str(iteration));save()
   print(project['name'],'run',iteration,'SBOM',r['fullSbomSeconds'],'full analysis',r['analysis']['fullAnalysisSeconds'],'components',r['analysis']['components'],flush=True)
 # Four simultaneous independent requests, with one cookie jar per client.
 def concurrent_run(index):
  client=login()
  try:
   p=projects[index];s,identity=create(client,p,'concurrent-'+str(index))
   return {'project':p['name'],'identitySeconds':identity,'under10Seconds':identity<10,'analysis':analyze(client,p,s,'parallel-1')}
  finally:client.request('/api/logout','POST',expected=204)
 with concurrent.futures.ThreadPoolExecutor(4) as pool:
  for r in pool.map(concurrent_run,range(4)):RESULT['concurrent'].append(r);save();print('concurrent',r['project'],r['analysis']['fullAnalysisSeconds'],flush=True)
 RESULT['finishedAt']=datetime.datetime.now(datetime.timezone.utc).isoformat()
 RESULT['sequentialPass']=all(p['identity']['under10Seconds'] and all(r['under30Seconds'] and r['analysis']['under300Seconds'] for r in p['iterations']) for p in RESULT['projects'])
 RESULT['concurrentAnalysisPass']=all(r['analysis']['under300Seconds'] for r in RESULT['concurrent'])
 RESULT['concurrentIdentityPass']=all(r['under10Seconds'] for r in RESULT['concurrent'])
 save();print('REAL PROJECT BENCHMARK COMPLETE',RESULT['sequentialPass'],RESULT['concurrentAnalysisPass'],flush=True)
except Exception as e:
 RESULT['failure']=str(e);save();raise
finally:c.request('/api/logout','POST',expected=204)
