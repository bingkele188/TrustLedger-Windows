#!/usr/bin/env python3
"""Own the private database, five nodes and the application. Never resets data."""
from environment import *
from setup import prepare
import sys, signal, urllib.request, webbrowser, argparse, fcntl

children = []
stopping = False
lock = None


def stop(*_):
    global stopping
    stopping = True


for sig in [signal.SIGINT, signal.SIGTERM, signal.SIGHUP]:
    signal.signal(sig, stop)
p = argparse.ArgumentParser()
p.add_argument("--no-browser", action="store_true")
p.add_argument("--build", action="store_true")
args = p.parse_args()
try:
    RUNTIME.mkdir(mode=0o700, exist_ok=True)
    RUNTIME.chmod(0o700)
    lock = (RUNTIME / '.launch.lock').open('a')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise RuntimeError('此项目已在启动或运行中，请查看状态，不要重复启动。')
    if port_open(4192):
        raise RuntimeError('4192 端口已有服务，未启动第二套系统；请使用 04-diagnose.cmd 检查。')
    print('正在校验运行环境与交付文件。', flush=True)
    prepare(args.build)
    RUNTIME.mkdir(mode=0o700, exist_ok=True)
    (RUNTIME / "launcher.pid").write_text(str(os.getpid()))
    print('正在启动项目私有数据库。', flush=True)
    children.append(start_mysql())
    print('正在启动 FISCO BCOS 网络。', flush=True)
    prepare_chain()
    with (RUNTIME / "services.log").open("ab") as log:
        children.append(
            subprocess.Popen(
                [sys.executable, "-u", str(ROOT / "scripts/run-nodes.py")],
                cwd=ROOT,
                stdout=log,
                stderr=log,
                start_new_session=True,
            )
        )
    deadline = time.monotonic() + startup_timeout(120)
    while not all(port_open(p) for p in range(21200, 21205)):
        if (
            stopping
            or any(c.poll() is not None for c in children)
            or time.monotonic() > deadline
        ):
            raise RuntimeError("节点启动未完成，请查看 runtime/services.log")
        time.sleep(0.5)
    print('正在启动 Fabric 身份网络。', flush=True)
    with (RUNTIME / "services.log").open("ab") as log:
        fabric_process=subprocess.Popen([sys.executable,"-u",str(ROOT/"scripts/run-fabric.py")],cwd=ROOT,stdout=log,stderr=log,start_new_session=True)
    children.append(fabric_process)
    deadline=time.monotonic()+startup_timeout(300)
    while not (port_open(27999) and (RUNTIME/"fabric/deployed.json").exists()):
        if stopping or fabric_process.poll() is not None or time.monotonic()>deadline:
            raise RuntimeError("Fabric 尚未启动，请查看 runtime/fabric/logs 与 services.log")
        time.sleep(.4)
    jar = ROOT / "release/trustledger-2.0.0.jar"
    print('正在启动网页服务与业务合约。', flush=True)
    immutable = RUNTIME / (
        "trustledger-app-" + hashlib.sha256(jar.read_bytes()).hexdigest()[:12] + ".jar"
    )
    if not immutable.exists():
        shutil.copy2(jar, immutable)
    with (RUNTIME / "application.log").open("ab") as log:
        app = subprocess.Popen(
            [
                str(JAVA),
                "--enable-native-access=ALL-UNNAMED",
                "-Xmx1400m",
                "-Djava.net.preferIPv4Stack=true",
                "-jar",
                str(immutable),
            ],
            cwd=ROOT,
            env=environment(),
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
    children.append(app)
    (RUNTIME / "backend.pid").write_text(str(app.pid))
    deadline = time.monotonic() + startup_timeout(180)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    while not stopping:
        if any(c.poll() is not None for c in children):
            raise RuntimeError("有本机服务退出，请查看 runtime 日志")
        try:
            with opener.open(
                "http://127.0.0.1:4192/api/session", timeout=2
            ) as response:
                ready = json.load(response)
            break
        except Exception:
            if time.monotonic() > deadline:
                raise RuntimeError("应用启动超时，请查看 runtime/application.log")
            time.sleep(0.5)
    if not stopping:
        print(
            "链证已启动：http://127.0.0.1:4192/\nWindows 后台运行请使用 03-stop.cmd 停止服务。\n首次使用请创建管理员；漏洞库在后台下载和导入，完成后可分析软件。",
            flush=True,
        )
        if not args.no_browser:
            webbrowser.open("http://127.0.0.1:4192/")
    while not stopping:
        if any(c.poll() is not None for c in children):
            raise RuntimeError("本机服务异常退出，请检查日志后重新启动")
        time.sleep(0.5)
except (RuntimeError, subprocess.CalledProcessError) as e:
    print("启动未完成：" + str(e), file=sys.stderr)
    sys.exit(1)
finally:
    for c in reversed(children):
        # Every child above was created with start_new_session=True.
        # Its process group can include a running Grype/Syft/Gateway subprocess.
        try:
            os.killpg(c.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            c.wait(timeout=35)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(c.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            c.wait()
    launcher_file = RUNTIME / 'launcher.pid'
    if launcher_file.exists() and launcher_file.read_text().strip() == str(os.getpid()):
        (RUNTIME / 'backend.pid').unlink(missing_ok=True)
        launcher_file.unlink(missing_ok=True)
    if lock:
        lock.close()
