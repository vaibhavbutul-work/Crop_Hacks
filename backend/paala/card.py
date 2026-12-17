"""Picture card: tonight's advice for a farmer who may not read.

One image, understood without reading:
  * a traffic light (red / yellow / green) for the risk,
  * a drawing for each job (water the field, make smoke, cover plants, wake up),
  * a clock face showing the time of each job, with a sun or moon for day or night.
Short text in the farmer's language sits under the pictures for whoever can read it.

Rendered as SVG with the standard library only, so the Lambda can store it in S3 or send it by
SMS / WhatsApp link later, and the app can show, download or share it.
"""
from __future__ import annotations

import math
from datetime import datetime
from xml.sax.saxutils import escape

from . import messages

W = 600  # height depends on the number of rows
INK, MUTED, PAPER, LINE = "#1F2621", "#6A6F68", "#F4F1EA", "#E2DCCF"
RISK = {
    "red": ("#A3311F", "#F6E7E3"),
    "yellow": ("#94650A", "#F7EEDA"),
    "green": ("#2F6B40", "#E6F0E7"),
    "none_region": ("#2F6B40", "#E6F0E7"),
}
FONT = "'Noto Sans','Noto Sans Devanagari','Nirmala UI','Mangal',system-ui,sans-serif"


def _t(x, y, text, size=20, weight=400, fill=INK, anchor="start", rtl=False):
    direction = ' direction="rtl"' if rtl else ""
    return (f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}"{direction}>{escape(text)}</text>')


def _wrap(text: str, max_chars: int, max_lines: int = 3) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > max_chars and cur:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(".।") + "…"
    return lines


# ------------------------------------------------------------------ drawings (100 x 100 boxes)

def _traffic_light(x, y, risk):
    lit = {"red": 0, "yellow": 1, "green": 2, "none_region": 2}[risk]
    colors = ["#D2412B", "#E9A419", "#3D9150"]
    out = [f'<rect x="{x}" y="{y}" width="96" height="244" rx="26" fill="#22302A"/>']
    for i, c in enumerate(colors):
        cy = y + 44 + i * 78
        if i == lit:
            out.append(f'<circle cx="{x + 48}" cy="{cy}" r="36" fill="{c}" opacity="0.35"/>')
            out.append(f'<circle cx="{x + 48}" cy="{cy}" r="29" fill="{c}"/>')
        else:
            out.append(f'<circle cx="{x + 48}" cy="{cy}" r="29" fill="{c}" opacity="0.18"/>')
    return "".join(out)


def _icon_water(x, y):
    return (f'<g transform="translate({x},{y})">'
            '<path d="M22 38 L78 38 L70 88 Q50 96 30 88 Z" fill="#5D7E99"/>'
            '<path d="M28 38 Q50 6 72 38" fill="none" stroke="#22302A" stroke-width="5" stroke-linecap="round"/>'
            '<ellipse cx="50" cy="38" rx="28" ry="7" fill="#9DB7CC"/>'
            '<path d="M86 52 q6 9 0 14 q-6 -5 0 -14z M90 72 q5 8 0 12 q-5 -4 0 -12z" fill="#5D7E99"/>'
            '</g>')


def _icon_smoke(x, y):
    return (f'<g transform="translate({x},{y})">'
            '<path d="M30 52 Q24 30 40 34 Q60 4 70 36 Q76 28 78 46 Q70 54 50 54 Z" fill="#9A9C94" opacity="0.65"/>'
            '<path d="M20 40 Q10 22 28 22 Q36 6 52 16" fill="none" stroke="#9A9C94" stroke-width="6" stroke-linecap="round"/>'
            '<path d="M50 94 C26 94 22 70 36 58 C36 70 44 72 46 62 C48 52 56 50 58 42 C70 54 78 66 72 80 C68 90 60 94 50 94 Z" fill="#D2622B"/>'
            '<path d="M50 94 C40 94 38 84 44 78 C46 84 50 84 52 78 C58 82 60 90 50 94 Z" fill="#E9A419"/>'
            '<rect x="22" y="90" width="56" height="7" rx="3" fill="#6B4A2B"/>'
            '</g>')


