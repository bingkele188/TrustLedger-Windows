#!/usr/bin/env python3
"""Pause only the five node PIDs recorded by this local runtime; always resume them."""
from pathlib import Path
import json, time, os, signal, subprocess
from http_client import Client, wait

R = Path(__file__).resolve().parents[1]
pids = json.loads((R / "runtime/node-pids.json").read_text())
assert len(pids) == 5
for pid in pids:
    cmd = subprocess.run(
        ["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True
    ).stdout
    assert str(R / "tools/bin/fisco-bcos") in cmd
creds = json.loads((R / "runtime/acceptance-credentials.json").read_text())
c = Client()
c.login(creds["admin"]["username"], creds["admin"]["password"])
evidence = []
stamp = str(int(time.time()))
active = next(
    x
    for x in c.request("/api/publications")
    if x["state"] == "ACTIVE"
    and c.request("/api/publications/" + x["id"] + "/verify")["result"]
    == "RECORD_VERIFIED"
)


def asset(suffix):
    return c.request(
        "/api/software",
        "POST",
        {
            "name": "节点恢复演练 " + suffix,
            "slug": "nodes-" + stamp + "-" + suffix,
            "ecosystem": "Node.js",
            "description": "真实节点暂停与恢复实验",
        },
    )


try:
    os.kill(pids[4], signal.SIGSTOP)
    start = time.monotonic()
    s = asset("four")
    wait(
        lambda: c.request("/api/software/" + s["id"]),
        lambda x: x["state"] == "ACTIVE",
        90,
    )
    evidence.append(
        {
            "case": "one node paused; remaining four commit identity",
            "result": "PASS",
            "seconds": round(time.monotonic() - start, 3),
        }
    )
    os.kill(pids[3], signal.SIGSTOP)
    s = asset("three")
    time.sleep(15)
    state = c.request("/api/software/" + s["id"])
    assert state["state"] != "ACTIVE"
    evidence.append(
        {
            "case": "two nodes paused; three nodes do not confirm during 15-second observation",
            "result": "PASS",
            "observedState": state["state"],
        }
    )
    os.kill(pids[3], signal.SIGCONT)
    os.kill(pids[4], signal.SIGCONT)
    wait(
        lambda: c.request("/api/software/" + s["id"]),
        lambda x: x["state"] == "ACTIVE",
        180,
    )
    evidence.append(
        {"case": "same pending identity confirms after nodes resume", "result": "PASS"}
    )
    for pid in pids:
        os.kill(pid, signal.SIGSTOP)
    start = time.monotonic()
    v = c.request("/api/publications/" + active["id"] + "/verify")
    assert v["result"] == "UNKNOWN"
    evidence.append(
        {
            "case": "all nodes paused; verification reports UNKNOWN",
            "result": "PASS",
            "seconds": round(time.monotonic() - start, 3),
            "checks": v["checks"],
        }
    )
finally:
    for pid in pids:
        try:
            os.kill(pid, signal.SIGCONT)
        except ProcessLookupError:
            pass
wait(
    lambda: c.request("/api/publications/" + active["id"] + "/verify"),
    lambda x: x["result"] == "RECORD_VERIFIED",
    180,
)
evidence.append(
    {"case": "verification recovers after all nodes resume", "result": "PASS"}
)
(R / "docs/evidence/node-faults.json").write_text(
    json.dumps(
        {
            "checkedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "method": "SIGSTOP/SIGCONT pauses, not host destruction or a Byzantine attack. One Mac, five validator processes.",
            "cases": evidence,
        },
        ensure_ascii=False,
        indent=2,
    )
)
print("PASS node fault cases", len(evidence), flush=True)
