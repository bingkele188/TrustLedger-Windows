#!/usr/bin/env python3
"""Fetch pinned originals; append frozen dependency lockfiles without executing the apps."""
from pathlib import Path
import subprocess,hashlib,json,zipfile
root=Path(__file__).resolve().parent/'real-projects'
def verify(path,digest):
 if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:raise SystemExit('Input digest mismatch: '+str(path))
for item in json.loads((root/'manifest.json').read_text()):
 source=item.get('upstream',item);original=root/source['file'];target=root/item['file']
 if not original.exists():subprocess.run(['curl','-fL','--retry','3','-o',str(original),source['url']],check=True)
 verify(original,source['sha256'])
 if 'overlays' in item and not target.exists():
  for addition in item['overlays']:verify(root/addition['path'],addition['sha256'])
  with zipfile.ZipFile(original) as src,zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as out:
   for entry in src.infolist():out.writestr(entry,src.read(entry.filename))
   for addition in item['overlays']:
    info=zipfile.ZipInfo(addition['destination'],(2026,11,23,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
    out.writestr(info,(root/addition['path']).read_bytes())
 verify(target,item['sha256']);print(item['name'],item['version'],'verified')
