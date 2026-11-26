#!/usr/bin/env python3
"""
MediVoice - project report diagrams
===================================
Draws every analysis / design diagram used in the project report with
matplotlib and writes 200-dpi PNG files to ``docs/figures/``.

    python docs/diagrams.py            # draw all figures
    python docs/diagrams.py dfd1 erd   # draw only the named figures

The names used in the diagrams are taken from the real implementation so
that the DFD, ERD, table structures and modules stay synchronised:

* DFD processes  P1-P8  == code modules M1-M8 (see ``fig_modules``)
* DFD data stores D1-D8 == ERD entities == SQLite tables in ``schema.sql``

The script also exposes :func:`schedule`, the critical-path computation
used for both the Gantt chart and the PERT chart, so the report builder
can print exactly the same numbers.

Drawing approach: one figure inch == one data unit, so coordinates below
are in inches and font sizes are in points.
"""
import math
import sys
from datetime import date, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import (Circle, Ellipse, FancyBboxPatch, Polygon,  # noqa: E402
                                Rectangle)

OUT = Path(__file__).resolve().parent / "figures"

# ---------------------------------------------------------------------------
# Style
# ---------------------------------------------------------------------------
BLUE = "#0d47a1"          # outlines and arrows
TEXT = "#1a1a1a"
F_PROC = "#e3f2fd"        # process fill
F_ENT = "#fff3e0"         # external entity fill
F_STORE = "#e8f5e9"       # data store fill
F_REL = "#fce4ec"         # ERD relationship fill
F_ATTR = "#ffffff"
F_NOTE = "#fffde7"
ORANGE = "#ef6c00"        # critical path
GREY = "#607d8b"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})


def canvas(w, h):
    """Figure of ``w`` x ``h`` inches whose data units are inches."""
    fig = plt.figure(figsize=(w, h))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    return fig, ax


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name, dpi=200, facecolor="white")
    plt.close(fig)
    autocrop(OUT / name)
    print("  wrote", name)


def autocrop(path, pad=30):
    """Trim the white margin around a saved PNG (keeps ``pad`` pixels)."""
    from PIL import Image, ImageChops
    img = Image.open(path).convert("RGB")
    diff = ImageChops.difference(img, Image.new("RGB", img.size, (255, 255, 255)))
    bbox = diff.getbbox()
    if bbox:
        x0, y0, x1, y1 = bbox
        img.crop((max(x0 - pad, 0), max(y0 - pad, 0), min(x1 + pad, img.width),
                  min(y1 + pad, img.height))).save(path, dpi=(200, 200))


# ---------------------------------------------------------------------------
# Geometry helpers: every shape knows whether a point is inside it, so an
# arrow can be clipped exactly to the shape outline (bisection along a ray).
# ---------------------------------------------------------------------------
class Shape:
    def __init__(self, x, y):
        self.x, self.y = x, y

    @property
    def c(self):
        return (self.x, self.y)

    def inside(self, px, py):  # pragma: no cover - overridden
        raise NotImplementedError

    def border(self, toward, origin=None):
        """Point where the ray origin->toward leaves the shape."""
        ox, oy = origin or self.c
        dx, dy = toward[0] - ox, toward[1] - oy
        n = math.hypot(dx, dy) or 1.0
        dx, dy = dx / n, dy / n
        lo, hi = 0.0, 0.05
        while self.inside(ox + dx * hi, oy + dy * hi) and hi < 50:
            lo, hi = hi, hi * 2
        for _ in range(40):
            mid = (lo + hi) / 2
            if self.inside(ox + dx * mid, oy + dy * mid):
                lo = mid
            else:
                hi = mid
        return (ox + dx * hi, oy + dy * hi)

    # anchor helpers
    def top(self, dx=0):
        return self.border((self.x + dx, self.y + 99), (self.x + dx, self.y))

    def bottom(self, dx=0):
        return self.border((self.x + dx, self.y - 99), (self.x + dx, self.y))

    def left(self, dy=0):
        return self.border((self.x - 99, self.y + dy), (self.x, self.y + dy))

    def right(self, dy=0):
        return self.border((self.x + 99, self.y + dy), (self.x, self.y + dy))


class CircleS(Shape):
    def __init__(self, x, y, r):
        super().__init__(x, y)
        self.r = r

    def inside(self, px, py):
        return math.hypot(px - self.x, py - self.y) <= self.r


class BoxS(Shape):
    def __init__(self, x, y, w, h):
        super().__init__(x, y)
        self.w, self.h = w, h

    def inside(self, px, py):
        return abs(px - self.x) <= self.w / 2 and abs(py - self.y) <= self.h / 2


class DiamondS(BoxS):
    def inside(self, px, py):
        return abs(px - self.x) / (self.w / 2) + abs(py - self.y) / (self.h / 2) <= 1


class EllipseS(BoxS):
    def inside(self, px, py):
        return ((px - self.x) / (self.w / 2)) ** 2 + ((py - self.y) / (self.h / 2)) ** 2 <= 1


class PointS(Shape):
    def inside(self, px, py):
        return False

    def border(self, toward, origin=None):
        return self.c


def P(x, y):
    """A bare point usable wherever a shape is expected."""
    return PointS(x, y)


# ---------------------------------------------------------------------------
# Primitive drawing helpers
# ---------------------------------------------------------------------------
def text(ax, x, y, s, size=9, weight="normal", color=TEXT, ha="center", va="center",
         style="normal", z=6, bg=None, **kw):
    bbox = dict(boxstyle="round,pad=0.12", fc=bg, ec="none") if bg else None
    return ax.text(x, y, s, fontsize=size, fontweight=weight, color=color, ha=ha, va=va,
                   fontstyle=style, zorder=z, bbox=bbox, linespacing=1.15, **kw)


def box(ax, x, y, w, h, label="", fill=F_PROC, size=9, weight="normal", rounded=False,
        lw=1.3, ec=BLUE, dashed=False, z=3, label_color=TEXT):
    style = "round,pad=0,rounding_size=0.08" if rounded else "square,pad=0"
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle=style, fc=fill, ec=ec,
                                lw=lw, ls="--" if dashed else "-", zorder=z))
    if label:
        text(ax, x, y, label, size=size, weight=weight, color=label_color, z=z + 1)
    return BoxS(x, y, w, h)


def process(ax, x, y, pid, name, r=0.62, size=8.2):
    """DFD process (Yourdon/DeMarco notation): circle with number and name."""
    ax.add_patch(Circle((x, y), r, fc=F_PROC, ec=BLUE, lw=1.4, zorder=3))
    ax.plot([x - r * 0.80, x + r * 0.80], [y + r * 0.42, y + r * 0.42], color=BLUE, lw=0.9, zorder=4)
    text(ax, x, y + r * 0.66, pid, size=size, weight="bold", color=BLUE)
    text(ax, x, y - r * 0.12, name, size=size)
    return CircleS(x, y, r)


def entity(ax, x, y, name, w=1.4, h=0.62, size=9, dup=False):
    """DFD external entity (square); ``dup`` marks a duplicated entity."""
    ax.add_patch(Rectangle((x - w / 2 + 0.05, y - h / 2 - 0.05), w, h, fc="#d7ccc8", ec="none", zorder=2))
    s = box(ax, x, y, w, h, name, fill=F_ENT, size=size, weight="bold", lw=1.5)
    if dup:  # diagonal stroke in the lower-right corner
        ax.plot([x + w / 2 - 0.2, x + w / 2], [y - h / 2, y - h / 2 + 0.2], color=BLUE, lw=1.2, zorder=5)
    return s


def store(ax, x, y, sid, name, w=1.9, h=0.42, size=8.2, dup=False):
    """DFD data store: open-ended rectangle  |D1 | USERS ."""
    x0, x1, y0, y1 = x - w / 2, x + w / 2, y - h / 2, y + h / 2
    ax.add_patch(Rectangle((x0, y0), w, h, fc=F_STORE, ec="none", zorder=3))
    ax.plot([x1, x0, x0, x1], [y1, y1, y0, y0], color=BLUE, lw=1.4, zorder=4)
    idw = 0.42
    ax.plot([x0 + idw, x0 + idw], [y0, y1], color=BLUE, lw=1.0, zorder=4)
    if dup:
        ax.plot([x0 + 0.1, x0 + 0.1], [y0, y1], color=BLUE, lw=1.0, zorder=4)
    text(ax, x0 + idw / 2 + (0.04 if dup else 0), y, sid, size=size, weight="bold", color=BLUE)
    text(ax, (x0 + idw + x1) / 2, y, name, size=size)
    return BoxS(x, y, w, h)


def diamond(ax, x, y, label, w=1.3, h=0.62, fill=F_REL, size=8.2):
    ax.add_patch(Polygon([(x - w / 2, y), (x, y + h / 2), (x + w / 2, y), (x, y - h / 2)],
                         closed=True, fc=fill, ec=BLUE, lw=1.3, zorder=3))
    text(ax, x, y, label, size=size)
    return DiamondS(x, y, w, h)


def ellipse(ax, x, y, label, w=1.25, h=0.40, size=7.6, key=False, fill=F_ATTR, ec=BLUE):
    ax.add_patch(Ellipse((x, y), w, h, fc=fill, ec=ec, lw=1.0, zorder=3))
    t = text(ax, x, y, label, size=size)
    if key:  # underline primary key attribute
        t.set_text(label)
        fig = ax.figure
        fig.canvas.draw()
        bb = t.get_window_extent().transformed(ax.transData.inverted())
        ax.plot([bb.x0, bb.x1], [bb.y0 + 0.01, bb.y0 + 0.01], color=TEXT, lw=0.8, zorder=6)
    return EllipseS(x, y, w, h)


def line_path(ax, pts, color=BLUE, lw=1.2, ls="-", head=True, head_start=False, z=2,
              hollow=False, head_size=11):
    """Polyline; arrow head on the last segment (``-|>``)."""
    xs, ys = zip(*pts)
    if len(pts) > 2:
        ax.plot(xs[:-1], ys[:-1], color=color, lw=lw, ls=ls, zorder=z, solid_capstyle="butt")
    style = "-|>" if head else "-"
    if head and head_start:
        style = "<|-|>"
    ax.annotate("", xy=pts[-1], xytext=pts[-2], zorder=z,
                arrowprops=dict(arrowstyle=style, color=color, lw=lw, ls=ls,
                                mutation_scale=head_size, shrinkA=0, shrinkB=0,
                                fc="white" if hollow else color))
    if head_start and len(pts) > 2:  # start head on a multi-segment path
        ax.annotate("", xy=pts[0], xytext=pts[1], zorder=z,
                    arrowprops=dict(arrowstyle="-|>", color=color, lw=lw, mutation_scale=head_size,
                                    shrinkA=0, shrinkB=0))


def _point_at(pts, frac):
    seg = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    target = sum(seg) * frac
    for i, L in enumerate(seg):
        if target <= L or i == len(seg) - 1:
            t = 0 if L == 0 else min(target / L, 1)
            return (pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t,
                    pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t)
        target -= L
    return pts[-1]


def flow(ax, a, b, label=None, via=(), oa=(0, 0), ob=(0, 0), lpos=0.5, loff=(0, 0), size=7.2,
         color=BLUE, ls="-", head=True, both=False, lw=1.2, ha="center", hollow=False,
         label_color=None, head_size=11):
    """Labelled arrow from shape ``a`` to shape ``b``.

    ``via`` are intermediate way-points, ``oa`` / ``ob`` shift the start / end
    anchor inside the shapes (to draw parallel arrows), ``lpos`` is the label
    position along the path (0..1) and ``loff`` an extra label offset.
    """
    via = list(via)
    oa_pt = (a.x + oa[0], a.y + oa[1])
    ob_pt = (b.x + ob[0], b.y + ob[1])
    first = via[0] if via else ob_pt
    last = via[-1] if via else oa_pt
    start = a.border(first, oa_pt) if not isinstance(a, PointS) else a.c
    end = b.border(last, ob_pt) if not isinstance(b, PointS) else b.c
    pts = [start] + via + [end]
    line_path(ax, pts, color=color, lw=lw, ls=ls, head=head, head_start=both, hollow=hollow,
              head_size=head_size)
    if label:
        lx, ly = _point_at(pts, lpos)
        text(ax, lx + loff[0], ly + loff[1], label, size=size, bg="white", ha=ha,
             color=label_color or TEXT, z=7)
    return pts


def plain(ax, a, b, via=(), oa=(0, 0), ob=(0, 0), **kw):
    """Undirected connector (ERD lines, use-case associations)."""
    return flow(ax, a, b, via=via, oa=oa, ob=ob, head=False, **kw)


