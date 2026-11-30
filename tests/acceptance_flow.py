#!/usr/bin/env python3
"""Real HTTP, MySQL, Syft, Grype and five-node FISCO happy-path probe."""
from pathlib import Path
import json, time
from http_client import Client, wait

R = Path(__file__).resolve().parents[1]
creds = json.loads((R / "runtime/acceptance-credentials.json").read_text())
a = Client()
a.login(creds["admin"]["username"], creds["admin"]["password"])
r = Client()
r.login(creds["reviewer"]["username"], creds["reviewer"]["password"])
wait(
    lambda: r.request("/api/session"), lambda x: x["user"]["chainStatus"] == "CONFIRMED"
)
stamp = str(int(time.time()))
state = {}
s = a.request(
    "/api/software",
    "POST",
    {
        "name": "链证 Node.js 验收样例",
        "slug": "acceptance-" + stamp,
        "ecosystem": "Node.js",
        "description": "真实依赖包分析与链上发布验收",
    },
)
state["software"] = s["id"]
print("created software", s["id"], flush=True)
s = wait(
    lambda: a.request("/api/software/" + s["id"]), lambda x: x["state"] == "ACTIVE"
)
print("identity anchored", flush=True)
source = (R / "tests/fixtures/node-sample.zip").read_bytes()
upload = a.upload(
    "/api/software/" + s["id"] + "/versions",
    source,
    fields={"version": "1.0.0", "kind": "ZIP"},
)
state["run"] = upload["analysis"]["id"]
state["version"] = upload["version"]["id"]
(R / "runtime/acceptance-state.json").write_text(json.dumps(state))
print("analysis queued", state["run"], flush=True)
run = wait(
    lambda: a.request("/api/analyses/" + state["run"]),
    lambda x: x["state"] in ("RECORDED", "FAILED"),
    timeout=420,
)
assert run["state"] == "RECORDED", run.get("error")
print("real scan:", run["component_count"], run["vulnerability_count"], flush=True)
a.request(
    "/api/analyses/" + state["run"] + "/review",
    "POST",
    {"approved": True, "note": "禁止自审测试"},
    expected=403,
)
r.request(
    "/api/analyses/" + state["run"] + "/review",
    "POST",
    {"approved": True, "note": "核对组件、漏洞与快照后通过；验收样例不用于生产"},
)
wait(
    lambda: a.request("/api/analyses/" + state["run"]),
    lambda x: x["state"] == "APPROVED",
)
print("independent review anchored", flush=True)
p = a.request("/api/analyses/" + state["run"] + "/publish", "POST")
state["publication"] = p["id"]
(R / "runtime/acceptance-state.json").write_text(json.dumps(state))
wait(
    lambda: a.request("/api/publications"),
    lambda xs: any(x["id"] == p["id"] and x["state"] == "ACTIVE" for x in xs),
)
print("signed release anchored", flush=True)
verified = a.upload("/api/publications/" + p["id"] + "/verify", source)
print(json.dumps(verified, ensure_ascii=False), flush=True)
assert verified["result"] == "VERIFIED", verified
bad = a.upload("/api/publications/" + p["id"] + "/verify", source + b"changed")
assert bad["result"] == "INVALID", bad
print("tampered file rejected", flush=True)
state["verification"] = verified
(R / "docs/evidence/first-real-flow.json").write_text(
    json.dumps(state, ensure_ascii=False, indent=2)
)
print("PASS", flush=True)
