#!/usr/bin/env python3
"""Own five foreground node processes; stop only children created by this script."""
from pathlib import Path
import json
import signal
import socket
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
children = []
stopping = False


def occupied(port):
    with socket.socket() as connection:
        connection.settimeout(0.3)
        return connection.connect_ex(("127.0.0.1", port)) == 0


def stop(*_):
    global stopping
    stopping = True


signal.signal(signal.SIGINT, stop)
signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGHUP, stop)
try:
    for port in list(range(21200, 21205)) + list(range(31300, 31305)):
        if occupied(port):
            raise SystemExit(f"端口 {port} 已被占用，已停止，未创建第二套网络。")
    for index in range(5):
        node = ROOT / "runtime/nodes/127.0.0.1" / f"node{index}"
        with (node / "supervisor.log").open("ab") as log:
            children.append(
                subprocess.Popen(
                    [
                        str(ROOT / "tools/bin/fisco-bcos"),
                        "-c",
                        "config.ini",
                        "-g",
                        "config.genesis",
                    ],
                    cwd=node,
                    stdout=log,
                    stderr=log,
                )
            )
    (ROOT / "runtime/node-pids.json").write_text(json.dumps([p.pid for p in children]))
    print("5 个本机 FISCO BCOS 节点已启动。", flush=True)
    while not stopping:
        failed = [i for i, child in enumerate(children) if child.poll() is not None]
        if failed:
            raise SystemExit(
                f"节点 {failed} 意外退出，正在停止本次启动的网络，请检查节点日志。"
            )
        time.sleep(0.5)
finally:
    for child in children:
        if child.poll() is None:
            child.terminate()
    deadline = time.monotonic() + 25
    for child in children:
        try:
            child.wait(timeout=max(0.1, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
    if children:
        (ROOT / "runtime/node-pids.json").unlink(missing_ok=True)
