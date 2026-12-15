# ShortlistAI: project context for Claude

Read this first in any new session. `README.md` is the human-facing setup guide; this file holds
the requirements, decisions and gotchas behind the code.

## What this is

**ShortlistAI** is an AI hiring dashboard built with Streamlit and Cohere. A recruiter pastes a
job description (JD). The AI extracts structured requirements and scores every resume in the
library against them. Code (not the model) ranks the candidates. The recruiter then moves
candidates through a pipeline, and an AI assistant answers questions using file tools.

- **Live:** https://shortlist-ai-assistant.streamlit.app/ (Streamlit Community Cloud, deploys from `main`)
- **Repo:** https://github.com/Singamchetty/shortlist-ai-assistant (branch `main`)
- **Business problem:** manual resume screening is slow and inconsistent between reviewers. The
  app gives a ranked, evidence-backed shortlist with interview questions in minutes.

## Origin: the course assignment (must stay satisfied)

The project started as a course assignment. These requirements are still graded:

- **Part A (60%): `fs_tools.py`**, with exactly these signatures:
  - `read_file(filepath) -> dict`: reads PDF, TXT and DOCX; returns content and metadata; handles errors gracefully.
  - `list_files(directory, extension=None) -> list`: returns name, size and modified date; filters by extension.
  - `write_file(filepath, content) -> dict`: creates folders as needed; returns success or failure.
  - `search_in_file(filepath, keyword) -> dict`: case-insensitive; returns matches with surrounding context.
- **Part B (40%): `llm_file_assistant.py`.** The LLM calls the tools based on user queries, e.g.
  "Read all resumes in the resumes folder", "Find resumes mentioning Python experience", "Create
  a summary file for resume_john_doe.pdf".
- **Deliverables:** documented source, `requirements.txt`, 5–10 dummy resumes, `README.md`, and a
  2–3 minute demo video showing tool calling. The video is recorded by the user.

Keep the 3 TXT samples: they cover the TXT format and keep the sample count at 7 (the minimum is 5).

## Files

| File | Role |
| --- | --- |
| `assistant_app.py` | Streamlit entry point. `st.navigation(position="top")` with function pages: Overview, Jobs, Candidates, Assistant, Library, Settings. Also the welcome dialog. |
| `screener.py` | `parse_job_description`, `screen_resumes` (ThreadPoolExecutor, 4 workers, cache by content hash), `finalize` (ranking rules), `build_report`, `results_to_csv`, `SAMPLE_JD`. |
| `store.py` | Saves jobs, results and stages atomically to `data/store.json`. Each save also writes `reports/pipeline_snapshot.md` so the chat assistant can read the pipeline. |
| `ui.py` | All CSS plus HTML components (KPI cards, pipeline bars, match rows, chips). |
| `fs_tools.py` | Part A tools, sandboxed to the current directory (or `FS_TOOLS_ROOT`). `TOOLS` dict = name → function. |
| `llm_file_assistant.py` | Part B: `TOOL_SCHEMAS`, `run_tool`, `FileAssistant.ask(msg, on_event)` tool loop (max 15 rounds), CLI chat. |
| `chat_loa.py` | The user's original RAG app (FAISS + sentence-transformers). Kept at the user's request; not part of the deployed app. |
| `resumes/` | 7 fictional sample resumes (2 PDF, 2 DOCX, 3 TXT). |
| `.streamlit/config.toml` | Theme (primary `#2563EB`, background `#F4F6FB`) and 5 MB upload limit. |
| `assets/logo.svg` | ShortlistAI logo, used with `st.logo`. |
| `.devcontainer/` | Added by the user for Codespaces; runs `streamlit run assistant_app.py`. |
| `requirements.txt` | Slim, for deployment: cohere, pypdf, python-docx, streamlit. |
| `requirements-rag.txt` | Heavy dependencies for `chat_loa.py` only (torch, faiss, numpy<2 …). |

Git-ignored runtime folders: `data/`, `reports/`, `jobs/` (uploaded JDs), `summaries/`, `.venv`.

## Key design decisions

- **Cohere, not OpenAI or Anthropic.** The user's existing code used Cohere. Model default:
  `command-a-03-2025`. Tool calling uses the Cohere v2 `tools=` format; screening uses
  `response_format={"type": "json_object", "json_schema": ...}`.
