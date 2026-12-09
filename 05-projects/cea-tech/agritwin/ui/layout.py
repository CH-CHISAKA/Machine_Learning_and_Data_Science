"""Page frame, theme and shared components: a clean, minimal, sans-serif layout."""

from __future__ import annotations

import math
from contextlib import contextmanager

from nicegui import ui

from ..colors import COUNTRY_COLORS, CROP_COLORS, MODE_COLORS, PALETTE  # noqa: F401 - re-exported
from ..provenance import DESCRIPTIONS, LABELS, Kind

APP_NAME = "AgriTwin East Africa"
NAV = [("/", "Overview"), ("/crops", "Crops"), ("/climate", "Climate & water"), ("/models", "Forecasts"),
       ("/twin", "Season twin")]

SDG = {2: ("Zero hunger", "#DDA63A"), 12: ("Responsible consumption and production", "#BF8B2E"),
       13: ("Climate action", "#3F7E44")}
KIND_COLOR = {Kind.DATA: "#2f6f4f", Kind.REFERENCE: "#3f6e99", Kind.ASSUMPTION: "#8a6d1f", Kind.COMPUTED: "#4a5a52",
              Kind.PREDICTED: "#6b4fa8", Kind.SIMULATED: "#a0601a"}

CSS = r"""
:root{--bg:#f7f6f3;--surface:#ffffff;--ink:#1b1f1d;--ink-2:#3f4743;--muted:#6f7772;--line:#e6e3dc;--accent:#1f5f3f}
body{background:var(--bg);color:var(--ink);font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
-webkit-font-smoothing:antialiased}
.q-page-container,.nicegui-content{background:var(--bg)}
.topbar{background:var(--surface)!important;color:var(--ink);border-bottom:1px solid var(--line)}
.brand{font-weight:700;font-size:1.02rem;letter-spacing:-.01em;color:var(--ink);text-decoration:none!important}
.nav{display:flex;gap:.2rem;overflow-x:auto;scrollbar-width:none}
.nav a{color:var(--muted);text-decoration:none;font-size:.88rem;padding:.4rem .7rem;border-radius:8px;white-space:nowrap}
.nav a:hover{color:var(--ink);background:var(--bg)}
.nav a.active{color:var(--ink);font-weight:600;background:var(--bg)}
.page{width:100%;max-width:1180px;margin:0 auto;padding:2rem 1.25rem 4rem}
.title{font-size:1.75rem;font-weight:700;letter-spacing:-.02em;line-height:1.2;margin:0}
.lede{color:var(--ink-2);font-size:1rem;line-height:1.55;max-width:52rem;margin-top:.5rem}
.card{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:1.1rem 1.2rem}
.card-title{font-weight:600;font-size:.98rem}
.card-sub{color:var(--muted);font-size:.83rem;margin-top:.15rem;line-height:1.4}
.label{color:var(--muted);font-size:.75rem;text-transform:uppercase;letter-spacing:.06em;font-weight:600}
.big{font-size:1.65rem;font-weight:700;letter-spacing:-.02em;line-height:1.15}
.small{font-size:.84rem;color:var(--ink-2);line-height:1.45}
.muted{color:var(--muted)}
.chip{display:inline-flex;align-items:center;border-radius:999px;padding:.1rem .55rem;font-size:.7rem;font-weight:600;
border:1px solid currentColor;white-space:nowrap}
.sdg{display:inline-flex;align-items:center;gap:.35rem;border-radius:6px;padding:.15rem .5rem;font-size:.72rem;
font-weight:700;color:#fff;letter-spacing:.02em}
.g2{display:grid;gap:1rem;grid-template-columns:repeat(auto-fit,minmax(min(100%,440px),1fr))}
.g3{display:grid;gap:1rem;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr))}
.g4{display:grid;gap:1rem;grid-template-columns:repeat(auto-fit,minmax(min(100%,210px),1fr))}
.tbl{width:100%;border-collapse:collapse;font-size:.85rem}
.tbl th{text-align:left;color:var(--muted);font-weight:600;font-size:.74rem;text-transform:uppercase;letter-spacing:.04em;
border-bottom:1px solid var(--line);padding:.45rem .5rem;white-space:nowrap}
.tbl td{border-bottom:1px solid var(--line);padding:.45rem .5rem;vertical-align:top}
.tbl td:first-child{white-space:nowrap}
.tbl .num{text-align:right;font-variant-numeric:tabular-nums}
.tbl tr.hl td{background:#f2f7f3;font-weight:600}
.insight{border-left:3px solid var(--accent);padding:.15rem 0 .15rem .8rem;font-size:.92rem;line-height:1.5;color:var(--ink-2)}
.step{display:flex;flex-direction:column;gap:.25rem;padding:.9rem 1rem;border:1px solid var(--line);border-radius:12px;
background:var(--surface);text-decoration:none!important;color:var(--ink)}
.step:hover{border-color:#c9c4b8}
.step .n{font-size:.72rem;font-weight:700;color:var(--accent);letter-spacing:.06em}
.dot{width:.65rem;height:.65rem;border-radius:50%;display:inline-block;flex:none}
.q-field__label{color:var(--muted)}
.hero-num{font-size:3rem;font-weight:700;letter-spacing:-.03em;line-height:1}
.hero-cap{font-size:.95rem;color:var(--ink-2);line-height:1.4;margin-top:.45rem}
.hint{display:flex;gap:.4rem;align-items:flex-start;font-size:.82rem;color:var(--muted);line-height:1.4}
.hint .i{flex:none;width:1.05rem;height:1.05rem;border-radius:50%;border:1px solid currentColor;font-size:.68rem;
font-weight:700;display:inline-flex;align-items:center;justify-content:center;margin-top:.05rem}
.why{background:#f3f6f4;border-radius:10px;padding:.7rem .85rem;font-size:.86rem;color:var(--ink-2);line-height:1.45}
.why b{color:var(--ink)}
.answer{background:var(--surface);border:1px solid var(--line);border-left:4px solid var(--accent);border-radius:12px;
padding:1rem 1.2rem}
.tile{display:block;padding:.9rem 1rem;border:1px solid var(--line);border-radius:12px;background:var(--surface);
color:var(--ink)!important;text-decoration:none!important;font-weight:600}
.tile:hover{border-color:#c9c4b8}
.tile span{display:block;font-weight:400;font-size:.82rem;color:var(--muted);margin-top:.15rem}
.option .big{font-size:2rem}
.q-slider__pin-value-marker-text,.q-slider__text{font-size:.75rem}
@media (max-width:700px){.page{padding:1.2rem 1rem 3rem}.title{font-size:1.4rem}.big{font-size:1.35rem}}
"""

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com"'
         ' crossorigin><link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap"'
         ' rel="stylesheet">')


