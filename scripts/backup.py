#!/usr/bin/env python3
"""Private, verified cold backup. Restore always writes a NEW directory."""
from environment import ROOT, RUNTIME, port_open
from pathlib import Path
import argparse, json, hashlib, subprocess, shutil, os, time

KEEP = [
    "mysql",
    "nodes",
    "fabric",
    "objects",
    "snapshots",
    "master.key",
    "deployment.json",
    "local-secrets.json",
    "acceptance-credentials.json",
]


def digest(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def stopped():
    if any(port_open(p) for p in [4192, 13316, *range(21200, 21205), *range(27050,27055), 27151, 27161, 27999]):
        raise RuntimeError("请先停止本项目全部服务，再进行一致性冷备份或恢复")


def copy_file(src, dst):
    # APFS clone copies are independent files; fallback is a regular byte copy.
    if subprocess.run(
        ["cp", "-c", "-p", str(src), str(dst)], capture_output=True
    ).returncode:
        shutil.copy2(src, dst)
    return str(dst)


def manifest(folder):
    rows = []
    for p in sorted(folder.rglob("*")):
        if p.is_symlink():
            raise RuntimeError("备份范围含符号链接，请核对原文件")
        if p.is_file() and p.name != "BACKUP-MANIFEST.json":
            rows.append(
                {
                    "path": p.relative_to(folder).as_posix(),
                    "size": p.stat().st_size,
                    "sha256": digest(p),
                }
            )
    return rows


def validate(folder):
    record = json.loads((folder / "BACKUP-MANIFEST.json").read_text())
    actual = manifest(folder)
    if actual != record["files"]:
        raise RuntimeError("备份文件数量、长度或摘要不符")
    return record


def backup(destination):
    stopped()
    destination = destination.resolve()
    if destination.exists() or destination == RUNTIME or RUNTIME in destination.parents:
        raise RuntimeError("请选择运行目录之外的全新备份目录")
    destination.mkdir(mode=0o700, parents=True)
    for name in KEEP:
        src = RUNTIME / name
        dst = destination / name
        if not src.exists():
            if name == "acceptance-credentials.json":
                continue
            raise RuntimeError("必要备份项缺失：" + name)
        if src.is_dir():
            shutil.copytree(src, dst, copy_function=copy_file)
        else:
            copy_file(src, dst)
    rows = manifest(destination)
    record = {
        "format": "trustledger-cold-backup-v1",
        "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "private": True,
        "files": rows,
    }
    p = destination / "BACKUP-MANIFEST.json"
    p.write_text(json.dumps(record, ensure_ascii=False, indent=2))
    p.chmod(0o600)
    validate(destination)
    return {
        "files": len(rows),
        "bytes": sum(x["size"] for x in rows),
        "destination": str(destination),
        "verified": True,
    }


def restore(source, destination):
    stopped()
    source = source.resolve()
    destination = destination.resolve()
    record = validate(source)
    if destination.exists() or destination == ROOT or source in destination.parents:
        raise RuntimeError("恢复目标必须是一个不存在的新目录，不会覆盖原运行数据")
    shutil.copytree(source, destination, copy_function=copy_file)
    destination.chmod(0o700)
    validate(destination)
    (destination / "BACKUP-MANIFEST.json").unlink()
    return {
        "files": len(record["files"]),
        "destination": str(destination),
        "verified": True,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    b = sub.add_parser("create")
    b.add_argument("destination", type=Path)
    v = sub.add_parser("verify")
    v.add_argument("source", type=Path)
    s = sub.add_parser("restore")
    s.add_argument("source", type=Path)
    s.add_argument("destination", type=Path)
    a = p.parse_args()
    try:
        if a.action == "create":
            result = backup(a.destination)
        elif a.action == "restore":
            result = restore(a.source, a.destination)
        else:
            result = {"verified": True, "files": len(validate(a.source)["files"])}
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (RuntimeError, OSError, ValueError) as e:
        raise SystemExit(str(e))
