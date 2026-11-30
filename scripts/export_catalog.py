#!/usr/bin/env python3
"""Export Grype schema 6.1.10 to a display/search catalog using stdlib only.

This is our read-only schema adapter, NOT output from `grype db search vuln`.
Usage: python3 export_catalog.py dbPath outJsonl [--description-limit 1000]
One JSON line per exact (provider_id, vulnerability name); all variants survive.
Display severity is the maximum recognized grade across all recorded assessments
and variants, including withdrawn/rejected records. It is NOT a scan verdict.
CVSS v2/v3 base scores are supported; v4/unknown schemes remain unscored.
The full original database is the source of complete descriptions and evidence.
"""
import argparse
import collections
import datetime as dt
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import sys
import time

SCHEMA = (6, 1, 10)
FORMAT_VERSION = "grype-catalog-v1"
GRADES = ["UNKNOWN", "NEGLIGIBLE", "LOW", "MEDIUM", "HIGH", "CRITICAL"]
CVE = re.compile(r"CVE-[0-9]{4}-[0-9]{4,}$", re.IGNORECASE)
TEXT_GRADES = {x.lower(): x for x in GRADES}
TEXT_GRADES.update({"none": "NEGLIGIBLE", "moderate": "MEDIUM", "important": "HIGH"})