def num(x, digits: int = 0, unit: str = "") -> str:
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "–"
    s = f"{x:,.{digits}f}"
    return f"{s} {unit}" if unit else s


def pct(x, digits: int = 0, signed: bool = False) -> str:
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "–"
    return f"{x:+.{digits}f} %" if signed else f"{x:.{digits}f} %"


def chip(kind: Kind) -> ui.html:
    el = ui.html(f'<span class="chip" style="color:{KIND_COLOR[kind]}">{LABELS[kind]}</span>')
    el.tooltip(DESCRIPTIONS[kind])
    return el


def sdg_tag(goal: int) -> str:
    name, colour = SDG[goal]
    return f'<span class="sdg" style="background:{colour}">SDG {goal}</span>'


def dot(colour: str) -> str:
    return f'<span class="dot" style="background:{colour}"></span>'


@contextmanager
def card(title: str = "", sub: str = "", kind: Kind | None = None, classes: str = ""):
    with ui.element("div").classes(f"card w-full min-w-0 {classes}") as c:
        if title or kind:
            with ui.row().classes("w-full items-start justify-between no-wrap gap-2"):
                with ui.column().classes("gap-0"):
                    if title:
                        ui.label(title).classes("card-title")
                    if sub:
                        ui.label(sub).classes("card-sub")
                if kind:
                    chip(kind)
        yield c


def stat(label: str, value: str, sub: str = "", kind: Kind | None = None) -> None:
    with card(kind=None):
        with ui.row().classes("w-full items-center justify-between no-wrap"):
            ui.label(label).classes("label")
            if kind:
                chip(kind)
        ui.label(value).classes("big")
        if sub:
            ui.label(sub).classes("small")


def table(rows: list[dict], columns: list[tuple[str, str]], numeric: set[str] | None = None,
          highlight: str | None = None, key: str | None = None) -> ui.html:
    numeric = numeric or set()
    head = "".join(f'<th class="{"num" if k in numeric else ""}">{lab}</th>' for k, lab in columns)
    body = ""
    for r in rows:
        cls = ' class="hl"' if highlight is not None and key and r.get(key) == highlight else ""
        body += f"<tr{cls}>" + "".join(f'<td class="{"num" if k in numeric else ""}">{r.get(k, "")}</td>'
                                       for k, _ in columns) + "</tr>"
    return ui.html(f'<div style="overflow-x:auto"><table class="tbl"><thead><tr>{head}</tr></thead>'
                   f'<tbody>{body}</tbody></table></div>').classes("w-full")


def chart(options: dict, height: str = "320px") -> ui.echart:
    return ui.echart(options).classes("w-full").style(f"height:{height}")


def insight(html: str) -> None:
    ui.html(f'<div class="insight">{html}</div>').classes("w-full")


@contextmanager
def frame(route: str, title: str, lede: str = ""):
    ui.add_head_html(FONTS)
    ui.colors(primary="#1f5f3f")
    with ui.header(elevated=False).classes("topbar items-center gap-4 px-5 py-2 no-wrap"):
        ui.html(f'<a class="brand" href="/">{APP_NAME}</a>')
        links = "".join(f'<a class="{"active" if p == route else ""}" href="{p}">{lab}</a>' for p, lab in NAV)
        ui.html(f'<nav class="nav">{links}</nav>').classes("min-w-0")
    with ui.column().classes("page gap-5"):
        with ui.column().classes("gap-0"):
            ui.html(f'<h1 class="title">{title}</h1>')
            if lede:
                ui.html(f'<div class="lede">{lede}</div>')
        yield
