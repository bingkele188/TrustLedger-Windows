#!/usr/bin/env python3
"""Bounded tool-stage benchmark: first invocation + nine repeats, no OS cache flush."""
from pathlib import Path
import json, zipfile, subprocess, time, os, hashlib, statistics, platform

R = Path(__file__).resolve().parents[1]
OUT = R / "runtime/benchmark"
OUT.mkdir(parents=True, exist_ok=True)
fixtures = []
for item in json.loads((R / "tests/benchmark-fixtures/manifest.json").read_text()):
    path = R / "tests/benchmark-fixtures" / item["file"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"]
    fixtures.append(
        (item["ecosystem"], item["nominalInputCount"], path, item["meaning"])
    )
results = []
env = dict(
    os.environ,
    GRYPE_DB_CACHE_DIR=str(R / "runtime/snapshots/bootstrap"),
    GRYPE_DB_AUTO_UPDATE="false",
    GRYPE_CHECK_FOR_APP_UPDATE="false",
    SYFT_CHECK_FOR_APP_UPDATE="false",
)
for ecosystem, size, path, meaning in fixtures:
    import shutil

    source = OUT / (path.stem + "-source")
    if source.exists():
        shutil.rmtree(source)
    with zipfile.ZipFile(path) as z:
        z.extractall(source)
    source = OUT / (path.stem + "-source")
    runs = []
    for i in range(len(runs), 10):
        folder = OUT / (path.stem + "-run-" + str(i))
        folder.mkdir(exist_ok=True)
        start = time.perf_counter()
        with (folder / "syft.log").open("wb") as log:
            subprocess.run(
                [
                    str(R / "tools/bin/syft"),
                    "dir:" + str(source),
                    "-q",
                    "-o",
                    "syft-json=" + str(folder / "syft.json"),
                    "-o",
                    "spdx-json=" + str(folder / "spdx.json"),
                    "-o",
                    "cyclonedx-json=" + str(folder / "cyclonedx.json"),
                ],
                env=env,
                stdout=log,
                stderr=log,
                check=True,
                timeout=120,
            )
        sbom = time.perf_counter() - start
        start = time.perf_counter()
        with (folder / "grype.log").open("wb") as log:
            subprocess.run(
                [
                    str(R / "tools/bin/grype"),
                    "sbom:" + str(folder / "syft.json"),
                    "-q",
                    "-o",
                    "json",
                    "--file",
                    str(folder / "grype.json"),
                ],
                env=env,
                stdout=log,
                stderr=log,
                check=True,
                timeout=300,
            )
        scan = time.perf_counter() - start
        doc = json.loads((folder / "syft.json").read_text())
        report = json.loads((folder / "grype.json").read_text())
        runs.append(
            {
                "iteration": i,
                "sbomSeconds": round(sbom, 4),
                "scanSeconds": round(scan, 4),
                "components": len(doc["artifacts"]),
                "matches": len(report["matches"]),
            }
        )
    result = {
        "ecosystem": ecosystem,
        "inputCount": size,
        "archiveBytes": path.stat().st_size,
        "archiveSha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "sampleMeaning": meaning,
        "runs": runs,
        "medianRepeatedSbomSeconds": round(
            statistics.median(x["sbomSeconds"] for x in runs[1:]), 4
        ),
        "medianRepeatedScanSeconds": round(
            statistics.median(x["scanSeconds"] for x in runs[1:]), 4
        ),
    }
    results.append(result)
    print(
        ecosystem,
        size,
        "PASS",
        result["medianRepeatedSbomSeconds"],
        result["medianRepeatedScanSeconds"],
        flush=True,
    )
    (R / "docs/evidence/performance.json").write_text(
        json.dumps(
            {
                "method": "First invocation and nine repeated invocations per fixture. New tool process each time. No OS cache flush; do not call this a true cold-cache test. Excludes queue wait, ZIP extraction, database import and chain confirmation. Controlled local fixtures only.",
                "system": platform.platform(),
                "cases": results,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
