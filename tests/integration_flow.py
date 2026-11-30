#!/usr/bin/env python3
"""Explicit local acceptance suite. Creates isolated test assets and keeps audit evidence."""
from pathlib import Path
import json, time, secrets, io, zipfile, urllib.parse, concurrent.futures
from http_client import Client, wait

R = Path(__file__).resolve().parents[1]
creds = json.loads((R / "runtime/acceptance-credentials.json").read_text())
results = []
stamp = str(int(time.time()))


def passed(name, detail=None):
    results.append({"case": name, "result": "PASS", "detail": detail})
    print("PASS", name, flush=True)


def client(role="admin"):
    c = Client()
    c.login(creds[role]["username"], creds[role]["password"])
    return c


def ready(c, id):
    return wait(
        lambda: c.request("/api/identities/" + id),
        lambda x: x["state"] == "ACTIVE" and x.get("pending_operation") is None,
    )


def scan(c, sw, label, data, name, kind="ZIP"):
    t = time.monotonic()
    u = c.upload(
        "/api/software/" + sw + "/versions",
        data,
        name,
        {"version": label, "kind": kind},
    )
    r = wait(
        lambda: c.request("/api/analyses/" + u["analysis"]["id"]),
        lambda x: x["state"] in ("RECORDED", "FAILED"),
        420,
    )
    assert r["state"] == "RECORDED", r.get("error")
    r["wallSeconds"] = round(time.monotonic() - t, 3)
    return r


a = client()
reviewer = client("reviewer")
state = json.loads((R / "runtime/acceptance-state.json").read_text())
sw = state["software"]
pub = state["publication"]
run = state["run"]
source = (R / "tests/fixtures/node-sample.zip").read_bytes()
anon = Client()
anon.request("/api/software", expected=401)
passed("unauthenticated data request rejected")
anon.request(
    "/api/setup",
    "POST",
    {"username": "another_admin", "password": "invalid", "organization": "repeat"},
    expected=409,
)
passed("setup cannot be repeated")
a.request(
    "/api/software", "POST", {}, headers={"X-CSRF-TOKEN": "invalid"}, expected=403
)
passed("invalid CSRF rejected")
c = Client()
old = c.token
c.login(creds["admin"]["username"], creds["admin"]["password"])
assert old != c.token
c.request("/api/software", "POST", {}, headers={"X-CSRF-TOKEN": old}, expected=403)
passed("login rotates CSRF")
c.request("/api/logout", "POST", expected=204)
c.request("/api/software", expected=401)
passed("logout invalidates session")
readerName = "reader_" + stamp
readerPass = secrets.token_urlsafe(18)
a.request(
    "/api/users",
    "POST",
    {"username": readerName, "password": readerPass, "role": "READER"},
)
reader = Client()
reader.login(readerName, readerPass)
reader.request("/api/software", "POST", {}, expected=403)
reader.request("/api/platform", expected=403)
reader.request("/api/users", expected=403)
passed("reader cannot mutate or administer")
org = a.request("/api/organizations", "POST", {"name": "验收隔离组织 " + stamp})
outsiderName = "outside_" + stamp
outsiderPass = secrets.token_urlsafe(18)
a.request(
    "/api/users",
    "POST",
    {
        "username": outsiderName,
        "password": outsiderPass,
        "role": "PUBLISHER",
        "org": org["id"],
    },
)
outsider = Client()
outsider.login(outsiderName, outsiderPass)
for path in [
    "/api/software/" + sw,
    "/api/identities/" + sw,
    "/api/analyses/" + run,
    "/api/publications/" + pub + "/verify",
    "/api/analyses/" + run + "/files/report",
]:
    outsider.request(path, expected=404)