def _icon_cover(x, y):
    return (f'<g transform="translate({x},{y})">'
            '<path d="M8 50 Q50 8 92 50" fill="none" stroke="#A0661C" stroke-width="9" stroke-linecap="round"/>'
            '<path d="M50 92 L50 60" stroke="#2F6B40" stroke-width="6" stroke-linecap="round"/>'
            '<path d="M50 70 Q30 66 30 52 Q46 52 50 68 Z M50 64 Q70 60 72 46 Q54 46 50 62 Z" fill="#3D9150"/>'
            '<rect x="20" y="90" width="60" height="6" rx="3" fill="#6B4A2B"/>'
            '</g>')


def _icon_alarm(x, y):
    return (f'<g transform="translate({x},{y})">'
            '<circle cx="50" cy="56" r="34" fill="#FFFFFF" stroke="#22302A" stroke-width="7"/>'
            '<path d="M50 56 L50 36 M50 56 L64 64" stroke="#A3311F" stroke-width="6" stroke-linecap="round"/>'
            '<path d="M14 26 a16 16 0 0 1 22 -10 M86 26 a16 16 0 0 0 -22 -10" fill="none" stroke="#22302A" stroke-width="7" stroke-linecap="round"/>'
            '<path d="M28 88 L22 96 M72 88 L78 96" stroke="#22302A" stroke-width="7" stroke-linecap="round"/>'
            '</g>')


def _icon_sleep(x, y):
    return (f'<g transform="translate({x},{y})">'
            '<path d="M60 14 A38 38 0 1 0 88 66 A30 30 0 1 1 60 14 Z" fill="#E9C46A"/>'
            '<circle cx="82" cy="22" r="3" fill="#E9C46A"/><circle cx="20" cy="18" r="2.5" fill="#E9C46A"/>'
            '<path d="M70 82 l12 0 l-12 12 l12 0" fill="none" stroke="#5D7E99" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>'
            '</g>')


def _clock(cx, cy, r, dt: datetime):
    """Analog clock face with the hands at `dt`, plus a sun (day) or moon (night) badge."""
    h, m = dt.hour % 12, dt.minute
    a_h = math.radians((h + m / 60) * 30 - 90)
    a_m = math.radians(m * 6 - 90)
    ticks = "".join(
        f'<line x1="{cx + math.cos(math.radians(i * 30)) * (r - 8):.1f}" y1="{cy + math.sin(math.radians(i * 30)) * (r - 8):.1f}" '
        f'x2="{cx + math.cos(math.radians(i * 30)) * (r - 2):.1f}" y2="{cy + math.sin(math.radians(i * 30)) * (r - 2):.1f}" '
        f'stroke="{INK}" stroke-width="{3 if i % 3 == 0 else 1.5}"/>' for i in range(12))
    night = dt.hour >= 18 or dt.hour < 6
    bx, by = cx + r * 0.78, cy - r * 0.78
    badge = (f'<circle cx="{bx}" cy="{by}" r="13" fill="#22302A"/>'
             f'<path d="M{bx + 3} {by - 8} A9 9 0 1 0 {bx + 8} {by + 4} A7 7 0 1 1 {bx + 3} {by - 8} Z" fill="#E9C46A"/>'
             if night else
             f'<circle cx="{bx}" cy="{by}" r="13" fill="#F7EEDA"/><circle cx="{bx}" cy="{by}" r="7" fill="#E9A419"/>')
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#FFFFFF" stroke="{INK}" stroke-width="3"/>{ticks}'
            f'<line x1="{cx}" y1="{cy}" x2="{cx + math.cos(a_h) * r * 0.5:.1f}" y2="{cy + math.sin(a_h) * r * 0.5:.1f}" stroke="{INK}" stroke-width="6" stroke-linecap="round"/>'
            f'<line x1="{cx}" y1="{cy}" x2="{cx + math.cos(a_m) * r * 0.75:.1f}" y2="{cy + math.sin(a_m) * r * 0.75:.1f}" stroke="{INK}" stroke-width="3.5" stroke-linecap="round"/>'
            f'<circle cx="{cx}" cy="{cy}" r="4" fill="{INK}"/>{badge}')


def _dt(iso: str | None) -> datetime | None:
    return datetime.fromisoformat(iso) if iso else None


# ------------------------------------------------------------------ card

