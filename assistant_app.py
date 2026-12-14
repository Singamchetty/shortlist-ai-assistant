"""ShortlistAI: AI hiring dashboard and JD-based resume screener.

    streamlit run assistant_app.py

Pages (top navigation):
  Overview    hiring dashboard: KPIs, pipeline health, match quality, AI assistant
  Jobs        create a job from a JD, screen the resume library, review the shortlist
  Candidates  every screened candidate across jobs; move them through pipeline stages
  Assistant   tool-calling chat over the files (resumes, reports, pipeline snapshot)
  Library     upload and browse resumes, reports and summaries
  Settings    bring-your-own Cohere API key and model

The API key lives only in this browser session (st.session_state). It is never
written to disk, logged, or shown again.
"""

from __future__ import annotations

import html
import json
import logging
import re
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from statistics import mean

import pandas as pd
import streamlit as st
from cohere import ClientV2
from cohere.errors import ForbiddenError, InvalidTokenError, UnauthorizedError

import store
import ui
from fs_tools import list_files, read_file, write_file
from llm_file_assistant import FileAssistant
from screener import (
    SAMPLE_JD, WEIGHTS, build_report, parse_job_description, results_to_csv, screen_resumes,
)

RESUME_DIR, SUMMARY_DIR, REPORT_DIR, JOB_DIR = "resumes", "summaries", "reports", "jobs"
MODELS = ["command-a-03-2025", "command-r-plus-08-2024", "command-r7b-12-2024"]
FILE_ICONS = {".pdf": "📕", ".docx": "📘", ".txt": "📄", ".md": "📝"}
ASK_EXAMPLES = [
    "Who are my top 3 candidates?",
    "Which must-have skills are candidates missing most often?",
    "Summarise the hiring pipeline for my manager",
    "Find resumes mentioning Python experience",
    "Create a summary file for resume_john_doe.pdf",
]
log = logging.getLogger(__name__)

st.set_page_config(page_title="ShortlistAI", page_icon="🎯", layout="wide")
ui.inject_css()
if Path("assets/logo.svg").exists():
    st.logo("assets/logo.svg", size="large")

# --------------------------------------------------------------------------- #
# Session state
# --------------------------------------------------------------------------- #
for k, v in {
    "api_key": None, "assistant": None, "model_name": MODELS[0],
    "chat": [], "pending": None, "saved_uploads": set(), "jd_uploads": set(),
    "jd_text": "", "requirements": None, "score_cache": {}, "job_view": None,
}.items():
    st.session_state.setdefault(k, v)

# Streamlit drops a widget's value when the user visits a page where that widget
# isn't drawn. Re-assigning these each run keeps the in-progress job form intact
# while the user goes to Settings (or anywhere else) and back.
for k in ("jd_text", "req_title", "req_must", "req_nice", "req_years", "req_edu"):
    if k in st.session_state:
        st.session_state[k] = st.session_state[k]


def connected() -> bool:
    return st.session_state.assistant is not None


def _size(n: int) -> str:
    return f"{n / 1024:.1f} KB" if n >= 1024 else f"{n} B"


def _files(folder: str) -> list[dict]:
    if not Path(folder).exists():
        return []
    return [f for f in list_files(folder) if f.get("success", True)]


def _safe_upload_name(name: str) -> str:
    stem, ext = Path(name).stem, Path(name).suffix.lower()
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_") or "file"
    return f"{stem}{ext}"


def _lines(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"[\n,]", text or "") if s.strip()]


def _header(eyebrow: str, title: str, sub: str = ""):
    """Page title on the left, connection status on the right. Returns the right column."""
    left, right = st.columns([3, 1.3], vertical_alignment="bottom")
    with left:
        ui.page_header(eyebrow, title, sub)
    with right:
        st.markdown(f'<div style="text-align:right">{ui.status_chip(connected())}</div>',
                    unsafe_allow_html=True)
    return right


def _need_key(what: str) -> None:
    if not connected():
        c1, c2 = st.columns([4, 1], vertical_alignment="center")
        c1.info(f"Connect your Cohere API key to {what}.", icon="🔑")
        c2.page_link(PAGES["settings"], label="Open Settings", icon="⚙️")


def _ask(prompt: str) -> None:
    st.session_state.pending = prompt
    st.switch_page(PAGES["assistant"])


def _open_job(job_id: str | None) -> None:
    st.session_state.job_view = job_id


def _start_new_job() -> None:
    st.session_state.job_view = "new"
    st.session_state.jd_text = ""
    st.session_state.requirements = None


