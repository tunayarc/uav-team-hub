"""Build the design-direction mockups: Team page, Project log list and palette, per direction.

Run from this folder:  python build.py   (stdlib only; fails if any colour misses its contrast)
Open <direction>/team.html?mode=dark|light in a browser; shoot.sh renders the screenshots.
All people and log entries are invented sample data.
"""

import html
import sys
from pathlib import Path

from directions import DIRECTIONS
from palette import LAYERS, STATUSES, SUBTEAMS, contrast, css_tokens, report

HERE = Path(__file__).parent

# --- sample data -------------------------------------------------------------------

SUBTEAM_NAMES = {
    "avionics": "Avionics and electrical",
    "software": "Software and autonomy",
    "structures": "Structures and manufacturing",
    "aerodynamics": "Aerodynamics",
    "management": "Management",
}
SHORT = {sw.key: sw.label for sw in SUBTEAMS}

PEOPLE = [
    ("Tunay Arıcı", "EEE", "avionics", "Admin", True),
    ("Mert Öztürk", "EEE", "avionics", "Member", False),
    ("Elif Demir", "CNG", "software", "Member", False),
    ("Selin Çelik", "SNG", "software", "Member", False),
    ("Kerem Aydın", "MECH", "structures", "Member", False),
    ("Burak Şahin", "MECH", "structures", "Viewer", False),
    ("Zeynep Kaya", "ASE", "aerodynamics", "Member", False),
    ("Ayşe Yılmaz", "ASE", "management", "Admin", False),
]
PERSON = {name: (dept, sub) for name, dept, sub, _, _ in PEOPLE}

LOG = [
    ("Today", "Saturday 5 December", [
        ("14:20", "Test", "Wind tunnel run 3: stall at 14° angle of attack", "Zeynep Kaya",
         "Stall began 2° earlier than XFLR5 predicted. Tuft photos attached; next run with vortex generators on the outer panels.",
         [("pa", "Main wing"), ("sa", "Fly the mission envelope")], "partial", "4 photos", True),
        ("11:05", "Test", "Telemetry range check at 1.2 km", "Mert Öztürk",
         "RSSI −92 dBm at 1.2 km, no lost packets in 10 minutes. Antenna mast at 2 m.",
         [("pa", "RFD900x telemetry"), ("la", "Ground link")], "pass", "1 log file", False),
    ]),
    ("Yesterday", "Friday 4 December", [
        ("21:40", "Decision", "ArduPlane 4.5 instead of PX4", "Selin Çelik",
         "Vote 6–2. Better documented fixed-wing auto-landing, and four of us have flown it before.",
         [("la", "Flight control"), ("sa", "Land autonomously")], None, None, False),
        ("16:30", "Build", "Fuselage mould laid up, two carbon layers", "Kerem Aydın",
         "Cure overnight at room temperature; demould Monday.",
         [("pa", "Fuselage")], None, "6 photos", False),
    ]),
    ("Thursday", "3 December", [
        ("18:10", "Test", "ESC thermal test at 40 A", "Mert Öztürk",
         "ESC reached 98 °C after 90 s and cut throttle. Ordering a 60 A ESC; retest with the new duct.",
         [("pa", "Propulsion ESC")], "fail", "2 photos", False),
        ("10:00", "Plan", "Autonomous landing in SITL", "Elif Demir",
         "Waiting for the final airframe mass to tune TECS.",
         [("oa", "Land in the competition area")], "todo", None, False),
    ]),
]

TABS = ["Architecture", "Project log", "Test analysis", "Inventory", "Glossary", "Activity", "Team"]

# --- icons -------------------------------------------------------------------------


def icon(name: str) -> str:
    paths = {
        "search": '<circle cx="7" cy="7" r="4.5"/><path d="m10.5 10.5 3.5 3.5"/>',
        "pass": '<path d="m3.5 8.5 3 3 6-7"/>',
        "partial": '<circle cx="8" cy="8" r="5.5"/><path d="M8 2.5a5.5 5.5 0 0 1 0 11z" fill="currentColor"/>',
        "fail": '<path d="m4 4 8 8M12 4l-8 8"/>',
        "todo": '<circle cx="8" cy="8" r="5.5"/>',
        "plus": '<path d="M8 3v10M3 8h10"/>',
        "clip": '<path d="M10.5 5.5 6 10a1.4 1.4 0 0 0 2 2l5-5a2.8 2.8 0 0 0-4-4L4 8a4.2 4.2 0 0 0 6 6l3.5-3.5"/>',
        "check": '<path d="m3.5 8.5 3 3 6-7"/>',
    }
    return (
        f'<svg class="i" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8"'
        f' stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{paths[name]}</svg>'
    )


BRANDMARKS = {
    # a drawing-frame corner with a tick
    "drawing-set": '<svg class="mark" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 3h18v18H3z" stroke-width="1.5"/><path d="M13 21v-6h8"/><path d="M6 6l5 5"/></svg>',
    # an attitude indicator: horizon line in a circle
    "flight-deck": '<svg class="mark" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10" fill="none" stroke="currentColor" stroke-width="2"/><path d="M2.5 13.5h19A10 10 0 0 1 2.5 13.5z" fill="currentColor"/><path d="M8 11h3l1 1.5 1-1.5h3" fill="none" stroke="var(--brand)" stroke-width="2"/></svg>',
    "mission-report": "",
}

# --- shared fragments ----------------------------------------------------------------

e = html.escape


def email(name: str) -> str:
    fold = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    return f"{name.split()[0].translate(fold).lower()}@metu.edu.tr"


def initials(name: str) -> str:
    return "".join(part[0] for part in name.split()[:2])