def actor(ax, x, y, name, s=1.0, size=9):
    """UML stick-figure actor whose feet are at ``y``."""
    k = dict(color=BLUE, lw=1.6, zorder=4)
    ax.add_patch(Circle((x, y + 1.0 * s), 0.13 * s, fc="white", ec=BLUE, lw=1.6, zorder=4))
    ax.plot([x, x], [y + 0.87 * s, y + 0.42 * s], **k)
    ax.plot([x - 0.28 * s, x + 0.28 * s], [y + 0.72 * s, y + 0.72 * s], **k)
    ax.plot([x, x - 0.24 * s], [y + 0.42 * s, y + 0.05 * s], **k)
    ax.plot([x, x + 0.24 * s], [y + 0.42 * s, y + 0.05 * s], **k)
    text(ax, x, y - 0.13, name, size=size, weight="bold")
    return BoxS(x, y + 0.55 * s, 0.7 * s, 1.25 * s)


def uml_class(ax, x, top, name, attrs=(), methods=(), w=2.5, stereo=None, size=7.4, fill="#f5f9ff",
              italic=False):
    """UML class box with name / attribute / operation compartments; returns BoxS."""
    lh = 0.17
    head = 0.30 + (0.16 if stereo else 0)
    h_attr = max(len(attrs), 1) * lh + 0.08 if attrs else 0.1
    h_meth = max(len(methods), 1) * lh + 0.08 if methods else 0.1
    h = head + h_attr + h_meth
    y0 = top - h
    ax.add_patch(Rectangle((x - w / 2, y0), w, h, fc=fill, ec=BLUE, lw=1.2, zorder=3))
    ax.plot([x - w / 2, x + w / 2], [top - head] * 2, color=BLUE, lw=0.9, zorder=4)
    ax.plot([x - w / 2, x + w / 2], [top - head - h_attr] * 2, color=BLUE, lw=0.9, zorder=4)
    if stereo:
        text(ax, x, top - 0.13, stereo, size=size - 0.4, style="italic")
        text(ax, x, top - 0.32, name, size=size + 0.6, weight="bold", style="italic" if italic else "normal")
    else:
        text(ax, x, top - head / 2, name, size=size + 0.6, weight="bold",
             style="italic" if italic else "normal")
    yy = top - head - 0.04 - lh / 2
    for a in attrs:
        text(ax, x - w / 2 + 0.07, yy, a, size=size, ha="left")
        yy -= lh
    yy = top - head - h_attr - 0.04 - lh / 2
    for m in methods:
        text(ax, x - w / 2 + 0.07, yy, m, size=size, ha="left")
        yy -= lh
    return BoxS(x, y0 + h / 2, w, h)


# ---------------------------------------------------------------------------
# Project schedule (critical path method) - shared by Gantt and PERT charts
# ---------------------------------------------------------------------------
PROJECT_START = date(2026, 6, 1)
ACTIVITIES = [
    ("A", "Requirement analysis & literature review", 7, []),
    ("B", "System design & architecture", 14, ["A"]),
    ("C", "Database & storage setup", 7, ["B"]),
    ("D", "User interface & upload module", 14, ["B"]),
    ("E", "Authentication & administration module", 10, ["C"]),
    ("F", "AI pipeline implementation", 28, ["C"]),
    ("G", "Report management & PDF export", 7, ["F"]),
    ("H", "Integration & UI testing", 14, ["D", "E", "G"]),
    ("I", "Security hardening", 7, ["H"]),
    ("J", "Performance optimisation", 7, ["H"]),
    ("K", "Documentation & project report", 10, ["I", "J"]),
]


def schedule():
    """Forward / backward pass of the critical path method.

    Returns a list of dicts with keys ``id, name, duration, deps, es, ef, ls,
    lf, slack, critical, start_date, end_date`` (days are counted from
    ``PROJECT_START`` = day 0; ``end_date`` is the last working day).
    """
    acts = {a: {"id": a, "name": n, "duration": d, "deps": deps} for a, n, d, deps in ACTIVITIES}
    order = [a for a, *_ in ACTIVITIES]  # already topologically sorted
    for a in order:
        act = acts[a]
        act["es"] = max((acts[d]["ef"] for d in act["deps"]), default=0)
        act["ef"] = act["es"] + act["duration"]
    finish = max(a["ef"] for a in acts.values())
    for a in reversed(order):
        succ = [s for s in order if a in acts[s]["deps"]]
        act = acts[a]
        act["lf"] = min((acts[s]["ls"] for s in succ), default=finish)
        act["ls"] = act["lf"] - act["duration"]
        act["slack"] = act["ls"] - act["es"]
        act["critical"] = act["slack"] == 0
        act["start_date"] = PROJECT_START + timedelta(days=act["es"])
        act["end_date"] = PROJECT_START + timedelta(days=act["ef"] - 1)
    return [acts[a] for a in order]


# ---------------------------------------------------------------------------
# 1. Layered architecture
# ---------------------------------------------------------------------------
def fig_architecture():
    fig, ax = canvas(10.4, 7.6)
    layers = [  # (y-centre, height, title, fill)
        (6.75, 1.05, "PRESENTATION LAYER", "#e3f2fd"),
        (5.15, 1.75, "APPLICATION LAYER  (Flask web server)", "#ede7f6"),
        (3.05, 1.65, "PROCESSING LAYER  (background pipeline thread)", "#e8f5e9"),
        (1.15, 1.30, "DATA LAYER", "#fff8e1"),
    ]
    L, R = 0.35, 7.35
    for y, h, title, fill in layers:
        ax.add_patch(FancyBboxPatch((L, y - h / 2), R - L, h, boxstyle="round,pad=0,rounding_size=0.1",
                                    fc=fill, ec=BLUE, lw=1.3, zorder=1))
        text(ax, L + 0.12, y + h / 2 - 0.17, title, size=8.5, weight="bold", color=BLUE, ha="left")

    # presentation tier
    for i, lab in enumerate(["Web browser\nHTML5 + Bootstrap 5",
                             "JavaScript (app.js)\nvalidation, upload, polling",
                             "MediaRecorder API\nin-browser recording"]):
        box(ax, 1.45 + i * 2.3, 6.6, 2.05, 0.55, lab, fill="white", size=8)

    # application tier: security band + blueprints
    box(ax, (L + R) / 2, 5.62, R - L - 0.3, 0.34,
        "Security layer:  login session  |  RBAC  |  CSRF token  |  CSP & security headers  |  audit",
        fill="#fce4ec", size=7.8)
    bw, step, x0 = 1.55, 1.72, 1.25
    app_boxes = []
    for i, lab in enumerate(["M1  auth\nlogin / RBAC", "M2  consultations\nupload & status",
                             "M7  reports\nsearch & download", "M8  admin\nusers & audit"]):
        app_boxes.append(box(ax, x0 + i * step, 4.82, bw, 0.62, lab, fill="white", size=7.8))

    # processing tier
    names = ["M3  Transcription\nWhisper (hi)", "M4  Translation\nWhisper (hi → en)",
             "M5  Medical NLP\nlexicon · ICD-10 · RxNorm", "M6  Report generator\ntemplate / Claude"]
    pboxes = [box(ax, x0 + i * step, 2.95, bw, 0.72, n, fill="white", size=7.4) for i, n in enumerate(names)]
    for a, b in zip(pboxes, pboxes[1:]):
        flow(ax, a, b)
    text(ax, (L + R) / 2, 2.4, "pipeline.py:  PENDING → TRANSCRIBED → TRANSLATED → ANALYZED → COMPLETED",
         size=7.3, style="italic", color=GREY)

    # data tier
    dl = [("SQLite database\nD1 USERS … D8 AUDIT_LOGS", 1.45),
          ("Encrypted file storage\n(Fernet / AES) - audio", 3.85),
          ("Whisper model cache\n(Hugging Face)", 6.15)]
    dboxes = [box(ax, x, 1.0, 2.1, 0.62, lab, fill="white", size=7.8) for lab, x in dl]

    # interactions between tiers
    flow(ax, P(3.75, 6.32), P(3.75, 5.79), both=True)
    text(ax, 3.9, 6.12, "HTTP requests / JSON responses", size=7.2, ha="left", bg="white")
    flow(ax, P(3.8, 4.5), P(3.8, 3.87))
    text(ax, 3.95, 4.18, "start_job(audio_id)", size=7.2, ha="left")
    # application tier reads/writes the database directly (left margin route)
    flow(ax, app_boxes[0], dboxes[0], via=[(0.18, 4.82), (0.18, 1.0)], oa=(0, 0), size=7)
    text(ax, 0.18, 3.0, "SQL", size=7, bg="white")
    # processing tier -> data tier
    flow(ax, P(1.45, 2.22), P(1.45, 1.32), both=True)
    text(ax, 1.6, 1.98, "stage results (D4–D7)", size=7, ha="left", bg="#fff8e1")
    flow(ax, P(3.85, 1.32), P(3.85, 2.22))
    text(ax, 4.0, 1.98, "decrypted audio", size=7, ha="left", bg="#fff8e1")
    flow(ax, P(6.15, 1.32), P(6.15, 2.22))
    text(ax, 6.3, 1.98, "model weights", size=7, ha="left", bg="#fff8e1")

    # optional cloud providers
    box(ax, 9.05, 3.6, 2.25, 3.6, "", fill="#fafafa", dashed=True, rounded=True, ec=GREY)
    text(ax, 9.05, 5.2, "Optional cloud providers", size=8.3, weight="bold", color=GREY)
    text(ax, 9.05, 4.95, "(selected in .env)", size=7.4, color=GREY, style="italic")
    for i, lab in enumerate(["Amazon Transcribe", "Amazon Translate", "Amazon Comprehend\nMedical",
                             "Claude API /\nAmazon Bedrock"]):
        box(ax, 9.05, 4.45 - i * 0.78, 1.95, 0.56, lab, fill="white", size=7.8, ec=GREY)
    flow(ax, P(R, 2.95), P(7.93, 2.95), ls="--", color=GREY, both=True)
    text(ax, 7.64, 3.12, "HTTPS", size=6.8, color=GREY)
    save(fig, "fig_architecture.png")


# ---------------------------------------------------------------------------
# 2. Context diagram (DFD level 0)
# ---------------------------------------------------------------------------
def fig_dfd0():
    fig, ax = canvas(9.6, 6.2)
    sys_ = CircleS(4.8, 3.1, 1.25)
    ax.add_patch(Circle(sys_.c, sys_.r, fc=F_PROC, ec=BLUE, lw=1.8, zorder=3))
    ax.plot([4.8 - 1.0, 4.8 + 1.0], [3.62, 3.62], color=BLUE, lw=1.0, zorder=4)
    text(ax, 4.8, 3.9, "0", size=11, weight="bold", color=BLUE)
    text(ax, 4.8, 3.05, "MediVoice\nSystem", size=11, weight="bold")

    doc = entity(ax, 1.0, 3.1, "DOCTOR", w=1.5)
    adm = entity(ax, 8.6, 3.1, "ADMINISTRATOR", w=1.75)
    pat = entity(ax, 4.8, 5.65, "PATIENT", w=1.5)

    flow(ax, doc, sys_, "login credentials\npatient details\nconsultation audio / text\nsearch criteria, review sign-off",
         oa=(0, 0.2), ob=(0, 0.55), lpos=0.42, loff=(0, 0.62), size=7.3)
    flow(ax, sys_, doc, "processing status\nmedical report (PDF / JSON / HTML)\nconsultation history",
         oa=(0, -0.55), ob=(0, -0.2), lpos=0.58, loff=(0, -0.52), size=7.3)
    flow(ax, adm, sys_, "login credentials\nuser account details\npassword reset",
         oa=(0, 0.2), ob=(0, 0.55), lpos=0.45, loff=(0, 0.5), size=7.3)
    flow(ax, sys_, adm, "user list\naudit report\nsystem settings",
         oa=(0, -0.55), ob=(0, -0.2), lpos=0.55, loff=(0, -0.45), size=7.3)
    flow(ax, pat, sys_, "spoken consultation\n(recorded by doctor)", oa=(-0.35, 0), ob=(-0.35, 0),
         lpos=0.5, loff=(-0.95, 0), size=7.3)
    flow(ax, sys_, pat, "printed report /\nprescription", oa=(0.35, 0), ob=(0.35, 0),
         lpos=0.5, loff=(0.85, 0), size=7.3)
    save(fig, "fig_dfd0.png")


