#!/usr/bin/env python3
"""Restart the owned local stack; retained filename for existing test callers."""
from environment import ROOT, RUNTIME, port_open
import subprocess
import sys
import time
import urllib.request

subprocess.run([sys.executable, str(ROOT / "scripts/stop.py")], cwd=ROOT, check=True)
deadline = time.monotonic() + 60
while any(port_open(port) for port in [4192, 13316, *range(21200, 21205), *range(27050,27055), 27151, 27161, 27999]):
    if time.monotonic() > deadline:
        raise RuntimeError("本项目服务尚未停止，未启动重复进程")
    time.sleep(0.5)
RUNTIME.mkdir(parents=True, exist_ok=True)
with (RUNTIME / "launcher.log").open("ab") as log:
    process = subprocess.Popen(
        [sys.executable, "-u", str(ROOT / "scripts/launch.py"), "--no-browser"],
        cwd=ROOT,
        stdout=log,
        stderr=log,
        start_new_session=True,
    )
deadline = time.monotonic() + 180
while True:
    if process.poll() is not None:
        raise RuntimeError("启动进程退出，请查看 runtime/launcher.log")
    try:
        with urllib.request.urlopen("http://127.0.0.1:4192/api/session", timeout=2) as response:
            if response.status == 200:
                break
    except Exception:
        if time.monotonic() > deadline:
            raise RuntimeError("应用未就绪，请查看 runtime/application.log")
        time.sleep(0.5)
print("本项目数据库、FISCO、Fabric与应用已重新启动：http://127.0.0.1:4192/")
