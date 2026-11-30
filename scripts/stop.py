#!/usr/bin/env python3
"""Stop only processes recorded by this project and matching their ownership."""
from environment import *
import signal

for name, token in [
    ("backend.pid", "trustledger-app-"),
    ("launcher.pid", "scripts/launch.py"),
    ("services.pid", "dev-services.py"),
]:
    p = RUNTIME / name
    if not p.exists():
        continue
    pid = int(p.read_text())
    command = subprocess.run(
        ["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True
    ).stdout
    cwd = subprocess.run(
        ["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"],
        capture_output=True,
        text=True,
    ).stdout
    if token in command and (str(ROOT) in command or ("n" + str(ROOT) + "\n") in cwd):
        # The Java process owns a new session; analysis/download children share its group.
        # Stop those children too, before waiting for the service supervisor.
        try:
            if name == 'backend.pid' and os.getpgid(pid) == pid:
                os.killpg(pid, signal.SIGTERM)
            else:
                os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            p.unlink(missing_ok=True)
            continue
        deadline = time.monotonic() + startup_timeout(180)
        while time.monotonic() < deadline:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                break
            status = Path('/proc') / str(pid) / 'stat'
            if status.exists() and status.read_text().split(') ', 1)[1].startswith('Z '):
                break
            time.sleep(0.4)
        else:
            raise RuntimeError("服务尚未停止，保留数据，请检查日志")
        print("已停止本项目服务", pid)
    p.unlink(missing_ok=True)
