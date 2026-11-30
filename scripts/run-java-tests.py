#!/usr/bin/env python3
"""Run test groups with local settings without exposing database credentials."""
import argparse
import os
import subprocess
from environment import ROOT, JAVA, environment, port_open
from setup import maven, java_home

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('group',choices=['unit','chain','database','schema'])
a=p.parse_args()
env=dict(os.environ,JAVA_HOME=java_home())
command=[maven(),'-q']
if a.group!='unit':
    if a.group=='database' and port_open(4192):
        raise SystemExit('请先停止Web应用，再单独启动 scripts/dev-services.py，避免后台工作者领取数据库测试夹具。')
    if a.group in ['chain','database'] and not all(port_open(x) for x in [13316,*range(21200,21205)]):
        raise SystemExit('需要本项目MySQL及五个节点正在运行。')
    if a.group=='database':
        env.update(environment())
        env['JAVA_HOME']=java_home()
    names={'chain':'ContractIntegrationTest','database':'DatabaseIntegrationTest','schema':'SchemaCorpusTest'}
    command += ['-Dtest='+names[a.group],'-Dexcluded.test.tags=']
subprocess.run(command+['test'],cwd=ROOT,env=env,check=True)