def person_link(name: str) -> str:
    dept, sub = PERSON[name]
    return f'<a class="who sub-{sub}" href="#"><i class="dot"></i>{e(name)}</a>'


def subtag(d: str, sub: str) -> str:
    if d != "flight-deck":
        return ""
    return f'<span class="subtag sub-{sub}"><i class="dot"></i>{SHORT[sub]}</span>'


def status(key: str | None) -> str:
    if not key:
        return ""
    label = next(sw.label for sw in STATUSES if sw.key == key)
    return f'<span class="st st-{key}">{icon(key)}{label}</span>'


def element(layer: str, name: str) -> str:
    return f'<span class="el"><b class="ly ly-{layer}" title="{layer.upper()} layer">{layer.upper()}</b>{e(name)}</span>'


def header(d: str, page: str) -> str:
    tabs = "".join(
        f'<a href="#"{" aria-current=page" if t == page else ""}>{t}</a>' for t in TABS
    )
    countdown = ""
    if d == "mission-report":
        countdown = (
            '<div class="tminus" title="Sample date">'
            '<b>T−212</b><span>days to the competition</span></div>'
        )
    search = (
        f'<label class="search">{icon("search")}<span class="sr">Search</span>'
        '<input placeholder="Search parts, log, requirements, people"><kbd>/</kbd></label>'
    )
    me = '<a class="me sub-avionics" href="#"><i class="dot"></i>Tunay Arıcı<span class="role">Admin</span></a>'
    brand = f'<a class="brand" href="#">{BRANDMARKS[d]}UAV Team Hub</a>'
    if d == "flight-deck":
        return (
            f'<aside class="rail">{brand}<nav class="tabs" aria-label="Main">{tabs}</nav>'
            f'<p class="railfoot">8 people · 5 subteams</p></aside>'
            f'<div class="col"><header class="bar">{search}{me}</header>'
        )
    phase = ""
    if d == "mission-report":
        phases = [("Concept", "done"), ("Preliminary design", "done"), ("Critical design", "now"),
                  ("Build", ""), ("Flight tests", ""), ("Competition", "")]
        phase = '<ol class="phases" aria-label="Project phases">' + "".join(
            f'<li class="{c}">{p}</li>' for p, c in phases) + "</ol>"
    return (
        f'<header class="bar">{brand}{search}{countdown}{me}</header>{phase}'
        f'<nav class="tabs" aria-label="Main">{tabs}</nav>'
    )


def footer(d: str) -> str:
    return "</div>" if d == "flight-deck" else ""


def page(d: str, title: str, body: str, tokens: str, css: str) -> str:
    mode_script = (
        "<script>const m=new URLSearchParams(location.search).get('mode');"
        "if(m)document.documentElement.dataset.mode=m;</script>"
    )
    return (
        f'<!DOCTYPE html><html lang="en" class="{d}"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{title} · {d}</title>{mode_script}"
        f"<style>{tokens}{BASE_CSS}{css}</style></head><body>{body}</body></html>"
    )


# --- pages -----------------------------------------------------------------------------


def team(d: str) -> str:
    head_extra = ""
    if d == "drawing-set":
        head_extra = (
            '<dl class="tblock"><div class="wide"><dt>Project</dt><dd>UAV-26 fixed wing</dd></div>'
            "<div><dt>Sheet</dt><dd>Team</dd></div><div><dt>Drawn by</dt><dd>Tunay Arıcı</dd></div>"
            "<div><dt>Date</dt><dd>2026-12-05</dd></div><div><dt>Changes</dt><dd>14 this week</dd></div></dl>"
        )
    ann = ""
    if d == "flight-deck":
        ann = (
            '<div class="ann" role="status"><div class="lit lit-brand"><b>1</b><span>Approval pending</span></div>'
            "<div><b>8</b><span>Active</span></div><div><b>5</b><span>Subteams</span></div>"
            "<div><b>1</b><span>Deactivated</span></div></div>"
        )
    pending = (
        '<section class="pending" aria-labelledby="p-h">'
        '<span class="mono none">DK</span>'
        '<div><h2 id="p-h">Deniz Koç wants to join</h2>'
        '<p class="c">CNG · deniz.koc@metu.edu.tr · signed up 2 hours ago</p></div>'
        '<form class="act"><label class="sr" for="r">Role</label>'
        '<select id="r" class="sel"><option>Member</option><option>Viewer</option><option>Admin</option></select>'
        f'<button class="btn" type="button">{icon("check")}Approve</button></form></section>'
    )
    groups = []
    if d == "flight-deck":  # one grid of crew tiles, each tagged with its subteam
        SUBTEAM_NAMES_FLAT = {"all": "Crew"}
    for key, full in (SUBTEAM_NAMES_FLAT if d == "flight-deck" else SUBTEAM_NAMES).items():
        members = [p for p in PEOPLE if key in (p[2], "all")]
        rows = "".join(
            f'<li class="p sub-{sub}"><span class="mono">{initials(n)}</span>'
            f'<a class="n" href="#">{e(n)}{" <small>you</small>" if you else ""}</a>'
            f'<span class="role">{role}</span>'
            f'<span class="c">{dept} · {email(n)}</span>{subtag(d, sub)}</li>'
            for n, dept, sub, role, you in members
        )
        count = f"{len(members)} {'person' if len(members) == 1 else 'people'}"
        dim = f'<p class="dim"><span>{count}</span></p>' if d == "drawing-set" else ""
        cnt = "" if d == "drawing-set" else f'<span class="count">{len(members)}</span>'
        groups.append(
            f'<section class="grp sub-{key}"><h2><i class="dot"></i>{full}{cnt}</h2>{dim}'
            f'<ul class="people">{rows}</ul></section>'
        )
    gone = (
        '<details class="gone"><summary>Deactivated <span class="count">1</span></summary>'
        '<p>Can Arslan · MECH · Structures. Deactivated 14 November by Ayşe Yılmaz: '
        "“Left the team.” <a href=\"#\">Reactivate</a></p></details>"
    )
    body = (
        f'<main><section class="head"><div><h1>Team</h1>'
        '<p class="lead">Eight people in five subteams. Approve newcomers, and keep roles and subteams current.</p>'
        f"</div>{head_extra}</section>{ann}{pending}<div class=\"crew\">{''.join(groups)}</div>{gone}</main>"
    )
    return header(d, "Team") + body + footer(d)


