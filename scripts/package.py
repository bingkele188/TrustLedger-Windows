#!/usr/bin/env python3
"""Create and verify a portable course bundle, never including live runtime data."""
from pathlib import Path
import argparse,hashlib,json,os,zipfile

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('output',type=Path,nargs='?')
p.add_argument('--manifest-only',action='store_true')
a=p.parse_args();output=a.output.resolve() if a.output else None
if not a.manifest_only and output is None:raise SystemExit('请提供交付包路径')
if output and output.exists():raise SystemExit('目标压缩包已存在，未覆盖。')
if output and (output==ROOT or ROOT in output.parents):raise SystemExit('交付包必须放在工程目录之外。')


def included(path):
    rel=path.relative_to(ROOT)
    if rel.parts[:2]==('fabric','bin'):return path.name in {'bin','identity','gateway','SHA256SUMS'}
    if rel.parts[:2] in [('tools','fabric'),('tools','mysql'),('tools','compat')]:return False
    if rel.parts[:2]==('tests','real-projects') and path.suffix=='.zip':return False
    if any(x in {'node_modules','target','__pycache__','.git','downloads','bin'} or x.startswith('runtime') for x in rel.parts):return False
    if path.name in {'.DS_Store','DELIVERY-FILES.json','.windows-installation.json'} or path.suffix in {'.log','.pyc','.key','.pem','.pid'}:return False
    if rel.parts[:2]==('frontend','dist'):return False
    return True


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(4*1024*1024),b''):h.update(block)
    return h.hexdigest()


known=[]
for name in ['local-secrets.json','acceptance-credentials.json']:
    source=ROOT/'runtime'/name
    if source.exists():
        def collect(x,key=''):
            if isinstance(x,dict):
                for k,v in x.items():collect(v,k)
            elif isinstance(x,str) and 'password' in key.lower() and len(x)>=10:known.append(x.encode())
        collect(json.loads(source.read_text()))
files=[]
for folder,dirs,names in os.walk(ROOT):
    dirs[:]=[d for d in dirs if included(Path(folder)/d)]
    for name in names:
        file=Path(folder)/name
        if included(file):
            if file.is_symlink():raise SystemExit('源码范围含符号链接，未打包：'+str(file.relative_to(ROOT)))
            if file.stat().st_size<20*1024*1024:
                data=file.read_bytes()
                if any(secret in data for secret in known):raise SystemExit('发现本机密码，未打包；请检查文件：'+str(file.relative_to(ROOT)))
            files.append(file)
files.sort(key=lambda p:p.relative_to(ROOT).as_posix())
for required in ['README.md','NOTICE.md','release/trustledger-2.0.0.jar','01-install.cmd','02-start.cmd','03-stop.cmd','04-diagnose.cmd','windows/manage.ps1','scripts/install-wsl.py','scripts/linux_tools.py','pom.xml','frontend/package-lock.json','fabric/bin/identity','fabric/bin/gateway','fabric/bin/SHA256SUMS','tools/linux-amd64-manifest.json']:
    if ROOT/required not in files:raise SystemExit('交付项缺失：'+required)
jar=ROOT/'release/trustledger-2.0.0.jar'
if digest(jar)!=(ROOT/'release/SHA256SUMS').read_text().split()[0]:raise SystemExit('JAR摘要不符')
rows=[{'path':f.relative_to(ROOT).as_posix(),'bytes':f.stat().st_size,'sha256':digest(f),'mode':oct(f.stat().st_mode&0o777)} for f in files]
manifest={'format':'trustledger-delivery-v1','version':'2.3-windows-wsl2-preview-20261124','platform':'windows-wsl2-linux-amd64','files':rows,'excludes':'Live databases, nodes, private keys, passwords, runtime directories, dependencies caches and private backups'}
if a.manifest_only:
    (ROOT/'DELIVERY-FILES.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    print('交付清单已生成，文件数：'+str(len(rows)))
    raise SystemExit(0)
output.parent.mkdir(parents=True,exist_ok=True)
base='TrustLedger-Windows/'
with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for f in files:z.write(f,base+f.relative_to(ROOT).as_posix())
    z.writestr(base+'DELIVERY-FILES.json',json.dumps(manifest,ensure_ascii=False,indent=2))
with zipfile.ZipFile(output) as z:
    if z.testzip() is not None:raise SystemExit('压缩包CRC校验失败')
    for row in rows:
        raw=z.read(base+row['path'])
        if len(raw)!=row['bytes'] or hashlib.sha256(raw).hexdigest()!=row['sha256']:raise SystemExit('压缩后摘要不符')
sha=digest(output)
output.with_suffix('.zip.sha256').write_text(sha+'  '+output.name+'\n')
print(json.dumps({'file':str(output),'files':len(rows)+1,'bytes':output.stat().st_size,'sha256':sha,'verified':True,'runtimeExcluded':True,'knownLocalPasswordsChecked':bool(known)},ensure_ascii=False,indent=2))
