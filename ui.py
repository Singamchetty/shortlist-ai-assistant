"""Styles and small HTML components for the Streamlit app.

All text that can come from users, files or the LLM is passed through
``html.escape`` before it is placed in HTML.
"""

from __future__ import annotations

import html

import streamlit as st

PRIMARY = "#2563EB"
GREEN, SKY, AMBER, RED, SLATE = "#16A34A", "#38BDF8", "#F59E0B", "#EF4444", "#94A3B8"
STAGE_COLORS = {"New": SLATE, "Shortlisted": PRIMARY, "Interview": SKY,
                "Offer": AMBER, "Hired": GREEN, "Rejected": RED}
REC_CLASS = {"Strong yes": "rec-sy", "Yes": "rec-y", "Maybe": "rec-m", "No": "rec-n"}

_ICONS = {
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>'
             '<path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "briefcase": '<rect x="2" y="7" width="20" height="14" rx="2"/>'
                 '<path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/>',
    "target": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/>'
              '<circle cx="12" cy="12" r="2"/>',
    "star": '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 '
            '5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>',
    "pipeline": '<path d="M3 3v18h18"/><path d="m19 9-5 5-4-4-3 3"/>',
    "sparkles": '<path d="m12 3-1.9 5.8a2 2 0 0 1-1.3 1.3L3 12l5.8 1.9a2 2 0 0 1 1.3 1.3L12 21'
                'l1.9-5.8a2 2 0 0 1 1.3-1.3L21 12l-5.8-1.9a2 2 0 0 1-1.3-1.3Z"/>',
    "alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 '
             '1.73-3Z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
}


def icon(name: str, size: int = 20, color: str = "currentColor") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
            f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round">{_ICONS[name]}</svg>')


def e(text) -> str:
    return html.escape(str(text))


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stMarkdown, button, input, textarea, select {
  font-family: 'Inter', system-ui, -apple-system, sans-serif !important;
}
.block-container {padding-top: 5rem; padding-bottom: 3rem; max-width: 1280px;}
[data-testid="InputInstructions"] {display: none;}
h1, h2, h3 {letter-spacing: -0.02em;}

/* Cards: any container created with key="card_*" */
[class*="st-key-card"] {
  background: #FFFFFF; border: 1px solid #E6EAF2; border-radius: 18px;
  padding: 1.15rem 1.25rem; box-shadow: 0 1px 2px rgba(16,24,40,.04);
}

