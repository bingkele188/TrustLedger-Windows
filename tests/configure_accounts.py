#!/usr/bin/env python3
"""Record existing, dedicated course-test accounts locally; never creates users."""
from pathlib import Path
from getpass import getpass
import json,os
from http_client import Client

out=Path(__file__).resolve().parents[1]/'runtime/acceptance-credentials.json'
if out.exists():raise SystemExit('验收账号文件已存在，未覆盖。')
values={};actors=[]
for key,label,role in [('admin','本机管理员','ADMIN'),('reviewer','同组织独立审核员','REVIEWER')]:
    username=input(label+'用户名：').strip();password=getpass(label+'密码：')
    c=Client();user=c.login(username,password);c.request('/api/logout','POST')
    if user['role']!=role:raise SystemExit(label+'角色不符。')
    actors.append(user);values[key]={'username':username,'password':password}
if actors[0]['org']!=actors[1]['org'] or actors[0]['id']==actors[1]['id']:
    raise SystemExit('需要同组织的两个独立账号。')
fd=os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
with os.fdopen(fd,'w') as f:json.dump(values,f,ensure_ascii=False,indent=2)
print('本机私有验收账号已记录；不会进入源码交付包。')