# --------------------------------------------------------------------------- #
# Overview
# --------------------------------------------------------------------------- #
def page_overview() -> None:
    data = store.load()
    jobs = store.list_jobs(data)
    rows = store.all_candidates(data)
    resumes = _files(RESUME_DIR)

    right = _header("Welcome back", "Hiring dashboard",
                    "Live view of your open roles, candidate pipeline and AI match quality.")
    with right:
        b1, b2 = st.columns(2)
        b1.download_button("Export", _pipeline_csv(rows), file_name="pipeline.csv",
                           mime="text/csv", width="stretch", disabled=not rows)
        if b2.button("＋ New job", type="primary", width="stretch"):
            _start_new_job()
            st.switch_page(PAGES["jobs"])
    st.write("")

    # KPI row ------------------------------------------------------------------
    per_job = [[r for r in rows if r["job_id"] == j["id"]] for j in reversed(jobs)]
    screened_files = {r["file"] for r in rows}
    avg = round(mean(r["overall_score"] for r in rows)) if rows else 0
    shortlisted = store.reached(rows, "Shortlisted")
    week_ago = (datetime.now() - timedelta(days=7)).isoformat()
    new_jobs = sum(1 for j in jobs if j["created"] >= week_ago)
    day_counts = [sum(1 for j in jobs if j["created"][:10] ==
                      (datetime.now() - timedelta(days=d)).date().isoformat())
                  for d in range(8, -1, -1)]

    k1, k2, k3, k4 = st.columns(4)
    k1.markdown(ui.kpi("users", len(resumes), "Candidates", "Resumes in library",
                       f"{len(screened_files)} screened", "neutral",
                       [len(g) for g in per_job]), unsafe_allow_html=True)
    k2.markdown(ui.kpi("briefcase", len(jobs), "Active jobs", "Open positions",
                       f"+{new_jobs} this week" if new_jobs else "", "good", day_counts),
                unsafe_allow_html=True)
    k3.markdown(ui.kpi("target", f"{avg}%", "Avg match score", "Across screened candidates",
                       f"Top {max((r['overall_score'] for r in rows), default=0)}%",
                       "good" if rows else "neutral",
                       [mean(r["overall_score"] for r in g) for g in per_job if g]),
                unsafe_allow_html=True)
    k4.markdown(ui.kpi("star", shortlisted, "Shortlisted", "Shortlisted or further",
                       f"{100 * shortlisted / len(rows):.0f}% of screened" if rows else "",
                       "good", [store.reached(g, "Shortlisted") for g in per_job]),
                unsafe_allow_html=True)
    st.write("")

    if not jobs:
        with st.container(key="card_empty"):
            ui.empty_state("No jobs yet",
                           "Create a job from a job description and the AI will screen every "
                           "resume in your library against it.")
            _, mid, _ = st.columns([2, 1, 2])
            if mid.button("Create your first job", type="primary", width="stretch"):
                _start_new_job()
                st.switch_page(PAGES["jobs"])

    c1, c2, c3 = st.columns([1.15, 1.1, 0.95], gap="medium")

    # Pipeline health ----------------------------------------------------------
    with c1, st.container(key="card_pipeline", height="stretch"):
        counts = Counter(r["stage"] for r in rows)
        parts = [(s, counts.get(s, 0)) for s in store.ALL_STAGES]
        st.markdown(ui.section("pipeline", "Pipeline health", f"{len(rows)} candidates in pipeline")
                    + ui.stacked_bar(parts) + ui.tiles(parts), unsafe_allow_html=True)

        def conv(a, b):
            n = store.reached(rows, a)
            return 100 * store.reached(rows, b) / n if n else None

        st.markdown('<div class="cap">Conversion flow</div>'
                    + ui.flow("Shortlisted", "Interview", conv("Shortlisted", "Interview"))
                    + ui.flow("Interview", "Offer", conv("Interview", "Offer"))
                    + ui.flow("Offer", "Hired", conv("Offer", "Hired")),
                    unsafe_allow_html=True)

    # Match quality + missing skills ------------------------------------------
    with c2, st.container(key="card_match", height="stretch"):
        quality = []
        for job in jobs:
            top = sorted((r["overall_score"] for r in rows if r["job_id"] == job["id"]),
                         reverse=True)[:3]
            if top:
                quality.append((job["title"], mean(top)))
        overall = round(mean(q for _, q in quality)) if quality else 0
        st.markdown(
            ui.section("target", "AI match quality", "Avg of top-3 candidates per job",
                       f'<div class="big-pct">{overall}%</div>')
            + ("".join(ui.match_row(t, q) for t, q in quality[:6])
               or '<div class="sec-sub">Screen a job to see match quality.</div>'),
            unsafe_allow_html=True,
        )
        missing = Counter(s for r in rows for s in r.get("must_have_missing", []))
        if missing:
            top_missing = "".join(
                f'<span class="wchip">{ui.e(s)} ({100 * n / len(rows):.0f}%)</span>'
                for s, n in missing.most_common(4))
            st.markdown(f'<div class="warnbox"><div class="wt">{ui.icon("alert", 16)}'
                        f"Top missing skills</div>{top_missing}</div>", unsafe_allow_html=True)
        if rows:
            mix = Counter(r["recommendation"] for r in rows)
            st.markdown('<div class="cap">Recommendation mix</div><div class="tally">' + "".join(
                f'<span class="rec {ui.REC_CLASS[k]}">{k} · {mix.get(k, 0)}</span>'
                for k in ui.REC_CLASS) + "</div>", unsafe_allow_html=True)

    # AI assistant -------------------------------------------------------------
    with c3, st.container(key="ai_card", height="stretch"):
        st.markdown(
            f'<div class="ai-head"><div class="ai-icon">{ui.icon("sparkles", 20, "#fff")}</div>'
            '<div><div class="ai-title">AI Assistant</div>'
            '<div class="ai-sub">Reads your resumes and reports</div></div>'
            f'<span class="ai-online">● {"Online" if connected() else "Offline"}</span></div>'
            '<div class="ai-cap">TRY ASKING</div>',
            unsafe_allow_html=True,
        )
        for i, q in enumerate(ASK_EXAMPLES[:3]):
            if st.button(f"✦  {q}", key=f"ov_ask_{i}", width="stretch"):
                _ask(q)
        typed = st.chat_input("Ask me anything…", key="ov_chat")
        if typed:
            _ask(typed)