# ---------------------------------------------------------------------------
# 3. DFD level 1
# ---------------------------------------------------------------------------
def fig_dfd1():
    fig, ax = canvas(12.6, 10.6)
    s = 7.0  # label font size
    # external entities
    doc = entity(ax, 0.95, 7.6, "DOCTOR")
    pat = entity(ax, 0.95, 4.75, "PATIENT")
    doc2 = entity(ax, 0.95, 2.55, "DOCTOR", dup=True)
    pat2 = entity(ax, 0.95, 0.75, "PATIENT", dup=True)
    adm = entity(ax, 11.55, 8.75, "ADMINISTRATOR", w=1.75)

    # processes
    p1 = process(ax, 3.4, 8.75, "P1", "Authenticate &\nAuthorise User")
    p8 = process(ax, 9.2, 8.75, "P8", "Administer\nUsers & Audit")
    p2 = process(ax, 3.2, 5.75, "P2", "Register Patient\n& Upload Audio")
    p3 = process(ax, 6.2, 5.75, "P3", "Transcribe\nSpeech")
    p4 = process(ax, 9.2, 5.75, "P4", "Translate to\nEnglish")
    p5 = process(ax, 11.4, 2.75, "P5", "Extract Medical\nEntities")
    p6 = process(ax, 8.0, 2.55, "P6", "Generate\nReport")
    p7 = process(ax, 4.6, 2.55, "P7", "Manage &\nDeliver Reports")

    # data stores
    d1 = store(ax, 6.3, 9.55, "D1", "USERS")
    d8 = store(ax, 6.3, 8.0, "D8", "AUDIT_LOGS")
    d2 = store(ax, 2.55, 4.05, "D2", "PATIENTS")
    d3 = store(ax, 4.7, 4.05, "D3", "AUDIO_FILES")
    d3b = store(ax, 9.2, 7.25, "D3", "AUDIO_FILES", dup=True)
    d4 = store(ax, 7.75, 4.45, "D4", "TRANSCRIPTS")
    d5 = store(ax, 11.3, 4.45, "D5", "TRANSLATIONS", w=2.0)
    d2b = store(ax, 9.75, 3.75, "D2", "PATIENTS", dup=True, w=1.75)
    d6 = store(ax, 9.75, 1.15, "D6", "ANALYSES /\nMEDICAL_ENTITIES", w=2.35, h=0.55, size=7.4)
    d7 = store(ax, 6.3, 1.15, "D7", "REPORTS")
    d8b = store(ax, 4.6, 0.45, "D8", "AUDIT_LOGS", dup=True)
    text(ax, 5.15, 3.62, "(+ encrypted audio file\n in secure storage)", size=6.5, style="italic", color=GREY, ha="left")

    # --- P1 authentication
    flow(ax, doc, p1, "login\ncredentials", oa=(0.2, 0.18), ob=(-0.2, 0.15), lpos=0.45, loff=(-0.35, 0.25), size=s)
    flow(ax, p1, doc, "session /\naccess decision", oa=(-0.1, -0.25), ob=(0.45, -0.05), lpos=0.55, loff=(0.4, -0.25), size=s)
    flow(ax, adm, p1, "login credentials", via=[(11.55, 10.3), (3.4, 10.3)], lpos=0.5, size=s)
    flow(ax, d1, p1, "user record", oa=(-0.3, 0.05), ob=(0.1, 0.25), lpos=0.5, loff=(0, 0.16), size=s)
    flow(ax, p1, d1, "failed attempts,\nlast login", oa=(0.2, -0.1), ob=(-0.6, -0.1), lpos=0.62, loff=(0.0, -0.32), size=s)
    flow(ax, p1, d8, "login events", oa=(0, -0.3), ob=(-0.3, 0), lpos=0.5, loff=(0, -0.16), size=s)

    # --- P8 administration
    flow(ax, adm, p8, "user details,\npassword reset", oa=(0, 0.15), ob=(0, 0.15), lpos=0.5, loff=(0, 0.3), size=s)
    flow(ax, p8, adm, "user list,\naudit report", oa=(0, -0.2), ob=(0, -0.2), lpos=0.5, loff=(0, -0.3), size=s)
    flow(ax, p8, d1, "user accounts", oa=(-0.1, 0.25), ob=(0.3, 0), lpos=0.5, loff=(0, 0.16), size=s)
    flow(ax, d8, p8, "audit entries", oa=(0.3, 0), ob=(0, -0.3), lpos=0.5, loff=(0, -0.16), size=s)

    # --- P2 registration & upload
    flow(ax, doc, p2, "patient details,\nconsultation audio / text", oa=(0.3, -0.1), ob=(-0.25, 0.25), lpos=0.5, loff=(0.95, 0.1), size=s)
    flow(ax, pat, p2, "spoken\nconsultation\n(recorded)", lpos=0.45, loff=(-0.05, 0.42), size=s)
    flow(ax, p2, d2, "patient record", oa=(-0.2, 0), ob=(0.2, 0), lpos=0.5, loff=(-0.55, 0), size=s)
    flow(ax, p2, d3, "audio metadata", oa=(0.25, 0), ob=(-0.2, 0), lpos=0.45, loff=(0.55, 0.05), size=s)
    flow(ax, p2, d8, "upload event", oa=(0.3, 0.3), ob=(-0.5, 0), lpos=0.45, loff=(-0.05, 0.12), size=s)

    # --- P3 / P4 speech
    flow(ax, d3, p3, "audio file", oa=(0.4, 0), ob=(-0.25, 0), lpos=0.5, loff=(0.45, -0.05), size=s)
    flow(ax, p3, d4, "Hindi transcript", oa=(0.2, 0), ob=(-0.2, 0), lpos=0.45, loff=(0.62, 0.05), size=s)
    flow(ax, d4, p4, "transcript", oa=(0.3, 0), ob=(-0.3, -0.2), lpos=0.5, loff=(0.4, -0.07), size=s)
    flow(ax, d3b, p4, "audio file", lpos=0.5, loff=(0.38, 0), size=s)
    flow(ax, p4, d5, "English\ntranslation", oa=(0.25, -0.1), ob=(-0.3, 0), lpos=0.5, loff=(0.5, 0.1), size=s)

    # --- P5 analysis
    flow(ax, d5, p5, "English text", ob=(0, 0), lpos=0.5, loff=(0.45, 0), size=s)
    flow(ax, p5, d2b, "demographics", oa=(-0.2, 0.2), ob=(0.5, 0), lpos=0.5, loff=(-0.5, -0.2), size=s)
    flow(ax, p5, d6, "coded entities,\nde-identified text", oa=(-0.1, -0.2), ob=(0.6, 0), lpos=0.5, loff=(0.6, -0.15), size=s)

    # --- P6 report
    flow(ax, d2b, p6, "patient details", oa=(-0.4, 0), ob=(0.2, 0.2), lpos=0.5, loff=(-0.55, 0.0), size=s)
    flow(ax, d6, p6, "entities", oa=(-0.6, 0), ob=(0.2, -0.2), lpos=0.5, loff=(0.12, -0.14), size=s)
    flow(ax, p6, d7, "report JSON", oa=(-0.2, -0.2), ob=(0.5, 0), lpos=0.5, loff=(0.15, -0.15), size=s)
    flow(ax, p6, d8b, "report-generated\nevent", via=[(8.0, 0.45)], lpos=0.62, loff=(0.0, 0.0), size=s)

    # --- P7 delivery
    flow(ax, d3, p7, "consultation\nstatus", oa=(-0.1, 0), ob=(0.0, 0), lpos=0.45, loff=(-0.48, 0), size=s)
    flow(ax, d7, p7, "report", oa=(-0.5, 0), ob=(0.2, -0.2), lpos=0.5, loff=(0.05, -0.15), size=s)
    flow(ax, doc2, p7, "search criteria,\nreview sign-off", oa=(0, 0.15), ob=(0, 0.15), lpos=0.5, loff=(0, 0.3), size=s)
    flow(ax, p7, doc2, "status, history,\nreport PDF / JSON / HTML", oa=(0, -0.2), ob=(0, -0.15), lpos=0.5, loff=(0, -0.33), size=s)
    flow(ax, p7, pat2, "printed report", oa=(-0.3, -0.3), lpos=0.5, loff=(0.25, -0.12), size=s)
    flow(ax, p7, d8b, "view / download\nevents", oa=(0, 0), lpos=0.5, loff=(-0.62, 0), size=s)
    save(fig, "fig_dfd1.png")


# ---------------------------------------------------------------------------
# 4. DFD level 2 - AI processing (P3 - P6)
# ---------------------------------------------------------------------------
def fig_dfd2_processing():
    fig, ax = canvas(12.6, 8.8)
    s = 7.0
    r = 0.6
    d3 = store(ax, 1.25, 7.5, "D3", "AUDIO_FILES")
    p31 = process(ax, 3.55, 7.5, "3.1", "Decrypt &\ndecode audio", r=r)
    p32 = process(ax, 6.1, 7.5, "3.2", "Run Whisper\nASR", r=r)
    d4 = store(ax, 8.8, 7.5, "D4", "TRANSCRIPTS")
    p41 = process(ax, 6.1, 5.6, "4.1", "Whisper speech\ntranslation", r=r)
    d5 = store(ax, 8.8, 5.6, "D5", "TRANSLATIONS", w=2.0)
    k1 = store(ax, 11.5, 7.5, "K1", "LEXICON\n(ICD-10 / RxNorm)", w=1.95, h=0.55, size=7.2)
    p51 = process(ax, 11.4, 5.6, "5.1", "Sentence\nsegmentation", r=r)
    p52 = process(ax, 11.4, 3.65, "5.2", "Lexicon matching\n& coding", r=r)
    p53 = process(ax, 8.8, 3.65, "5.3", "Negation &\ndosage parsing", r=r)
    d6 = store(ax, 6.1, 3.65, "D6", "ANALYSES /\nMEDICAL_ENTITIES", w=2.3, h=0.55, size=7.2)
    p54 = process(ax, 3.55, 4.6, "5.4", "PHI detection\n& masking", r=r)
    d2 = store(ax, 1.25, 3.3, "D2", "PATIENTS")
    p61 = process(ax, 3.55, 1.45, "6.1", "Assemble report\nsections", r=r)
    p62 = process(ax, 6.1, 1.45, "6.2", "Validate /\nfallback", r=r)
    p63 = process(ax, 8.65, 1.45, "6.3", "Store\nreport", r=r)
    d7 = store(ax, 11.4, 1.45, "D7", "REPORTS")
    k1b = store(ax, 1.25, 1.45, "K1", "LEXICON\n(care advice)", w=1.85, h=0.55, size=7.2, dup=True)

    flow(ax, d3, p31, "encrypted audio\n(stored_path)", lpos=0.5, loff=(0, 0.3), size=s)
    flow(ax, p31, p32, "decoded temp\naudio", lpos=0.5, loff=(0, 0.3), size=s)
    flow(ax, p32, d4, "Hindi transcript", lpos=0.5, loff=(0, 0.2), size=s)
    flow(ax, p31, p41, "decoded temp audio", via=[(3.55, 5.6)], lpos=0.7, loff=(0, 0.17), size=s)
    flow(ax, p41, d5, "English translation", lpos=0.5, loff=(0, 0.2), size=s)
    flow(ax, d5, p51, "English text", lpos=0.5, loff=(0, 0.17), size=s)
    flow(ax, p51, p52, "sentences", lpos=0.5, loff=(0.45, 0), size=s)
    flow(ax, k1, p52, "terms,\ncodes", via=[(12.3, 3.65)], oa=(0.8, 0), lpos=0.45, loff=(0.0, 0), size=s)
    flow(ax, p52, p53, "candidate\nentities", lpos=0.5, loff=(0, 0.3), size=s)
    flow(ax, p53, d6, "coded entities\n(+ negation, dosage)", lpos=0.5, loff=(0, 0.42), size=s)
    flow(ax, d5, p54, "English text", oa=(-0.7, 0), via=[(8.1, 4.62)], lpos=0.6, loff=(0, 0.15), size=s)
    flow(ax, p54, d6, "masked text,\nPHI items", oa=(0.3, -0.2), ob=(-0.6, 0.1), lpos=0.5, loff=(0.45, 0.22), size=s)
    flow(ax, p54, d2, "demographics\n(name, age, gender)", oa=(-0.2, -0.2), lpos=0.45, loff=(-0.2, 0.32), size=s)
    flow(ax, d6, p61, "coded entities", oa=(-0.4, 0), lpos=0.5, loff=(0.55, 0.0), size=s)
    flow(ax, d2, p61, "patient details", lpos=0.5, loff=(-0.25, -0.16), size=s)
    flow(ax, k1b, p61, "care advice,\nred flags", lpos=0.5, loff=(0, 0.3), size=s)
    flow(ax, p61, p62, "draft report", lpos=0.5, loff=(0, 0.17), size=s)
    flow(ax, p62, p63, "validated\nreport", lpos=0.5, loff=(0, 0.3), size=s)
    flow(ax, p63, d7, "report JSON", lpos=0.5, loff=(0, 0.17), size=s)
    save(fig, "fig_dfd2_processing.png")