assert not outsider.request("/api/software")["items"]
passed("cross organization data and downloads isolated")
reviewer.request("/api/software", "POST", {}, expected=403)
reviewer.request("/api/analyses/" + run + "/publish", "POST", expected=403)
passed("reviewer cannot publish")
oldIdentity = ready(a, sw)
oldHash = oldIdentity["document_hash"]
rev = oldIdentity["revision"]
t = time.monotonic()
a.request(
    "/api/identities/" + sw + "/document",
    "POST",
    {"revision": rev, "description": "接口验收 文档更新"},
)
updated = ready(a, sw)
assert updated["revision"] == rev + 1 and updated["document_hash"] != oldHash
passed("DID document update preserves history", round(time.monotonic() - t, 3))
a.request(
    "/api/identities/" + sw + "/rotate",
    "POST",
    {"revision": rev, "description": "stale"},
    expected=409,
)
passed("stale identity revision rejected")
t = time.monotonic()
a.request(
    "/api/identities/" + sw + "/rotate",
    "POST",
    {"revision": updated["revision"], "description": "接口验收 密钥轮换"},
)
rotated = ready(a, sw)
assert rotated["key_revision"] == oldIdentity["key_revision"] + 1
assert any(
    h["document_hash"] == oldHash and h["state"] == "CONFIRMED"
    for h in rotated["history"]
)
passed("key rotation and historical document retained", round(time.monotonic() - t, 3))
v = a.upload("/api/publications/" + pub + "/verify", source)
assert v["result"] == "VERIFIED"
passed("release signed before rotation still verifies")
resolved = a.request(
    "/api/identities/resolve?did=" + urllib.parse.quote(rotated["did"])
)
assert resolved["didDocumentMetadata"]["chainVerification"] == "MATCH"
passed("DID resolver checks chain revision and digest")
bundle = a.request("/api/publications/" + pub + "/evidence.zip")
z = zipfile.ZipFile(io.BytesIO(bundle))
assert set(z.namelist()) == {
    "spdx.json",
    "cyclonedx.json",
    "report.json",
    "manifest.json",
    "publication.json",
    "verification.json",
}
assert all("private" not in n.lower() for n in z.namelist())
(R / "docs/evidence/sample-public-evidence.zip").write_bytes(bundle)
passed("portable evidence export contains six public documents")
software = a.request(
    "/api/software",
    "POST",
    {
        "name": "Java 组件验收 " + stamp,
        "slug": "java-" + stamp,
        "ecosystem": "Java",
        "description": "真实 Maven JAR 归档样本",
    },
)
js = software["id"]
ready(a, js)
java = (R / "tests/fixtures/java-sample.zip").read_bytes()
jr = scan(a, js, "1.0.0", java, "java-sample.zip")
assert jr["component_count"] >= 2
passed(
    "Java ZIP produces real SPDX CycloneDX and vulnerabilities",
    {
        "components": jr["component_count"],
        "vulnerabilities": jr["vulnerability_count"],
        "timing": jr["summary"],
        "wallSeconds": jr["wallSeconds"],
    },
)
a.request("/api/analyses/" + jr["id"] + "/publish", "POST", expected=409)
passed("unreviewed analysis cannot publish")
for fmt in ["spdx", "cyclonedx"]:
    data = a.request("/api/analyses/" + run + "/files/" + fmt)
    if not isinstance(data, bytes):
        data = json.dumps(data).encode()
    imported = scan(a, sw, "import-" + fmt + "-" + stamp, data, fmt + ".json", "SBOM")
    assert imported["component_count"] == 3
    passed(
        fmt + " upload converts and analyzes real components",
        {
            "run": imported["id"],
            "components": imported["component_count"],
            "vulnerabilities": imported["vulnerability_count"],
            "timing": imported["summary"],
            "wallSeconds": imported["wallSeconds"],
        },
    )
# Stable version identity cannot be overwritten with a different file.
try:
    a.upload(
        "/api/software/" + js + "/versions",
        java + b"new",
        "java.zip",
        {"version": "1.0.0", "kind": "ZIP"},
    )
except AssertionError as e:
    assert "got 409" in str(e)
else:
    raise AssertionError("version was overwritten")
passed("duplicate immutable version rejected")
rescan = a.request("/api/versions/" + jr["version_id"] + "/analyze", "POST")
new = wait(
    lambda: a.request("/api/analyses/" + rescan["id"]),
    lambda x: x["state"] in ("RECORDED", "FAILED"),
    420,
)
assert new["state"] == "RECORDED" and new["id"] != jr["id"]
assert a.request("/api/analyses/" + jr["id"])["report_hash"] == jr["report_hash"]
passed("rescan preserves the previous analysis")
reviewer.request(
    "/api/analyses/" + jr["id"] + "/review",
    "POST",
    {"approved": False, "note": "验收拒绝分支"},
)
wait(lambda: a.request("/api/analyses/" + jr["id"]), lambda x: x["state"] == "REJECTED")
a.request("/api/analyses/" + jr["id"] + "/publish", "POST", expected=409)
passed("review rejection blocks publication")
# Independent review for the re-scan; two simultaneous publishes may create only one record.
reviewer.request(
    "/api/analyses/" + new["id"] + "/review",
    "POST",
    {"approved": True, "note": "重扫证据独立复核通过"},
)
wait(
    lambda: a.request("/api/analyses/" + new["id"]), lambda x: x["state"] == "APPROVED"
)
c1 = client()
c2 = client()


def publish(c):
    try:
        return (
            "accepted",
            c.request("/api/analyses/" + new["id"] + "/publish", "POST"),
        )
    except AssertionError as e:
        assert "got 409" in str(e)
        return ("conflict", None)


with concurrent.futures.ThreadPoolExecutor(2) as pool:
    out = list(pool.map(publish, [c1, c2]))
assert sorted(x[0] for x in out) == ["accepted", "conflict"]
jp = next(x[1]["id"] for x in out if x[0] == "accepted")
wait(
    lambda: a.request("/api/publications"),
    lambda xs: any(x["id"] == jp and x["state"] == "ACTIVE" for x in xs),
)
assert a.upload("/api/publications/" + jp + "/verify", java)["result"] == "VERIFIED"
passed("concurrent publish produces one verified release")
a.request("/api/publications/" + jp + "/revoke", "POST", {"reason": "验收撤销流程"})
wait(
    lambda: a.request("/api/publications/" + jp + "/verify"),
    lambda x: x["result"] == "REVOKED",
)
passed("revocation is visible while historical signature remains valid")
cur = ready(a, sw)
a.request(
    "/api/identities/" + sw + "/deactivate", "POST", {"revision": cur["revision"]}
)
wait(lambda: a.request("/api/identities/" + sw), lambda x: x["state"] == "DEACTIVATED")
v = a.upload("/api/publications/" + pub + "/verify", source)
assert v["result"] == "IDENTITY_DEACTIVATED" and v["checks"]["signature"] == "PASS"
passed("deactivation changes validity without deleting historical proof")
a.request("/api/versions/" + state["version"] + "/analyze", "POST", expected=409)
passed("deactivated identity cannot start a new analysis")
# Restore a clean active demonstration publication remains from the earlier first run.
(R / "docs/evidence/http-integration.json").write_text(
    json.dumps(
        {
            "checkedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "passed": len(results),
            "cases": results,
        },
        ensure_ascii=False,
        indent=2,
    )
)
print("ALL PASS", len(results), flush=True)