def log(d: str) -> str:
    ann = ""
    if d == "flight-deck":
        ann = (
            '<div class="ann" role="status"><div><b>3</b><span>Tests this week</span></div>'
            '<div class="lit st-pass"><b>1</b><span>Passed</span></div>'
            '<div class="lit st-partial"><b>1</b><span>Partial</span></div>'
            '<div class="lit st-fail"><b>1</b><span>Failed</span></div>'
            "<div><b>0</b><span>Open decisions</span></div></div>"
        )
    head_extra = ""
    if d == "drawing-set":
        head_extra = (
            '<dl class="tblock"><div class="wide"><dt>Project</dt><dd>UAV-26 fixed wing</dd></div>'
            "<div><dt>Sheet</dt><dd>Project log</dd></div><div><dt>Entries</dt><dd>128</dd></div>"
            "<div><dt>Date</dt><dd>2026-12-05</dd></div><div><dt>This week</dt><dd>9 entries</dd></div></dl>"
        )
    chips = "".join(
        f'<button class="chip" type="button" aria-pressed="{"true" if i == 0 else "false"}">{c}</button>'
        for i, c in enumerate(["All", "Tests", "Decisions", "Builds", "Plans", "Notes"])
    )
    subchips = "".join(
        f'<button class="chip sub-{sw.key}" type="button" aria-pressed="false"><i class="dot"></i>{sw.label}</button>'
        for sw in SUBTEAMS
    )
    days = []
    for day, date, entries in LOG:
        items = []
        for time, kind, title, who, text, els, st, att, saved in entries:
            attach = f'<span class="att">{icon("clip")}{att}</span>' if att else ""
            items.append(
                f'<article class="entry{" saved" if saved else ""}"><time>{time}</time>'
                f'<div class="body"><p class="kind">{kind}</p><h3><a href="#">{e(title)}</a></h3>'
                f'<p class="text">{e(text)}</p><p class="meta">{person_link(who)}'
                f"{''.join(element(l, n) for l, n in els)}{attach}</p></div>"
                f'<div class="result">{status(st)}</div></article>'
            )
        dim = f'<p class="dim"><span>{len(entries)} entries</span></p>' if d == "drawing-set" else ""
        days.append(
            f'<section class="day"><h2>{day} <span>{date}</span></h2>{dim}'
            f'<div class="entries">{"".join(items)}</div></section>'
        )
    toast = (
        f'<p class="toast" role="status">{icon("check")}Saved. Press <kbd>N</kbd> for another entry.</p>'
    )
    body = (
        '<main><section class="head"><div><h1>Project log</h1>'
        '<p class="lead">What we did, why, and what happened: the raw material of the paper.</p>'
        f'<p class="acts"><a class="btn" href="#">{icon("plus")}New entry <kbd>N</kbd></a></p></div>'
        f"{head_extra}</section>{ann}"
        f'<div class="filters" role="group" aria-label="Filter"><div>{chips}</div><div>{subchips}</div></div>'
        f"{toast}{''.join(days)}"
        f'<p class="fab"><a class="btn" href="#">{icon("plus")}New entry</a></p></main>'
    )
    return header(d, "Project log") + body + footer(d)


def palette_page(direction) -> str:
    r = report(direction)
    rows = []
    families = [("Arcadia layers", LAYERS, "Square tags on elements, bands on the diagram"),
                ("Subteams", SUBTEAMS, "Round dots and monograms next to people"),
                ("Status", STATUSES, "Icon plus word: never colour alone"),
                ("Brand", [direction.brand], "Buttons and links only")]
    for title, swatches, use in families:
        cells = []
        for sw in swatches:
            s = direction.solved[sw.key]
            lt = min(contrast(s["light"], direction.light.bg), contrast(s["light"], direction.light.raised))
            dk = min(contrast(s["dark"], direction.dark.bg), contrast(s["dark"], direction.dark.raised))
            chip = "" if sw.family == "brand" else (
                f'<span class="sw-fill" style="background:{s["fill"]}">{e(sw.label.split(" · ")[0])}</span>')
            cells.append(
                f'<li class="sw" style="--c:var(--{sw.key})">{chip}'
                f'<b class="sw-text">{e(sw.label)}</b>'
                f'<span class="sw-hex">light {s["light"]} · {lt:.1f}:1<br>dark {s["dark"]} · {dk:.1f}:1'
                f'{"" if sw.family == "brand" else "<br>chip " + s["fill"] + f" · {contrast(s['fill'], '#111316'):.1f}:1"}</span></li>'
            )
        rows.append(f'<section class="fam"><h2>{title}</h2><p class="c">{use}</p><ul>{"".join(cells)}</ul></section>')
    (dl, a1, b1), (dd, a2, b2) = r["closest"]["light"], r["closest"]["dark"]
    note = (
        f'<p class="lead">Every colour passes 4.5:1 for text in both modes (WCAG AA). Closest pair across families: '
        f"{a1} / {b1}, ΔE {dl:.3f} in light mode; {a2} / {b2}, ΔE {dd:.3f} in dark mode "
        "(OKLab; 0.02 is just noticeable).</p>"
    )
    in_use = (
        '<section class="fam"><h2>In use</h2><p class="c">Each family has its own shape, and a word always goes with the colour.</p>'
        f'<p class="meta demo">{element("pa", "Main wing")}{element("la", "Flight control")}'
        f'{person_link("Zeynep Kaya")}<span class="who sub-software"><span class="mono" style="width:28px;height:28px;font-size:11px">ED</span>Elif Demir</span>'
        f'{status("pass")}{status("partial")}{status("fail")}{status("todo")}'
        f'<a class="btn" href="#">{icon("plus")}New entry</a><a href="#" class="lnk">A link</a></p></section>'
    )
    return f'<main class="pal"><h1>Palette</h1>{note}{in_use}{"".join(rows)}</main>'


