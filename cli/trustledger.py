#!/usr/bin/env python3
"""链证命令行：数字身份、SBOM、漏洞分析、发布与核验。"""
from pathlib import Path
import argparse, getpass, http.cookiejar, json, os, sys, time, urllib.request, urllib.error, urllib.parse, zipfile, tempfile, subprocess, shutil

ROOT = Path(__file__).resolve().parents[1]


class API:
    def __init__(self, url, cookies):
        parsed=urllib.parse.urlsplit(url)
        if parsed.scheme!="http" or parsed.hostname!="127.0.0.1" or parsed.username is not None or parsed.password is not None:
            raise ValueError("本机工具仅允许连接 127.0.0.1")
        self.url = url.rstrip("/")
        self.file = Path(cookies)
        self.file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.cookies = http.cookiejar.LWPCookieJar(str(self.file))
        if self.file.exists():
            self.cookies.load(ignore_discard=True)
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookies)
        )
        self.token = None
        self.token = self.call("/csrf")["token"]

    def call(self, path, method="GET", body=None, headers=None):
        h = dict(headers or {})
        data = body
        if body is not None and not isinstance(body, bytes):
            data = json.dumps(body).encode()
            h["Content-Type"] = "application/json"
        if self.token and method != "GET":
            h["X-CSRF-TOKEN"] = self.token
        try:
            with self.opener.open(
                urllib.request.Request(
                    self.url + "/api" + path, data=data, headers=h, method=method
                ),
                timeout=120,
            ) as response:
                raw = response.read()
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                message = json.loads(raw).get("detail", str(e))
            except ValueError:
                message = str(e)
            raise RuntimeError(f"{e.code}: {message}") from None
        self.cookies.save(ignore_discard=True)
        self.file.chmod(0o600)
        try:
            return json.loads(raw) if raw else None
        except ValueError:
            return raw

    def upload(self, path, file, fields=None):
        p = Path(file)
        if p.stat().st_size > 32*1024*1024:raise ValueError("上传文件超过32MB")
        boundary = "TrustLedgerCLI7bd1d"
        parts = []
        for k, v in (fields or {}).items():
            parts.append(
                f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
            )
        filename = p.name.replace('"', "").replace("\r", "").replace("\n", "")
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode()
            + p.read_bytes()
            + b"\r\n"
        )
        parts.append(f"--{boundary}--\r\n".encode())
        return self.call(
            path,
            "POST",
            b"".join(parts),
            {"Content-Type": "multipart/form-data; boundary=" + boundary},
        )


def safe_extract(z, dest):
    total = 0
    seen = set()
    with zipfile.ZipFile(z) as archive:
        if len(archive.infolist()) > 10000:
            raise ValueError("ZIP 条目超过 10000")
        for entry in archive.infolist():
            name = entry.filename.replace("\\", "/")
            parts = Path(name).parts
            total += entry.file_size
            if (
                name.startswith("/")
                or ".." in parts
                or ":" in name
                or entry.flag_bits & 1
                or ((entry.external_attr >> 16) & 0o170000) == 0o120000
            ):
                raise ValueError("ZIP 含危险路径、加密内容或符号链接")
            if total > 512 * 1024 * 1024:
                raise ValueError("ZIP 解压大小超过 512 MB")
            target = dest.joinpath(*parts)
            if str(target) in seen:
                raise ValueError("ZIP 路径重复")
            seen.add(str(target))
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(entry) as src, target.open("wb") as out:
                    shutil.copyfileobj(src, out)


