#!/usr/bin/env python3
from pathlib import Path
import os,shutil,subprocess,hashlib
R=Path(__file__).resolve().parents[1]
go=os.environ.get('TRUSTLEDGER_GO') or shutil.which('go')
if not go:raise SystemExit('源码构建需要 Go 1.26.4 或以上；请按 Go 官方 Linux 安装说明配置。运行交付包不需要 Go。')
B=R/'fabric/bin';B.mkdir(exist_ok=True)
for name in ['identity','gateway']:
 subprocess.run([go,'build','-trimpath','-o',str(B/name),'./cmd/'+name],cwd=R/'fabric',env=dict(os.environ,CGO_ENABLED='0'),check=True)
(B/'SHA256SUMS').write_text(''.join(hashlib.sha256((B/n).read_bytes()).hexdigest()+'  '+n+'\n' for n in ['identity','gateway']))
print('Fabric application binaries built and hashed')