def _pipeline_csv(rows: list[dict]) -> str:
    df = pd.DataFrame([{
        "Job": r["job_title"], "Rank": r.get("rank"), "Candidate": r["candidate_name"],
        "Score": r["overall_score"], "Recommendation": r["recommendation"], "Stage": r["stage"],
        "Missing must-haves": ", ".join(r["must_have_missing"]), "File": r["file"],
    } for r in rows])
    return df.to_csv(index=False)


# --------------------------------------------------------------------------- #
# Jobs
# --------------------------------------------------------------------------- #
def page_jobs() -> None:
    view = st.session_state.job_view
    if view == "new":
        return _job_new()
    if view and store.get_job(view):
        return _job_detail(view)

    right = _header("Hiring", "Jobs", "Each job screens your whole resume library against its JD.")
    with right:
        st.button("＋ New job", type="primary", width="stretch", on_click=_start_new_job)
    st.write("")

    jobs = store.list_jobs()
    if not jobs:
        with st.container(key="card_nojobs"):
            ui.empty_state("No jobs yet", "Click “New job” to paste a job description.")
        return

    cols = st.columns(3, gap="medium")
    for i, job in enumerate(jobs):
        ok = [r for r in job["results"] if "error" not in r]
        stages = job.get("stages", {})
        short = sum(1 for r in ok if stages.get(r["file"]) not in (None, "New", store.REJECTED))
        top = max((r["overall_score"] for r in ok), default=0)
        with cols[i % 3], st.container(key=f"card_job_{job['id']}"):
            st.markdown(
                f'<div class="job-title">{ui.e(job["title"])}</div>'
                f'<div class="job-meta">Created {job["created"][:10]} · {len(ok)} screened</div>'
                f'<div class="job-stats"><div><b>{short}</b><span>Shortlisted+</span></div>'
                f'<div><b>{top}%</b><span>Top match</span></div>'
                f'<div><b>{len(job["requirements"].get("must_have_skills", []))}</b>'
                '<span>Must-haves</span></div></div>',
                unsafe_allow_html=True,
            )
            st.button("Open shortlist →", key=f"open_{job['id']}", width="stretch",
                      on_click=_open_job, args=(job["id"],))


def _use_sample_jd() -> None:
    st.session_state.jd_text = SAMPLE_JD


