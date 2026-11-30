#!/usr/bin/env python3
"""Isolated local services. Never resets an existing database or chain."""
from pathlib import Path
import os, json, subprocess, socket, time, hashlib, shutil, secrets, tempfile

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "runtime"
JAVA = Path(os.environ.get('TRUSTLEDGER_JAVA_HOME', '/usr/lib/jvm/java-21-openjdk-amd64')) / 'bin/java'
MYSQL = ROOT / 'tools/mysql/bin'
SOCKET_DIR = Path(tempfile.gettempdir()) / (
    'trustledger-' + str(os.getuid()) + '-' + hashlib.sha256(str(ROOT).encode()).hexdigest()[:10]
)


def startup_timeout(seconds):
    factor = float(os.environ.get('TRUSTLEDGER_TIMEOUT_FACTOR', '1'))
    if not 1 <= factor <= 20:
        raise RuntimeError('TRUSTLEDGER_TIMEOUT_FACTOR must be between 1 and 20')
    return seconds * factor


def mysql_environment():
    # Ubuntu 24.04 renamed the x86-64 libaio SONAME; keep the alias project-local.
    paths = [str(ROOT / 'tools/compat')]
    if os.environ.get('LD_LIBRARY_PATH'):
        paths.append(os.environ['LD_LIBRARY_PATH'])
    return dict(os.environ, LD_LIBRARY_PATH=os.pathsep.join(paths))


def port_open(port):
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def run(args, **kw):
    return subprocess.run([str(a) for a in args], cwd=ROOT, check=True, **kw)


def secrets_config():
    p = RUNTIME / "local-secrets.json"
    if not p.exists():
        if (RUNTIME / "mysql/auto.cnf").exists():
            raise RuntimeError(
                "已有数据库但缺少原凭据，请恢复 local-secrets.json，不能重置"
            )
        p.write_text(
            json.dumps(
                {
                    "rootPassword": secrets.token_hex(24),
                    "appPassword": secrets.token_hex(24),
                }
            )
        )
        p.chmod(0o600)
    return json.loads(p.read_text())


def start_mysql():
    RUNTIME.mkdir(mode=0o700, exist_ok=True)
    RUNTIME.chmod(0o700)
    if not MYSQL.joinpath("mysqld").exists():
        raise RuntimeError("缺少项目私有 MySQL 8.4，请先运行 01-install.cmd。")
    if port_open(13316):
        raise RuntimeError("数据库端口13316已占用；请使用正在运行的窗口")
    SOCKET_DIR.mkdir(mode=0o700, exist_ok=True)
    SOCKET_DIR.chmod(0o700)
    secret = secrets_config()
    data = RUNTIME / "mysql"
    fresh = not (data / "auto.cnf").exists()
    if fresh:
        data.mkdir(mode=0o700, exist_ok=True)
        with (RUNTIME / "mysql-init.log").open("ab") as log:
            run(
                [
                    MYSQL / "mysqld",
                    "--no-defaults",
                    f"--datadir={data}",
                    "--initialize-insecure",
                ],
                stdout=log,
                stderr=log,
                env=mysql_environment(),
            )
    conf = RUNTIME / "mysql.cnf"
    conf.write_text(
        f"[mysqld]\nbasedir={MYSQL.parent}\ndatadir={data}\nbind-address=127.0.0.1\nport=13316\nsocket={SOCKET_DIR}/mysql.sock\npid-file={RUNTIME}/mysql.pid\nlog-error={RUNTIME}/mysql.log\nmysqlx=0\nlocal-infile=0\ninnodb-buffer-pool-size=256M\n"
    )
    conf.chmod(0o600)
    client = RUNTIME / "mysql-client.cnf"
    client.write_text(
        f'[client]\nuser=root\npassword={secret["rootPassword"]}\nsocket={SOCKET_DIR}/mysql.sock\n'
    )
    client.chmod(0o600)
    out = (RUNTIME / "mysql-supervisor.log").open("ab")
    process = subprocess.Popen(
        [str(MYSQL / "mysqld"), f"--defaults-file={conf}"]
        + (["--skip-networking"] if fresh else []),
        stdout=out,
        stderr=out,
        start_new_session=True,
        env=mysql_environment(),
    )
    out.close()
    try:
        deadline = time.monotonic() + startup_timeout(90)
        while time.monotonic() < deadline:
            args = (
                [str(MYSQL / "mysqladmin")]
                + (
                    [
                        "--no-defaults",
                        "--user=root",
                        f"--socket={SOCKET_DIR}/mysql.sock",
                    ]
                    if fresh
                    else [f"--defaults-file={client}"]
                )
                + ["ping"]
            )
            if (
                subprocess.run(
                    args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    env=mysql_environment(),
                ).returncode
                == 0
            ):
                break
            if process.poll() is not None:
                raise RuntimeError("MySQL启动失败，查看 runtime/mysql.log")
            time.sleep(0.3)
        else:
            raise RuntimeError("数据库启动超时")
        if fresh:
            sql = f"ALTER USER 'root'@'localhost' IDENTIFIED BY '{secret['rootPassword']}'; CREATE DATABASE trustledger CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin; CREATE USER 'trustledger'@'127.0.0.1' IDENTIFIED BY '{secret['appPassword']}'; CREATE USER 'trustledger'@'localhost' IDENTIFIED BY '{secret['appPassword']}'; GRANT ALL ON trustledger.* TO 'trustledger'@'127.0.0.1'; GRANT ALL ON trustledger.* TO 'trustledger'@'localhost';"
            run(
                [
                    MYSQL / "mysql",
                    "--no-defaults",
                    "--user=root",
                    f"--socket={SOCKET_DIR}/mysql.sock",
                ],
                input=sql.encode(),
                stdout=subprocess.DEVNULL,
                env=mysql_environment(),
            )
            process.terminate()
            process.wait(timeout=30)
            return start_mysql()
        return process
    except BaseException:
        process.terminate()
        process.wait(timeout=30)
        raise


def prepare_chain():
    nodes = RUNTIME / "nodes"
    if nodes.exists():
        if not all(
            (nodes / "127.0.0.1" / f"node{i}" / "config.genesis").exists()
            for i in range(5)
        ):
            raise RuntimeError("现有节点不完整，请恢复备份")
        return
    if (RUNTIME / "deployment.json").exists():
        raise RuntimeError("原链缺失，禁止建立替代链")
    run(
        [
            "bash",
            "tools/build_chain_local.sh",
            "-l",
            "127.0.0.1:5",
            "-o",
            "runtime/nodes",
            "-e",
            "tools/bin/fisco-bcos",
            "-p",
            "31300,21200",
            "-v",
            "3.0.0",
        ]
    )
    for cfg in nodes.glob("127.0.0.1/node*/config.ini"):
        if "[chain]" not in cfg.read_text():
            with cfg.open("a") as out:
                out.write(
                    "\n[chain]\nsm_crypto=false\nchain_id=chain0\ngroup_id=group0\n"
                )
    for p in nodes.rglob("*"):
        if p.is_file() and p.suffix in (".key", ".pem"):
            p.chmod(0o600)


def environment():
    return dict(
        os.environ,
        TRUSTLEDGER_ROOT=str(ROOT),
        TRUSTLEDGER_DB_PASSWORD=secrets_config()["appPassword"],
    )


if __name__ == "__main__":
    prepare_chain()
    print("节点配置已准备")