# ---------------------------------------------------------------------------
# 5. DFD level 2 - P1 authentication
# ---------------------------------------------------------------------------
def fig_dfd2_auth():
    fig, ax = canvas(11.2, 7.0)
    s = 7.0
    r = 0.6
    user = entity(ax, 1.05, 5.6, "DOCTOR /\nADMINISTRATOR", w=1.7, h=0.75, size=8.5)
    p11 = process(ax, 3.4, 5.6, "1.1", "Validate\ncredentials", r=r)
    p12 = process(ax, 5.7, 5.6, "1.2", "Check\nlock-out", r=r)
    p13 = process(ax, 8.0, 5.6, "1.3", "Verify scrypt\nhash", r=r)
    p14 = process(ax, 10.25, 5.6, "1.4", "Create\nsession", r=r)
    p15 = process(ax, 7.0, 1.85, "1.5", "Record failure\n/ lock", r=r)
    p16 = process(ax, 2.3, 1.65, "1.6", "Authorise\nrequest (RBAC)", r=r)
    d1 = store(ax, 7.0, 3.95, "D1", "USERS")
    d1b = store(ax, 10.2, 3.95, "D1", "USERS", dup=True, w=1.5)
    d8 = store(ax, 9.55, 0.6, "D8", "AUDIT_LOGS")
    d1c = store(ax, 3.5, 0.45, "D1", "USERS", dup=True, w=1.6)
    d8c = store(ax, 1.05, 0.45, "D8", "AUDIT_LOGS", dup=True, w=1.85)
    other = box(ax, 2.3, 3.25, 1.6, 0.5, "P2 – P8\n(protected pages)", fill="#f5f5f5", size=7.3, dashed=True)

    # login sequence (top row)
    flow(ax, user, p11, "e-mail,\npassword", oa=(0, 0.12), ob=(0, 0.12), lpos=0.5, loff=(0.05, 0.27), size=s)
    flow(ax, p11, user, "input error", oa=(0, -0.2), ob=(0, -0.2), lpos=0.5, loff=(0, -0.15), size=s)
    flow(ax, p11, p12, "valid e-mail", lpos=0.5, loff=(0, 0.17), size=s)
    flow(ax, p12, p13, "not locked", lpos=0.5, loff=(0, 0.17), size=s)
    flow(ax, p13, p14, "hash\nmatches", lpos=0.5, loff=(0, 0.3), size=s)
    flow(ax, d1, p12, "locked_until", oa=(-0.6, 0), lpos=0.5, loff=(-0.05, 0.1), size=s)
    flow(ax, d1, p13, "password_hash,\nis_active", oa=(0.6, 0), lpos=0.5, loff=(0.05, 0.1), size=s)
    # failure branch
    flow(ax, p12, p15, "locked", oa=(0, 0), via=[(5.7, 2.05)], ob=(0, 0.2), lpos=0.55, loff=(-0.3, 0), size=s)
    flow(ax, p13, p15, "mismatch", via=[(8.2, 2.05)],
         oa=(0.2, 0), ob=(0, 0.2), lpos=0.35, loff=(0.38, 0), size=s)
    flow(ax, p15, d1, "failed_attempts,\nlocked_until", lpos=0.5, loff=(0.62, 0), size=s)
    flow(ax, p15, d8, "LOGIN_FAILED /\nLOGIN_LOCKED", oa=(0.3, -0.3), lpos=0.5, loff=(-0.15, -0.3), size=s)
    flow(ax, p15, user, "error message", oa=(0, -0.2), via=[(4.45, 1.65), (4.45, 4.75), (1.05, 4.75)],
         lpos=0.82, loff=(0, 0.15), size=s)
    # success branch
    flow(ax, p14, d1b, "reset counter,\nlast_login", oa=(-0.05, 0), lpos=0.5, loff=(-0.6, 0), size=s)
    flow(ax, p14, d8, "LOGIN_SUCCESS", oa=(0.3, 0), via=[(11.12, 5.6), (11.12, 0.6)], lpos=0.55,
         loff=(-0.05, 0), size=s)
    flow(ax, p14, user, "session cookie", via=[(10.25, 6.75), (1.05, 6.75)], lpos=0.5, loff=(0, 0.15), size=s)
    # authorisation of every later request
    flow(ax, other, p16, "request +\nsession", oa=(-0.3, 0), ob=(-0.3, 0), lpos=0.5, loff=(-0.5, 0), size=s)
    flow(ax, p16, other, "granted /\n403 denied", oa=(0.3, 0), ob=(0.3, 0), lpos=0.5, loff=(0.55, 0), size=s)
    flow(ax, d1c, p16, "role,\nis_active", lpos=0.5, loff=(0.4, 0.05), size=s)
    flow(ax, p16, d8c, "ACCESS_DENIED", lpos=0.5, loff=(-0.55, 0.05), size=s)
    save(fig, "fig_dfd2_auth.png")


# ---------------------------------------------------------------------------
# 6. ER diagram (Chen notation)
# ---------------------------------------------------------------------------
def fig_erd():
    fig, ax = canvas(13.4, 9.0)
    o = 0.45  # left margin
    ew, eh = 1.45, 0.55

    def ent(x, y, n):
        return box(ax, x, y, ew, eh, n, fill=F_ENT, size=8.6, weight="bold", lw=1.6)

    patient = ent(o + 0.85, 7.25, "PATIENT")
    user = ent(o + 4.6, 7.25, "USER")
    audit = ent(o + 8.4, 7.25, "AUDIT_LOG")
    report = ent(o + 11.9, 7.25, "REPORT")
    audio = ent(o + 0.85, 4.2, "AUDIO_FILE")
    transcript = ent(o + 4.35, 4.2, "TRANSCRIPT")
    translation = ent(o + 8.1, 4.2, "TRANSLATION")
    analysis = ent(o + 11.9, 4.2, "ANALYSIS")
    medent = ent(o + 11.9, 1.25, "MEDICAL_ENTITY")
    medent.w = 1.6

    r_reg = diamond(ax, o + 2.7, 7.25, "registers")
    r_perf = diamond(ax, o + 6.5, 7.25, "performs")
    r_rev = diamond(ax, o + 10.15, 8.45, "reviews")
    r_has = diamond(ax, o + 0.85, 5.75, "has")
    r_upl = diamond(ax, o + 2.75, 5.75, "uploads")
    r_prod = diamond(ax, o + 2.6, 4.2, "produces")
    r_tr = diamond(ax, o + 6.2, 4.2, "translated\nto", h=0.7)
    r_an = diamond(ax, o + 10.0, 4.2, "analysed\ninto", h=0.7)
    r_gen = diamond(ax, o + 11.9, 5.75, "generates")
    r_con = diamond(ax, o + 11.9, 2.7, "contains")

    def rel(e1, r, e2, c1, c2, via1=(), via2=(), p1=0.25, p2=0.75, d1=(0.13, 0.13), d2=(0.13, 0.13),
            partial2=False):
        pts1 = plain(ax, e1, r, via=via1)
        pts2 = plain(ax, r, e2, via=via2, ls="--" if partial2 else "-")
        a = _point_at(pts1, p1)
        b = _point_at(pts2, p2)
        text(ax, a[0] + d1[0], a[1] + d1[1], c1, size=8.5, weight="bold", color=ORANGE)
        text(ax, b[0] + d2[0], b[1] + d2[1], c2, size=8.5, weight="bold", color=ORANGE)

    rel(user, r_reg, patient, "1", "N", d1=(0, 0.16), d2=(0, 0.16))
    rel(user, r_perf, audit, "1", "N", d1=(0, 0.16), d2=(0, 0.16))
    rel(user, r_rev, report, "1", "N", via1=[(user.x, 8.45)], via2=[(report.x, 8.45)], p1=0.3, p2=0.85,
        d1=(0.13, 0), d2=(0.13, 0), partial2=True)
    rel(patient, r_has, audio, "1", "N", d1=(0.14, 0), d2=(0.14, 0))
    rel(user, r_upl, audio, "1", "N", p1=0.3, p2=0.7, d1=(0.15, 0.1), d2=(0.15, 0.1))
    rel(audio, r_prod, transcript, "1", "1", d1=(0, 0.16), d2=(0, 0.16))
    rel(transcript, r_tr, translation, "1", "1", d1=(0, 0.16), d2=(0, 0.16))
    rel(translation, r_an, analysis, "1", "1", d1=(0, 0.16), d2=(0, 0.16))
    rel(analysis, r_gen, report, "1", "1", d1=(0.14, 0), d2=(0.14, 0))
    rel(analysis, r_con, medent, "1", "N", d1=(0.14, 0), d2=(0.14, 0))

    def attrs(e, items):
        for (dx, dy, label, key) in items:
            el = ellipse(ax, e.x + dx, e.y + dy, label, key=key, w=max(1.05, 0.085 * len(label) + 0.35))
            plain(ax, el, e, lw=0.9)

    attrs(patient, [(-0.55, 0.85, "patient_id", True), (0.75, 0.85, "full_name", False),
                    (-0.6, -0.75, "age", False), (0.75, -0.72, "gender", False)])
    attrs(user, [(-0.85, 0.85, "user_id", True), (0.85, 0.85, "email", False),
                 (0.35, -0.85, "full_name", False), (1.55, -0.62, "role", False)])
    attrs(audit, [(-0.75, 0.85, "log_id", True), (0.8, 0.85, "action", False),
                  (0.0, -0.8, "logged_at", False)])
    attrs(report, [(-1.05, -0.7, "report_id", True), (-0.85, 0.82, "is_reviewed", False),
                   (-1.6, 0.0, "report_json", False)])
    attrs(audio, [(-0.45, -0.85, "audio_id", True), (0.95, -0.85, "status", False),
                  (0.3, -1.42, "stored_path", False)])
    attrs(transcript, [(-0.55, -0.85, "transcript_id", True), (0.8, -1.35, "transcript_text", False)])
    attrs(translation, [(-0.75, -0.85, "translation_id", True), (0.7, -1.35, "translated_text", False)])
    attrs(analysis, [(-1.2, -0.85, "analysis_id", True), (-1.25, 0.7, "phi_count", False)])
    attrs(medent, [(-1.5, 0.35, "entity_id", True), (-1.75, -0.25, "category", False),
                   (-1.05, -0.78, "code", False), (0.25, -0.85, "code_system", False)])

    # legend
    lx, ly = o + 4.6, 1.3
    box(ax, lx, ly, 0.9, 0.36, "ENTITY", fill=F_ENT, size=7.4, weight="bold")
    diamond(ax, lx + 1.35, ly, "relationship", w=1.35, h=0.42, size=7)
    ellipse(ax, lx + 2.85, ly, "attribute", w=1.05, h=0.36, size=7.2)
    ellipse(ax, lx + 4.05, ly, "primary_key", w=1.15, h=0.36, size=7.2, key=True)
    text(ax, lx - 0.55, ly - 0.55, "1 / N = cardinality    - - -  partial (optional) participation",
         size=7.4, ha="left", color=GREY)
    save(fig, "fig_erd.png")