def render_svg(advisory: dict, message: dict, crop_name: str, place: str, farmer: str | None = None) -> str:
    lang = message.get("lang") or messages.DEFAULT_LANG
    rtl = bool(message.get("rtl"))
    risk = advisory["risk"]
    fg, bg = RISK.get(risk, RISK["green"])
    sentences = {s["key"]: s["text"] for s in message.get("sentences", [])}
    headline = sentences.get(f"risk_{risk}") or sentences.get("no_frost_region") or ""
    msg = messages.lang_pack(lang)["msg"]

    rows: list[tuple] = []  # (icon_fn, start_dt, end_dt, caption)
    for a in advisory.get("actions", []):
        if a["type"] == "irrigate":
            rows.append((_icon_water, _dt(a["start"]), _dt(a["end"]), sentences.get("act_irrigate", "")))
        elif a["type"] == "smoke":
            rows.append((_icon_smoke, _dt(a["at"]), None, sentences.get("act_smoke", "")))
        elif a["type"] == "cover":
            rows.append((_icon_cover, None, None, sentences.get("act_cover", "")))
    if advisory.get("wake_at"):
        rows.insert(0, (_icon_alarm, _dt(advisory["wake_at"]), None, msg["wake"]))
        rows.sort(key=lambda r: (r[1] is None, r[1] or datetime.max))
    if not rows:
        # Safe night: the moon, and a clock at the coldest hour with how cold it gets.
        coldest = _dt(advisory.get("coldest_at"))
        cap = f"{advisory['min_leaf_c']}°C" if advisory.get("min_leaf_c") is not None else ""
        rows.append((_icon_sleep, coldest, None, cap))

    rows = rows[:4]
    row_h = 150
    H = 336 + row_h * len(rows) + 58  # card grows with the number of jobs: no empty space

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
             f'<rect width="{W}" height="{H}" fill="{PAPER}"/>',
             f'<rect x="16" y="16" width="{W - 32}" height="296" rx="22" fill="{bg}" stroke="{fg}" stroke-width="3"/>',
             _traffic_light(40, 42, risk)]

    tx = 160
    who = " · ".join(p for p in (farmer, crop_name) if p)
    parts.append(_t(tx, 70, who, 26, 700, fg))
    for i, line in enumerate(_wrap(headline, 26, 4)):
        parts.append(_t(tx, 112 + i * 36, line, 27, 700, INK))
    night_label = advisory.get("night_of", "")
    parts.append(_t(tx, 292, f"{place} · {night_label}".strip(" ·"), 17, 400, MUTED))

    y = 336
    for icon, start, end, caption in rows:
        parts.append(f'<rect x="16" y="{y}" width="{W - 32}" height="{row_h - 12}" rx="18" fill="#FFFFFF" stroke="{LINE}" stroke-width="2"/>')
        scale = min(1.0, (row_h - 28) / 100)
        parts.append(f'<g transform="translate(34,{y + 8}) scale({scale:.2f})">{icon(0, 0)}</g>')
        cy = y + (row_h - 12) / 2
        cr = min(44, (row_h - 34) / 2)
        cx = 196
        if start:
            parts.append(_clock(cx, cy, cr, start))
            label = messages.format_time(start, lang)
            if end:
                parts.append(f'<path d="M{cx + cr + 10} {cy} l26 0 m-9 -8 l9 8 l-9 8" fill="none" stroke="{MUTED}" stroke-width="3" stroke-linecap="round"/>')
                parts.append(_clock(cx + 2 * cr + 46, cy, cr, end))
                tx2 = cx + 3 * cr + 62
                parts.append(_t(tx2, cy - 4, messages.format_time(start, lang), 22, 700, INK))
                parts.append(_t(tx2, cy + 24, f"– {messages.format_time(end, lang)}", 22, 700, INK))
            else:
                text_x = cx + cr + 24
                parts.append(_t(text_x, cy - 6, label, 26, 700, INK))
                for i, line in enumerate(_wrap(caption, 22, 2)):
                    parts.append(_t(text_x, cy + 24 + i * 24, line, 17, 400, MUTED))
        else:
            for i, line in enumerate(_wrap(caption, 30, 3)):
                parts.append(_t(150, cy - 10 + i * 26, line, 19, 600 if i == 0 else 400, INK))
        y += row_h

    parts.append(f'<line x1="32" y1="{H - 52}" x2="{W - 32}" y2="{H - 52}" stroke="{LINE}" stroke-width="2"/>')
    parts.append(_t(32, H - 22, "Paala Pehredaar", 18, 700, "#25563B"))
    tenths = round(advisory.get("probability", 0) * 10)
    if risk != "none_region":
        parts.append(_t(W - 32, H - 22, f"{tenths}/10 · {advisory.get('min_leaf_c', '')}°C", 18, 600, fg, "end"))
    parts.append("</svg>")
    return "".join(parts)
