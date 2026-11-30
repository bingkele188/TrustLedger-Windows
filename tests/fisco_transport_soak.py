#!/usr/bin/env python3
"""Opt-in real-node concurrent read test; do not run concurrently with fault tests."""
import argparse,os,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--seconds',type=int,default=1800);a=p.parse_args()
if a.seconds<120:raise SystemExit('At least 120 seconds required')
cp=ROOT/'runtime/interop-classpath.txt';cp.parent.mkdir(exist_ok=True)
subprocess.run(['mvn','-q','test-compile','dependency:build-classpath','-Dmdep.outputFile='+str(cp),'-Dmdep.includeScope=test'],cwd=ROOT,check=True)
java=Path(os.environ.get('TRUSTLEDGER_JAVA_HOME',os.environ.get('JAVA_HOME','/usr/lib/jvm/java-21-openjdk-amd64')))/'bin/java'
classpath=os.pathsep.join([str(ROOT/'target/test-classes'),str(ROOT/'target/classes'),cp.read_text().strip()])
subprocess.run([str(java),'--enable-native-access=ALL-UNNAMED','-Xmx256m','-cp',classpath,'cn.trustledger.FiscoTransportSoak',str(ROOT),str(a.seconds)],cwd=ROOT,check=True)