# ---------------------------------------------------------------------------
# 7. Relational schema / referential integrity diagram
# ---------------------------------------------------------------------------
TABLES = {
    "users": [("user_id", "INTEGER", "PK"), ("full_name", "VARCHAR(100)", ""), ("email", "VARCHAR(120)", "UQ"),
              ("password_hash", "VARCHAR(255)", ""), ("role", "VARCHAR(10)", ""), ("is_active", "INTEGER", ""),
              ("failed_attempts", "INTEGER", ""), ("locked_until", "TIMESTAMP", ""),
              ("created_at", "TIMESTAMP", ""), ("last_login", "TIMESTAMP", "")],
    "patients": [("patient_id", "VARCHAR(8)", "PK"), ("full_name", "VARCHAR(100)", ""), ("age", "INTEGER", ""),
                 ("gender", "VARCHAR(10)", ""), ("created_by", "INTEGER", "FK"), ("created_at", "TIMESTAMP", "")],
    "audit_logs": [("log_id", "INTEGER", "PK"), ("user_id", "INTEGER", "FK"), ("action", "VARCHAR(40)", ""),
                   ("entity_type", "VARCHAR(20)", ""), ("entity_id", "VARCHAR(20)", ""),
                   ("ip_address", "VARCHAR(45)", ""), ("details", "TEXT", ""), ("logged_at", "TIMESTAMP", "")],
    "audio_files": [("audio_id", "INTEGER", "PK"), ("patient_id", "VARCHAR(8)", "FK"), ("user_id", "INTEGER", "FK"),
                    ("original_filename", "VARCHAR(255)", ""), ("stored_path", "VARCHAR(255)", "UQ"),
                    ("file_format", "VARCHAR(8)", ""), ("file_size_bytes", "INTEGER", ""),
                    ("duration_seconds", "REAL", ""), ("is_encrypted", "INTEGER", ""), ("status", "VARCHAR(12)", ""),
                    ("error_message", "TEXT", ""), ("uploaded_at", "TIMESTAMP", ""), ("completed_at", "TIMESTAMP", "")],
    "transcripts": [("transcript_id", "INTEGER", "PK"), ("audio_id", "INTEGER", "FK,UQ"),
                    ("language_code", "VARCHAR(5)", ""), ("transcript_text", "TEXT", ""), ("engine", "VARCHAR(30)", ""),
                    ("created_at", "TIMESTAMP", "")],
    "translations": [("translation_id", "INTEGER", "PK"), ("transcript_id", "INTEGER", "FK,UQ"),
                     ("source_language", "VARCHAR(5)", ""), ("target_language", "VARCHAR(5)", ""),
                     ("translated_text", "TEXT", ""), ("engine", "VARCHAR(30)", ""), ("created_at", "TIMESTAMP", "")],
    "analyses": [("analysis_id", "INTEGER", "PK"), ("translation_id", "INTEGER", "FK,UQ"), ("engine", "VARCHAR(30)", ""),
                 ("phi_count", "INTEGER", ""), ("masked_text", "TEXT", ""), ("created_at", "TIMESTAMP", "")],
    "medical_entities": [("entity_id", "INTEGER", "PK"), ("analysis_id", "INTEGER", "FK"), ("category", "VARCHAR(20)", ""),
                         ("entity_text", "VARCHAR(200)", ""), ("code_system", "VARCHAR(10)", ""), ("code", "VARCHAR(20)", ""),
                         ("description", "VARCHAR(200)", ""), ("attribute", "VARCHAR(100)", ""), ("is_negated", "INTEGER", ""),
                         ("confidence", "REAL", "")],
    "reports": [("report_id", "INTEGER", "PK"), ("analysis_id", "INTEGER", "FK,UQ"), ("report_json", "TEXT", ""),
                ("generator", "VARCHAR(30)", ""), ("processing_seconds", "REAL", ""), ("is_reviewed", "INTEGER", ""),
                ("reviewed_by", "INTEGER", "FK"), ("created_at", "TIMESTAMP", "")],
}
STORE_ID = {"users": "D1", "patients": "D2", "audio_files": "D3", "transcripts": "D4", "translations": "D5",
            "analyses": "D6", "medical_entities": "D6", "reports": "D7", "audit_logs": "D8"}


def fig_schema():
    import matplotlib.patheffects as pe
    fig, ax = canvas(12.7, 10.4)
    rh, tw = 0.215, 2.95
    pos = {"users": (1.85, 10.0), "patients": (1.85, 7.0), "audit_logs": (1.85, 4.95),
           "audio_files": (6.25, 10.0), "transcripts": (6.25, 6.4), "translations": (6.25, 4.45),
           "analyses": (10.6, 10.0), "medical_entities": (10.6, 8.0), "reports": (10.6, 5.25)}
    rows = {}  # (table, column) -> (y, x_left, x_right)
    for t, cols in TABLES.items():
        x, top = pos[t]
        x0 = x - tw / 2
        h = rh * (len(cols) + 1)
        ax.add_patch(Rectangle((x0, top - h), tw, h, fc="white", ec=BLUE, lw=1.3, zorder=3))
        ax.add_patch(Rectangle((x0, top - rh), tw, rh, fc=BLUE, ec=BLUE, lw=1.3, zorder=3))
        text(ax, x0 + 0.08, top - rh / 2, t, size=8.3, weight="bold", color="white", ha="left")
        text(ax, x0 + tw - 0.08, top - rh / 2, STORE_ID[t], size=7.6, weight="bold", color="#bbdefb", ha="right")
        for i, (c, typ, k) in enumerate(cols):
            y = top - rh * (i + 1.5)
            if i % 2:
                ax.add_patch(Rectangle((x0, y - rh / 2), tw, rh, fc="#f3f7fd", ec="none", zorder=3))
            kc = ORANGE if "PK" in k else ("#2e7d32" if "FK" in k else GREY)
            text(ax, x0 + 0.06, y, k, size=6.6, weight="bold", color=kc, ha="left")
            text(ax, x0 + 0.5, y, c, size=7.3, weight="bold" if "PK" in k else "normal", ha="left")
            text(ax, x0 + tw - 0.07, y, typ, size=6.6, color=GREY, ha="right")
            rows[(t, c)] = (y, x0, x0 + tw)

    halo = [pe.Stroke(linewidth=4.5, foreground="white"), pe.Normal()]
    drawn_one = set()

    def fk(child, col, parent, pcol, route, dy_end=0.0, n_label="N"):
        """Draw FK child.col -> parent.pcol.  ``route`` = list of x / y way-point
        instructions: ('x', value) moves horizontally, ('y', value) vertically."""
        yc, cl, cr = rows[(child, col)]
        yp, pl, pr = rows[(parent, pcol)]
        side_c, side_p = route[0], route[-1]
        start = (cl if side_c == "L" else cr, yc)
        end = (pl if side_p == "L" else pr, yp + dy_end)
        pts = [start]
        cur = list(start)
        for kind, v in route[1:-1]:
            if kind == "x":
                cur[0] = v
            else:
                cur[1] = v
            pts.append(tuple(cur))
        pts.append((pts[-1][0], end[1]))
        pts.append(end)
        xs, ys = zip(*pts)
        ax.plot(xs[:-1], ys[:-1], color="#2e7d32", lw=1.15, zorder=2, path_effects=halo)
        ax.annotate("", xy=pts[-1], xytext=pts[-2], zorder=2,
                    arrowprops=dict(arrowstyle="-|>", color="#2e7d32", lw=1.15, mutation_scale=9,
                                    shrinkA=0, shrinkB=0))
        text(ax, start[0] + (-0.1 if side_c == "L" else 0.1), yc + 0.09, n_label, size=7, weight="bold",
             color=ORANGE)
        key = (parent, pcol, side_p)
        if key not in drawn_one:  # one "1" per referenced key is enough
            drawn_one.add(key)
            text(ax, end[0] + (-0.1 if side_p == "L" else 0.1), yp + 0.17, "1", size=7, weight="bold",
                 color=ORANGE)

    # left margin: three foreign keys into users.user_id, nested so they never cross
    fk("patients", "created_by", "users", "user_id", ["L", ("x", 0.25), "L"], dy_end=-0.05)
    fk("audit_logs", "user_id", "users", "user_id", ["L", ("x", 0.15), "L"], dy_end=0.02)
    fk("reports", "reviewed_by", "users", "user_id",
       ["R", ("x", 12.55), ("y", 2.45), ("x", 0.05), "L"], dy_end=0.08)
    # gutter between column 1 and 2
    fk("audio_files", "patient_id", "patients", "patient_id", ["L", ("x", 3.9), "R"])
    fk("audio_files", "user_id", "users", "user_id", ["L", ("x", 4.2), "R"])
    # column 2 chain (right-hand gutter)
    fk("transcripts", "audio_id", "audio_files", "audio_id", ["R", ("x", 7.95), "R"], n_label="1")
    fk("translations", "transcript_id", "transcripts", "transcript_id", ["R", ("x", 8.2), "R"], n_label="1")
    fk("analyses", "translation_id", "translations", "translation_id", ["L", ("x", 8.5), "R"], n_label="1")
    # right margin: entities and reports into analyses.analysis_id
    fk("medical_entities", "analysis_id", "analyses", "analysis_id", ["R", ("x", 12.2), "R"], dy_end=-0.04)
    fk("reports", "analysis_id", "analyses", "analysis_id", ["R", ("x", 12.38), "R"], dy_end=0.05,
       n_label="1")
    # legend
    lx, ly = 3.3, 1.75
    text(ax, lx, ly + 0.5, "PK primary key     FK foreign key     UQ unique", size=7.6, ha="left")
    line_path(ax, [(lx, ly + 0.18), (lx + 0.7, ly + 0.18)], color="#2e7d32", head_size=9)
    text(ax, lx + 0.85, ly + 0.18, "foreign key → referenced primary key   (N / 1 = cardinality)",
         size=7.6, ha="left")
    text(ax, lx, ly - 0.15, "D1 … D8 = matching DFD data store / ERD entity", size=7.6, ha="left")
    save(fig, "fig_schema.png")


# ---------------------------------------------------------------------------
# 8. Use-case diagram
# ---------------------------------------------------------------------------
def fig_usecase():
    fig, ax = canvas(10.6, 9.6)
    bx0, bx1, by0, by1 = 1.7, 8.95, 0.35, 9.3
    ax.add_patch(Rectangle((bx0, by0), bx1 - bx0, by1 - by0, fc="#fbfcff", ec=BLUE, lw=1.5, zorder=1))
    text(ax, bx0 + 0.15, by1 - 0.2, "MediVoice", size=10, weight="bold", color=BLUE, ha="left")

    def uc(x, y, label, w=1.95):
        return ellipse(ax, x, y, label, w=w, h=0.48, size=7.8, fill="#e3f2fd")

    c1 = 3.35
    names1 = ["Login", "Logout", "Change password", "Upload audio", "Record audio",
              "Type consultation\ntext", "Track processing", "View report", "Search history",
              "Mark report\nreviewed", "Delete consultation"]
    ys = [8.55 - i * 0.74 for i in range(len(names1))]
    u = {n: uc(c1, y, n) for n, y in zip(names1, ys)}
    c2 = 5.75
    u["Retry failed\nprocessing"] = uc(c2, u["Track processing"].y + 0.35, "Retry failed\nprocessing")
    u["Download\nPDF / JSON / HTML"] = uc(c2, u["View report"].y - 0.05, "Download\nPDF / JSON / HTML", w=2.05)
    u["Print report"] = uc(c2, u["View report"].y - 0.8, "Print report")
    c3 = 7.65
    u["Manage users"] = uc(c3, 7.3, "Manage users")
    u["Reset password"] = uc(c3, 6.2, "Reset password")
    u["View audit trail"] = uc(c3, 4.6, "View audit trail")
    u["View system\nsettings"] = uc(c3, 3.6, "View system\nsettings")

    doc = actor(ax, 0.75, 4.55, "Doctor")
    adm = actor(ax, 9.85, 4.55, "Administrator")
    # associations end on the near-side vertex of each ellipse, so no line can
    # pass through a neighbouring use case
    for n in names1:
        e = u[n]
        plain(ax, P(1.04, 5.27), P(e.x - e.w / 2, e.y), lw=0.9)
    for n in ["Manage users", "View audit trail", "View system\nsettings"]:
        e = u[n]
        plain(ax, P(9.56, 5.27), P(e.x + e.w / 2, e.y), lw=0.9)
    # generalisation: Administrator is a Doctor (inherits all doctor use cases)
    flow(ax, P(9.85, 4.35), P(0.75, 4.35), via=[(9.85, 0.12), (0.75, 0.12)], hollow=True, lw=1.1, head_size=14)
    text(ax, 5.3, 0.12, "generalisation: Administrator inherits every Doctor use case", size=7.4, bg="white",
         color=GREY)

    def ext(src, dst, lbl="«extend»", **kw):
        flow(ax, u[src], u[dst], lbl, ls="--", lw=0.9, size=6.8, label_color=GREY, **kw)

    ext("Retry failed\nprocessing", "Track processing", lpos=0.5, loff=(0.1, 0.15))
    ext("Download\nPDF / JSON / HTML", "View report", loff=(0, 0.13))
    ext("Print report", "View report", loff=(0.1, -0.1))
    ext("Reset password", "Manage users", loff=(0.42, 0))
    note = box(ax, 6.65, 1.25, 3.7, 0.72,
               "Every use case except Login «include» Login:\nan authenticated session is checked by\n"
               "@login_required / @role_required.", fill=F_NOTE, size=7.3, lw=0.9)
    save(fig, "fig_usecase.png")