def digest_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def base_score(vector):
    """FIRST CVSS v2 and v3 base equations; reject unsupported/malformed data."""
    if not isinstance(vector, str):
        raise ValueError("missing-vector")
    vector = vector.strip().strip("()")
    parts = vector.split("/")
    if vector.startswith(("CVSS:3.0/", "CVSS:3.1/")):
        version, parts = parts[0].split(":")[1], parts[1:]
    elif vector.startswith("CVSS:4."):
        raise ValueError("unsupported-cvss-v4")
    elif vector.startswith("CVSS:2.0/"):
        version, parts = "2.0", parts[1:]
    elif vector.startswith("AV:"):
        version = "2.0"
    else:
        raise ValueError("unsupported-cvss-version")
    pairs = [p.split(":", 1) for p in parts]
    if any(len(p) != 2 for p in pairs) or len({p[0] for p in pairs}) != len(pairs):
        raise ValueError("malformed-vector")
    m = dict(pairs)
    try:
        if version == "2.0":
            impact = 10.41 * (
                1
                - math.prod(
                    1 - {"N": 0, "P": 0.275, "C": 0.660}[m[k]] for k in ["C", "I", "A"]
                )
            )
            exploit = (
                20
                * {"L": 0.395, "A": 0.646, "N": 1}[m["AV"]]
                * {"H": 0.35, "M": 0.61, "L": 0.71}[m["AC"]]
                * {"M": 0.45, "S": 0.56, "N": 0.704}[m["Au"]]
            )
            score = (
                0 if impact == 0 else ((0.6 * impact) + (0.4 * exploit) - 1.5) * 1.176
            )
            return math.floor(min(10, max(0, score)) * 10 + 0.5) / 10
        scope = m["S"]
        if scope not in ("U", "C"):
            raise KeyError("S")
        iss = 1 - math.prod(
            1 - {"N": 0, "L": 0.22, "H": 0.56}[m[k]] for k in ["C", "I", "A"]
        )
        impact = (
            6.42 * iss
            if scope == "U"
            else 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15
        )
        pr = (
            {"N": 0.85, "L": 0.62, "H": 0.27}
            if scope == "U"
            else {"N": 0.85, "L": 0.68, "H": 0.5}
        )
        exploit = (
            8.22
            * {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2}[m["AV"]]
            * {"L": 0.77, "H": 0.44}[m["AC"]]
            * pr[m["PR"]]
            * {"N": 0.85, "R": 0.62}[m["UI"]]
        )
        if impact <= 0:
            return 0.0
        score = min(10, (impact + exploit) * (1 if scope == "U" else 1.08))
        rounded_integer = int(round(score * 100000))
        return (
            rounded_integer / 100000
            if rounded_integer % 10000 == 0
            else (rounded_integer // 10000 + 1) / 10
        )
    except (KeyError, TypeError) as error:
        raise ValueError("invalid-or-missing-base-metric") from error


def score_grade(score):
    if score == 0:
        return "NEGLIGIBLE"
    return (
        "CRITICAL"
        if score >= 9
        else "HIGH" if score >= 7 else "MEDIUM" if score >= 4 else "LOW"
    )


def display_severity(severities):
    grades, unsupported = [], []
    for assessment in severities or []:
        scheme = str(assessment.get("scheme", "")).upper()
        value = assessment.get("value")
        if isinstance(value, str) and value.lower() in TEXT_GRADES:
            grades.append(TEXT_GRADES[value.lower()])
        elif scheme == "CVSS" and isinstance(value, dict):
            try:
                grades.append(score_grade(base_score(value.get("vector"))))
            except ValueError as error:
                unsupported.append(str(error))
        else:
            unsupported.append("unsupported-scheme:" + scheme)
    return max(grades, key=GRADES.index, default="UNKNOWN"), unsupported


def variant(row, limit):
    blob = json.loads(row["value"])
    if (
        not isinstance(blob, dict)
        or not isinstance(blob.get("id"), str)
        or blob["id"].casefold() != row["name"].casefold()
    ):
        raise ValueError("blob identity mismatch at upstream row " + str(row["id"]))
    description = blob.get("description") or ""
    if not isinstance(description, str):
        raise ValueError("invalid description at upstream row " + str(row["id"]))
    severity, unsupported = display_severity(blob.get("severities"))
    refs = blob.get("refs") or []
    result = {
        "upstreamId": row["id"],
        "blobId": row["blob_id"],
        "reportedId": blob["id"],
        "identifierCaseNormalized": blob["id"] != row["name"],
        "status": row["status"],
        "severity": severity,
        "description": description[:limit],
        "descriptionTruncated": len(description) > limit,
        "descriptionOriginalLength": len(description),
        "url": refs[0].get("url", "") if refs else "",
        "publishedAt": row["published_date"],
        "modifiedAt": row["modified_date"],
        "withdrawnAt": row["withdrawn_date"],
        "aliases": blob.get("aliases") or [],
        "severities": blob.get("severities") or [],
        "unscoredAssessments": unsupported,
        "rawBlobSha256": hashlib.sha256(row["value"].encode()).hexdigest(),
    }
    return result


def export_catalog(db_path, out_path, description_limit=1000):
    db, out = Path(db_path).resolve(), Path(out_path).resolve()
    manifest_path = Path(str(out) + ".metadata.json")
    partial = Path(str(out) + ".partial")
    if description_limit < 0:
        raise ValueError("description limit must be nonnegative")
    if not db.is_file() or db == out or db in out.parents:
        raise ValueError("invalid input/output path")
    if any(p.exists() for p in [out, partial, manifest_path]):
        raise FileExistsError("output already exists; choose a fresh output path")
    start = time.monotonic()
    started_at = dt.datetime.now(dt.timezone.utc).isoformat()
    before = db.stat()
    source_sha = digest_file(db)
    conn = sqlite3.connect(db.as_uri() + "?mode=ro&immutable=1", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    conn.execute("PRAGMA temp_store=MEMORY")
    try:
        metadata = conn.execute(
            "SELECT model,revision,addition,build_timestamp FROM db_metadata"
        ).fetchall()
        if len(metadata) != 1 or tuple(metadata[0])[:3] != SCHEMA:
            raise ValueError("unsupported schema; expected exactly 6.1.10")
        providers = [
            dict(r) for r in conn.execute("SELECT * FROM providers ORDER BY id")
        ]
        expected_rows = conn.execute(
            "SELECT COUNT(*) FROM vulnerability_handles"
        ).fetchone()[0]
        cursor = conn.execute(
            """SELECT v.id,v.name,v.provider_id,v.status,v.published_date,
            v.modified_date,v.withdrawn_date,v.blob_id,b.value
            FROM vulnerability_handles v JOIN blobs b ON b.id=v.blob_id
            ORDER BY v.provider_id COLLATE BINARY,v.name COLLATE BINARY,v.id"""
        )
        counters, provider_counts = collections.Counter(), collections.Counter()
        severity_counts, unscored_counts = collections.Counter(), collections.Counter()
        cves, cves_with_aliases = set(), set()
        output_sha = hashlib.sha256()
        with partial.open("xb") as stream:
            for (source, external_id), group in itertools.groupby(
                cursor, key=lambda r: (r["provider_id"], r["name"])
            ):
                variants = [variant(row, description_limit) for row in group]
                lead = max(
                    variants,
                    key=lambda v: (
                        GRADES.index(v["severity"]),
                        v["modifiedAt"] or "",
                        v["upstreamId"],
                    ),
                )
                record = {
                    "source": source,
                    "id": external_id,
                    "severity": lead["severity"],
                    "severityScope": "display-max-not-scan-verdict",
                    "description": lead["description"],
                    "url": lead["url"],
                    "descriptionTruncated": lead["descriptionTruncated"],
                    "displayVariantUpstreamId": lead["upstreamId"],
                    "variantCount": len(variants),
                    "variants": variants,
                }
                line = (
                    json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
                ).encode()
                stream.write(line)
                output_sha.update(line)
                counters["catalogEntries"] += 1
                counters["upstreamVariants"] += len(variants)
                counters["variantGroups"] += len(variants) > 1
                provider_counts[source] += 1
                severity_counts[lead["severity"]] += 1
                if CVE.fullmatch(external_id):
                    cves.add(external_id.upper())
                    cves_with_aliases.add(external_id.upper())
                for v in variants:
                    counters["truncatedDescriptions"] += v["descriptionTruncated"]
                    counters["caseNormalizedIdentifiers"] += v[
                        "identifierCaseNormalized"
                    ]
                    counters["variantsWithUnscoredAssessments"] += bool(
                        v["unscoredAssessments"]
                    )
                    unscored_counts.update(v["unscoredAssessments"])
                    cves_with_aliases.update(
                        a.upper()
                        for a in v["aliases"]
                        if isinstance(a, str) and CVE.fullmatch(a)
                    )
                if counters["catalogEntries"] % 250000 == 0:
                    print(
                        json.dumps({"progress": dict(counters)}),
                        file=sys.stderr,
                        flush=True,
                    )
        if counters["upstreamVariants"] != expected_rows:
            raise ValueError("missing blob rows; export is incomplete")
        after = db.stat()
        unchanged = (
            before.st_size == after.st_size
            and before.st_mtime_ns == after.st_mtime_ns
            and source_sha == digest_file(db)
        )
        if not unchanged:
            raise ValueError("source database changed during export")
        manifest = {
            "formatVersion": FORMAT_VERSION,
            "exporter": "local-readonly-schema-adapter",
            "sourceDatabase": str(db),
            "sourceSha256": source_sha,
            "sourceBytes": before.st_size,
            "schemaVersion": "6.1.10",
            "builtAt": metadata[0]["build_timestamp"],
            "providers": providers,
            "startedAt": started_at,
            "elapsedSeconds": round(time.monotonic() - start, 3),
            "sourceUnchanged": unchanged,
            "sqliteReadOnly": True,
            "counts": dict(counters),
            "distinctCveIds": len(cves),
            "distinctCveIdsIncludingAliases": len(cves_with_aliases),
            "entriesByProvider": dict(provider_counts),
            "displaySeverityCounts": dict(severity_counts),
            "unscoredAssessmentReasons": dict(unscored_counts),
            "outputBytes": partial.stat().st_size,
            "outputSha256": output_sha.hexdigest(),
            "descriptionLimitCharacters": description_limit,
            "severityPolicy": "Maximum recognized assessment grade across all variants, regardless of status; display sorting only. UNKNOWN < NEGLIGIBLE < LOW < MEDIUM < HIGH < CRITICAL. Scores use thresholds 0 / 0.1 / 4 / 7 / 9. CVSS v4 and unknown schemes remain unscored; no environmental/temporal scoring.",
            "limitations": "No package applicability, OS context, fix decision, EPSS or KEV enrichment in this catalog. Use the full original Grype database and scanner for findings. Full descriptions, references and raw blobs remain in sourceDatabase, linked by upstreamId/blobId and snapshot digest.",
            "scoreReferences": [
                "https://www.first.org/cvss/v3.1/specification-document",
                "https://www.first.org/cvss/v2/guide",
            ],
        }
        # Hard-link publication refuses to overwrite an existing target, including races.
        os.link(partial, out)
        partial.unlink()
        with manifest_path.open("x") as stream:
            json.dump(manifest, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        return manifest
    finally:
        conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dbPath")
    parser.add_argument("outJsonl")
    parser.add_argument("--description-limit", type=int, default=1000)
    args = parser.parse_args()
    result = export_catalog(args.dbPath, args.outJsonl, args.description_limit)
    print(
        json.dumps(
            {
                k: result[k]
                for k in [
                    "counts",
                    "distinctCveIds",
                    "distinctCveIdsIncludingAliases",
                    "outputBytes",
                    "elapsedSeconds",
                    "sourceUnchanged",
                ]
            },
            ensure_ascii=False,
        )
    )
