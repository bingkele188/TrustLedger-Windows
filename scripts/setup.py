#!/usr/bin/env python3
"""Prepare pinned Linux tools and optionally rebuild the Windows/WSL2 bundle."""
from environment import ROOT, JAVA, run
from linux_tools import prepare_all, digest, require_platform
import argparse, os, re, shutil, subprocess, sys


def java_home():
    return str(JAVA.resolve().parent.parent)


def maven():
    executable = shutil.which("mvn")
    if not executable:
        raise RuntimeError("源码构建需要 Maven 3.9、Node.js 22+ 和 Go；运行交付包不需要这些构建工具。")
    return executable


def build():
    env = dict(os.environ, JAVA_HOME=java_home())
    run([sys.executable, "scripts/build-fabric.py"], env=env)
    run(["npm", "ci"])
    run(["node", "scripts/compile-contracts.cjs"])
    run(["npm", "--prefix", "frontend", "ci"])
    run(["npm", "--prefix", "frontend", "run", "build"])
    run([maven(), "-q", "clean", "package"], env=env)
    jar = ROOT / "release/trustledger-2.0.0.jar"
    jar.parent.mkdir(exist_ok=True)
    shutil.copy2(ROOT / "target/trustledger-2.0.0.jar", jar)
    (jar.parent / "SHA256SUMS").write_text(digest(jar) + "  " + jar.name + "\n")


def prepare(force=False):
    require_platform()
    if not JAVA.is_file():
        raise RuntimeError("缺少 Java 21，请先运行 01-install.cmd。")
    version = subprocess.run([str(JAVA), "-version"], capture_output=True, text=True, check=True)
    if not re.search(r'version "21[.\"]', version.stderr + version.stdout):
        raise RuntimeError("此发行包要求 Java 21。请安装 openjdk-21-jre-headless。")
    prepare_all()
    if force:
        build()
    jar = ROOT / "release/trustledger-2.0.0.jar"
    expected = (ROOT / "release/SHA256SUMS").read_text().split()[0]
    if not jar.is_file() or digest(jar) != expected:
        raise RuntimeError("应用 JAR 缺失或摘要不符，请重新解压交付包。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true")
    prepare(parser.parse_args().build)
    print("Linux x64 工具与应用已准备完成。")
