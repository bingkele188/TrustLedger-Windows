#!/usr/bin/env python3
"""Run unmodified upstream W3C DID tests against captured live TrustLedger responses.

First run installs an isolated, historical test harness (never the application server).
Use --suite /path/to/checkout to reuse a prepared checkout at the pinned commit.
"""
import argparse, datetime, hashlib, json, os, subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
COMMIT='939b31d07d5b1699340ac0702ec0fa46ffcdef0a'
REPOSITORY='https://github.com/w3c/did-test-suite.git'
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--suite',type=Path,default=ROOT/'runtime/did-test-suite')
a=p.parse_args();suite=a.suite.resolve();work=ROOT/'runtime/did-w3c';work.mkdir(parents=True,exist_ok=True)
def run(args,cwd):
    subprocess.run(args,cwd=cwd,check=True)
if not suite.exists():
    run(['git','clone',REPOSITORY,str(suite)],ROOT)
    run(['git','checkout','--detach',COMMIT],suite)
actual=subprocess.check_output(['git','rev-parse','HEAD'],cwd=suite,text=True).strip()
if actual!=COMMIT:raise SystemExit('W3C checkout differs from the pinned commit')
# Reject modified upstream assertions. Local dependency lock regeneration is permitted.
changes=subprocess.check_output(['git','diff','--name-only','HEAD','--','packages'],cwd=suite,text=True).splitlines()
if any(x.endswith('.js') and '/suites/' in x for x in changes):raise SystemExit('Upstream test assertions were modified')
jest=suite/'packages/did-core-test-server/node_modules/.bin/jest'
if not jest.exists():
    run(['npm','install','--ignore-scripts','--no-fund','--no-audit'],suite)
    run(['npx','--no-install','lerna','bootstrap','--ignore-scripts'],suite)
if not (suite/'packages/jest-did-matcher/dist/index.js').exists():
    run(['npm','run','build'],suite/'packages/jest-did-matcher')
fixture=ROOT/'docs/evidence/did-w3c-fixtures.json'
if not fixture.exists():raise SystemExit('Run integrations/did-resolver/live.mjs first')
setup=work/'trustledger-setup.cjs'
setup.write_text('global.systemSuiteConfig = require('+json.dumps(str(fixture))+');\n')
result=work/'jest-result.json';log=work/'jest.log'
cmd=[str(jest),'--runInBand','--setupFiles',str(setup),
     '--testPathPattern','suites/(did-identifier|did-core-properties|did-production|did-consumption|did-resolution)/.*spec.js',
     '--json','--outputFile',str(result)]
with log.open('w') as stream:
    code=subprocess.run(cmd,cwd=suite/'packages/did-core-test-server',stdout=stream,stderr=subprocess.STDOUT).returncode
data=json.loads(result.read_text())
summary={k:data[k] for k in ['success','numTotalTestSuites','numPassedTestSuites','numFailedTestSuites','numTotalTests','numPassedTests','numFailedTests','numPendingTests']}
summary.update(checkedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(),repository=REPOSITORY,commit=COMMIT,
    fixtureSha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),
    scope='Unmodified upstream identifier, core-properties, JSON production/consumption and resolution assertions using captured live responses. Not W3C certification; not a public Universal Resolver deployment.',
    excluded='No JSON-LD HTTP representation, service dereferencing, versionTime, or remote cross-organization federation. Unsupported representation errors tested in project unit and live HTTP tests, not in the old upstream harness.',
    suites=[{'name':Path(x['name']).parent.name,'status':x['status'],'tests':len(x['assertionResults'])} for x in data['testResults']],
    failures=[{'name':t['fullName'],'messages':t['failureMessages']} for s in data['testResults'] for t in s['assertionResults'] if t['status']=='failed'])
(ROOT/'docs/evidence/did-w3c-suite.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
print(json.dumps({k:v for k,v in summary.items() if k not in ['failures','excluded']},ensure_ascii=False,indent=2))
if code or not data['success']:raise SystemExit('W3C checks failed; see runtime/did-w3c/jest.log')