# ---------------------------------------------------------------------------
# 9. Class diagram
# ---------------------------------------------------------------------------
def fig_class():
    fig, ax = canvas(13.6, 10.4)
    cols = [1.85, 5.15, 8.45, 11.75]
    w = 2.75

    def realise_tree(iface, classes, trunk_x):
        """Realisation (dashed line + hollow triangle) from implementations to an interface."""
        apex = iface.bottom()
        tri_y = apex[1] - 0.16
        ax.add_patch(Polygon([(apex[0] - 0.1, tri_y), (apex[0] + 0.1, tri_y), apex], closed=True,
                             fc="white", ec=BLUE, lw=1.1, zorder=5))
        bottom = min(c.y for c in classes)
        ax.plot([apex[0], apex[0], trunk_x, trunk_x], [tri_y, tri_y - 0.15, tri_y - 0.15, bottom],
                color=BLUE, lw=1.0, ls="--", zorder=2)
        for c in classes:
            ax.plot([trunk_x, c.x - c.w / 2], [c.y, c.y], color=BLUE, lw=1.0, ls="--", zorder=2)

    top_if = 7.55
    ifaces = [
        uml_class(ax, cols[0], top_if, "Transcriber", [], ["name: str", "transcribe(path, language)", "  → (text, duration)"],
                  w=w, stereo="«interface»", italic=True),
        uml_class(ax, cols[1], top_if, "Translator", [], ["name: str", "translate(text, src, audio_path)", "  → english_text"],
                  w=w, stereo="«interface»", italic=True),
        uml_class(ax, cols[2], top_if, "MedicalNLP", [], ["name: str", "analyse(text) → {entities,", "  masked_text, demographics}"],
                  w=w, stereo="«interface»", italic=True),
        uml_class(ax, cols[3], top_if, "ReportGenerator", [], ["name: str", "generate(text, analysis, patient)", "  → report: dict"],
                  w=w, stereo="«interface»", italic=True),
    ]
    off = 0.25
    cw = w - 0.4
    # implementations (stacked, offset right of the trunk)
    t1 = uml_class(ax, cols[0] + off, 6.15, "MockTranscriber", ["SAMPLE_HINDI: str"], ["transcribe(...)"], w=cw)
    t2 = uml_class(ax, cols[0] + off, 5.05, "AwsTranscriber", ["client, s3, bucket"], ["transcribe(...)"], w=cw)
    t3 = uml_class(ax, cols[0] + off, 3.95, "WhisperTranscriber", [], ["transcribe(...)"], w=cw)
    r1 = uml_class(ax, cols[1] + off, 6.15, "PassThroughTranslator", [], ["translate(...)"], w=cw)
    r2 = uml_class(ax, cols[1] + off, 5.2, "AwsTranslator", ["MAX_BYTES = 9000"], ["translate(...)"], w=cw)
    r3 = uml_class(ax, cols[1] + off, 3.95, "WhisperTranslator", [], ["translate(...)"], w=cw)
    n1 = uml_class(ax, cols[2] + off, 6.15, "LocalMedicalNLP", ["name = 'local-lexicon-nlp'"],
                   ["analyse(text)", "_time_after(sentence, pos)"], w=cw)
    n2 = uml_class(ax, cols[2] + off, 4.75, "AwsComprehendMedical", ["client"], ["analyse(text)"], w=cw)
    g1 = uml_class(ax, cols[3] + off, 6.15, "TemplateReportGenerator", ["name = 'template-engine'"],
                   ["generate(...)", "_vitals(text)", "_dedupe_codes(dx)"], w=cw)
    g2 = uml_class(ax, cols[3] + off, 4.6, "ClaudeReportGenerator", ["client: Anthropic", "model: str"], ["generate(...)"], w=cw)
    g3 = uml_class(ax, cols[3] + off, 3.25, "BedrockReportGenerator", ["client: AnthropicBedrockMantle", "model: str"],
                   ["generate(...)"], w=cw)
    realise_tree(ifaces[0], [t1, t2, t3], cols[0] - w / 2 + 0.12)
    realise_tree(ifaces[1], [r1, r2, r3], cols[1] - w / 2 + 0.12)
    realise_tree(ifaces[2], [n1, n2], cols[2] - w / 2 + 0.12)
    realise_tree(ifaces[3], [g1, g2, g3], cols[3] - w / 2 + 0.12)

    # Whisper base class
    base = uml_class(ax, (cols[0] + cols[1]) / 2 + off, 2.65, "_WhisperBase",
                     ["model_name, device, compute_type"], ["_run(audio_path, language, task)"], w=3.0)
    for c in (t3, r3):
        flow(ax, c, base, hollow=True, head_size=14, lw=1.1)
    lib = box(ax, base.x, 0.75, 2.6, 0.5, "faster_whisper.WhisperModel\n(cached singleton)", fill="#f5f5f5",
              size=7.3, dashed=True)
    flow(ax, base, lib, "«use»", ls="--", lw=1.0, size=7, loff=(0.3, 0))

    # top row: pipeline module, Config, SecureStorage
    pipe = uml_class(ax, 6.8, 10.25, "pipeline", ["JOBS: dict", "STAGES = (transcribe, translate,", "  analyse, report)"],
                     ["start_job(app, audio_id, typed_text)", "run_pipeline(app, audio_id, typed_text)",
                      "job_status(audio_id) → dict"], w=3.6, stereo="«module»")
    cfg = uml_class(ax, 1.9, 10.25, "Config", ["TRANSCRIBE_PROVIDER", "TRANSLATE_PROVIDER", "MEDICAL_NLP_PROVIDER",
                                               "REPORT_PROVIDER", "WHISPER_MODEL, …"], [], w=2.7)
    sto = uml_class(ax, 11.7, 10.25, "SecureStorage", ["root: Path", "encrypt: bool", "_fernet: Fernet"],
                    ["save(patient_id, data, ext)", "read(path) → bytes", "as_temp_file(path, suffix)", "delete(path)"], w=2.9)
    flow(ax, pipe, cfg, "«use» get_*(config)", ls="--", lw=1.0, size=7, lpos=0.5, loff=(0, 0.14))
    flow(ax, pipe, sto, "«use»", ls="--", lw=1.0, size=7, loff=(0, 0.14))
    for i, f in enumerate(ifaces):
        flow(ax, P(pipe.x - 1.2 + i * 0.8, pipe.y - pipe.h / 2), f, ls="--", lw=1.0, head_size=10)
    text(ax, 6.8, top_if + 0.45, "«use»", size=7, color=GREY, bg="white")
    text(ax, 12.9, 1.1, "- - -▷  realisation\n——▷  generalisation\n- - ->  dependency «use»", size=7.3,
         ha="right", color=GREY)
    save(fig, "fig_class.png")


# ---------------------------------------------------------------------------
# 10. Activity diagram
# ---------------------------------------------------------------------------
def fig_activity():
    fig, ax = canvas(8.6, 12.4)
    X = 3.6

    def act(x, y, label, w=2.5, h=0.46):
        return box(ax, x, y, w, h, label, fill="#e3f2fd", rounded=True, size=7.8)

    def dec(x, y, label=""):
        d = diamond(ax, x, y, label, w=0.5, h=0.38, fill="white", size=6.8)
        return d

    start = P(X, 12.05)
    ax.add_patch(Circle(start.c, 0.13, fc=BLUE, zorder=4))
    a_login = act(X, 11.4, "Enter e-mail & password")
    d_valid = dec(X, 10.7)
    a_fail = act(6.6, 10.7, "Record failure\n(lock after 5 attempts)", w=2.2, h=0.55)
    a_dash = act(X, 10.0, "Open dashboard")
    d_mode = dec(X, 9.3)
    a_up = act(1.25, 8.6, "Upload file", w=1.7)
    a_rec = act(X, 8.6, "Record in browser", w=1.9)
    a_txt = act(6.0, 8.6, "Type consultation text", w=2.25)
    m_mode = dec(X, 7.95)
    a_cval = act(X, 7.35, "Client-side validation\n(type, size, duration)", h=0.55)
    a_sval = act(X, 6.6, "Server-side validation")
    d_sval = dec(X, 6.0)
    a_err = act(6.6, 6.0, "Show error message", w=2.1)
    a_store = act(X, 5.4, "Encrypt & store file,\ncreate PATIENT / AUDIO_FILE", h=0.55)
    d_typed = dec(X, 4.75)
    a_tr = act(1.35, 4.15, "Transcribe (Whisper)", w=2.1)
    a_tl = act(1.35, 3.5, "Translate to English", w=2.1)
    m_typed = dec(X, 3.0)
    a_an = act(X, 2.45, "Extract medical entities\n(ICD-10, RxNorm, PHI)", h=0.55)
    a_gen = act(X, 1.75, "Generate report")
    d_ai = dec(X, 1.15)
    a_fb = act(6.6, 1.15, "Template fallback", w=1.9)
    a_save = act(X, 0.55, "Save report (COMPLETED),\nview / review / download", w=2.8, h=0.55)
    end = CircleS(7.2, 0.55, 0.16)
    ax.add_patch(Circle(end.c, 0.16, fc="white", ec=BLUE, lw=1.5, zorder=4))
    ax.add_patch(Circle(end.c, 0.09, fc=BLUE, zorder=5))

    s = 7.0
    flow(ax, start, a_login, oa=(0, 0))
    flow(ax, a_login, d_valid)
    flow(ax, d_valid, a_fail, "[invalid]", lpos=0.45, loff=(0, 0.15), size=s)
    flow(ax, a_fail, a_login, via=[(6.6, 11.4)], size=s)
    flow(ax, d_valid, a_dash, "[valid]", loff=(0.35, 0), size=s)
    flow(ax, a_dash, d_mode)
    flow(ax, d_mode, a_up, "[upload]", via=[(1.25, 9.3)], lpos=0.35, loff=(0, 0.14), size=s)
    flow(ax, d_mode, a_rec, "[record]", loff=(0.4, 0), size=s)
    flow(ax, d_mode, a_txt, "[type]", via=[(6.0, 9.3)], lpos=0.35, loff=(0, 0.14), size=s)
    flow(ax, a_up, m_mode, via=[(1.25, 7.95)])
    flow(ax, a_rec, m_mode)
    flow(ax, a_txt, m_mode, via=[(6.0, 7.95)])
    flow(ax, m_mode, a_cval)
    flow(ax, a_cval, a_sval)
    flow(ax, a_sval, d_sval)
    flow(ax, d_sval, a_err, "[invalid]", lpos=0.45, loff=(0, 0.15), size=s)
    flow(ax, a_err, a_dash, via=[(7.95, 6.0), (7.95, 10.0)], size=s)
    flow(ax, d_sval, a_store, "[valid]", loff=(-0.4, 0), size=s)
    flow(ax, a_store, d_typed)
    flow(ax, d_typed, a_tr, "[audio]", via=[(1.35, 4.75)], lpos=0.4, loff=(0, 0.14), size=s)
    flow(ax, a_tr, a_tl)
    flow(ax, a_tl, m_typed, via=[(1.35, 3.0)])
    flow(ax, d_typed, m_typed, "[typed text:\nskip speech\nstages]", loff=(0.62, 0.1), size=s)
    flow(ax, m_typed, a_an)
    flow(ax, a_an, a_gen)
    flow(ax, a_gen, d_ai)
    flow(ax, d_ai, a_fb, "[AI provider failed]", lpos=0.5, loff=(0, 0.15), size=s)
    flow(ax, d_ai, a_save, "[ok]", loff=(-0.28, 0.02), size=s)
    flow(ax, a_fb, a_save, via=[(6.6, 0.85), (a_save.x + 1.0, 0.85)], size=s)
    flow(ax, a_save, end)
    text(ax, 0.2, 4.88, "background pipeline thread ↓", size=7.2, color=GREY, ha="left", style="italic")
    ax.plot([0.15, 8.45], [5.03, 5.03], color=GREY, lw=0.8, ls=":")
    save(fig, "fig_activity.png")