# --- styles --------------------------------------------------------------------------

BASE_CSS = """
*,*::before,*::after{box-sizing:border-box}
html{color-scheme:light dark}html[data-mode=light]{color-scheme:light}html[data-mode=dark]{color-scheme:dark}
body{margin:0;background:var(--bg);color:var(--ink);-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
a{color:inherit;text-decoration:none}
:focus-visible{outline:2px solid var(--brand);outline-offset:3px;border-radius:4px}
h1,h2,h3,p,ul,ol,dl,dd{margin:0}ul,ol{padding:0;list-style:none}
button,input,select{font:inherit;color:inherit}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.i{width:1em;height:1em;flex:none}
kbd{font:inherit;font-size:.78em;line-height:1;padding:.2em .45em;border-radius:5px;background:color-mix(in srgb,currentColor 12%,transparent)}
.sub-avionics{--c:var(--avionics);--cf:var(--avionics-fill)}.sub-software{--c:var(--software);--cf:var(--software-fill)}
.sub-structures{--c:var(--structures);--cf:var(--structures-fill)}.sub-aerodynamics{--c:var(--aerodynamics);--cf:var(--aerodynamics-fill)}
.sub-management{--c:var(--management);--cf:var(--management-fill)}
.ly-oa{--cf:var(--oa-fill)}.ly-sa{--cf:var(--sa-fill)}.ly-la{--cf:var(--la-fill)}.ly-pa{--cf:var(--pa-fill)}
.st-pass{--c:var(--pass);--cf:var(--pass-fill)}.st-partial{--c:var(--partial);--cf:var(--partial-fill)}
.st-fail{--c:var(--fail);--cf:var(--fail-fill)}.st-todo{--c:var(--todo);--cf:var(--todo-fill)}
.lit-brand{--cf:var(--brand);--on:var(--bg)}
.dot{display:inline-block;width:.62em;height:.62em;border-radius:50%;background:var(--cf);box-shadow:inset 0 0 0 1.5px var(--c);flex:none}
.who{display:inline-flex;align-items:center;gap:.45em;color:var(--ink);font-weight:500}
.me{display:inline-flex;align-items:center;gap:.5em;font-weight:600;white-space:nowrap}
.mono{display:grid;place-items:center;border-radius:50%;background:var(--cf);color:var(--on-fill);font-weight:700;flex:none}
.mono.none{background:var(--raised);color:var(--muted);box-shadow:inset 0 0 0 1.5px var(--line)}
.ly{display:inline-grid;place-items:center;min-width:2.1em;height:1.55em;padding:0 .3em;border-radius:3px;background:var(--cf);color:var(--on-fill);font-size:.76em;font-weight:700;letter-spacing:.03em}
.el{display:inline-flex;align-items:center;gap:.45em}
.st{display:inline-flex;align-items:center;gap:.4em;color:var(--c);font-weight:600;white-space:nowrap}
.st .i{stroke-width:2.2}
.att{display:inline-flex;align-items:center;gap:.35em}
.search{display:flex;align-items:center;gap:10px;color:var(--muted);background:var(--raised);min-width:0}
.search input{flex:1;min-width:0;border:0;background:none;outline:none;color:var(--ink)}
.search input::placeholder{color:var(--muted)}
.search:focus-within{box-shadow:0 0 0 2px var(--brand)}
.btn{display:inline-flex;align-items:center;gap:.5em;border:0;cursor:pointer;background:var(--brand);color:var(--bg);font-weight:600;white-space:nowrap;transition:transform 80ms ease-out,filter 120ms}
.btn:hover{filter:brightness(1.08)}.btn:active{transform:translateY(1px) scale(.99)}
.btn kbd{background:color-mix(in srgb,var(--bg) 22%,transparent)}
.sel{border-radius:8px;border:1px solid var(--line);background:var(--bg);padding:.55em .7em}
.chip{display:inline-flex;align-items:center;gap:.45em;border:0;cursor:pointer;border-radius:999px;background:var(--raised);padding:.4em .85em;font-weight:500;transition:background 120ms}
.chip[aria-pressed=true]{background:var(--ink);color:var(--bg)}
.c{color:var(--muted)}
.role{color:var(--muted);font-weight:500;font-size:.86em}
.count{color:var(--muted);font-weight:500;margin-left:.4em}
h3 a:hover,.n:hover,.who:hover{text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:3px}
.toast{display:flex;width:fit-content;align-items:center;gap:.6em;background:var(--ink);color:var(--bg);font-weight:500;animation:pop 180ms ease-out}
.toast .i{color:var(--pass-fill)}
.entry.saved{animation:saved 200ms ease-out}
@keyframes pop{from{transform:translateY(4px);opacity:0}}
@keyframes saved{from{background:color-mix(in srgb,var(--brand) 14%,transparent)}}
.fab{display:none}
.gone summary{cursor:pointer;color:var(--muted);font-weight:600}
.gone p{margin-top:8px;color:var(--muted)}.gone a{color:var(--brand);font-weight:600}
.pal .fam ul{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:18px 24px;margin-top:14px}
.sw{display:grid;gap:6px}.sw-fill{display:grid;place-items:center;height:44px;border-radius:8px;color:#111316;font-weight:700}
.sw-text{color:var(--c)}.sw-hex{font-size:12.5px;color:var(--muted);font-variant-numeric:tabular-nums}
.pal .fam{margin-top:28px}.pal{max-width:1100px}
.demo{display:flex;flex-wrap:wrap;align-items:center;gap:12px 22px;margin-top:14px}.demo .btn{padding:8px 14px;border-radius:8px}
.lnk{color:var(--brand);text-decoration:underline;text-underline-offset:3px;font-weight:600}
@media (max-width:860px){.tabs{mask-image:linear-gradient(to right,#000 calc(100% - 40px),transparent);padding-right:40px}}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}
@media (max-width:700px){.fab{display:block;position:sticky;bottom:14px;margin-top:24px;z-index:2}
.fab .btn{width:100%;justify-content:center;box-shadow:0 8px 24px -8px rgb(0 0 0/.45)}.head .acts{display:none}}
"""


