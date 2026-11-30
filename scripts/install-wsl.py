#!/usr/bin/env python3
"""Verify a distribution and install it into the Linux home without overwriting data."""
from pathlib import Path, PurePosixPath
import argparse, hashlib, json, os, platform, shutil, stat, subprocess, sys, tempfile

PACKAGES = ['openjdk-21-jre-headless','python3','curl','openssl','jq','lsof',
            'libaio1t64','libnuma1','libncurses6','libatomic1','libgomp1','unzip','xz-utils']


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def verify_source(source):
    manifest_path = source / 'DELIVERY-FILES.json'
    data = json.loads(manifest_path.read_text(encoding='utf-8'))
    if data.get('platform') != 'windows-wsl2-linux-amd64':
        raise RuntimeError('请选择 Windows WSL2 交付包，不能使用 Mac 压缩包。')
    paths = set()
    for row in data['files']:
        relative = PurePosixPath(row['path'])
        if relative.is_absolute() or '..' in relative.parts or not relative.parts:
            raise RuntimeError('交付清单中包含不安全路径')
        if row['path'] in paths or any(part.startswith('runtime') for part in relative.parts):
            raise RuntimeError('交付清单中包含重复项或运行数据')
        paths.add(row['path'])
        file = source / row['path']
        if file.is_symlink() or source.resolve() not in file.resolve().parents:
            raise RuntimeError('交付清单指向目录外或符号链接')
        if not file.is_file() or file.stat().st_size != row['bytes'] or digest(file) != row['sha256']:
            raise RuntimeError('源码包损坏或已修改：' + row['path'])
    return data, digest(manifest_path)


def install_files(source, target):
    data, fingerprint = verify_source(source)
    marker = target / '.windows-installation.json'
    if target.exists():
        if not marker.is_file() or json.loads(marker.read_text()).get('deliverySha256') != fingerprint:
            raise RuntimeError('安装目录已有其他版本或文件，未覆盖。请先备份并选择一个新目录：' + str(target))
        print('已安装相同版本，保留现有源码、账号和账本。', flush=True)
        return
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.trustledger-install-',dir=target.parent) as folder:
        staging = Path(folder) / 'application'
        staging.mkdir(mode=0o700)
        for row in data['files']:
            dest = staging / row['path']
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source / row['path'],dest)
            dest.chmod(int(row.get('mode','0o644'),8) & 0o777)
        shutil.copyfile(source/'DELIVERY-FILES.json',staging/'DELIVERY-FILES.json')
        (staging / marker.name).write_text(json.dumps({'format':'trustledger-wsl-install-v1',
            'deliverySha256':fingerprint,'version':data['version']},indent=2))
        staging.rename(target)
    print('已安装到：' + str(target), flush=True)


def install_packages():
    missing=[]
    for name in PACKAGES:
        result=subprocess.run(['dpkg-query','-W','-f=${Status}',name],capture_output=True,text=True)
        if result.returncode or result.stdout.strip()!='install ok installed':missing.append(name)
    if not missing:
        print('Linux 基础运行环境已经安装。',flush=True)
        return
    print('需要安装 Linux 运行环境；请输入你自己设置的 Ubuntu 密码，输入时不显示字符。',flush=True)
    subprocess.run(['sudo','-v'],check=True)
    subprocess.run(['sudo','apt-get','update'],check=True)
    subprocess.run(['sudo','env','DEBIAN_FRONTEND=noninteractive','apt-get','-o','DPkg::Lock::Timeout=180','install','-y',*missing],check=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--target',type=Path,default=Path.home()/'trustledger-windows')
    args=parser.parse_args()
    if platform.system()!='Linux' or platform.machine().lower() not in ('x86_64','amd64'):
        raise RuntimeError('此包面向 Ubuntu 24.04 x64；ARM Windows 尚不在此包范围。')
    if sys.version_info<(3,12):raise RuntimeError('需要 Ubuntu 24.04 的 Python 3.12 或以上版本。')
    release=dict(line.split('=',1) for line in Path('/etc/os-release').read_text().splitlines() if '=' in line)
    if release.get('ID','').strip('"')!='ubuntu' or release.get('VERSION_ID','').strip('"')!='24.04':
        raise RuntimeError('请安装并选择 Ubuntu-24.04；此安装器不改动其他 Linux 发行版。')
    if os.geteuid()==0:raise RuntimeError('请先在 Ubuntu 创建普通用户，并用该用户运行；不能以 root 安装和启动应用。')
    source=args.source.resolve();target=args.target.expanduser().resolve()
    if str(target).startswith('/mnt/') or target==source or source in target.parents:
        raise RuntimeError('运行目录必须独立放在 Linux 文件系统，例如 ~/trustledger-windows。')
    if not target.exists() and shutil.disk_usage(target.parent).free<25*1024**3:
        raise RuntimeError('Linux 文件系统可用空间不足 25 GiB，请先扩容或释放空间。')
    install_files(source,target)
    install_packages()
    subprocess.run([sys.executable,str(target/'scripts/setup.py')],cwd=target,check=True)
    print('安装完成。回到 Windows 双击 02-start.cmd；首次进入网页时创建你自己的管理员账号。')


if __name__=='__main__':
    try:main()
    except (RuntimeError,OSError,ValueError,subprocess.CalledProcessError) as error:
        print('安装未完成：'+str(error),file=sys.stderr)
        sys.exit(1)
