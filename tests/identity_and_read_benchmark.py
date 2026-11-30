#!/usr/bin/env python3
"""60 real identity anchors in an isolated organization; bounded 10-client read load."""
from pathlib import Path
import json, secrets, time, concurrent.futures, statistics
from http_client import Client, wait

R = Path(__file__).resolve().parents[1]
creds = json.loads((R / "runtime/acceptance-credentials.json").read_text())
a = Client()
a.login(creds["admin"]["username"], creds["admin"]["password"])
stamp = str(int(time.time()))
org = a.request("/api/organizations", "POST", {"name": "身份与读取性能测试 " + stamp})
username = "perf_" + stamp
password = secrets.token_urlsafe(18)
a.request(
    "/api/users",
    "POST",
    {"username": username, "password": password, "role": "PUBLISHER", "org": org["id"]},
)
c = Client()
c.login(username, password)
wait(
    lambda: c.request("/api/session"), lambda x: x["user"]["chainStatus"] == "CONFIRMED"
)
identity = []
for n in range(60):
    start = time.perf_counter()
    s = c.request(
        "/api/software",
        "POST",
        {
            "name": "身份基准样本 " + str(n + 1),
            "slug": "identity-" + stamp + "-" + str(n + 1),
            "ecosystem": "Node.js",
            "description": "性能验收专用组织中的真实链身份",
        },
    )
    wait(
        lambda: c.request("/api/software/" + s["id"]),
        lambda x: x["state"] == "ACTIVE",
        60,
    )
    identity.append({"id": s["id"], "seconds": round(time.perf_counter() - start, 4)})
    print("identity", n + 1, identity[-1]["seconds"], flush=True)
# Each worker owns one cookie jar. The data set is real, bounded and disclosed.
clients = []
for _ in range(10):
    cl = Client()
    cl.login(username, password)
    clients.append(cl)
deadline = time.monotonic() + 60


def read(cl):
    times = []
    errors = 0
    while time.monotonic() < deadline:
        start = time.perf_counter()
        try:
            cl.request("/api/software?page=1&size=30")
        except Exception:
            errors += 1
        times.append(time.perf_counter() - start)
        time.sleep(0.08)
    return times, errors


with concurrent.futures.ThreadPoolExecutor(10) as pool:
    raw = list(pool.map(read, clients))
values = sorted(x for times, _ in raw for x in times)
i = sorted(x["seconds"] for x in identity)
result = {
    "identity": {
        "samples": 60,
        "result": "PASS" if max(i) < 10 else "OUTSIDE_TARGET",
        "medianSeconds": statistics.median(i),
        "p95Seconds": i[int(0.95 * (len(i) - 1))],
        "maxSeconds": max(i),
        "samplesDetail": identity,
        "method": "Sequential HTTP create to ACTIVE chain projection, 0.7s polling resolution. First software also creates its organization DID.",
    },
    "read": {
        "concurrency": 10,
        "durationSeconds": 60,
        "realSoftwareRows": 60,
        "pageSize": 30,
        "requests": len(values),
        "errors": sum(e for _, e in raw),
        "p95Seconds": values[int(0.95 * (len(values) - 1))],
        "maxSeconds": max(values),
        "scope": "Actual 60-asset organization only; does not establish the earlier 1000-asset/5000-version capacity target.",
    },
}
(R / "docs/evidence/identity-and-read-performance.json").write_text(
    json.dumps(result, ensure_ascii=False, indent=2)
)
print(
    "PERFORMANCE COMPLETE",
    json.dumps(
        {
            k: {x: y for x, y in v.items() if x != "samplesDetail"}
            for k, v in result.items()
        },
        ensure_ascii=False,
    ),
    flush=True,
)