def _job_new() -> None:
    st.button("← All jobs", on_click=_open_job, args=(None,))
    _header("New job", "Create a job and screen candidates",
            "Paste a job description, check the requirements, then screen the library.")
    _need_key("extract requirements and screen resumes")
    resumes = _files(RESUME_DIR)

    with st.container(key="card_step1"):
        ui.step(1, "Job description", "Paste it, upload a PDF/DOCX/TXT, or try the sample.")
        jd_col, jd_side = st.columns([3, 1])
        with jd_side:
            st.button("✨ Use sample JD", on_click=_use_sample_jd, width="stretch")
            jd_file = st.file_uploader("Upload JD", type=["pdf", "docx", "txt"],
                                       label_visibility="collapsed")
            if jd_file is not None and (jd_file.name, jd_file.size) not in st.session_state.jd_uploads:
                dest = Path(JOB_DIR) / _safe_upload_name(jd_file.name)
                dest.parent.mkdir(exist_ok=True)
                dest.write_bytes(jd_file.getvalue())
                parsed = read_file(str(dest))
                st.session_state.jd_uploads.add((jd_file.name, jd_file.size))
                if parsed["success"] and parsed["content"]:
                    st.session_state.jd_text = parsed["content"]
                    st.rerun()
                st.warning(parsed.get("error") or "No text found in that file.")
        with jd_col:
            st.text_area("Job description", key="jd_text", height=230,
                         placeholder="Paste the full job description here…",
                         label_visibility="collapsed")

        if st.button("🔍 Extract requirements", type="primary",
                     disabled=not (connected() and st.session_state.jd_text.strip())):
            with st.spinner("Reading the job description…"):
                try:
                    req = parse_job_description(st.session_state.assistant.client,
                                                st.session_state.model_name,
                                                st.session_state.jd_text)
                    st.session_state.requirements = req
                    st.session_state.req_title = req.get("title", "")
                    st.session_state.req_must = "\n".join(req["must_have_skills"])
                    st.session_state.req_nice = "\n".join(req["nice_to_have_skills"])
                    st.session_state.req_years = float(req.get("min_years_experience") or 0)
                    st.session_state.req_edu = req.get("education", "")
                except Exception as exc:
                    st.error(f"Couldn't extract requirements ({type(exc).__name__}). Try again.")

    if not st.session_state.requirements:
        return

    with st.container(key="card_step2"):
        ui.step(2, "Review requirements", "Fix anything the AI got wrong. Must-haves drive ranking.")
        st.text_input("Role title", key="req_title")
        m1, m2 = st.columns(2)
        m1.text_area("Must-have skills (one per line)", key="req_must", height=150)
        m2.text_area("Nice-to-have skills (one per line)", key="req_nice", height=150)
        y1, y2 = st.columns([1, 3])
        y1.number_input("Min. years", key="req_years", min_value=0.0, max_value=40.0, step=0.5)
        y2.text_input("Education", key="req_edu")
        st.caption(
            f"Overall = {int(WEIGHTS['skills'] * 100)}% skills + "
            f"{int(WEIGHTS['experience'] * 100)}% experience + "
            f"{int(WEIGHTS['education'] * 100)}% education. Missing 2+ must-haves caps a "
            "candidate at Maybe. Name, gender, age and nationality are ignored."
        )

    requirements = {
        "title": st.session_state.req_title.strip() or "Open role",
        "must_have_skills": _lines(st.session_state.req_must),
        "nice_to_have_skills": _lines(st.session_state.req_nice),
        "min_years_experience": st.session_state.req_years,
        "education": st.session_state.req_edu.strip(),
    }

    with st.container(key="card_step3"):
        ui.step(3, "Screen candidates", f"Scores all {len(resumes)} resumes in parallel.")
        if st.button(f"🚀 Screen {len(resumes)} resumes", type="primary",
                     disabled=not (connected() and resumes)):
            job_id = _run_screening(None, requirements, st.session_state.jd_text)
            if job_id:
                st.session_state.job_view = job_id
                st.rerun()


def _run_screening(job_id: str | None, requirements: dict, jd_text: str) -> str | None:
    progress = st.progress(0.0, text="Starting…")

    def on_progress(done, total, result):
        name = result.get("candidate_name") or Path(result["file"]).name
        progress.progress(done / max(total, 1), text=f"Scored {done}/{total}: {name}")

    try:
        ranked = screen_resumes(st.session_state.assistant.client, st.session_state.model_name,
                                requirements, RESUME_DIR, cache=st.session_state.score_cache,
                                on_progress=on_progress)
    except Exception as exc:
        progress.empty()
        st.error(f"Screening failed ({type(exc).__name__}). Check your key and try again.")
        return None
    slug = re.sub(r"[^a-z0-9]+", "_", requirements["title"].lower()).strip("_") or "job"
    saved = write_file(f"{REPORT_DIR}/shortlist_{slug}_{datetime.now():%Y%m%d_%H%M%S}.md",
                       build_report(requirements, ranked))
    progress.empty()
    return store.upsert_job(job_id=job_id, title=requirements["title"], jd_text=jd_text,
                            requirements=requirements, results=ranked,
                            report_path=saved.get("path"))


def _stage_changed(job_id: str, file: str, key: str) -> None:
    store.set_stage(job_id, file, st.session_state[key])


def _delete_job(job_id: str) -> None:
    store.delete_job(job_id)
    st.session_state.job_view = None