def fonts(*faces) -> str:
    latin = "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD"
    ext = "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF"
    out = []
    for family, stem, weight, stretch in faces:
        for subset, rng in (("latin", latin), ("latin-ext", ext)):
            out.append(
                f'@font-face{{font-family:"{family}";src:url(../fonts/{stem.format(s=subset)}) format("woff2");'
                f"font-weight:{weight};font-stretch:{stretch};font-display:swap;unicode-range:{rng}}}"
            )
    return "".join(out)


CSS = {}

CSS["drawing-set"] = fonts(
    ("Barlow", "barlow-{s}-400.woff2", 400, "100%"),
    ("Barlow", "barlow-{s}-500.woff2", 500, "100%"),
    ("Barlow", "barlow-{s}-600.woff2", 600, "100%"),
    ("Barlow Semi Condensed", "barlow-semi-condensed-{s}-600.woff2", 600, "100%"),
    ("Barlow Semi Condensed", "barlow-semi-condensed-{s}-700.woff2", 700, "100%"),
) + """
body{font:400 16px/1.55 Barlow,system-ui,sans-serif}
.bar,.tabs,main{max-width:1360px;margin-inline:auto;padding-inline:40px}
.bar{display:flex;align-items:center;gap:28px;padding-block:18px}
.brand{display:flex;align-items:center;gap:10px;font:700 21px/1 "Barlow Semi Condensed";letter-spacing:.01em}
.mark{width:22px;height:22px}
.search{flex:1;max-width:520px;border-radius:6px;padding:9px 14px}
.me{margin-left:auto}
.tabs{display:flex;gap:30px;overflow-x:auto;box-shadow:inset 0 -1px var(--line)}
.tabs a{padding:12px 0 10px;color:var(--muted);font:600 16px "Barlow Semi Condensed";letter-spacing:.02em;border-bottom:2px solid transparent;white-space:nowrap}
.tabs a[aria-current]{color:var(--ink);border-color:var(--ink)}
main{padding-bottom:96px}
.head{position:relative;isolation:isolate;display:grid;grid-template-columns:1fr auto;gap:40px;align-items:end;padding:52px 0 40px}
.head::before{content:"";position:absolute;z-index:-1;inset:0 -40px;background-image:linear-gradient(var(--line) 1px,transparent 1px),linear-gradient(90deg,var(--line) 1px,transparent 1px);background-size:24px 24px;mask-image:linear-gradient(#000,transparent 92%);opacity:.7}
h1{font:700 68px/.95 "Barlow Semi Condensed";letter-spacing:-.015em}
.lead{margin-top:14px;font-size:19px;color:var(--muted);max-width:50ch}
.acts{margin-top:22px}
.btn{padding:11px 18px;border-radius:6px}
.tblock{display:grid;grid-template-columns:repeat(2,minmax(130px,auto));gap:1.5px;background:var(--ink);border:1.5px solid var(--ink)}
.tblock>div{background:var(--bg);padding:7px 14px 8px}.tblock .wide{grid-column:span 2}
.tblock dt{font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.tblock dd{font:600 16px/1.3 "Barlow Semi Condensed"}
.dim{display:flex;align-items:center;gap:12px;color:var(--muted);font-size:13px;font-weight:500;margin:8px 0 6px}
.dim::before,.dim::after{content:"";flex:1;height:11px;background:linear-gradient(currentColor,currentColor) center/100% 1px no-repeat}
.dim::before{border-left:1px solid}.dim::after{border-right:1px solid}
.pending{display:grid;grid-template-columns:auto 1fr auto;gap:6px 18px;align-items:center;padding:22px 26px;background:var(--raised);border-radius:8px;margin-bottom:48px}
.pending .mono{width:48px;height:48px;font-size:16px}
.pending h2{font:600 23px/1.2 "Barlow Semi Condensed"}
.act{display:flex;gap:10px}
.crew{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,560px),1fr));gap:44px 64px}
.grp h2{display:flex;align-items:center;gap:10px;font:600 25px/1.2 "Barlow Semi Condensed"}
.grp h2 .dot{width:12px;height:12px}
.p{display:grid;grid-template-columns:42px 1fr auto;gap:0 14px;align-items:center;padding:10px 0}
.p .mono{width:42px;height:42px;grid-row:span 2;font:700 15px "Barlow Semi Condensed"}
.p .n{font-weight:600;font-size:17px}.p .n small{font-weight:500;color:var(--muted);font-size:13px;margin-left:6px}
.p .c{grid-column:2;font-size:14.5px}.p .role{grid-row:1/span 2;grid-column:3}
.gone{margin-top:48px}
.filters{display:grid;gap:10px;margin-bottom:28px}.filters div{display:flex;flex-wrap:wrap;gap:8px}
.chip{border-radius:6px}
.toast{padding:10px 16px;border-radius:6px;margin-bottom:28px}
.day{margin-bottom:36px}
.day h2{font:700 28px/1.1 "Barlow Semi Condensed"}.day h2 span{font-weight:600;color:var(--muted);font-size:18px;margin-left:8px}
.entry{display:grid;grid-template-columns:72px 1fr auto;gap:0 24px;padding:18px 0}
.entry+.entry{box-shadow:0 -1px var(--line)}
.entry time{font:600 17px "Barlow Semi Condensed";font-variant-numeric:tabular-nums;color:var(--muted);padding-top:20px}
.kind{font-size:13.5px;color:var(--muted);font-weight:500}
.entry h3{font:600 22px/1.25 "Barlow Semi Condensed";margin:2px 0 6px}
.text{max-width:70ch;margin-bottom:12px}
.meta{display:flex;flex-wrap:wrap;align-items:center;gap:8px 20px;font-size:14.5px;color:var(--muted)}
.result{padding-top:22px}
.pal{padding-top:40px}
@media (max-width:700px){
.bar,.tabs,main{padding-inline:18px}.bar{flex-wrap:wrap;gap:12px 16px}.search{order:3;flex-basis:100%;max-width:none}
.tabs{gap:22px}.head{grid-template-columns:1fr;gap:24px;padding:32px 0 28px}h1{font-size:46px}.lead{font-size:17px}
.head::before{inset:0 -18px}.pending{grid-template-columns:auto 1fr;padding:18px}.act{grid-column:1/-1}.act .btn{flex:1;justify-content:center}
.entry{grid-template-columns:1fr;padding:16px 0}.entry time{padding:0;font-size:15px}.result{padding:8px 0 0}
.p{grid-template-columns:42px 1fr}.p .role{grid-row:auto;grid-column:2}.p .c{display:none}
.tblock .wide{display:none}.tblock dd{font-size:14.5px}}
"""

