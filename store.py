"""Persistence for jobs, screening results and pipeline stages.

Everything lives in one JSON file (``data/store.json``), written atomically.
After every change a Markdown snapshot of the pipeline is written to
``reports/pipeline_snapshot.md`` so the chat assistant can answer questions
such as "who are my top 3 candidates?" with its file tools.
"""

from __future__ import annotations

import json
import os
import tempfile
import uuid
from datetime import datetime
from pathlib import Path

from fs_tools import write_file

STORE_PATH = Path("data/store.json")
SNAPSHOT_PATH = "reports/pipeline_snapshot.md"

# Hiring pipeline, in order. "Rejected" is a terminal side-exit.
STAGES = ["New", "Shortlisted", "Interview", "Offer", "Hired"]
REJECTED = "Rejected"
ALL_STAGES = STAGES + [REJECTED]


def _empty() -> dict:
    return {"jobs": {}}


def load() -> dict:
    try:
        return json.loads(STORE_PATH.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return _empty()


def save(data: dict) -> None:
    STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=STORE_PATH.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, STORE_PATH)
    write_file(SNAPSHOT_PATH, snapshot_markdown(data))


def default_stage(result: dict) -> str:
    return "Shortlisted" if result.get("recommendation") in ("Strong yes", "Yes") else "New"


def list_jobs(data: dict | None = None) -> list[dict]:
    data = data or load()
    return sorted(data["jobs"].values(), key=lambda j: j["created"], reverse=True)


def get_job(job_id: str) -> dict | None:
    return load()["jobs"].get(job_id)


def upsert_job(*, job_id: str | None, title: str, jd_text: str, requirements: dict,
               results: list[dict], report_path: str | None) -> str:
    data = load()
    job = data["jobs"].get(job_id) if job_id else None
    if job is None:
        job_id = uuid.uuid4().hex[:10]
        job = {"id": job_id, "created": datetime.now().isoformat(timespec="seconds"),
               "stages": {}}
    stages = job.get("stages", {})
    for r in results:
        if "error" not in r:
            stages.setdefault(r["file"], default_stage(r))
    job.update({
        "title": title, "jd_text": jd_text, "requirements": requirements,
        "results": results, "report_path": report_path, "stages": stages,
        "screened_at": datetime.now().isoformat(timespec="seconds"),
    })
    data["jobs"][job_id] = job
    save(data)
    return job_id


def set_stage(job_id: str, file: str, stage: str) -> None:
    if stage not in ALL_STAGES:
        return
    data = load()
    job = data["jobs"].get(job_id)
    if job is not None:
        job.setdefault("stages", {})[file] = stage
        save(data)


def delete_job(job_id: str) -> None:
    data = load()
    data["jobs"].pop(job_id, None)
    save(data)


def all_candidates(data: dict | None = None) -> list[dict]:
    """Every screened candidate across jobs, with job title and current stage."""
    rows = []
    for job in list_jobs(data):
        for r in job.get("results", []):
            if "error" in r:
                continue
            rows.append({**r, "job_id": job["id"], "job_title": job["title"],
                         "stage": job.get("stages", {}).get(r["file"], default_stage(r))})
    return rows


def reached(rows: list[dict], stage: str) -> int:
    """How many candidates reached ``stage`` or beyond (rejections excluded)."""
    i = STAGES.index(stage)
    return sum(1 for r in rows if r["stage"] in STAGES and STAGES.index(r["stage"]) >= i)


def snapshot_markdown(data: dict) -> str:
    rows = all_candidates(data)
    lines = [f"# Hiring pipeline snapshot ({datetime.now():%Y-%m-%d %H:%M})", ""]
    if not rows:
        return "\n".join(lines + ["No candidates screened yet."]) + "\n"
    for job in list_jobs(data):
        job_rows = sorted((r for r in rows if r["job_id"] == job["id"]),
                          key=lambda r: -r["overall_score"])
        lines += [f"## Job: {job['title']}", "",
                  "| Rank | Candidate | Score | Recommendation | Stage | Missing must-haves |",
                  "| --- | --- | --- | --- | --- | --- |"]
        for r in job_rows:
            lines.append(f"| {r.get('rank', '')} | {r['candidate_name']} | {r['overall_score']} | "
                         f"{r['recommendation']} | {r['stage']} | "
                         f"{', '.join(r['must_have_missing']) or '-'} |")
        lines.append("")
    return "\n".join(lines)