def local_sbom(args):
    start = time.monotonic()
    p = Path(args.file).resolve()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any((out / n).exists() for n in ["spdx.json", "cyclonedx.json", "syft.json"]):
        raise ValueError("输出文件已存在，请使用新的输出目录")
    with tempfile.TemporaryDirectory(prefix="trustledger-sbom-") as tmp:
        source = Path(tmp) / "source"
        source.mkdir()
        if p.is_dir():
            target = "dir:" + str(p)
            command = []
        elif p.suffix.lower() == ".zip":
            safe_extract(p, source)
            target = "dir:" + str(source)
            command = []
        else:
            target = str(p)
            command = ["convert"]
        command = (
            [str(ROOT / "tools/bin/syft")]
            + command
            + [
                target,
                "-q",
                "-o",
                "spdx-json=" + str(out / "spdx.json"),
                "-o",
                "cyclonedx-json=" + str(out / "cyclonedx.json"),
                "-o",
                "syft-json=" + str(out / "syft.json"),
            ]
        )
        subprocess.run(
            command,
            check=True,
            timeout=120,
            env=dict(os.environ, SYFT_CHECK_FOR_APP_UPDATE="false"),
        )
        count = len(json.loads((out / "syft.json").read_text()).get("artifacts", []))
        if count == 0:
            raise ValueError("未识别组件，不能将空清单作为安全证明")
        jar = ROOT / "release/trustledger-2.0.0.jar"
        if not jar.exists():
            jar = ROOT / "target/trustledger-2.0.0.jar"
        subprocess.run(
            [
                str(Path(os.environ.get('TRUSTLEDGER_JAVA_HOME','/usr/lib/jvm/java-21-openjdk-amd64'))/'bin/java'),
                "-jar",
                str(jar),
                "--validate-sbom",
                str(out / "spdx.json"),
                str(out / "cyclonedx.json"),
            ],
            check=True,
            timeout=60,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        return {
            "components": count,
            "seconds": round(time.monotonic() - start, 3),
            "officialSchemas": "PASS",
            "output": str(out),
        }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", default="http://127.0.0.1:4192")
    p.add_argument("--cookies", default=str(ROOT / "runtime/cli-cookies.txt"))
    sub = p.add_subparsers(dest="tool", required=True)
    login = sub.add_parser("login", help="登录，密码从隐藏输入读取")
    login.add_argument("--username", required=True)
    sub.add_parser("logout")
    identity = sub.add_parser("identity", help="数字身份工具")
    ids = identity.add_subparsers(dest="action", required=True)
    ids.add_parser("list")
    create = ids.add_parser("create")
    create.add_argument("--name", required=True)
    create.add_argument("--slug", required=True)
    create.add_argument("--ecosystem", choices=["Java", "Node.js"], required=True)
    create.add_argument("--description", default="")
    query = ids.add_parser("query")
    query.add_argument("--did", required=True)
    for action in ["update", "rotate", "deactivate"]:
        sp = ids.add_parser(action)
        sp.add_argument("--id", required=True)
        sp.add_argument("--revision", required=True, type=int)
        sp.add_argument("--description", default="")
    sbom = sub.add_parser("sbom", help="独立生成两种标准清单，无需登录")
    sp = sbom.add_subparsers(dest="action", required=True).add_parser("generate")
    sp.add_argument("--file", required=True)
    sp.add_argument("--out", required=True)
    scan = sub.add_parser("scan", help="漏洞分析工具")
    ss = scan.add_subparsers(dest="action", required=True)
    analyze = ss.add_parser("analyze")
    analyze.add_argument("--software", required=True)
    analyze.add_argument("--version", required=True)
    analyze.add_argument("--file", required=True)
    analyze.add_argument("--kind", choices=["ZIP", "SBOM"], default="ZIP")
    analyze.add_argument("--wait", action="store_true")
    report = ss.add_parser("report")
    report.add_argument("--id", required=True)
    review = ss.add_parser("review")
    review.add_argument("--id", required=True)
    review.add_argument("--decision", choices=["approve", "reject"], required=True)
    review.add_argument("--note", required=True)
    release = sub.add_parser("release")
    rs = release.add_subparsers(dest="action", required=True)
    publish = rs.add_parser("publish")
    publish.add_argument("--run", required=True)
    revoke = rs.add_parser("revoke")
    revoke.add_argument("--id", required=True)
    revoke.add_argument("--reason", required=True)
    rs.add_parser("list")
    verify = sub.add_parser("verify")
    verify.add_argument("--id", required=True)
    verify.add_argument("--file")
    export = sub.add_parser("export")
    export.add_argument("--id", required=True)
    export.add_argument("--out", required=True)
    args = p.parse_args()
    if args.tool == "sbom":
        result = local_sbom(args)
    else:
        api = API(args.url, args.cookies)
        if args.tool == "login":
            result = api.call(
                "/login",
                "POST",
                {
                    "username": args.username,
                    "password": os.environ.get("TRUSTLEDGER_PASSWORD")
                    or getpass.getpass("密码："),
                },
            )
        elif args.tool == "logout":
            result = api.call("/logout", "POST")
            api.file.unlink(missing_ok=True)
        elif args.tool == "identity":
            if args.action == "list":
                result = api.call("/identities")
            elif args.action == "create":
                result = api.call(
                    "/software",
                    "POST",
                    {
                        "name": args.name,
                        "slug": args.slug,
                        "ecosystem": args.ecosystem,
                        "description": args.description,
                    },
                )
            elif args.action == "query":
                result = api.call(
                    "/identities/resolve?did=" + urllib.parse.quote(args.did)
                )
            else:
                result = api.call(
                    "/identities/"
                    + args.id
                    + "/"
                    + ({"update": "document"}.get(args.action, args.action)),
                    "POST",
                    {"revision": args.revision, "description": args.description},
                )
        elif args.tool == "scan":
            if args.action == "analyze":
                result = api.upload(
                    "/software/" + args.software + "/versions",
                    args.file,
                    {"version": args.version, "kind": args.kind},
                )
                if args.wait:
                    run = result["analysis"]["id"]
                    deadline = time.monotonic() + 480
                    while True:
                        result = api.call("/analyses/" + run)
                        if result["state"] in ["RECORDED", "FAILED"]:
                            break
                        if time.monotonic() > deadline:
                            raise RuntimeError(
                                "分析仍在进行，可用 scan report 查看任务 " + run
                            )
                        time.sleep(1)
                    if result["state"] == "FAILED":
                        raise RuntimeError(result.get("error", "分析失败"))
            elif args.action == "report":
                result = api.call("/analyses/" + args.id)
            else:
                result = api.call(
                    "/analyses/" + args.id + "/review",
                    "POST",
                    {"approved": args.decision == "approve", "note": args.note},
                )
        elif args.tool == "release":
            if args.action == "list":
                result = api.call("/publications")
            elif args.action == "publish":
                result = api.call("/analyses/" + args.run + "/publish", "POST")
            else:
                result = api.call(
                    "/publications/" + args.id + "/revoke",
                    "POST",
                    {"reason": args.reason},
                )
        elif args.tool == "verify":
            result = (
                api.upload("/publications/" + args.id + "/verify", args.file)
                if args.file
                else api.call("/publications/" + args.id + "/verify")
            )
        else:
            out = Path(args.out)
            if out.exists():
                raise ValueError("输出文件已存在")
            out.write_bytes(api.call("/publications/" + args.id + "/evidence.zip"))
            result = {"output": str(out.resolve())}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)