CSS["flight-deck"] = fonts(
    ("Saira", "saira-{s}-standard.woff2", "100 900", "50% 125%"),
    ("Atkinson Next", "atkinson-next-{s}-wght.woff2", "200 800", "100%"),
    ("Atkinson Mono", "atkinson-mono-{s}-wght.woff2", "200 800", "100%"),
) + """
body{font:400 15.5px/1.55 "Atkinson Next",system-ui,sans-serif;display:grid;grid-template-columns:236px minmax(0,1fr);min-height:100vh}
.rail{position:sticky;top:0;height:100vh;display:flex;flex-direction:column;gap:6px;padding:22px 14px;background:var(--raised)}
.brand{display:flex;align-items:center;gap:10px;padding:2px 10px 22px;font:700 19px/1 Saira;font-stretch:115%}
.mark{width:24px;height:24px}
.tabs{display:flex;flex-direction:column;gap:2px}
.tabs a{padding:9px 12px;border-radius:8px;color:var(--muted);font:500 15.5px Saira;font-stretch:108%;transition:background 120ms,color 120ms}
.tabs a:hover{color:var(--ink)}
.tabs a[aria-current]{background:var(--bg);color:var(--ink);box-shadow:inset 3px 0 var(--brand)}
.railfoot{margin-top:auto;padding:0 12px;font-size:13px;color:var(--muted)}
.bar{display:flex;align-items:center;gap:20px;padding:20px 40px}
.search{flex:1;max-width:560px;border-radius:10px;padding:10px 14px}
.me{margin-left:auto}
main{padding:12px 40px 96px;max-width:1280px}
.head{display:flex;justify-content:space-between;align-items:end;gap:24px}
h1{font:650 48px/1 Saira;font-stretch:120%;letter-spacing:-.01em}
.lead{margin-top:10px;font-size:17px;color:var(--muted);max-width:56ch}
.acts{margin-top:18px}
.btn{padding:11px 18px;border-radius:10px}
.ann{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px;margin:28px 0 30px}
.ann>div{display:flex;flex-direction:column;gap:6px;padding:13px 15px;border-radius:10px;background:var(--raised)}
.ann b{font:600 30px/1 "Atkinson Mono";font-variant-numeric:tabular-nums}
.ann span{font:600 12px/1 Saira;font-stretch:112%;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.ann .lit{background:color-mix(in srgb,var(--cf) 13%,var(--raised));box-shadow:inset 0 3px var(--cf)}
.ann .lit b{color:var(--c)}.ann .lit span{color:var(--ink)}
.ann .lit span::before{content:"";display:inline-block;width:7px;height:7px;margin:0 8px 1px 0;border-radius:50%;background:var(--cf);box-shadow:0 0 8px var(--cf)}
.pending{display:grid;grid-template-columns:auto 1fr auto;gap:4px 16px;align-items:center;padding:18px 20px;border-radius:14px;background:var(--raised);box-shadow:inset 4px 0 var(--brand);margin-bottom:36px}
.pending .mono{width:46px;height:46px;font:700 16px Saira}
.pending h2{font:600 21px/1.2 Saira;font-stretch:110%}
.act{display:flex;gap:10px}
.crew{display:grid;gap:30px}
.grp h2{display:flex;align-items:center;gap:10px;font:600 18px Saira;font-stretch:110%;margin-bottom:12px}
.grp h2 .dot{display:none}
.people{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px}
.subtag{grid-column:2;display:inline-flex;align-items:center;gap:6px;margin-top:6px;font-size:13px;font-weight:600;color:var(--ink)}
.p{position:relative;overflow:hidden;display:grid;grid-template-columns:44px 1fr;gap:0 12px;align-items:center;padding:16px 16px 14px;border-radius:12px;background:var(--raised)}
.p::before{content:"";position:absolute;inset:0 0 auto;height:3px;background:var(--c)}
.p .mono{width:44px;height:44px;grid-row:span 4;align-self:start;font:700 15px Saira;font-stretch:110%}
.p .n{font-weight:600;font-size:16.5px}.p .n small{font-weight:500;color:var(--muted);margin-left:6px}
.p .c{font-size:13.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.gone{margin-top:36px}
.filters{display:grid;gap:10px;margin:0 0 22px}.filters div{display:flex;flex-wrap:wrap;gap:8px}
.chip{border-radius:8px}
.toast{padding:10px 16px;border-radius:10px;margin-bottom:22px}
.day{background:var(--raised);border-radius:14px;padding:8px 22px 6px;margin-bottom:14px}
.day h2{font:600 15px Saira;font-stretch:110%;padding:12px 0 6px;color:var(--ink)}.day h2 span{color:var(--muted);font-weight:500;margin-left:6px}
.entry{display:grid;grid-template-columns:64px 1fr 130px;gap:0 18px;padding:16px 0}
.entry+.entry{box-shadow:0 -1px var(--line)}
.entry time{font:500 15px "Atkinson Mono";color:var(--muted);padding-top:22px}
.kind{font-size:13px;color:var(--muted)}
.entry h3{font:600 18px/1.3 Saira;font-stretch:106%;margin:1px 0 4px}
.text{max-width:72ch;margin-bottom:10px;color:var(--ink)}
.meta{display:flex;flex-wrap:wrap;align-items:center;gap:8px 18px;font-size:14px;color:var(--muted)}
.result{padding-top:22px}
.st{padding:4px 10px 4px 8px;border-radius:999px;background:color-mix(in srgb,var(--c) 14%,transparent)}
.pal{padding-top:8px}body:has(.pal){display:block}body:has(.pal) .pal{padding:32px 40px}
@media (max-width:860px){
body{display:block}.rail{position:static;height:auto;flex-direction:row;align-items:center;gap:0;padding:0;background:none}
.brand{padding:18px 18px 0}.railfoot{display:none}
.rail{flex-wrap:wrap}.tabs{order:3;flex-basis:100%;flex-direction:row;overflow-x:auto;padding:10px 18px 0;gap:4px}
.tabs a{white-space:nowrap}.tabs a[aria-current]{background:var(--raised);box-shadow:inset 0 -3px var(--brand)}
.bar{padding:14px 18px;gap:12px;flex-wrap:wrap}.search{flex-basis:100%;max-width:none;order:2}.me{order:1;margin-left:0}
main{padding:8px 18px 80px}h1{font-size:38px}.lead{font-size:16px}
.ann{grid-template-columns:1fr 1fr}.pending{grid-template-columns:auto 1fr}.act{grid-column:1/-1}.act .btn{flex:1;justify-content:center}
.day{padding:6px 16px 4px}.entry{grid-template-columns:1fr}.entry time{padding:0;font-size:14px}.result{padding:8px 0 0}}
"""