- **Ranking lives in code.** The LLM returns sub-scores and evidence only.
  `overall = 0.5*skills + 0.3*experience + 0.2*education`. Missing 2+ must-haves caps the score
  at 64 ("Maybe"). Thresholds: Strong yes ≥80, Yes ≥65, Maybe ≥50, otherwise No.
- **Pipeline stages:** New, Shortlisted, Interview, Offer, Hired, plus Rejected. The default is
  Shortlisted when the recommendation is Strong yes or Yes, otherwise New. Conversion rate =
  share of candidates who reached the next stage.
- **Fairness and safety:** the prompts tell the model to ignore protected attributes and to treat
  resume text as untrusted (prompt injection). UI copy says people make the final decision.
- **Dashboard numbers come only from real data.** Never add fabricated trends or deltas.
- **Branding:** the UI took inspiration from a third-party dashboard screenshot (the "TIQ"
  product). Use our own name and logo only; never copy theirs.

## Security rules followed (keep them)

- **API key is bring-your-own.** It lives only in `st.session_state`. It is never written to
  disk or logged, and errors are generic. It's validated with `ClientV2(...).models.list(page_size=1)`.
- **No secrets in the repo.** An old hardcoded Cohere key was removed from `chat_loa.py` before
  the first commit. The user was told to rotate it.
- **Escaping:** all LLM, file or user text placed in `unsafe_allow_html` markup goes through
  `html.escape` (`ui.e`).
- **File access:** tools resolve paths inside the sandbox root and refuse `../`, absolute paths
  outside the root, and writes over 1 MB. Upload names are sanitised.
- **Shared data on the hosted app:** everyone on the deployed app shares one filesystem (stores,
  uploads, reports). The user knows this.

## Gotchas (learned the hard way)

- **Intel Mac (x86_64):** PyTorch stops at 2.2.2, which forces `numpy<2`, `pyarrow<20` (19.0.1),
  `transformers<4.47` and `sentence-transformers<4`. These matter only for `chat_loa.py`.
- **Use the project `.venv`.** The user's global pyenv Python 3.13 was deliberately cleaned to
  just `pip`. Never `pip install` globally.
- **Streamlit Cloud's Python has no wheels for torch 2.2.2 or numpy 1.26**, hence the split
  requirements files. Netlify can't host Streamlit.
- **`check_api_key()` is deprecated in cohere 5+ and always raises.** Don't use it.
- **`st.dialog` is a fragment.** Clicking a button inside it reruns only the dialog, so call
  `st.rerun()` from inside the dialog to close it.
- **Streamlit drops widget state on pages where the widget isn't drawn.** The top of
  `assistant_app.py` re-assigns `jd_text` and `req_*` each run to keep them. Do the same for any
  new form field that must survive page switches.
- **Model choice is stored in `model_name`, not in the widget key**, for the same reason
  (`model_widget` is the widget key).
- **A running server caches imported modules.** After editing `ui.py` or `store.py`, restart
  `streamlit run` to see the change.
- `use_container_width` is deprecated. Use `width="stretch"`.

## How to run and test

```bash
.venv/bin/python -m streamlit run assistant_app.py     # app
.venv/bin/python llm_file_assistant.py                 # CLI chat (prompts for key)
```

Testing without a real key:
- Monkeypatch `cohere.ClientV2` and `llm_file_assistant.ClientV2` with a fake client whose
  `chat(**kw)` returns `SimpleNamespace(message=...)` and whose `models.list` is a no-op.
- Drive pages with `streamlit.testing.v1.AppTest` through a small harness that replaces
  `st.navigation` and runs the page named by an env var. AppTest can't switch function pages
  natively.
- AppTest runs full reruns, so it misses dialog-fragment bugs. Check those in real Chrome:
  headless Chrome with `--remote-debugging-port`, driven by the `websockets` package
  (installed in the venv).
- Delete `data/`, `reports/` and `jobs/` after tests. They hold seeded demo data, not user data.

## Working preferences (from the user)

- Keep replies short. The user is learning, so explain causes in one or two sentences.
- Commit and push only when asked. Commits end with the `Co-Authored-By` attribution line.
- The user's own resume must never be committed. `Rhea_resume.pdf` and `Vector_Store/` were
  pushed deliberately at the user's choice.
- Marketing copy (e.g. the LinkedIn post) presents ShortlistAI as a new app, not a rebuild, and
  doesn't claim RAG.
