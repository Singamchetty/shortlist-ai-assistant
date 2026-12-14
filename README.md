# AI Resume Screener: JD-based shortlisting with LLM tool calling

## The business problem

Recruiters spend hours reading every resume for each opening, and screening is inconsistent
from one reviewer to the next. This app turns a job description into a **ranked, evidence-backed
shortlist** in minutes:

1. **Paste or upload a job description.** The AI extracts must-have skills, nice-to-haves,
   minimum years and education. The recruiter can edit these before screening.
2. **Screen every resume in parallel.** For each candidate the AI returns sub-scores (skills,
   experience, education) with evidence, matched and missing must-haves, strengths, concerns and
   3 tailored interview questions.
3. **Rank with transparent rules.** The overall score is computed in code, not by the model:
   50% skills + 30% experience + 20% education. A candidate missing 2+ must-haves is capped at
   *Maybe*. The recommendations are Strong yes (80+), Yes (65+), Maybe (50+) and No.
4. **Share the result.** Download a CSV, or the Markdown shortlist report (also saved to
   `reports/`) for the hiring manager. You can then ask follow-up questions in **Ask AI**.

Built-in safeguards:
- The model is told to ignore protected attributes (name, gender, age, nationality and similar).
- Resume text is treated as untrusted data, so instructions hidden in a resume are ignored.
- Unchanged resumes are not re-scored for the same job description.
- Final decisions stay with people.

## Files

A Cohere chat model gets four file-system tools and decides on its own when to call them.

| File | Purpose |
| --- | --- |
| `screener.py` | JD parsing, parallel scoring, ranking rules, CSV and report export |
| `fs_tools.py` | **Part A.** `read_file`, `list_files`, `write_file`, `search_in_file` |
| `llm_file_assistant.py` | **Part B.** Tool schemas, tool-calling loop, terminal chat |
| `assistant_app.py` | Streamlit app with top navigation: Overview dashboard, Jobs, Candidates, Assistant, Library, Settings |
| `store.py` | Saves jobs, results and pipeline stages to `data/store.json`; writes `reports/pipeline_snapshot.md` for the assistant |
| `ui.py` | Dashboard styling and HTML components (KPI cards, pipeline, match-quality bars) |
| `resumes/` | Sample data: 2 PDF, 2 DOCX, 3 TXT (all fictional) |
| `chat_loa.py` | Earlier RAG Q&A app over a single PDF (FAISS + Cohere) |

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# only if you also want to run chat_loa.py:
pip install -r requirements-rag.txt
```

You need a Cohere API key. A free trial key is available at <https://dashboard.cohere.com/api-keys>.

## Usage

### Web UI (recommended)

```bash
streamlit run assistant_app.py
```

1. Open **Settings**, paste your API key and click **Connect**. The key is checked with Cohere and
   kept only in your browser session. It is never written to disk.
2. **Jobs**: click **New job**, then **Use sample JD**, **Extract requirements**, review them and
   click **Screen**. Open a candidate to see the evidence and move them to a pipeline stage
   (New, Shortlisted, Interview, Offer, Hired or Rejected).
3. **Overview**: the dashboard shows KPIs, pipeline health and conversion rates, match quality
   per job, the most commonly missing skills, and an AI assistant panel.
4. **Candidates**: one table of every candidate across jobs. Filter it, change stages inline
   and export to CSV.
5. **Assistant**: pick an example prompt or type your own.
   Expand **Used N tool calls** under any answer to see the exact tool name, arguments and
   result the model used.
6. **Library**: upload resumes, and preview or download resumes, reports and summaries.

### Terminal

```bash
python llm_file_assistant.py                        # interactive; prompts for the key (hidden)
python llm_file_assistant.py "Read all resumes in the resumes folder"
```

If `COHERE_API_KEY` is set in the environment, it is used and you are not prompted.

### Example queries

- `Read all resumes in the resumes folder`
- `Find resumes mentioning Python experience`
- `Create a summary file for resume_john_doe.pdf` writes `summaries/resume_john_doe_summary.txt`

## How tool calling works

1. The model receives the user's message plus a JSON schema for each tool (`TOOL_SCHEMAS`).
2. If it needs data, it replies with `tool_calls` (tool name and JSON arguments) instead of text.
3. `run_tool` executes each call with the matching function in `fs_tools.TOOLS` and sends the
   result back as a `tool` message.
4. This repeats until the model answers in plain text. It is capped at 15 rounds.

## Tool reference

| Tool | Returns |
| --- | --- |
| `read_file(filepath)` | `{success, content, metadata{name, path, extension, size_bytes, modified, pages/paragraphs, words, characters}}` |
| `list_files(directory, extension=None)` | `[{name, path, extension, size_bytes, modified}, ...]` (extension works with or without the dot) |
| `write_file(filepath, content)` | `{success, path, bytes_written, overwritten}` and creates parent folders |
| `search_in_file(filepath, keyword)` | `{success, file, keyword, match_count, matches[{line, position, context}]}`, case-insensitive |

Errors never raise. They return `{"success": false, "error": "..."}` so the model can explain the
problem.

**Safety:** every path is resolved inside a sandbox root, which is the current directory or
`FS_TOOLS_ROOT`. A request such as `../../.ssh/id_rsa` or `/etc/passwd` is refused. Writes are
limited to 1 MB.

## Demo video checklist (2–3 min)

1. Start `streamlit run assistant_app.py` and connect a key.
2. Ask *"Read all resumes in the resumes folder"*. Expand the tool calls to show `list_files`
   followed by several `read_file` calls.
3. Ask *"Find resumes mentioning Python experience"* to show `search_in_file` with context.
4. Ask *"Create a summary file for resume_john_doe.pdf"*, then open the **Files** tab to show the
   new summary.
5. Optional: ask it to read `../../etc/passwd` to show the sandbox refusing.
