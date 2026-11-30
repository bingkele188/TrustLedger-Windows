#!/usr/bin/env python3
"""Controlled local fault injection. Only the application's recorded Java PID is killed."""
from pathlib import Path
import sys, json, time, subprocess, os, signal

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "scripts"))
from environment import RUNTIME, MYSQL, ROOT, mysql_environment
from http_client import Client, wait

creds = json.loads((RUNTIME / "acceptance-credentials.json").read_text())
evidence = []


def login():
    c = Client()
    c.login(creds["admin"]["username"], creds["admin"]["password"])
    return c


def sql(statement):
    p = subprocess.run(
        [
            str(MYSQL / "mysql"),
            f"--defaults-file={RUNTIME}/mysql-client.cnf",
            "--batch",
            "--skip-column-names",
            "trustledger",
        ],
        input=statement,
        capture_output=True,
        text=True,
        check=True,
        env=mysql_environment(),
    )
    return p.stdout.strip()


a = login()
pub = next(
    x
    for x in a.request("/api/publications")
    if x["state"] == "ACTIVE"
    and a.request("/api/publications/" + x["id"] + "/verify")["result"]
    == "RECORD_VERIFIED"
)
command = json.loads(
    sql(
        "SELECT JSON_OBJECT('id',id,'tx',tx_hash,'block',block_number,'op',operation_hash) FROM chain_commands WHERE kind='RELEASE_PUBLISH' AND entity='"
        + pub["id"]
        + "';"
    )
)
oldtx = command["tx"]
eventcount = int(
    sql("SELECT COUNT(*) FROM chain_events WHERE tx_hash='" + oldtx + "';")
)
software = a.request(
    "/api/software",
    "POST",
    {
        "name": "任务恢复演练",
        "slug": "recovery-" + str(int(time.time())),
        "ecosystem": "Java",
        "description": "进程中断后由数据库租约接续的真实分析",
    },
)
wait(
    lambda: a.request("/api/software/" + software["id"]),
    lambda x: x["state"] == "ACTIVE",
)
u = a.upload(
    "/api/software/" + software["id"] + "/versions",
    (R / "tests/fixtures/java-sample.zip").read_bytes(),
    "java.zip",
    {"version": "1.0.0", "kind": "ZIP"},
)
job = u["analysis"]["job"]
run = u["analysis"]["id"]
wait(
    lambda: a.request("/api/platform"),
    lambda x: any(j["id"] == job and j["state"] == "RUNNING" for j in x["jobs"]),
    30,
)
pid = int((RUNTIME / "backend.pid").read_text())
cmd = subprocess.run(
    ["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True
).stdout
assert "trustledger-app-" in cmd and str(ROOT) in cmd
started = time.monotonic()
# Simulate a lost local projection before crashing. Keep both changes atomic so
# a background worker cannot observe a half-written recovery fixture.
sql(
    "START TRANSACTION; UPDATE chain_commands SET state='UNKNOWN',tx_hash=NULL,block_number=NULL,available_at=DATE_ADD(CURRENT_TIMESTAMP(6),INTERVAL 10 SECOND),lease_until=NULL WHERE id='"
    + command["id"]
    + "'; UPDATE publications SET state='PENDING' WHERE id='"
    + pub["id"]
    + "'; COMMIT;"
)
os.kill(pid, signal.SIGKILL)
subprocess.run(
    [sys.executable, str(R / "scripts/restart-backend.py")], cwd=R, check=True
)
deadline = time.monotonic() + 120
while True:
    try:
        a = login()
        break
    except Exception:
        if time.monotonic() > deadline:
            raise
        time.sleep(0.7)
restored = wait(
    lambda: a.request("/api/platform"),
    lambda x: any(
        c["id"] == command["id"] and c["state"] == "CONFIRMED" for c in x["commands"]
    ),
    120,
)
current = next(c for c in restored["commands"] if c["id"] == command["id"])
assert current["tx_hash"] == oldtx
assert (
    a.request("/api/publications/" + pub["id"] + "/verify")["result"]
    == "RECORD_VERIFIED"
)
newcount = int(sql("SELECT COUNT(*) FROM chain_events WHERE tx_hash='" + oldtx + "';"))
assert newcount == eventcount
evidence.append(
    {
        "case": "receipt projection lost after confirmed chain transaction",
        "result": "PASS",
        "sameTransactionHash": oldtx,
        "eventCountBefore": eventcount,
        "eventCountAfter": newcount,
        "method": "atomic reset of outbox and local projection immediately before backend crash; owned stack restart; no replacement transaction expected",
    }
)
analysis = wait(
    lambda: a.request("/api/analyses/" + run),
    lambda x: x["state"] in ["RECORDED", "FAILED"],
    420,
)
assert analysis["state"] == "RECORDED"
jobrow = json.loads(
    sql(
        "SELECT JSON_OBJECT('attempts',attempts,'fence',fence,'state',state) FROM jobs WHERE id='"
        + job
        + "';"
    )
)
assert (
    jobrow["attempts"] >= 2 and jobrow["fence"] >= 2 and jobrow["state"] == "SUCCEEDED"
)
evidence.append(
    {
        "case": "actual Java process killed during RUNNING analysis",
        "result": "PASS",
        "job": job,
        "run": run,
        "recoveredAfterSeconds": round(time.monotonic() - started, 3),
        "state": jobrow,
        "components": analysis["component_count"],
        "manifest": analysis["manifest_hash"],
    }
)
(R / "docs/evidence/recovery.json").write_text(
    json.dumps(
        {"checkedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "cases": evidence},
        ensure_ascii=False,
        indent=2,
    )
)
print(
    "PASS outbox same transaction, no duplicate event; killed scan resumed with a new fence",
    flush=True,
)