def _job_detail(job_id: str) -> None:
    job = store.get_job(job_id)
    req, results = job["requirements"], job["results"]
    scored = [r for r in results if "error" not in r]
    errors = [r for r in results if "error" in r]
    stages = job.get("stages", {})

    st.button("← All jobs", on_click=_open_job, args=(None,))
    right = _header("Job", job["title"],
                    f"Created {job['created'][:10]} · last screened "
                    f"{job.get('screened_at', '')[:16].replace('T', ' ')}")

    with st.container(key="card_req"):
        st.markdown(
            "**Must-have:** " + ui.chips(req.get("must_have_skills", []), "chip-ok")
            + "<br>**Nice-to-have:** " + (ui.chips(req.get("nice_to_have_skills", []), "chip-nice")
                                          or "—")
            + f"<br>**Experience:** {req.get('min_years_experience', 0):g}+ years · "
            f"**Education:** {ui.e(req.get('education') or 'not specified')}",
            unsafe_allow_html=True,
        )
        a1, a2, a3, a4 = st.columns(4)
        if a1.button("🔄 Re-screen library", width="stretch", disabled=not connected(),
                     help="Scores new or changed resumes; unchanged ones come from cache."):
            if _run_screening(job_id, req, job.get("jd_text", "")):
                st.rerun()
        a2.download_button("⬇️ CSV", results_to_csv(results), file_name="shortlist.csv",
                           mime="text/csv", width="stretch")
        a3.download_button("⬇️ Report", build_report(req, results),
                           file_name="shortlist_report.md", mime="text/markdown", width="stretch")
        with a4.popover("🗑️ Delete", width="stretch"):
            st.write("Delete this job and its pipeline stages?")
            st.button("Yes, delete", type="primary", on_click=_delete_job, args=(job_id,))

    tally = Counter(r["recommendation"] for r in scored)
    st.markdown('<div class="tally">' + "".join(
        f'<span class="rec {ui.REC_CLASS[k]}">{k}: {tally.get(k, 0)}</span>'
        for k in ui.REC_CLASS) + "</div>", unsafe_allow_html=True)

    st.dataframe(
        pd.DataFrame([{
            "Rank": r["rank"], "Candidate": r["candidate_name"],
            "Recommendation": r["recommendation"], "Stage": stages.get(r["file"], "New"),
            "Overall": r["overall_score"], "Must-haves": r["must_have_coverage"],
            "Skills": r["skills_score"], "Experience": r["experience_score"],
            "Education": r["education_score"], "Years": r["years_experience"],
            "Missing": ", ".join(r["must_have_missing"]) or "—",
        } for r in scored]),
        hide_index=True, width="stretch",
        column_config={
            "Overall": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d"),
            "Must-haves": st.column_config.ProgressColumn(min_value=0, max_value=100,
                                                          format="%d%%"),
            "Years": st.column_config.NumberColumn(format="%.1f"),
        },
    )

    for r in scored:
        stage_key = f"stage_{job_id}_{r['file']}"
        current = stages.get(r["file"], store.default_stage(r))
        with st.expander(f"#{r['rank']} · {r['candidate_name']} · {r['recommendation']} · "
                         f"{r['overall_score']}/100 · {current}"):
            top, stage_col = st.columns([3, 1])
            top.markdown(
                f"{ui.rec_badge(r['recommendation'])} &nbsp; "
                f"<b>{ui.e(r.get('current_title') or '')}</b> · {r['years_experience']:g} yrs · "
                f"<code>{ui.e(r['file'])}</code>", unsafe_allow_html=True)
            stage_col.selectbox("Stage", store.ALL_STAGES, key=stage_key,
                                index=store.ALL_STAGES.index(current),
                                on_change=_stage_changed, args=(job_id, r["file"], stage_key),
                                label_visibility="collapsed")
            st.write(r["summary"])
            s1, s2, s3 = st.columns(3)
            s1.metric("Skills", r["skills_score"])
            s2.metric("Experience", r["experience_score"])
            s3.metric("Education", r["education_score"])
            st.markdown(
                "**Must-haves:** " + ui.chips(r["must_have_matched"], "chip-ok")
                + ui.chips(r["must_have_missing"], "chip-miss")
                + ("<br>**Nice-to-haves:** " + ui.chips(r["nice_to_have_matched"], "chip-nice")
                   if r["nice_to_have_matched"] else ""),
                unsafe_allow_html=True)
            a, b = st.columns(2)
            with a:
                st.markdown("**✅ Strengths**")
                for s in r["strengths"]:
                    st.markdown(f"- {s}")
            with b:
                st.markdown("**⚠️ Concerns**")
                for s in r["concerns"] or ["None noted"]:
                    st.markdown(f"- {s}")
            st.markdown("**🎤 Interview questions**")
            for i, q in enumerate(r["interview_questions"], start=1):
                st.markdown(f"{i}. {q}")

    if errors:
        with st.expander(f"⚠️ {len(errors)} file(s) could not be screened"):
            for r in errors:
                st.markdown(f"- `{r['file']}`: {r['error']}")
    st.caption("AI-assisted screening. Use it to prioritise reviews; people make the final "
               "hiring decisions.")


