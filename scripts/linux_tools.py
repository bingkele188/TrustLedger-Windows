"""Pinned Linux x86-64 dependencies for the Windows/WSL2 distribution."""
from pathlib import Path, PurePosixPath
import hashlib, json, os, platform, shutil, subprocess, tarfile, tempfile

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def require_platform():
    if platform.system() != "Linux" or platform.machine().lower() not in ("x86_64", "amd64"):
        raise RuntimeError("此包需要 Windows WSL2 / Ubuntu 24.04 x64；请使用 Windows 启动入口。")
    if os.geteuid() == 0:
        raise RuntimeError("请用 Ubuntu 普通用户启动，不要用 root 或 sudo 启动应用。")
    if str(ROOT).startswith("/mnt/"):
        raise RuntimeError("请先运行 01-install.cmd，把项目安装到 Linux 用户目录；不要从 Windows 挂载盘启动。")


def manifest():
    return json.loads((ROOT / "tools/linux-amd64-manifest.json").read_text())


def download(spec):
    folder = ROOT / "tools/downloads"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / spec["url"].rsplit("/", 1)[1]
    if target.exists():
        if digest(target) != spec["archiveSha256"]:
            raise RuntimeError(f"下载缓存校验失败：{target.name}；请移走该文件后重新安装。")
        return target
    temp = target.with_name(target.name + ".part")
    print("下载并校验：" + target.name, flush=True)
    subprocess.run(["curl", "--fail", "--location", "--retry", "3", "--connect-timeout", "30",
                    "--max-time", "1200", "--output", str(temp), spec["url"]], check=True)
    if digest(temp) != spec["archiveSha256"]:
        raise RuntimeError("官方工具下载摘要不符，未安装：" + target.name)
    temp.replace(target)
    return target


def safe_relative(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise RuntimeError("工具包包含不安全路径：" + name)
    return path


def verify_files(directory, files):
    for name, expected in files.items():
        safe_relative(name)
        file = directory / name
        if not file.is_file() or file.is_symlink() or digest(file) != expected:
            raise RuntimeError("工具文件缺失或摘要不符：" + str(file))


def install_tree(name, directory):
    spec = manifest()["tools"][name]
    marker = directory / ".trustledger-tool.json"
    if directory.exists():
        if not marker.is_file() or json.loads(marker.read_text()).get("archiveSha256") != spec["archiveSha256"]:
            raise RuntimeError("工具目录已有其他内容，未覆盖：" + str(directory))
        verify_files(directory, spec["files"])
        return
    archive = download(spec)
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".install-", dir=directory.parent) as tmp:
        staging = Path(tmp)
        with tarfile.open(archive) as bundle:
            for member in bundle.getmembers():
                if member.name not in (".", "./"):
                    safe_relative(member.name)
            bundle.extractall(staging, filter="data")
        source = staging / spec.get("archiveRoot", "")
        verify_files(source, spec["files"])
        (source / ".trustledger-tool.json").write_text(json.dumps({
            "name": name, "archiveSha256": spec["archiveSha256"], "url": spec["url"]}))
        source.rename(directory)


def install_binary(name):
    spec = manifest()["tools"][name]
    directory = ROOT / "tools/bin"
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / name
    member_name, expected = next(iter(spec["files"].items()))
    if target.exists():
        if target.is_symlink() or digest(target) != expected:
            raise RuntimeError("可执行程序摘要不符：" + name)
        target.chmod(0o755)
        return
    with tarfile.open(download(spec)) as bundle:
        member = bundle.getmember(member_name)
        if not member.isfile():
            raise RuntimeError("工具包结构异常：" + name)
        temp = target.with_suffix(".part")
        with bundle.extractfile(member) as source, temp.open("wb") as out:
            shutil.copyfileobj(source, out)
    if digest(temp) != expected:
        raise RuntimeError("可执行程序摘要不符：" + name)
    temp.chmod(0o755)
    temp.replace(target)


def prepare_fabric():
    require_platform()
    install_tree("fabric", ROOT / "tools/fabric")
    for line in (ROOT / "fabric/bin/SHA256SUMS").read_text().splitlines():
        expected, name = line.split()
        if name not in ("identity", "gateway"):
            raise RuntimeError("Fabric 应用摘要清单异常")
        binary = ROOT / "fabric/bin" / name
        if digest(binary) != expected:
            raise RuntimeError("Fabric 应用程序摘要不符：" + name)
        binary.chmod(0o755)
        with binary.open("rb") as stream:
            header = stream.read(20)
        if header[:4] != b"\x7fELF" or header[18:20] != b"\x3e\x00":
            raise RuntimeError("Fabric 程序不是 Linux x64 版本：" + name)


def prepare_all():
    require_platform()
    for name in ("fisco-bcos", "syft", "grype"):
        install_binary(name)
    install_tree("mysql", ROOT / "tools/mysql")
    prepare_mysql_compat()
    prepare_fabric()


def prepare_mysql_compat():
    directory = ROOT / 'tools/compat'
    directory.mkdir(parents=True, exist_ok=True)
    system = Path('/usr/lib/x86_64-linux-gnu')
    if not (system / 'libaio.so.1').is_file():
        target = system / 'libaio.so.1t64'
        if not target.is_file():
            raise RuntimeError('缺少 Ubuntu libaio1t64，请重新运行安装入口。')
        alias = directory / 'libaio.so.1'
        if alias.exists() or alias.is_symlink():
            if not alias.is_symlink() or alias.resolve() != target.resolve():
                raise RuntimeError('项目兼容库目录存在其他文件，未覆盖。')
        else:
            alias.symlink_to(target)
    from environment import mysql_environment
    result = subprocess.run([str(ROOT/'tools/mysql/bin/mysqld'),'--version'],
        env=mysql_environment(),capture_output=True,text=True)
    if result.returncode:
        raise RuntimeError('MySQL 运行库检查失败：'+result.stderr[-1000:])