CSS["mission-report"] = fonts(
    ("Archivo", "archivo-{s}-standard.woff2", "100 900", "62% 125%"),
) + """
body{font:400 16.5px/1.6 Archivo,system-ui,sans-serif}
.bar,.phases,.tabs,main{max-width:1240px;margin-inline:auto;padding-inline:48px}
.bar{display:flex;align-items:center;gap:28px;padding-block:22px 14px}
.brand{font:800 19px/1 Archivo;font-stretch:125%;letter-spacing:-.01em}
.search{flex:1;max-width:460px;border-radius:999px;padding:9px 16px}
.tminus{margin-left:auto;display:flex;align-items:baseline;gap:8px;white-space:nowrap}
.tminus b{font:800 24px/1 Archivo;font-stretch:125%;font-variant-numeric:tabular-nums;letter-spacing:-.01em}
.tminus span{font-size:13.5px;color:var(--muted)}
.phases{display:flex;gap:4px;font-size:12.5px;color:var(--muted)}
.phases li{flex:1;padding-top:9px;border-top:3px solid var(--line);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.phases .done{border-color:var(--ink);color:var(--ink)}.phases .now{border-color:var(--brand);color:var(--brand);font-weight:700}
.tabs{display:flex;gap:4px;padding-block:22px 0;overflow-x:auto}
.tabs a{padding:7px 14px;border-radius:999px;color:var(--muted);font-weight:500;white-space:nowrap;transition:background 120ms,color 120ms}
.tabs a:hover{color:var(--ink);background:var(--raised)}
.tabs a[aria-current]{background:var(--ink);color:var(--bg)}
main{padding-block:60px 110px}
.head{display:grid;grid-template-columns:1fr auto;align-items:end;gap:32px;margin-bottom:48px}
h1{font:800 92px/.9 Archivo;font-stretch:125%;letter-spacing:-.035em}
.lead{margin-top:20px;font-size:20px;line-height:1.5;color:var(--muted);max-width:44ch}
.acts{margin-top:28px}
.btn{padding:12px 20px;border-radius:999px}
.pending{display:grid;grid-template-columns:auto 1fr auto;gap:4px 18px;align-items:center;padding:22px 0;margin-bottom:12px;border-block:1px solid var(--line)}
.pending .mono{width:56px;height:56px;font:700 18px Archivo;font-stretch:115%}
.pending h2{font:700 24px/1.2 Archivo;font-stretch:112%}
.act{display:flex;gap:10px}
.sel{border-radius:999px}
.grp{display:grid;grid-template-columns:260px 1fr;gap:32px;padding:34px 0;border-bottom:1px solid var(--line)}
.grp h2{font:700 24px/1.15 Archivo;font-stretch:118%;letter-spacing:-.01em}
.grp h2 .dot{width:13px;height:13px;margin-right:10px;vertical-align:1px}
.grp h2 .count{display:block;margin:10px 0 0;font:800 44px/1 Archivo;font-stretch:125%;color:var(--c)}
.people{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,290px),1fr));gap:26px 28px;align-items:start}
.p{display:grid;grid-template-columns:58px 1fr;gap:1px 16px;align-items:center;align-content:center}
.p .mono{width:58px;height:58px;grid-row:span 3;font:700 19px Archivo;font-stretch:118%}
.p .n{font:600 19px/1.25 Archivo;font-stretch:108%}.p .n small{font-weight:500;color:var(--muted);font-size:13px;margin-left:6px}
.p .c{font-size:14px}
.gone{margin-top:34px}
.filters{display:grid;gap:10px;margin-bottom:36px}.filters div{display:flex;flex-wrap:wrap;gap:8px}
.toast{padding:10px 18px;border-radius:999px;margin-bottom:40px}
.day{display:grid;grid-template-columns:220px 1fr;gap:32px;margin-bottom:28px}
.day h2{font:800 36px/1 Archivo;font-stretch:125%;letter-spacing:-.02em}.day h2 span{display:block;margin-top:8px;font:500 15px Archivo;color:var(--muted);letter-spacing:0}
.entries{border-left:2px solid var(--line);padding-left:32px}
.entry{position:relative;display:grid;grid-template-columns:1fr auto;gap:0 24px;padding:4px 0 30px}
.entry::before{content:"";position:absolute;left:-40px;top:9px;width:10px;height:10px;border-radius:50%;background:var(--bg);box-shadow:0 0 0 2px var(--ink)}
.entry time{grid-column:1/-1;font:500 14px Archivo;font-stretch:90%;font-variant-numeric:tabular-nums;color:var(--muted)}
.kind{display:none}
.entry time::after{content:attr(data-kind)}
.entry h3{font:700 23px/1.2 Archivo;font-stretch:110%;letter-spacing:-.005em;margin:2px 0 8px}
.text{max-width:66ch;margin-bottom:12px}
.meta{display:flex;flex-wrap:wrap;align-items:center;gap:8px 20px;font-size:14.5px;color:var(--muted)}
.result{padding-top:30px}
.pal{padding-top:0}.pal h1{font-size:64px}
@media (max-width:760px){
.bar,.phases,.tabs,main{padding-inline:20px}.bar{flex-wrap:wrap;gap:12px 16px}.search{order:3;flex-basis:100%;max-width:none}
.tminus{margin-left:auto}.me{display:none}.phases li{font-size:0;padding-top:0}.phases li.now{font-size:12px;flex:2.5;padding-top:7px}
main{padding-block:36px 80px}.head{grid-template-columns:1fr}h1{font-size:54px}.lead{font-size:17px}
.grp,.day{grid-template-columns:1fr;gap:16px}.grp h2 .count{font-size:32px}
.pending{grid-template-columns:auto 1fr}.act{grid-column:1/-1}.act .btn{flex:1;justify-content:center}
.entries{padding-left:22px}.entry::before{left:-29px}.entry{grid-template-columns:1fr;padding-bottom:24px}.result{padding:8px 0 0}}
"""