# ---------------------------------------------------------------------------
# 11. Sequence diagram
# ---------------------------------------------------------------------------
def fig_sequence():
    names = ["Doctor", "Browser\n(app.js)", "Flask\nconsultations", "SecureStorage", "SQLite",
             "pipeline", "Whisper", "MedicalNLP", "Report\nGenerator"]
    W, H = 12.6, 13.2
    fig, ax = canvas(W, H)
    xs = [0.65 + i * 1.41 for i in range(len(names))]
    top = H - 0.45
    for x, n in zip(xs, names):
        if n == "Doctor":
            actor(ax, x, top - 0.95, "Doctor", s=0.7, size=8)
        else:
            box(ax, x, top - 0.3, 1.25, 0.52, n, fill="#e3f2fd", size=7.6, weight="bold")

    y = [top - 1.45]

    def msg(i, j, label, ret=False, dy=0.37):
        y0 = y[0]
        if i == j:  # self call
            pts = [(xs[i] + 0.06, y0), (xs[i] + 0.45, y0), (xs[i] + 0.45, y0 - 0.2), (xs[i] + 0.06, y0 - 0.2)]
            line_path(ax, pts, lw=1.0, head_size=9)
            text(ax, xs[i] + 0.52, y0 - 0.1, label, size=6.9, ha="left", bg="white")
            y[0] -= dy + 0.12
            return
        xa, xb = xs[i] + (0.06 if j > i else -0.06), xs[j] + (-0.06 if j > i else 0.06)
        line_path(ax, [(xa, y0), (xb, y0)], ls="--" if ret else "-", lw=1.0, head_size=9)
        text(ax, (xa + xb) / 2, y0 + 0.11, label, size=6.9, bg="white")
        y[0] -= dy

    def activation(i, y_from, y_to):
        ax.add_patch(Rectangle((xs[i] - 0.06, y_to), 0.12, y_from - y_to, fc="white", ec=BLUE, lw=0.9, zorder=2))

    a0 = y[0]
    msg(0, 1, "choose / record audio, Submit")
    msg(1, 1, "validate type, size, duration")
    msg(1, 2, "POST /consultations/new (multipart + CSRF)")
    msg(2, 2, "validate input, probe duration")
    msg(2, 4, "INSERT patients")
    msg(2, 3, "save(patient_id, data, ext)")
    msg(3, 2, "stored_path (*.enc)", ret=True)
    msg(2, 4, "INSERT audio_files (PENDING), audit")
    msg(2, 5, "start_job(audio_id)")
    msg(2, 1, "200 {ok, audio_id, url}", ret=True)
    a2 = y[0]
    activation(2, a0 - 0.84, a2 + 0.3)
    msg(1, 0, "redirect to consultation page", ret=True)
    p0 = y[0]
    msg(5, 3, "as_temp_file(stored_path)")
    msg(5, 6, "transcribe(audio, 'hi')")
    msg(6, 5, "Hindi text", ret=True)
    msg(5, 4, "INSERT transcripts; status TRANSCRIBED")
    msg(5, 6, "translate(..., audio_path)")
    msg(6, 5, "English text", ret=True)
    msg(5, 4, "INSERT translations; status TRANSLATED")
    msg(5, 7, "analyse(english)")
    msg(7, 5, "entities, masked text, demographics", ret=True)
    msg(5, 4, "INSERT analyses + medical_entities; ANALYZED")
    msg(5, 8, "generate(english, analysis, patient)")
    msg(8, 5, "report JSON (validated)", ret=True)
    msg(5, 4, "INSERT reports; status COMPLETED")
    p1 = y[0]
    activation(5, p0 + 0.1, p1 + 0.3)
    # polling loop frame (in parallel with the pipeline)
    ly0 = y[0] + 0.32          # frame top (above the first message label)
    y[0] -= 0.22               # room for the frame label
    msg(1, 2, "GET /api/consultations/<id>/status")
    msg(2, 1, "{status, stages, timings}", ret=True)
    ly1 = y[0] + 0.15
    fx0, fx1 = xs[1] - 0.45, xs[2] + 0.75
    ax.add_patch(Rectangle((fx0, ly1), fx1 - fx0, ly0 - ly1, fc="none", ec=GREY, lw=1.0, zorder=1))
    ax.add_patch(Polygon([(fx0, ly0), (fx0 + 1.75, ly0), (fx0 + 1.75, ly0 - 0.13), (fx0 + 1.65, ly0 - 0.22),
                          (fx0, ly0 - 0.22)], closed=True, fc="white", ec=GREY, lw=1.0, zorder=5))
    text(ax, fx0 + 0.06, ly0 - 0.11, "loop [every 2 s, until done]", size=6.6, ha="left", color=GREY, z=6)
    y[0] -= 0.15
    msg(1, 2, "GET /consultations/<id>")
    msg(2, 1, "report page (report, transcript, entities)", ret=True)
    msg(1, 0, "display medical report", ret=True)
    bottom = y[0] + 0.1  # lifelines end just below the last message
    for x, n in zip(xs, names):
        ax.plot([x, x], [bottom, top - 0.62 if n != "Doctor" else top - 1.15], color=GREY, lw=0.9,
                ls="--", zorder=1)
    save(fig, "fig_sequence.png")


# ---------------------------------------------------------------------------
# 12. State diagram
# ---------------------------------------------------------------------------
def fig_state():
    fig, ax = canvas(12.2, 4.6)
    y = 3.0
    xs = [1.25, 3.55, 5.85, 8.15, 10.45]
    names = ["PENDING", "TRANSCRIBED", "TRANSLATED", "ANALYZED", "COMPLETED"]
    st = [box(ax, x, y, 1.55, 0.6, n, fill="#e3f2fd", rounded=True, size=8.4, weight="bold")
          for x, n in zip(xs, names)]
    err = box(ax, 5.85, 0.85, 1.6, 0.6, "ERROR", fill="#ffebee", rounded=True, size=8.4, weight="bold",
              ec="#c62828")
    start = CircleS(0.18, y, 0.12)
    ax.add_patch(Circle(start.c, 0.12, fc=BLUE, zorder=4))
    flow(ax, start, st[0])
    text(ax, 0.05, 3.42, "upload stored", size=6.8, ha="left")
    events = ["transcript\nsaved", "translation\nsaved", "entities\nsaved", "report\nsaved"]
    for a, b, e in zip(st, st[1:], events):
        flow(ax, a, b, e, loff=(0, 0.3), size=6.8)
    # completed -> final (deleted)
    end = CircleS(11.95, 4.05, 0.15)
    ax.add_patch(Circle(end.c, 0.15, fc="white", ec=BLUE, lw=1.5, zorder=4))
    ax.add_patch(Circle(end.c, 0.08, fc=BLUE, zorder=5))
    flow(ax, st[-1], end, "delete", via=[(10.45, 4.05)], lpos=0.6, loff=(0, 0.15), size=6.8)
    # every in-progress state can fail
    for s_, tx in zip(st[:4], (-0.6, -0.2, 0.2, 0.6)):
        flow(ax, s_, err, ob=(tx, 0.0), color="#c62828", lw=1.0)
    text(ax, 2.2, 1.6, "exception in stage /\nserver restart", size=6.8, color="#c62828", bg="white")
    flow(ax, err, st[0], "retry (user)", oa=(-0.2, -0.15), ob=(-0.5, 0), via=[(0.75, 0.7)],
         lpos=0.3, loff=(0, 0.14), size=6.8)
    end2 = CircleS(8.25, 0.85, 0.15)
    ax.add_patch(Circle(end2.c, 0.15, fc="white", ec=BLUE, lw=1.5, zorder=4))
    ax.add_patch(Circle(end2.c, 0.08, fc=BLUE, zorder=5))
    flow(ax, err, end2, "delete", lpos=0.5, loff=(0, 0.15), size=6.8)
    text(ax, 6.0, 4.3, "AUDIO_FILES.status", size=8, color=GREY, style="italic")
    save(fig, "fig_state.png")


# ---------------------------------------------------------------------------
# 13 / 14. Gantt chart and PERT chart
# ---------------------------------------------------------------------------
def fig_gantt():
    acts = schedule()
    fig = plt.figure(figsize=(10.5, 4.9))
    ax = fig.add_axes([0.33, 0.13, 0.64, 0.83])
    for i, a in enumerate(acts):
        start = mdates.date2num(a["start_date"])
        ax.barh(i, a["duration"], left=start, height=0.55, color=ORANGE if a["critical"] else "#64b5f6",
                edgecolor=BLUE, lw=0.8, zorder=3)
        if a["slack"]:
            ax.barh(i, a["slack"], left=start + a["duration"], height=0.18, color="none", edgecolor=GREY,
                    hatch="////", lw=0.6, zorder=2)
        ax.text(start + a["duration"] + 0.6 + a["slack"], i, f"{a['duration']} d", va="center", fontsize=7.4)
    ax.set_yticks(range(len(acts)))
    ax.set_yticklabels([f"{a['id']}  {a['name']}" for a in acts], fontsize=8)
    ax.invert_yaxis()
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO, interval=1))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    plt.setp(ax.get_xticklabels(), rotation=60, ha="right", fontsize=7)
    ax.grid(axis="x", color="#e0e0e0", zorder=0)
    end = max(a["ef"] for a in acts)
    ax.set_xlim(mdates.date2num(PROJECT_START) - 1, mdates.date2num(PROJECT_START + timedelta(days=end)) + 5)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(fc=ORANGE, ec=BLUE, label="critical activity"),
                       Patch(fc="#64b5f6", ec=BLUE, label="non-critical activity"),
                       Patch(fc="none", ec=GREY, hatch="////", label="slack (float)")],
              loc="lower left", fontsize=7.4, frameon=False)
    fig.savefig(OUT / "fig_gantt.png", dpi=200, facecolor="white")
    plt.close(fig)
    autocrop(OUT / "fig_gantt.png")
    print("  wrote fig_gantt.png")


def fig_pert():
    import textwrap
    acts = {a["id"]: a for a in schedule()}
    fig, ax = canvas(13.2, 5.6)
    bw, bh = 1.32, 1.2
    step = 1.58
    col = {"A": 0, "B": 1, "C": 2, "D": 2, "E": 3, "F": 3, "G": 4, "H": 5, "I": 6, "J": 6, "K": 7}
    row = {"A": 2.75, "B": 2.75, "C": 3.55, "D": 1.15, "E": 2.0, "F": 4.3, "G": 4.3, "H": 2.75,
           "I": 3.75, "J": 1.75, "K": 2.75}
    pos = {k: (1.35 + col[k] * step, row[k]) for k in col}
    short = {"A": "Requirement analysis", "D": "UI & upload module", "E": "Authentication & admin",
             "G": "Report mgmt & PDF export", "K": "Documentation & report"}
    shapes = {}
    for k, (x, y) in pos.items():
        a = acts[k]
        crit = a["critical"]
        ec = ORANGE if crit else BLUE
        ax.add_patch(Rectangle((x - bw / 2, y - bh / 2), bw, bh, fc="#fff3e0" if crit else "#f5f9ff", ec=ec,
                               lw=2.0 if crit else 1.2, zorder=3))
        x0, x1, y0, y1 = x - bw / 2, x + bw / 2, y - bh / 2, y + bh / 2
        for yy in (y1 - 0.28, y0 + 0.28):
            ax.plot([x0, x1], [yy, yy], color=ec, lw=0.8, zorder=4)
        third = bw / 3
        for xx in (x0 + third, x0 + 2 * third):
            ax.plot([xx, xx], [y1 - 0.28, y1], color=ec, lw=0.8, zorder=4)
            ax.plot([xx, xx], [y0, y0 + 0.28], color=ec, lw=0.8, zorder=4)
        for i, v in enumerate([a["es"], a["duration"], a["ef"]]):
            text(ax, x0 + third * (i + 0.5), y1 - 0.14, str(v), size=7.6)
        for i, v in enumerate([a["ls"], a["slack"], a["lf"]]):
            text(ax, x0 + third * (i + 0.5), y0 + 0.14, str(v), size=7.6)
        name = "\n".join(textwrap.wrap(f"{k}: {short.get(k, a['name'])}", 15))
        text(ax, x, y, name, size=7.0, weight="bold")
        shapes[k] = BoxS(x, y, bw, bh)
    for k, a in acts.items():
        for d in a["deps"]:
            crit = acts[d]["critical"] and a["critical"] and acts[d]["ef"] == a["es"]
            via = [(pos["H"][0] - 0.95, pos["D"][1])] if (d, k) == ("D", "H") else ()
            flow(ax, shapes[d], shapes[k], via=via, ob=(-0.3, -0.35) if (d, k) == ("D", "H") else (0, 0),
                 color=ORANGE if crit else BLUE, lw=2.0 if crit else 1.1)
    start = box(ax, 0.3, 2.75, 0.45, 0.45, "Start", fill="white", size=6.8, rounded=True)
    flow(ax, start, shapes["A"], color=ORANGE, lw=2.0)
    # key
    kx, ky = 0.3, 4.75
    ax.add_patch(Rectangle((kx, ky - 0.45), 1.6, 0.85, fc="white", ec=GREY, lw=0.8))
    text(ax, kx + 0.8, ky + 0.22, "ES | Duration | EF", size=7.1)
    text(ax, kx + 0.8, ky - 0.03, "ID: activity", size=7.1, weight="bold")
    text(ax, kx + 0.8, ky - 0.28, "LS | Slack | LF", size=7.1)
    end = max(a["ef"] for a in acts.values())
    text(ax, 6.9, 0.2, f"Critical path (orange): A → B → C → F → G → H → (I ∥ J) → K     |     project duration = "
                       f"{end} days ({PROJECT_START:%d %b %Y} – {PROJECT_START + timedelta(days=end - 1):%d %b %Y})",
         size=7.8, color=ORANGE, weight="bold")
    save(fig, "fig_pert.png")


