#!/usr/bin/env python3
from environment import *
import signal, sys

children = []
stop = False


def halt(*_):
    global stop
    stop = True


for signum in [signal.SIGINT, signal.SIGTERM, signal.SIGHUP]:
    signal.signal(signum, halt)
try:
    (RUNTIME / "services.pid").write_text(str(os.getpid()))
    children.append(start_mysql())
    prepare_chain()
    children.append(
        subprocess.Popen(
            [sys.executable, "-u", "scripts/run-nodes.py"],
            cwd=ROOT,
            start_new_session=True,
        )
    )
    children.append(subprocess.Popen([sys.executable,"-u","scripts/run-fabric.py"],cwd=ROOT,start_new_session=True))
    print("V2 MySQL、FISCO与Fabric节点正在运行", flush=True)
    while not stop:
        if any(p.poll() is not None for p in children):
            raise RuntimeError("服务异常停止")
        time.sleep(0.5)
finally:
    for p in reversed(children):
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGTERM)
            try:
                p.wait(timeout=30)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
    (RUNTIME / "services.pid").unlink(missing_ok=True)
