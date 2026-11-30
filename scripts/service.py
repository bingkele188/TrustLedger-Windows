#!/usr/bin/env python3
"""Small Linux service controller used by the Windows launchers."""
from environment import ROOT, RUNTIME, JAVA, MYSQL, port_open, startup_timeout
from pathlib import Path
import argparse, json, os, subprocess, sys, time, urllib.request

HEALTH_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def owned_launcher():
    try:
        pid = int((RUNTIME / 'launcher.pid').read_text())
        proc = Path('/proc') / str(pid)
        command = (proc / 'cmdline').read_bytes().replace(b'\0', b' ').decode()
        return pid if (proc / 'cwd').resolve() == ROOT and 'scripts/launch.py' in command else None
    except (FileNotFoundError, ProcessLookupError, PermissionError, ValueError):
        return None


def ready():
    if not port_open(4192):
        return False
    try:
        # Never route loopback health checks through a Windows/user proxy.
        with HEALTH_OPENER.open('http://127.0.0.1:4192/api/session', timeout=3) as response:
            return 'setupRequired' in json.load(response)
    except Exception:
        return False


def start():
    if port_open(4192):
        if owned_launcher() and ready():
            print('链证已运行：http://localhost:4192/')
            return
        raise RuntimeError('4192 端口已被另一进程占用；未启动，也未停止该进程。')
    if owned_launcher():
        print('链证正在启动，等待现有启动任务。', flush=True)
        process = None
    else:
        RUNTIME.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (RUNTIME / 'launcher.log').open('ab') as log:
            process = subprocess.Popen([sys.executable, '-u', str(ROOT / 'scripts/launch.py'), '--no-browser'],
                cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        print('正在启动数据库、两套区块链和网页服务；首次启动需要几分钟。', flush=True)
    end = time.monotonic() + startup_timeout(720)
    while time.monotonic() < end:
        if process and process.poll() is not None:
            raise RuntimeError('启动失败；请运行 04-diagnose.cmd，详细记录在 runtime/launcher.log。')
        if owned_launcher() and ready():
            print('链证已就绪：http://localhost:4192/')
            return
        time.sleep(3)
    raise RuntimeError('等待就绪超时，未强制关闭正在启动的服务；请运行 04-diagnose.cmd。')


def diagnose():
    import platform
    print(json.dumps({'platform': platform.platform(), 'machine': platform.machine(),
        'root': str(ROOT), 'java': str(JAVA), 'mysql': str(MYSQL), 'launcher': owned_launcher(),
        'webReady': ready(), 'ports': {str(p): port_open(p) for p in [4192,13316,*range(21200,21205),*range(27050,27055),27151,27161,27999]}},
        ensure_ascii=False, indent=2))
    print('日志目录：' + str(RUNTIME))
    for relative in ['launcher.log','mysql.log','services.log','application.log']:
        path = RUNTIME / relative
        if path.is_file():
            print('\n[' + relative + '，最近 15 行]')
            with path.open('rb') as stream:
                stream.seek(max(0,path.stat().st_size-12000))
                print('\n'.join(stream.read().decode(errors='replace').splitlines()[-15:]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['start','stop','status','diagnose'])
    action = parser.parse_args().action
    try:
        if action == 'start': start()
        elif action == 'stop': subprocess.run([sys.executable,str(ROOT/'scripts/stop.py')],cwd=ROOT,check=True)
        elif action == 'status': print('RUNNING' if owned_launcher() and ready() else 'STARTING' if owned_launcher() else 'STOPPED')
        else: diagnose()
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