# ---------------------------------------------------------------------------
# 15. Flowchart of run_pipeline()
# ---------------------------------------------------------------------------
def fig_flowchart():
    fig, ax = canvas(8.6, 12.6)
    X = 3.5

    def term(y, label):
        return box(ax, X, y, 2.7, 0.45, label, fill="#c8e6c9", rounded=True, size=8, weight="bold")

    def proc(x, y, label, w=2.6, h=0.46):
        return box(ax, x, y, w, h, label, fill="#e3f2fd", size=7.7)

    def dec(x, y, label, w=2.1, h=0.7):
        return diamond(ax, x, y, label, w=w, h=h, fill="#fff8e1", size=7.4)

    n_start = term(12.2, "Start run_pipeline(audio_id)")
    n_load = proc(X, 11.5, "Load AUDIO_FILES + PATIENTS row;\ndecrypt audio to temp file", h=0.55)
    n_typed = dec(X, 10.7, "typed text?")
    n_tr = proc(X, 9.85, "Whisper transcribe (hi)")
    n_skip = proc(7.0, 10.7, "use typed text\nas transcript", w=1.9, h=0.55)
    n_d4 = proc(X, 9.15, "INSERT D4 TRANSCRIPTS;\nstatus = TRANSCRIBED", h=0.55)
    n_en = dec(X, 8.35, "source = en?")
    n_tl = proc(X, 7.5, "Whisper translate (hi → en)")
    n_d5 = proc(X, 6.8, "INSERT D5 TRANSLATIONS;\nstatus = TRANSLATED", h=0.55)
    n_an = proc(X, 6.05, "Medical NLP: entities, codes,\nnegation, dosage, PHI", h=0.55)
    n_d6 = proc(X, 5.3, "INSERT D6 ANALYSES + ENTITIES;\nupdate D2 demographics; ANALYZED", w=3.0, h=0.55)
    n_gen = proc(X, 4.55, "Generate report (configured provider)", w=3.0)
    n_ai = dec(X, 3.8, "AI error?")
    n_fb = proc(7.0, 3.8, "Template\nfallback", w=1.6, h=0.55)
    n_val = proc(X, 3.05, "validate_report()")
    n_d7 = proc(X, 2.35, "INSERT D7 REPORTS; status = COMPLETED;\naudit REPORT_GENERATED", w=3.2, h=0.55)
    n_end = term(0.45, "End")
    n_exc = proc(7.0, 1.25, "except: status = ERROR,\nsave error_message", w=2.4, h=0.55)

    s = 7.2
    flow(ax, n_start, n_load)
    flow(ax, n_load, n_typed)
    flow(ax, n_typed, n_tr, "No", loff=(0.25, 0), size=s)
    flow(ax, n_typed, n_skip, "Yes", lpos=0.4, loff=(0, 0.14), size=s)
    flow(ax, n_skip, n_d4, via=[(7.0, 9.15)])
    flow(ax, n_tr, n_d4)
    flow(ax, n_d4, n_en)
    flow(ax, n_en, n_tl, "No", loff=(0.25, 0), size=s)
    flow(ax, n_en, n_d5, "Yes (copy text)", via=[(6.2, 8.35), (6.2, 6.8)], lpos=0.18, loff=(0, 0.14), size=s)
    flow(ax, n_tl, n_d5)
    flow(ax, n_d5, n_an)
    flow(ax, n_an, n_d6)
    flow(ax, n_d6, n_gen)
    flow(ax, n_gen, n_ai)
    flow(ax, n_ai, n_val, "No", loff=(0.25, 0), size=s)
    flow(ax, n_ai, n_fb, "Yes", lpos=0.4, loff=(0, 0.14), size=s)
    flow(ax, n_fb, n_val, via=[(7.0, 3.05)])
    flow(ax, n_val, n_d7)
    flow(ax, n_d7, n_end)
    flow(ax, n_exc, n_end, via=[(7.0, 0.45)])
    # every step inside the dotted frame is protected by one try / except block
    ax.add_patch(Rectangle((0.3, 1.95), 8.1, 9.95, fc="none", ec=GREY, lw=0.9, ls=":", zorder=1))
    text(ax, 0.4, 11.75, "try", size=7.6, color=GREY, ha="left", style="italic")
    flow(ax, P(7.0, 1.95), n_exc, "any exception", lpos=0.5, loff=(0.75, 0.0), size=s, color="#c62828")
    save(fig, "fig_flowchart.png")


# ---------------------------------------------------------------------------
# 16. Network / deployment diagram
# ---------------------------------------------------------------------------
def fig_network():
    fig, ax = canvas(11.0, 6.3)
    red = "#c62828"
    # clinic LAN zone
    ax.add_patch(FancyBboxPatch((0.2, 0.2), 7.75, 5.85, boxstyle="round,pad=0,rounding_size=0.12",
                                fc="#f7fbff", ec=BLUE, lw=1.2, ls="--", zorder=1))
    text(ax, 0.4, 5.82, "Clinic LAN (private network)", size=8.5, weight="bold", color=BLUE, ha="left")
    ws1 = box(ax, 1.35, 4.6, 1.9, 0.75, "Doctor workstation\n(web browser)", fill="white", size=7.8)
    ws2 = box(ax, 1.35, 3.1, 1.9, 0.75, "Administrator PC\n(web browser)", fill="white", size=7.8)
    other = box(ax, 1.35, 1.35, 1.9, 0.6, "Other LAN devices", fill="#f5f5f5", size=7.8, ec=GREY)
    # host firewall
    ax.add_patch(Rectangle((3.42, 0.8), 0.26, 4.75, fc="#ffccbc", ec="#bf360c", lw=1.2, zorder=4))
    text(ax, 3.55, 2.3, "host firewall", size=7.6, rotation=90, color="#bf360c", weight="bold", z=6)
    # server
    ax.add_patch(FancyBboxPatch((3.95, 0.75), 3.7, 4.85, boxstyle="round,pad=0,rounding_size=0.1",
                                fc="#eef5e9", ec=BLUE, lw=1.4, zorder=2))
    text(ax, 5.8, 5.38, "MediVoice server", size=8.8, weight="bold", color=BLUE)
    proxy = box(ax, 5.8, 4.6, 3.1, 0.55, "Reverse proxy: HTTPS / TLS on :443\n(or Flask on 127.0.0.1:5000 for local use)",
                fill="white", size=7.1)
    app = box(ax, 5.8, 3.6, 3.1, 0.5, "Flask app + pipeline thread", fill="white", size=7.6)
    dbx = box(ax, 4.95, 2.45, 1.2, 0.6, "SQLite\nD1 – D8", fill="white", size=7.4)
    stx = box(ax, 6.65, 2.45, 1.2, 0.6, "Encrypted\nfile storage", fill="white", size=7.4)
    wm = box(ax, 5.8, 1.35, 3.1, 0.5, "Whisper model (runs on local CPU)", fill="white", size=7.6)
    # allowed traffic passes the firewall on port 443
    flow(ax, ws1, proxy, "HTTPS :443", lpos=0.3, loff=(0, 0.15), size=7.2)
    flow(ax, ws2, proxy, "HTTPS :443", via=[(3.0, 3.1), (3.0, 4.45)], ob=(0, -0.15), lpos=0.2,
         loff=(0, 0.15), size=7.2)
    # everything else is dropped
    flow(ax, other, P(3.4, 1.35), "blocked", color=red, lpos=0.5, loff=(0, 0.15), size=7.2, head=False)
    text(ax, 3.3, 1.35, "✕", size=13, color=red, weight="bold", z=7)
    flow(ax, proxy, app, both=True)
    flow(ax, app, dbx, both=True)
    flow(ax, app, stx, both=True)
    flow(ax, app, wm, both=True)
    # internet / optional cloud
    ax.add_patch(FancyBboxPatch((8.35, 1.6), 2.45, 3.2, boxstyle="round,pad=0,rounding_size=0.25",
                                fc="#fafafa", ec=GREY, lw=1.2, ls="--", zorder=1))
    text(ax, 9.57, 4.5, "Internet (optional)", size=8.2, weight="bold", color=GREY)
    box(ax, 9.57, 3.75, 2.05, 0.55, "Amazon Transcribe /\nTranslate / Comprehend", fill="white", size=7, ec=GREY)
    box(ax, 9.57, 2.55, 2.05, 0.55, "Anthropic Claude API /\nAmazon Bedrock", fill="white", size=7, ec=GREY)
    line_path(ax, [(7.35, 3.6), (8.05, 3.6), (8.05, 3.15), (8.35, 3.15)], color=GREY, ls="--", z=6)
    text(ax, 9.57, 1.92, "outbound HTTPS only, used when a\ncloud provider is enabled in .env", size=6.5,
         color=GREY)
    text(ax, 4.05, 0.45, "Firewall rule: allow inbound TCP 443 (or 5000 bound to localhost only); deny all other inbound ports",
         size=7.0, color="#bf360c")
    save(fig, "fig_network.png")


# ---------------------------------------------------------------------------
# 17. Module structure chart
# ---------------------------------------------------------------------------
def fig_modules():
    fig, ax = canvas(13.2, 5.6)
    root = box(ax, 6.6, 5.0, 3.6, 0.6, "MediVoice – AI-Powered Medical\nTranscription and Reporting System",
               fill=BLUE, size=8.6, weight="bold", label_color="white")
    mods = [("M1", "Authentication\n& Authorisation", "P1", ["login / logout", "password hashing", "lock-out",
                                                             "RBAC decorators", "change password"]),
            ("M2", "Patient Registration\n& Upload", "P2", ["dashboard", "upload / record / type", "validation",
                                                           "encrypted storage", "status API"]),
            ("M3", "Transcription", "P3", ["Whisper ASR (hi)", "AWS Transcribe", "audio decoding",
                                            "duration probe"]),
            ("M4", "Translation", "P4", ["Whisper translate", "AWS Translate", "pass-through (en)"]),
            ("M5", "Medical Entity\nExtraction", "P5", ["lexicon matching", "ICD-10 / RxNorm", "negation",
                                                        "dosage parsing", "PHI masking"]),
            ("M6", "Report\nGeneration", "P6", ["template engine", "Claude / Bedrock", "validation",
                                                 "fallback", "PDF export"]),
            ("M7", "Report Management\n& Delivery", "P7", ["history & search", "PDF / JSON / HTML",
                                                           "print, review", "delete", "REST API"]),
            ("M8", "Administration\n& Audit", "P8", ["manage users", "reset password", "audit trail",
                                                     "system settings"])]
    n = len(mods)
    xs = [0.85 + i * 1.64 for i in range(n)]
    ax.plot([xs[0], xs[-1]], [4.25, 4.25], color=BLUE, lw=1.2)
    ax.plot([6.6, 6.6], [4.7, 4.25], color=BLUE, lw=1.2)
    for x, (mid, name, pid, subs) in zip(xs, mods):
        ax.plot([x, x], [4.25, 3.95], color=BLUE, lw=1.2)
        box(ax, x, 3.55, 1.5, 0.8, "", fill="#e3f2fd")
        text(ax, x, 3.8, mid, size=8.3, weight="bold", color=BLUE)
        text(ax, x, 3.45, name, size=7.2, weight="bold")
        text(ax, x + 0.6, 3.82, pid, size=6.8, weight="bold", color=ORANGE)
        top = 3.0
        ax.plot([x, x], [3.15, top - 0.05], color=BLUE, lw=0.9)
        h = 0.3 * len(subs) + 0.12
        box(ax, x, top - 0.05 - h / 2, 1.5, h, "", fill="white", lw=1.0)
        for i, s_ in enumerate(subs):
            text(ax, x, top - 0.25 - i * 0.3, s_, size=6.9)
    text(ax, 6.6, 1.0, "Mx = code module    Px (orange) = matching DFD process    shared: config.py, db.py, "
                        "storage.py, pipeline.py, schema.sql", size=7.4, color=GREY)
    save(fig, "fig_modules.png")


FIGURES = {
    "architecture": fig_architecture, "dfd0": fig_dfd0, "dfd1": fig_dfd1,
    "dfd2_processing": fig_dfd2_processing, "dfd2_auth": fig_dfd2_auth, "erd": fig_erd,
    "schema": fig_schema, "usecase": fig_usecase, "class": fig_class, "activity": fig_activity,
    "sequence": fig_sequence, "state": fig_state, "gantt": fig_gantt, "pert": fig_pert,
    "flowchart": fig_flowchart, "network": fig_network, "modules": fig_modules,
}

if __name__ == "__main__":
    wanted = sys.argv[1:] or list(FIGURES)
    for name in wanted:
        FIGURES[name]()
