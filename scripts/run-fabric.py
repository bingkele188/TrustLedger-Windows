#!/usr/bin/env python3
from fabric_environment import Network
import signal,time,sys
stopping=False
def stop(*_):
 global stopping
 stopping=True
for sig in [signal.SIGINT,signal.SIGTERM,signal.SIGHUP]:signal.signal(sig,stop)
n=Network()
try:
 n.start()
 while not stopping:
  if any(p.poll() is not None for p in n.children):raise RuntimeError('Fabric child process exited')
  time.sleep(.4)
finally:n.close()