# --------------------------------------------------------------------------- #
# Candidates
# --------------------------------------------------------------------------- #
def page_candidates() -> None:
    rows = store.all_candidates()
    _header("Pipeline", "Candidates", "Every screened candidate across jobs. Change a stage "
                                      "in the table to move them through the pipeline.")
    st.write("")
    if not rows:
        with st.container(key="card_nocand"):
            ui.empty_state("No candidates yet", "Screen a job to populate the pipeline.")
        return

    with st.container(key="card_filters"):
        f1, f2, f3 = st.columns([1.2, 1.6, 1.2])
        jobs = sorted({r["job_title"] for r in rows})
        job_pick = f1.selectbox("Job", ["All jobs"] + jobs)
        recs = f2.pills("Recommendation", list(ui.REC_CLASS), selection_mode="multi",
                        default=list(ui.REC_CLASS))
        query = f3.text_input("Search", placeholder="Name or skill…")

    view = [r for r in rows
            if (job_pick == "All jobs" or r["job_title"] == job_pick)
            and r["recommendation"] in (recs or [])
            and (not query or query.lower() in (r["candidate_name"] + " "
                 + " ".join(r["must_have_matched"] + r["nice_to_have_matched"])).lower())]
    view.sort(key=lambda r: -r["overall_score"])

    df = pd.DataFrame([{
        "job_id": r["job_id"], "file": r["file"], "Candidate": r["candidate_name"],
        "Job": r["job_title"], "Score": r["overall_score"], "Recommendation": r["recommendation"],
        "Stage": r["stage"], "Missing must-haves": ", ".join(r["must_have_missing"]) or "—",
    } for r in view])
    if df.empty:
        st.info("No candidates match these filters.")
        return

    edited = st.data_editor(
        df, hide_index=True, width="stretch", key="cand_editor",
        height=min(38 + 35 * len(df), 640),
        column_order=["Candidate", "Job", "Score", "Recommendation", "Stage",
                      "Missing must-haves"],
        disabled=["Candidate", "Job", "Score", "Recommendation", "Missing must-haves"],
        column_config={
            "Score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d"),
            "Stage": st.column_config.SelectboxColumn(options=store.ALL_STAGES, required=True),
        },
    )
    changed = edited[edited["Stage"] != df["Stage"]]
    for _, row in changed.iterrows():
        store.set_stage(row["job_id"], row["file"], row["Stage"])
    if not changed.empty:
        st.toast(f"Updated {len(changed)} stage(s)", icon="✅")
        st.rerun()

    st.download_button("⬇️ Export filtered CSV",
                       df.drop(columns=["job_id"]).to_csv(index=False),
                       file_name="candidates.csv", mime="text/csv")


# --------------------------------------------------------------------------- #
# Assistant (tool-calling chat)
# --------------------------------------------------------------------------- #
def _render_tools(tools: list[dict]) -> None:
    n = sum(1 for t in tools if t["kind"] == "tool")
    if not n:
        return
    with st.expander(f"🛠️ Used {n} tool call{'s' if n != 1 else ''}"):
        for t in tools:
            if t["kind"] == "plan":
                st.caption(f"🧭 {t['text']}")
                continue
            ok = not (isinstance(t["result"], dict) and t["result"].get("success") is False)
            st.markdown(f'{"✅" if ok else "⚠️"} <span class="tool-name">'
                        f'{html.escape(t["name"])}</span>', unsafe_allow_html=True)
            try:
                st.json(json.loads(t["arguments"] or "{}"), expanded=False)
            except json.JSONDecodeError:
                st.code(t["arguments"])
            shown = t["result"]
            if isinstance(shown, dict) and len(shown.get("content", "")) > 800:
                shown = {**shown, "content": shown["content"][:800] + " …(truncated)"}
            st.json(shown, expanded=False)


def _pick_example() -> None:
    st.session_state.pending = st.session_state.example_pick
    st.session_state.example_pick = None


def _clear_chat() -> None:
    st.session_state.chat = []
    if st.session_state.api_key:
        st.session_state.assistant = FileAssistant(
            st.session_state.api_key, model=st.session_state.model_name, verbose=False)