def main() -> int:
    failed = False
    for direction in DIRECTIONS:
        r = report(direction)
        if r["failures"]:
            print("CONTRAST FAILURES", direction.key, r["failures"])
            failed = True
        out = HERE / direction.key
        out.mkdir(exist_ok=True)
        tokens = css_tokens(direction)
        css = CSS[direction.key]
        d = direction.key
        (out / "team.html").write_text(page(d, "Team", team(d), tokens, css), encoding="utf-8")
        log_html = log(d)
        if d == "mission-report":  # entry type sits after the time in this direction
            for _day, _date, entries in LOG:
                for entry in entries:
                    log_html = log_html.replace(
                        f"<time>{entry[0]}</time><div class=\"body\"><p class=\"kind\">{entry[1]}</p>",
                        f"<time data-kind=\" · {entry[1]}\">{entry[0]}</time><div class=\"body\"><p class=\"kind\">{entry[1]}</p>",
                        1,
                    )
        (out / "log.html").write_text(page(d, "Project log", log_html, tokens, css), encoding="utf-8")
        (out / "palette.html").write_text(
            page(d, "Palette", palette_page(direction), tokens, css), encoding="utf-8"
        )
        closest = ", ".join(f"{k} {v[0]:.3f} ({v[1]} / {v[2]})" for k, v in r["closest"].items())
        print(f"{d}: contrast {'FAIL' if r['failures'] else 'ok'}; closest {closest}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