/* Page header */
.eyebrow {color: #64748B; font-size: .9rem; margin-bottom: .1rem;}
.page-title {font-size: 2rem; font-weight: 800; color: #0F172A; margin: 0 0 .2rem;
             letter-spacing: -0.03em;}
.page-sub {color: #64748B; font-size: .95rem;}
.status {display: inline-flex; align-items: center; gap: .4rem; font-size: .8rem;
         font-weight: 600; padding: .3rem .7rem; border-radius: 999px;}
.status .dot {width: .5rem; height: .5rem; border-radius: 999px; display: inline-block;}
.status.on {background: #DCFCE7; color: #166534;} .status.on .dot {background: #16A34A;}
.status.off {background: #FEF3C7; color: #92400E;} .status.off .dot {background: #F59E0B;}

/* KPI cards */
.kpi {background: #fff; border: 1px solid #E6EAF2; border-radius: 18px; padding: 1.1rem 1.2rem;
      height: 100%; box-shadow: 0 1px 2px rgba(16,24,40,.04);}
.kpi-top {display: flex; justify-content: space-between; align-items: flex-start;}
.kpi-icon {width: 2.6rem; height: 2.6rem; border-radius: 12px; background: #EFF4FF;
           color: #2563EB; display: grid; place-items: center;}
.pill {font-size: .72rem; font-weight: 600; padding: .2rem .55rem; border-radius: 999px;
       white-space: nowrap;}
.pill.good {background: #DCFCE7; color: #166534;} .pill.bad {background: #FEE2E2; color: #991B1B;}
.pill.neutral {background: #F1F5F9; color: #475569;}
.kpi-bottom {display: flex; justify-content: space-between; align-items: flex-end;
             margin-top: .9rem; gap: .5rem;}
.kpi-value {font-size: 1.9rem; font-weight: 800; color: #0F172A; line-height: 1.1;}
.kpi-label {font-weight: 600; color: #0F172A; font-size: .92rem; margin-top: .15rem;}
.kpi-sub {color: #94A3B8; font-size: .8rem;}
.spark {display: flex; align-items: flex-end; gap: 3px; height: 44px;}
.spark span {width: 6px; border-radius: 3px; background: #BFD3FE;}
.spark span:last-child {background: #2563EB;}

/* Section headings inside cards */
.sec {display: flex; align-items: center; gap: .7rem; margin-bottom: .9rem;}
.sec-icon {width: 2.3rem; height: 2.3rem; border-radius: 10px; background: #EFF4FF;
           color: #2563EB; display: grid; place-items: center; flex-shrink: 0;}
.sec-title {font-weight: 700; color: #0F172A; font-size: 1.02rem;}
.sec-sub {color: #64748B; font-size: .82rem;}
.sec-right {margin-left: auto; text-align: right;}
.big-pct {font-size: 1.7rem; font-weight: 800; color: #2563EB; line-height: 1;}

/* Pipeline */
.stack {display: flex; height: 10px; border-radius: 999px; overflow: hidden;
        background: #F1F5F9; margin: .2rem 0 1rem;}
.tiles {display: grid; grid-template-columns: repeat(3, 1fr); gap: .5rem;}
.tile {background: #F8FAFC; border-radius: 12px; padding: .65rem .5rem; text-align: center;}
.tile .t-label {font-size: .78rem; color: #475569; display: flex; align-items: center;
                justify-content: center; gap: .35rem;}
.tile .t-val {font-size: 1.35rem; font-weight: 800; color: #0F172A;}
.dot {width: .55rem; height: .55rem; border-radius: 999px; display: inline-block;}
.cap {font-size: .72rem; font-weight: 700; color: #64748B; letter-spacing: .08em;
      text-transform: uppercase; margin: 1.1rem 0 .4rem;}
.flow {display: flex; align-items: center; gap: .6rem; background: #F8FAFC; border-radius: 10px;
       padding: .55rem .75rem; margin-bottom: .4rem; font-size: .86rem;}
.flow .to {color: #64748B;}
.flow .bar {margin-left: auto; width: 90px; height: 7px; border-radius: 999px;
            background: #E2E8F0; overflow: hidden;}
.flow .bar i {display: block; height: 100%; border-radius: 999px;}
.flow .pct {font-weight: 700; width: 3rem; text-align: right;}

/* Match quality rows */
.mrow {display: grid; grid-template-columns: minmax(0, 1.7fr) 1.6fr 3rem; align-items: center;
       gap: .8rem; margin: .55rem 0;}
.mrow .name {font-size: .88rem; color: #0F172A; white-space: nowrap; overflow: hidden;
             text-overflow: ellipsis;}
.mrow .track {height: 9px; border-radius: 999px; background: #F1F5F9; overflow: hidden;}
.mrow .track i {display: block; height: 100%; border-radius: 999px;
  background-image: repeating-linear-gradient(-45deg, rgba(255,255,255,.25) 0 6px,
                                                transparent 6px 12px);}
.mrow .val {font-weight: 700; font-size: .88rem; text-align: right;}
.warnbox {background: #FFFBEB; border: 1px solid #FDE68A; border-radius: 14px;
          padding: .8rem .9rem; margin-top: 1rem;}
.warnbox .wt {display: flex; align-items: center; gap: .45rem; color: #B45309;
              font-weight: 700; font-size: .88rem; margin-bottom: .5rem;}
.wchip {display: inline-block; background: #FEF3C7; color: #92400E; font-weight: 600;
        font-size: .76rem; padding: .25rem .6rem; border-radius: 999px; margin: .15rem .2rem 0 0;}

/* AI assistant card */
.st-key-ai_card {
  background: linear-gradient(160deg, #2F6BFF 0%, #1D4ED8 100%); border-radius: 18px;
  padding: 1.15rem 1.25rem; color: #fff; box-shadow: 0 12px 30px -14px rgba(37,99,235,.7);
}
.st-key-ai_card p, .st-key-ai_card span, .st-key-ai_card div {color: #fff;}
.ai-head {display: flex; align-items: center; gap: .7rem;}
.ai-icon {width: 2.6rem; height: 2.6rem; border-radius: 12px; background: rgba(255,255,255,.18);
          display: grid; place-items: center;}
.ai-title {font-weight: 700; font-size: 1.05rem;}
.ai-sub {opacity: .75; font-size: .82rem;}
.ai-online {margin-left: auto; font-size: .74rem; font-weight: 600; padding: .25rem .6rem;
            border-radius: 999px; background: rgba(255,255,255,.16); white-space: nowrap;
            align-self: flex-start;}
.ai-cap {font-size: .7rem; font-weight: 700; letter-spacing: .1em; opacity: .7;
         margin: 1rem 0 .3rem;}
.st-key-ai_card button {
  background: rgba(255,255,255,.1) !important; border: 1px solid rgba(255,255,255,.22) !important;
  color: #fff !important; border-radius: 12px !important; justify-content: flex-start !important;
  padding: .7rem .9rem !important; text-align: left;
}
.st-key-ai_card button:hover {background: rgba(255,255,255,.2) !important;}
.st-key-ai_card button p {color: #fff !important; font-size: .88rem; text-align: left;}
.st-key-ai_card button > div {justify-content: flex-start !important; width: 100%;}
.st-key-ai_card button [data-testid="stMarkdownContainer"] {width: 100%;}
.st-key-ai_card [data-testid="stChatInput"] {background: #fff; border-radius: 14px;}
.st-key-ai_card [data-testid="stChatInput"] textarea {color: #0F172A !important;}

/* Badges & chips */
.rec {display: inline-block; padding: .18rem .62rem; border-radius: 999px; font-size: .76rem;
      font-weight: 600; white-space: nowrap;}
.rec-sy {background: #DCFCE7; color: #166534;} .rec-y {background: #DBEAFE; color: #1E40AF;}
.rec-m {background: #FEF3C7; color: #92400E;} .rec-n {background: #FEE2E2; color: #991B1B;}
.chip {display: inline-block; padding: .14rem .55rem; margin: .12rem .2rem .12rem 0;
       border-radius: 8px; font-size: .78rem; border: 1px solid #E2E8F0;}
.chip-ok {background: #F0FDF4; border-color: #BBF7D0; color: #166534;}
.chip-miss {background: #FEF2F2; border-color: #FECACA; color: #991B1B;}
.chip-nice {background: #EEF2FF; border-color: #C7D2FE; color: #3730A3;}
.tally {display: flex; gap: .5rem; flex-wrap: wrap; margin: .2rem 0 .8rem;}

/* Job cards */
.job-title {font-weight: 700; font-size: 1.05rem; color: #0F172A;}
.job-meta {color: #64748B; font-size: .82rem; margin: .15rem 0 .7rem;}
.job-stats {display: flex; gap: 1.2rem;}
.job-stats b {display: block; font-size: 1.2rem; color: #0F172A;}
.job-stats span {color: #64748B; font-size: .76rem;}

/* Steps */
.step {display: flex; align-items: center; gap: .65rem; margin: .4rem 0 .6rem;}
.step .num {background: #2563EB; color: #fff; border-radius: 999px; width: 1.7rem;
            height: 1.7rem; display: grid; place-items: center; font-weight: 700;
            font-size: .82rem; flex-shrink: 0;}
.step .title {font-weight: 700; font-size: 1.05rem; color: #0F172A;}
.step .hint {color: #64748B; font-size: .84rem;}

/* Library rows */
.file-row {display: flex; justify-content: space-between; align-items: center; gap: .6rem;
           padding: .5rem .7rem; border-radius: 10px; background: #F8FAFC;
           margin-bottom: .35rem; font-size: .88rem;}
.file-row .fname {min-width: 0; overflow-wrap: anywhere; line-height: 1.3;}
.file-row .meta {color: #64748B; font-size: .75rem; flex-shrink: 0; white-space: nowrap;}

/* Chat */
div[data-testid="stChatMessage"] {background: #fff; border: 1px solid #E6EAF2;
                                  border-radius: 16px; padding: .8rem 1rem;}
.tool-name {font-family: ui-monospace, Menlo, monospace; font-weight: 600; color: #2563EB;}
.empty {text-align: center; padding: 2.5rem 1rem; color: #64748B;}
.empty .big {font-size: 1.25rem; font-weight: 700; color: #0F172A; margin: .6rem 0 .3rem;}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def page_header(eyebrow: str, title: str, sub: str = "") -> None:
    st.markdown(
        f'<div class="eyebrow">{e(eyebrow)}</div><div class="page-title">{e(title)}</div>'
        + (f'<div class="page-sub">{e(sub)}</div>' if sub else ""),
        unsafe_allow_html=True,
    )


def status_chip(connected: bool) -> str:
    return ('<span class="status on"><span class="dot"></span>AI connected</span>' if connected
            else '<span class="status off"><span class="dot"></span>AI not connected</span>')


def spark(values: list[float]) -> str:
    values = values[-9:] or [0]
    top = max(values) or 1
    bars = "".join(f'<span style="height:{max(8, int(44 * v / top))}px"></span>' for v in values)
    return f'<div class="spark">{bars}</div>'


def kpi(icon_name: str, value, label: str, sub: str, pill: str = "", pill_kind: str = "neutral",
        bars: list[float] | None = None) -> str:
    return (
        '<div class="kpi"><div class="kpi-top">'
        f'<div class="kpi-icon">{icon(icon_name)}</div>'
        + (f'<span class="pill {pill_kind}">{e(pill)}</span>' if pill else "")
        + '</div><div class="kpi-bottom"><div>'
        f'<div class="kpi-value">{e(value)}</div><div class="kpi-label">{e(label)}</div>'
        f'<div class="kpi-sub">{e(sub)}</div></div>{spark(bars or [])}</div></div>'
    )


def section(icon_name: str, title: str, sub: str = "", right: str = "") -> str:
    return (f'<div class="sec"><div class="sec-icon">{icon(icon_name, 18)}</div><div>'
            f'<div class="sec-title">{e(title)}</div><div class="sec-sub">{e(sub)}</div></div>'
            + (f'<div class="sec-right">{right}</div>' if right else "") + "</div>")


def score_color(pct: float) -> str:
    return GREEN if pct >= 70 else (AMBER if pct >= 50 else RED)


def stacked_bar(parts: list[tuple[str, int]]) -> str:
    total = sum(n for _, n in parts) or 1
    segs = "".join(f'<span style="width:{100 * n / total:.2f}%;background:{STAGE_COLORS[s]}">'
                   "</span>" for s, n in parts if n)
    return f'<div class="stack">{segs}</div>'


def tiles(parts: list[tuple[str, int]]) -> str:
    cells = "".join(
        f'<div class="tile"><div class="t-label"><span class="dot" '
        f'style="background:{STAGE_COLORS[s]}"></span>{e(s)}</div>'
        f'<div class="t-val">{n}</div></div>' for s, n in parts)
    return f'<div class="tiles">{cells}</div>'


def flow(src: str, dst: str, pct: float | None) -> str:
    shown = "—" if pct is None else f"{pct:.0f}%"
    color = score_color(pct or 0)
    return (f'<div class="flow"><span>{e(src)}</span><span class="to">→ {e(dst)}</span>'
            f'<span class="bar"><i style="width:{pct or 0:.0f}%;background:{color}"></i></span>'
            f'<span class="pct">{shown}</span></div>')


def match_row(name: str, pct: float) -> str:
    c = score_color(pct)
    return (f'<div class="mrow"><span class="name" title="{e(name)}">{e(name)}</span>'
            f'<span class="track"><i style="width:{pct:.0f}%;background-color:{c}"></i></span>'
            f'<span class="val" style="color:{c}">{pct:.0f}%</span></div>')


def chips(items, cls: str) -> str:
    return "".join(f'<span class="chip {cls}">{e(i)}</span>' for i in items)


def rec_badge(rec: str) -> str:
    return f'<span class="rec {REC_CLASS.get(rec, "rec-m")}">{e(rec)}</span>'


def step(num: int, title: str, hint: str) -> None:
    st.markdown(f'<div class="step"><div class="num">{num}</div><div>'
                f'<div class="title">{e(title)}</div><div class="hint">{e(hint)}</div></div></div>',
                unsafe_allow_html=True)


def empty_state(title: str, text: str) -> None:
    st.markdown(f'<div class="empty">{icon("sparkles", 34, PRIMARY)}<div class="big">{e(title)}'
                f'</div><div>{e(text)}</div></div>', unsafe_allow_html=True)