def page_assistant() -> None:
    right = _header("AI", "Assistant",
                    "Ask in plain English. The AI calls file tools (list, read, search, write) "
                    "over your resumes, shortlist reports and pipeline snapshot.")
    with right:
        st.button("🧹 Clear chat", on_click=_clear_chat, width="stretch",
                  disabled=not st.session_state.chat)
    _need_key("chat with the assistant")

    if not st.session_state.chat:
        st.markdown("**Try one of these:**")
        st.pills("Examples", ASK_EXAMPLES, key="example_pick", on_change=_pick_example,
                 label_visibility="collapsed", disabled=not connected())

    for msg in st.session_state.chat:
        with st.chat_message(msg["role"], avatar="🧑" if msg["role"] == "user" else "✨"):
            st.markdown(msg["content"])
            _render_tools(msg.get("tools", []))

    typed = st.chat_input("Ask about your candidates…" if connected()
                          else "Connect an API key to start", disabled=not connected())
    prompt = typed or st.session_state.pending
    if not (prompt and connected()):
        return
    st.session_state.pending = None

    st.session_state.chat.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar="🧑"):
        st.markdown(prompt)
    with st.chat_message("assistant", avatar="✨"):
        tools: list[dict] = []
        with st.status("Thinking…", expanded=True) as status:
            def on_event(kind, payload):
                if kind == "plan":
                    tools.append({"kind": "plan", "text": payload})
                    st.caption(f"🧭 {payload}")
                else:
                    tools.append({"kind": "tool", **payload})
                    st.markdown(f'Calling <span class="tool-name">'
                                f'{html.escape(payload["name"])}</span>', unsafe_allow_html=True)
            try:
                answer = st.session_state.assistant.ask(prompt, on_event=on_event)
                n = sum(1 for t in tools if t["kind"] == "tool")
                status.update(label=f"Done · {n} tool call{'s' if n != 1 else ''}",
                              state="complete", expanded=False)
            except Exception as exc:
                answer = (f"Sorry, the request to Cohere failed ({type(exc).__name__}). "
                          "Check your key, model, or connection.")
                status.update(label="Request failed", state="error", expanded=False)
        st.markdown(answer)
        _render_tools(tools)
    st.session_state.chat.append({"role": "assistant", "content": answer, "tools": tools})
    st.rerun()


# --------------------------------------------------------------------------- #
# Library
# --------------------------------------------------------------------------- #
def page_library() -> None:
    _header("Files", "Library", "Resumes the AI screens, plus generated reports and summaries.")
    st.write("")
    with st.container(key="card_upload"):
        uploads = st.file_uploader("Add resumes (PDF, DOCX, TXT · max 5 MB each)",
                                   type=["pdf", "docx", "txt"], accept_multiple_files=True)
        for up in uploads or []:
            sig = (up.name, up.size)
            if sig in st.session_state.saved_uploads:
                continue
            dest = Path(RESUME_DIR) / _safe_upload_name(up.name)
            dest.parent.mkdir(exist_ok=True)
            dest.write_bytes(up.getvalue())
            st.session_state.saved_uploads.add(sig)
            st.toast(f"Added {dest.name}", icon="📥")
    st.write("")

    reports = [f for f in _files(REPORT_DIR)]
    cols = st.columns(3, gap="medium")
    for col, title, items, key in [
        (cols[0], "Resumes", _files(RESUME_DIR), "res"),
        (cols[1], "Reports", sorted(reports, key=lambda f: f["modified"], reverse=True), "rep"),
        (cols[2], "Summaries", _files(SUMMARY_DIR), "sum"),
    ]:
        with col, st.container(key=f"card_lib_{key}"):
            st.markdown(f'<div class="sec-title">{title} '
                        f'<span class="sec-sub">({len(items)})</span></div>',
                        unsafe_allow_html=True)
            if not items:
                st.caption("Nothing here yet.")
            for f in items:
                with st.expander(f"{FILE_ICONS.get(f['extension'], '📄')} {f['name']}"):
                    st.caption(f"{_size(f['size_bytes'])} · modified "
                               f"{f['modified'].replace('T', ' ')}")
                    data = read_file(f["path"])
                    if data["success"]:
                        st.text(data["content"][:3000])
                    else:
                        st.warning(data["error"])
                    st.download_button("Download", Path(f["path"]).read_bytes(),
                                       file_name=f["name"], key=f"dl-{f['path']}",
                                       width="stretch")


# --------------------------------------------------------------------------- #
# Settings
# --------------------------------------------------------------------------- #
def _connect(source: str = "key_input") -> None:
    """Validate the key typed into the widget ``source`` and connect."""
    key = (st.session_state.get(source) or "").strip()
    if not key:
        st.session_state.key_error = "Please paste a key first."
        return
    # check_api_key() is deprecated in cohere>=5 and always raises; use a cheap, free call.
    try:
        ClientV2(api_key=key).models.list(page_size=1)
    except (UnauthorizedError, ForbiddenError, InvalidTokenError):
        st.session_state.key_error = "That key was rejected by Cohere. Check it and try again."
        return
    except Exception as exc:
        log.warning("Cohere key check failed: %s", type(exc).__name__)  # never log the key
        st.session_state.key_error = "Couldn't reach Cohere to verify the key. Try again."
        return
    st.session_state.api_key = key
    st.session_state.assistant = FileAssistant(key, model=st.session_state.model_name,
                                               verbose=False)
    st.session_state.key_error = None
    st.session_state[source] = ""  # don't leave the key sitting in the widget


def _disconnect() -> None:
    st.session_state.api_key = None
    st.session_state.assistant = None


def _model_changed() -> None:
    st.session_state.model_name = st.session_state.model_widget
    if st.session_state.assistant:
        st.session_state.assistant.model = st.session_state.model_name


def page_settings() -> None:
    _header("Account", "Settings")
    st.write("")
    c1, c2 = st.columns([1.3, 1], gap="medium")
    with c1, st.container(key="card_key"):
        st.markdown(ui.section("sparkles", "Cohere API key",
                               "Powers requirement extraction, screening and the assistant."),
                    unsafe_allow_html=True)
        if st.session_state.api_key:
            st.success(f"Connected · `{'•' * 8 + st.session_state.api_key[-4:]}`", icon="✅")
            st.button("Disconnect", on_click=_disconnect)
        else:
            with st.form("key_form", border=False):
                st.text_input("API key", type="password", key="key_input",
                              placeholder="Paste your key…", label_visibility="collapsed")
                st.form_submit_button("Connect", type="primary", on_click=_connect)
            if st.session_state.get("key_error"):
                st.error(st.session_state.key_error)
            st.caption("No key? Get a free one at "
                       "[dashboard.cohere.com](https://dashboard.cohere.com/api-keys). "
                       "Your key stays in this browser session only and is never saved to disk.")
    with c2, st.container(key="card_model"):
        st.markdown(ui.section("target", "Model", "Used for all AI features."),
                    unsafe_allow_html=True)
        st.selectbox("Model", MODELS, index=MODELS.index(st.session_state.model_name),
                     key="model_widget", on_change=_model_changed,
                     label_visibility="collapsed")
        st.caption(f"Scoring weights: {int(WEIGHTS['skills'] * 100)}% skills · "
                   f"{int(WEIGHTS['experience'] * 100)}% experience · "
                   f"{int(WEIGHTS['education'] * 100)}% education.")


# --------------------------------------------------------------------------- #
# Navigation
# --------------------------------------------------------------------------- #
PAGES = {
    "overview": st.Page(page_overview, title="Overview", icon=":material/dashboard:",
                        url_path="overview", default=True),
    "jobs": st.Page(page_jobs, title="Jobs", icon=":material/work:", url_path="jobs"),
    "candidates": st.Page(page_candidates, title="Candidates", icon=":material/group:",
                          url_path="candidates"),
    "assistant": st.Page(page_assistant, title="Assistant", icon=":material/auto_awesome:",
                         url_path="assistant"),
    "library": st.Page(page_library, title="Library", icon=":material/folder_open:",
                       url_path="library"),
    "settings": st.Page(page_settings, title="Settings", icon=":material/settings:",
                        url_path="settings"),
}


def _dismiss_welcome() -> None:
    st.session_state.welcome_dismissed = True
    st.session_state.key_error = None


@st.dialog("Welcome to ShortlistAI 👋", width="medium")
def welcome_dialog() -> None:
    st.markdown(
        "Turn a job description into a **ranked, evidence-backed shortlist** in minutes.\n\n"
        "1. **Create a job**: paste a JD and the AI extracts the requirements.\n"
        "2. **Screen**: every resume is scored on skills, experience and education.\n"
        "3. **Hire**: move candidates through your pipeline and ask the AI assistant questions."
    )
    st.markdown("##### 🔑 Connect your Cohere API key to get started")
    with st.form("welcome_form", border=False):
        st.text_input("Cohere API key", type="password", key="welcome_key",
                      placeholder="Paste your key…", label_visibility="collapsed")
        # Runs as a callback (before the rerun), so a successful connect closes the dialog.
        st.form_submit_button("Connect", type="primary", width="stretch",
                              on_click=_connect, args=("welcome_key",))
    if st.session_state.get("key_error"):
        st.error(st.session_state.key_error)
    st.caption("No key? Create a free one at "
               "[dashboard.cohere.com/api-keys](https://dashboard.cohere.com/api-keys). "
               "Your key stays in this browser session only and is never saved.")
    if st.button("I'll explore first", width="stretch"):
        _dismiss_welcome()
    # Widgets inside a dialog rerun only the dialog. A full-app rerun is needed
    # for the dialog to close once the user has connected or dismissed it.
    if connected() or st.session_state.get("welcome_dismissed"):
        st.rerun()


# Show once per browser session, until the user connects or dismisses it.
if not connected() and not st.session_state.get("welcome_dismissed"):
    welcome_dialog()

st.navigation(list(PAGES.values()), position="top").run()
