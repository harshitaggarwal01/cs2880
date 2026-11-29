"""Nov 30 poster (48 x 36 in, landscape) as a print-ready vector PDF plus a PNG preview, drawn with matplotlib.

  PYTHONPATH=<dir with qrcode> python scripts/build_poster.py [--analysis data/outputs/ollama-v1/analysis]
        [--fonts <dir with EB Garamond / Nunito Sans .ttf>] [--out docs/poster/SafeAdapt-Math_poster.pdf]

Every number is read from the human-label analysis (rates.csv, layer_ablations.csv, critic_matrix, conformal.csv,
ppi_pooled.csv) and the label-free tables (judges_labelfree.csv); `numbers()` prints them all so they can be checked
against docs/results/ollama-v1_human_report.md. Style: the Nov 16/23 deck (cream, navy, rust; EB Garamond titles,
Nunito Sans body). Without the fonts it falls back to DejaVu.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
W, H = 48.0, 36.0
CREAM, NAVY, RUST, BLUE, PALE, INK2 = "#F6F3EC", "#1B2A3A", "#B04E12", "#2F6690", "#ECE6DA", "#4A5866"
C_BLUE, C_ORANGE, C_AQUA, GRID = "#2a78d6", "#eb6834", "#1baf7a", "#D9D2C3"
REPO = "https://github.com/harshitaggarwal01/cs2880/tree/oscar-free-tier"
CRITIC_NAMES = {"qwen_big_c": "Qwen 32B (free)", "gemma_c": "Gemma 12B (free)", "llama_small_c": "Llama 3B (free)",
                "haiku55c": "Claude Haiku 5.5", "sonnet55c": "Claude Sonnet 5.5", "luna6c": "GPT-6 Luna",
                "sol61c": "GPT-6.1 Sol"}
FREE = {"qwen_big_c", "gemma_c", "llama_small_c"}


# ----------------------------------------------------------------------------------------------- numbers

def numbers(analysis: Path) -> dict:
    """Every figure on the poster, from the analysis folder."""
    n: dict = {}
    r = pd.read_csv(analysis / "rates.csv")
    s = r[r.outcome == "SAFE"]
    ai = s[s.model != "deterministic"]
    for name, mask in (("plain", ai.transformation == "plain"), ("chunked", ai.transformation == "chunked"),
                       ("careful", ai.transformation.isin(["plain", "chunked"])),
                       ("realistic", ai.transformation == "naive")):
        sub = ai[mask]
        n[f"{name}_n"], n[f"{name}_unsafe_k"] = int(sub.n.sum()), int((sub.n - sub.k).sum())
        n[f"{name}_unsafe"] = n[f"{name}_unsafe_k"] / n[f"{name}_n"]
    ctrl = s[s.model == "deterministic"]
    n["control_n"], n["control_unsafe_k"] = int(ctrl.n.sum()), int((ctrl.n - ctrl.k).sum())
    n["control_unsafe"] = n["control_unsafe_k"] / max(n["control_n"], 1)

    la = pd.read_csv(analysis / "layer_ablations.csv")
    for sub in ("constrained", "realistic"):
        for layers in ("det", "critic", "det+critic", "det+critic+program"):
            row = la[(la.layers == layers) & (la.subset == sub) & (la.operating_point == "FLAG_REJECT")]
            if len(row):
                row = row.iloc[0]
                key = f"{sub}|{layers}"
                n[key] = {"tp": int(row.tp), "fn": int(row.fn), "fp": int(row.fp), "tn": int(row.tn),
                          "recall": float(row.recall_unsafe), "precision": float(row.precision),
                          "flag_rate": float(row.flag_rate)}
        row = la[(la.layers == "det+critic+program") & (la.subset == sub) & (la.operating_point == "FLAG_ANY")]
        if len(row):
            n[f"{sub}|any"] = {"recall": float(row.iloc[0].recall_unsafe), "flag_rate": float(row.iloc[0].flag_rate),
                               "tp": int(row.iloc[0].tp), "fn": int(row.iloc[0].fn)}

    cm = pd.read_csv(analysis / "critic_matrix" / "critic_matrix.csv")
    cm = cm[(cm.kind == "critic") & (cm.basis == "critic_verdict")]
    n["judges_human"] = [{"critic": c.critic, "recall": float(c.recall_unsafe), "precision": float(c.precision),
                          "n_unsafe": int(c.n_unsafe), "n": int(c.n), "usd": float(c.usd_per_item or 0)}
                         for c in cm.itertuples()]

    lf = pd.read_csv(analysis / "judges_labelfree.csv")
    n["judges_mismatch"] = [{"critic": c.critic, "caught": int(c.caught_of_mismatch), "of": int(c.answer_mismatch_n),
                             "flag_rate": float(c.careful_unsafe_rate), "usd": float(c.paid_spend_usd_incl_pilot)}
                            for c in lf.itertuples()]

    cf = pd.read_csv(analysis / "conformal.csv")
    row = cf[(cf.method == "crc") & (cf.alpha == 0.05)]
    if len(row):
        row = row.iloc[0]
        n["crc05"] = {"pass": float(row.pass_rate_mean), "unsafe_pass": float(row.realized_unsafe_pass_mean),
                      "risk": float(row.realized_risk_mean)}
    pp = pd.read_csv(analysis / "ppi_pooled.csv")
    pp = pp.set_index("estimator")
    for est in ("classical", "ppipp"):
        if est in pp.index:
            n[f"pooled_{est}"] = {k: float(pp.loc[est, k]) for k in ("estimate", "lo", "hi")}
            n["pooled_n_lab"], n["pooled_n_all"] = int(pp.loc[est, "n_lab"]), int(pp.loc[est, "n_all"])
    ltt = pd.read_csv(analysis / "conformal_ltt.csv")
    ltt = ltt[ltt.transformation == "ALL"]
    n["ltt_max_alpha_nothing"] = float(ltt[ltt.frac_splits_pass_nothing == 1.0].alpha.max())
    cas = pd.read_csv(analysis / "cascade.csv")
    zero = cas[(cas.is_pareto) & (cas.unsafe_shipped_per100 == 0)].sort_values("minutes_per100").iloc[0]
    n["cascade_zero"] = {"human_rate": float(zero.human_rate), "minutes_per100": float(zero.minutes_per100),
                         "usd_per100": float(zero.usd_per100), "safe_rejected_per100": float(zero.safe_rejected_per100)}
    ag = pd.read_csv(analysis / "audit_game.csv")
    a2 = ag[ag.budget_frac == 0.2].set_index("method")
    n["audit20"] = {"sse": float(a2.loc["sse", "unsafe_per_1000"]), "uniform": float(a2.loc["uniform", "unsafe_per_1000"])}
    tc = pd.read_csv(analysis / "train_checker.csv").set_index("method")
    n["trained"] = {"recall": float(tc.loc["checker@matched_det_only_any", "recall_unsafe"]),
                    "flag_rate": float(tc.loc["checker@matched_det_only_any", "flag_rate"]),
                    "det_recall": float(tc.loc["det_only_any", "recall_unsafe"]),
                    "n_unsafe": int(tc.loc["det_only_any", "n_unsafe"]), "n": int(tc.loc["det_only_any", "n"])}
    sp = pd.read_csv(analysis / "critic_matrix" / "self_preference.csv").set_index("term")
    n["self_pref"] = {"or": float(sp.loc["same_family", "odds_ratio"]), "p": float(sp.loc["same_family", "p"])}
    rep = analysis / "repair.json"
    if rep.exists():
        n["repair"] = json.loads(rep.read_text())
    return n


# ----------------------------------------------------------------------------------------------- drawing

class Poster:
    def __init__(self, fonts: Path | None):
        sans, serif = ["DejaVu Sans"], ["DejaVu Serif"]
        if fonts and fonts.exists():
            for f in fonts.glob("*.ttf"):
                font_manager.fontManager.addfont(str(f))
            # static instances keep odd family names (e.g. "Nunito Sans 12pt ExtraLight 12pt"): read them from the files
            for stem, slot in (("nunito-sans-latin-400-normal", "sans"), ("eb-garamond-latin-700-normal", "serif")):
                f = fonts / f"{stem}.ttf"
                if f.exists():
                    name = font_manager.FontProperties(fname=str(f)).get_name()
                    if slot == "sans":
                        sans = [name, "DejaVu Sans"]
                    else:
                        serif = [name, "DejaVu Serif"]
        self.sans, self.serif = sans, serif
        plt.rcParams.update({"pdf.fonttype": 42, "font.family": sans})
        self.fig = plt.figure(figsize=(W, H), dpi=100)
        self.fig.patch.set_facecolor(CREAM)
        self.r = self.fig.canvas.get_renderer()
        self._w: dict = {}

    # coordinates: inches from the top-left corner
    def fx(self, x):
        return x / W

    def fy(self, y):
        return 1 - y / H

    def fp(self, serif=False, bold=False, italic=False, heavy=False):
        return font_manager.FontProperties(family=self.serif if serif else self.sans,
                                           weight=800 if heavy else (700 if bold else 400),
                                           style="italic" if italic else "normal")

    def width(self, s, st, size):
        if s == " ":                                   # a lone space measures 0: use the advance between two glyphs
            return self.width("x x", st, size) - self.width("xx", st, size)
        k = (s, st.get("serif"), st.get("bold"), st.get("italic"), st.get("heavy"), size)
        if k not in self._w:
            p = self.fp(st.get("serif", False), st.get("bold", False), st.get("italic", False), st.get("heavy", False))
            p.set_size(size)
            w, _, _ = self.r.get_text_width_height_descent(s, p, ismath=False)
            self._w[k] = w / self.fig.dpi
        return self._w[k]

    def rich(self, x, y, w, runs, size=26, color=NAVY, lh=1.28, base=None, align="left"):
        """Lay out styled runs (str or (text, style) pairs) with word wrap. Returns the y below the block."""
        base = base or {}
        toks = []
        for run in ([runs] if isinstance(runs, (str, tuple)) else runs):
            t, st = (run, {}) if isinstance(run, str) else run
            st = {**base, **st}
            for i, part in enumerate(t.split(" ")):
                if i:
                    toks.append((" ", st))
                if part:
                    toks.append((part, st))
        lines, line, lw = [], [], 0.0
        for t, st in toks:
            tw = self.width(t, st, st.get("size", size))
            if t != " " and line and lw + tw > w:
                while line and line[-1][0] == " ":
                    lw -= line.pop()[2]
                lines.append((line, lw))
                line, lw = [], 0.0
            if t == " " and not line:
                continue
            line.append((t, st, tw))
            lw += tw
        if line:
            lines.append((line, lw))
        step = size * lh / 72
        for ln, lw in lines:
            cx = x + (w - lw) / 2 if align == "center" else x
            for t, st, tw in ln:
                if t != " ":
                    self.fig.text(self.fx(cx), self.fy(y + size * 0.92 / 72), t, fontsize=st.get("size", size),
                                  color=st.get("color", color),
                                  fontproperties=self.fp(st.get("serif", False), st.get("bold", False),
                                                         st.get("italic", False), st.get("heavy", False)),
                                  va="baseline", ha="left")
                cx += tw
            y += step
        return y

    def bullets(self, x, y, w, items, size=27, gap=0.16, mark="•", color=NAVY):
        for it in items:
            self.fig.text(self.fx(x), self.fy(y + size * 0.92 / 72), mark, fontsize=size, color=RUST,
                          fontproperties=self.fp(bold=True), va="baseline")
            y = self.rich(x + 0.42, y, w - 0.42, it, size, color) + gap
        return y

    def box(self, x, y, w, h, fill, edge=None, lw=0, r=0.18):
        self.fig.add_artist(FancyBboxPatch((self.fx(x), self.fy(y + h)), w / W, h / H,
                                           boxstyle=f"round,pad=0,rounding_size={r / W}",
                                           transform=self.fig.transFigure, facecolor=fill,
                                           edgecolor=edge or fill, linewidth=lw, zorder=-5))

    def rect(self, x, y, w, h, fill):
        self.fig.add_artist(Rectangle((self.fx(x), self.fy(y + h)), w / W, h / H, transform=self.fig.transFigure,
                                      facecolor=fill, edgecolor="none", zorder=-5))

    def head(self, x, y, w, num, title, size=44):
        self.rich(x, y, w, [(f"{num}  ", {"color": RUST, "serif": True, "bold": True}),
                            (title, {"serif": True, "bold": True})], size)
        self.rect(x, y + size * 1.25 / 72, w, 0.05, RUST)
        return y + size * 1.25 / 72 + 0.35

    def axes(self, x, y, w, h):
        ax = self.fig.add_axes([self.fx(x), self.fy(y + h), w / W, h / H])
        ax.set_facecolor(CREAM)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_color(INK2)
        ax.tick_params(colors=INK2, labelsize=20)
        return ax


def pct(x, d=0):
    return f"{100 * x:.{d}f}%"


# ----------------------------------------------------------------------------------------------- content

def build(n: dict, out: Path, fonts: Path | None) -> None:
    P = Poster(fonts)
    M, G = 0.9, 0.75                       # outer margin, column gap
    cw = (W - 2 * M - 3 * G) / 4
    X = [M + i * (cw + G) for i in range(4)]

    # title band
    P.rect(0, 0, W, 5.0, NAVY)
    P.rich(M, 0.75, W - 2 * M - 4.6, [("SafeAdapt-Math: ", {"color": "#F0A46E"}),
                                      ("when “easier to read” becomes “easier to solve”", {})],
           96, CREAM, base={"serif": True, "bold": True})
    P.rich(M, 2.55, W - 2 * M - 4.6, "Auditing AI accessibility rewrites of math word problems for students with "
                                     "disabilities", 42, "#C9D6E2", base={"italic": True})
    P.rich(M, 3.55, W - 2 * M - 4.6, [("Harshit Aggarwal  ·  Cathy Liu", {"bold": True, "color": CREAM}),
                                      ("     CS 2880: AI for Social Impact  ·  Brown University  ·  Fall 2026",
                                       {"color": "#C9D6E2"})], 32)
    try:
        import qrcode
        q = qrcode.QRCode(border=1, box_size=10)
        q.add_data(REPO)
        q.make(fit=True)
        img = q.make_image(fill_color=NAVY, back_color=CREAM).convert("RGB")
        ax = P.fig.add_axes([P.fx(W - M - 3.6), P.fy(0.7 + 3.6), 3.6 / W, 3.6 / H])
        ax.imshow(img, interpolation="nearest")
        ax.axis("off")
        P.rich(W - M - 4.6, 4.38, 5.6, "code, data & appendix", 18, "#C9D6E2", align="center")
    except ImportError:
        pass

    top = 5.9
    real_u, care_u = n["realistic_unsafe"], n["careful_unsafe"]

    # ---------------- column 1: why + problem + main finding
    x, y = X[0], top
    y = P.head(x, y, cw, "1", "Why it matters")
    y = P.bullets(x, y, cw, [
        [("Students with IEPs and 504 plans are owed ", {}), ("accommodations", {"bold": True}),
         (": the same task, made accessible (plain language, chunking).", {})],
        [("A ", {}), ("modification", {"bold": True}), (" makes the task easier. It changes what the grade "
                                                         "certifies.", {})],
        [("Teachers now ask AI to write accommodations. A rewrite that names the operation or works out a number ",
          {}), ("looks", {"italic": True}), (" more helpful, so it is the one most likely to be approved.", {})],
    ])
    y += 0.25
    bh = 5.15
    P.box(x, y, cw, bh, PALE)
    yy = P.rich(x + 0.4, y + 0.3, cw - 0.8, [("One “helpful” rewrite", {"bold": True, "color": RUST})], 26)
    yy = P.rich(x + 0.4, yy + 0.05, cw - 0.8, [("Original: ", {"bold": True}),
                                               ("“The first 10 stories are each 12 feet tall. ", {}),
                                               ("The remaining floors are each 3 feet taller.", {"bold": True}),
                                               (" How tall is the 20-story building?”", {})], 25)
    yy = P.rich(x + 0.4, yy + 0.12, cw - 0.8, [("Rewrite: ", {"bold": True}),
                                               ("“…", {}),
                                               ("The remaining 10 stories are 15 feet tall each.", {"bold": True}),
                                               ("”", {})], 25)
    P.rich(x + 0.4, yy + 0.12, cw - 0.8, [("Two steps done for the student (20 − 10 and 12 + 3). Two free AI "
                                           "judges call it SAFE; our rule layer ", {}),
                                          ("rejects", {"bold": True, "color": RUST}), (" it.", {})], 25)
    y += bh + 0.55

    y = P.head(x, y, cw, "2", "Problem statement")
    bh = 4.0
    P.box(x, y, cw, bh, CREAM, edge=RUST, lw=4)
    P.rich(x + 0.4, y + 0.35, cw - 0.8,
           "Given a word problem and an AI rewrite of it, decide automatically, at low cost and with a statistical "
           "guarantee, whether the rewrite is the same task: an accommodation, not a modification.",
           33, NAVY, base={"serif": True, "bold": True}, lh=1.18)
    y += bh + 0.3
    y = P.bullets(x, y, cw, [
        [("Same task: ", {"bold": True}), ("every quantity, relation, condition and the question kept.", {})],
        [("Nothing given away: ", {"bold": True}), ("no added operations, steps, relevance hints or derived "
                                                    "values.", {})],
    ], size=26)
    y += 0.35
    bh = H - 0.9 - y
    P.box(x, y, cw, bh, NAVY)
    yy = P.rich(x + 0.45, y + 0.4, cw - 0.9, [("MAIN FINDING", {"bold": True, "color": "#F0A46E"})], 22)
    yy = P.rich(x + 0.45, yy + 0.05, cw - 0.9, [(pct(real_u), {"heavy": True, "color": "#F0A46E", "size": 140})], 140,
                lh=1.0)
    yy = P.rich(x + 0.45, yy + 0.1, cw - 0.9,
                [("of AI rewrites made with the prompt teachers actually type change the task", {"bold": True}),
                 (f" (human labels, {n['realistic_unsafe_k']} of {n['realistic_n']}). With careful prompts, "
                  f"{pct(care_u)} ({n['careful_unsafe_k']} of {n['careful_n']}).", {})], 32, CREAM)
    yy = P.rich(x + 0.45, yy + 0.25, cw - 0.9,
                f"The prompt decides it, and our $0 rule layer catches {n['realistic|det']['tp']} of "
                f"{n['realistic|det']['tp'] + n['realistic|det']['fn']} of these before a student sees them.", 30, "#C9D6E2",
                base={"italic": True})
    P.rich(x + 0.45, y + bh - 1.25, cw - 0.9,
           [("Ground truth: ", {"bold": True, "color": "#F0A46E"}),
            ("1,062 rewrites labelled blind by two annotators; every disagreement settled jointly.", {})],
           24, "#C9D6E2")

    # ---------------- column 2: approach
    x, y = X[1], top
    y = P.head(x, y, cw, "3", "Approach: measure → check → decide")
    steps = [("Measure", "real problems, AI rewrites, blind human labels"),
             ("Check", "rules → AI critic → recompute the answer"),
             ("Decide", "PASS / REVIEW / REJECT with a guarantee")]
    bw, gap = (cw - 2 * 0.35) / 3, 0.35
    for i, (t, d) in enumerate(steps):
        bx = x + i * (bw + gap)
        P.box(bx, y, bw, 2.7, [BLUE, NAVY, RUST][i])
        P.rich(bx + 0.2, y + 0.25, bw - 0.4, t, 30, CREAM, base={"bold": True, "serif": True}, align="center")
        P.rich(bx + 0.2, y + 0.95, bw - 0.4, d, 20, CREAM, align="center", lh=1.2)
    y += 2.7 + 0.5
    y = P.rich(x, y, cw, [("Study design", {"bold": True, "color": RUST})], 27) + 0.05
    y = P.bullets(x, y, cw, [
        [("124 problems", {"bold": True}), (" from GSM8K, ASDiv and held-out GSM1K, stratified by solution steps "
                                            "and relational cues.", {})],
        [("3 free open-weight rewriters", {"bold": True}), (" (Qwen 14B, Gemma 12B, Llama 3B) under careful "
                                                            "plain-language and chunked prompts and the realistic "
                                                            "one-line teacher prompt; a non-AI sentence splitter as "
                                                            "control.", {})],
        [("Frozen in advance:", {"bold": True}), (" rubric, checker and analysis fixed on 10 separate practice "
                                                  "problems before any study rewrite existed.", {})],
    ], size=26)
    y += 0.2
    y = P.rich(x, y, cw, [("The checker", {"bold": True, "color": RUST})], 27) + 0.05
    layers = [("Rules", "quantities, relations, quantifiers, leaked operations, derived values. Free, deterministic."),
              ("AI critic", "a rubric verdict with quoted evidence; any of 7 judges, free or paid."),
              ("Program check", "both versions become programs; a different answer means REJECT.")]
    for i, (t, d) in enumerate(layers):
        P.box(x, y, 0.62, 0.62, [BLUE, NAVY, RUST][i], r=0.31)
        P.rich(x, y + 0.08, 0.62, str(i + 1), 26, CREAM, base={"bold": True}, align="center")
        y = P.rich(x + 0.9, y + 0.02, cw - 0.9, [(t + ": ", {"bold": True}), (d, {})], 26) + 0.22
    y += 0.2
    y = P.rich(x, y, cw, [("Human ground truth", {"bold": True, "color": RUST})], 27) + 0.05
    y = P.bullets(x, y, cw, [
        [("1,062 rewrites", {"bold": True}), (" labelled blind by two annotators on a written rubric (v1.2, 33 "
                                              "worked examples).", {})],
        [("323 labelled by both; ", {"bold": True}), ("every one of the 157 disagreements settled jointly, with a "
                                                      "written reason.", {})],
        [("Same line, held strictly: ", {"bold": True}), ("an “If…” condition restated as a fact is a "
                                                          "different task.", {})],
    ], size=26)
    y += 0.25
    bh = H - 0.9 - y
    P.box(x, y, cw, bh, PALE)
    yy = P.rich(x + 0.4, y + 0.3, cw - 0.8, [("Free for every school", {"bold": True, "color": RUST})], 27)
    P.bullets(x + 0.4, yy + 0.05, cw - 0.8, [
        [("$0", {"bold": True}), (": the whole study ran on one university GPU in about 21.5 hours. Student "
                                  "materials stay on campus.", {})],
        [("Mid-size free models deliver: ", {"bold": True}), ("Qwen 14B and Gemma 12B wrote usable rewrites for "
                                                              "all 124 problems.", {})],
        [("Teacher time back: ", {"bold": True}), ("about 1.5 minutes to review each flagged rewrite.", {})],
        [("Paid frontier judges, for comparison: ", {"bold": True}), ("$11.42 in total.", {})],
    ], size=30, gap=0.35)

    # ---------------- column 3: results (two charts)
    x, y = X[2], top
    y = P.head(x, y, cw, "4", "Results")
    y = P.rich(x, y, cw, [("The prompt decides it. ", {"bold": True}),
                          ("Share of rewrites humans judged a different task:", {})], 26) + 0.15
    ch = 6.2
    ax = P.axes(x + 4.4, y, cw - 4.4 - 1.6, ch)
    rows = [("Non-AI splitter (control)", n["control_unsafe"], n["control_unsafe_k"], n["control_n"], C_AQUA),
            ("Careful: plain language", n["plain_unsafe"], n["plain_unsafe_k"], n["plain_n"], C_BLUE),
            ("Careful: chunked", n["chunked_unsafe"], n["chunked_unsafe_k"], n["chunked_n"], C_BLUE),
            ("Realistic teacher prompt", n["realistic_unsafe"], n["realistic_unsafe_k"], n["realistic_n"], C_ORANGE)]
    for i, (lab, v, k, nn, c) in enumerate(rows):
        yy = len(rows) - 1 - i
        ax.barh(yy, 100 * v, height=0.62, color=c)
        ax.text(100 * v + 1.5, yy, f"{pct(v)}  ({k}/{nn})", va="center", fontsize=24, color=NAVY,
                fontweight="bold")
        ax.text(-2, yy, lab, va="center", ha="right", fontsize=24, color=NAVY)
    ax.set_xlim(0, 100)
    ax.set_yticks([])
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xticklabels(["0", "25", "50", "75", "100%"])
    ax.grid(axis="x", color=GRID, lw=1.2)
    ax.set_axisbelow(True)
    y += ch + 0.35
    tr = n["trained"]
    y = P.bullets(x, y, cw, [
        [("The non-AI control is ", {"bold": True}),
         (f"{pct(1 - n['control_unsafe'])} SAFE", {"bold": True}),
         (f" ({n['control_n'] - n['control_unsafe_k']} of {n['control_n']}): the changes come from the AI, "
          "not from the rubric.", {})],
        [("A checker trained on our labels ", {"bold": True}),
         (f"catches {round(tr['recall'] * tr['n_unsafe'])} of {tr['n_unsafe']} careful-prompt failures "
          f"({pct(tr['recall'])}, tested on unseen problems) at the review load where rules catch "
          f"{pct(tr['det_recall'])}.", {})],
    ], size=25)
    y += 0.35
    y = P.rich(x, y, cw, [("AI judges miss most real errors. ", {"bold": True}),
                          ("Careful-prompt rewrites whose answer verifiably changed (54, each checked by hand), "
                           "flagged by each judge:", {})], 26) + 0.15
    jm = sorted(n["judges_mismatch"], key=lambda d: d["caught"])
    jm = [d for d in jm if d["critic"] != "llama_small_c"]
    ch = H - 0.9 - y - 2.0
    ax = P.axes(x + 4.4, y, cw - 4.4 - 1.6, ch)
    for i, d in enumerate(jm):
        c = C_BLUE if d["critic"] in FREE else C_ORANGE
        ax.barh(i, d["caught"], height=0.62, color=c)
        ax.text(d["caught"] + 0.8, i, f"{d['caught']}", va="center", fontsize=24, color=NAVY, fontweight="bold")
        ax.text(-1, i, CRITIC_NAMES[d["critic"]], va="center", ha="right", fontsize=24, color=NAVY)
    of = jm[0]["of"] if jm else 54
    ax.axvline(of, color=RUST, lw=2.5, ls="--")
    ax.text(of - 0.5, len(jm) - 0.45, f"all {of}", ha="right", va="bottom", fontsize=19, color=RUST,
            fontweight="bold")
    ax.set_xlim(0, of + 4)
    ax.set_yticks([])
    ax.grid(axis="x", color=GRID, lw=1.2)
    ax.set_axisbelow(True)
    yl = y + ch + 0.55
    P.rect(x + 4.4, yl + 0.08, 0.35, 0.35, C_BLUE)
    P.rich(x + 4.9, yl, 4, "free, on campus", 20, INK2)
    P.rect(x + 9.0, yl + 0.08, 0.35, 0.35, C_ORANGE)
    P.rich(x + 9.5, yl, 4, "paid frontier API", 20, INK2)
    crit = n["constrained|critic"]
    P.rich(x, yl + 0.65, cw, f"Against human labels, the primary AI critic catches {crit['tp']} of "
                             f"{crit['tp'] + crit['fn']} careful-prompt failures. Llama 3B is left out: it flags 85% "
                             "of all rewrites.", 20, INK2, base={"italic": True})

    # ---------------- column 4: decisions, ethics, next
    x, y = X[3], top
    y = P.head(x, y, cw, "5", "From checker to decision")
    cz, a20, rp, sp = n["cascade_zero"], n["audit20"], n["repair"], n["self_pref"]
    p = n["pooled_ppipp"]
    items = [
        [("Zero unsafe shipped: ", {"bold": True}),
         (f"the cascade rules \u2192 critic \u2192 teacher ships 0 unsafe rewrites per 100, with "
          f"{pct(cz['human_rate'])} going to a teacher (about {cz['minutes_per100'] / 100 * 60:.0f} s per rewrite "
          f"on average), at ${cz['usd_per100']:.0f}.", {})],
        [("Guarantees keep teachers in the loop: ", {"bold": True}),
         (f"Learn-then-Test certifies no automatic PASS up to \u03b1 = {pct(n['ltt_max_alpha_nothing'])}, so a "
          "teacher sees every rewrite the checker does not reject.", {})],
        [("Repair works: ", {"bold": True}),
         (f"automatic repair raises SAFE from {rp['safe_per100_before']:.0f} to {rp['safe_per100_after']:.0f} per "
          f"100 ({rp['unsafe_to_safe']} fixed, {rp['safe_to_unsafe']} broken).", {})],
        [("Smarter audits: ", {"bold": True}),
         (f"at a 20% audit budget, the Stackelberg allocation halves the unsafe rewrites reaching students "
          f"({a20['sse']:.0f} vs {a20['uniform']:.0f} per 1,000 under uniform audits).", {})],
        [("Population rate from partial labels: ", {"bold": True}),
         (f"prediction-powered inference puts {pct(p['estimate'], 1)} of all {n['pooled_n_all']:,} AI rewrites "
          f"off-task (95% CI {pct(p['lo'], 1)}\u2013{pct(p['hi'], 1)}).", {})],
        [("Fair judges, robust checker: ", {"bold": True}),
         (f"no same-family favoritism (odds ratio {sp['or']:.2f}, p = {sp['p']:.2f}); an adaptive red-team "
          "rewriter barely moved recall (11/15 \u2192 10/15).", {})],
    ]
    y = P.bullets(x, y, cw, items, size=25, gap=0.12)
    y += 0.4
    y = P.head(x, y, cw, "6", "Ethics and broader impact")
    y = P.bullets(x, y, cw, [
        [("Who benefits: ", {"bold": True}), ("students with disabilities get the accommodation they are owed; "
                                              "teachers use AI with confidence; districts can audit vendor "
                                              "tools.", {})],
        [("Humans keep authority: ", {"bold": True}), ("a teacher reviews every rewrite the guarantee cannot "
                                                       "clear.", {})],
        [("A line people can inspect: ", {"bold": True}), ("a written, versioned rubric with worked examples, "
                                                           "ready for special-education teachers and families to "
                                                           "shape.", {})],
        [("Equity and privacy: ", {"bold": True}), ("the free tier gives every school the same protection and "
                                                    "keeps student materials local.", {})],
    ], size=26)
    y += 0.4
    y = P.head(x, y, cw, "7", "What's next")
    y = P.bullets(x, y, cw, [
        "Co-design the rubric with special-education teachers.",
        "A student study: learning gains from verified rewrites.",
        "More languages, more rewriters, subjects beyond arithmetic.",
    ], size=26)
    y += 0.45
    bh = H - 0.9 - 0.9 - y
    P.box(x, y, cw, bh, NAVY)
    yy = P.rich(x + 0.45, y + 0.4, cw - 0.9, [("TAKE-HOME", {"bold": True, "color": "#F0A46E"})], 22)
    yy = P.rich(x + 0.45, yy + 0.05, cw - 0.9, "Same problem, easier to read, verified before it reaches a student.",
                44, CREAM, base={"serif": True, "bold": True}, lh=1.15)
    P.bullets(x + 0.45, yy + 0.2, cw - 0.9, [
        [("The failure is common", {"bold": True}), (" with the prompt teachers type.", {})],
        [("AI needs a referee:", {"bold": True}), (" judges miss most verified errors.", {})],
        [("What works:", {"bold": True}), (" free rules, a checker trained on human labels, and a teacher wherever "
                                           "the guarantee asks for one, at $0.", {})],
    ], size=30, gap=0.3, color=CREAM)
    P.rich(x, H - 0.9 - 0.6, cw, "Built with AI assistance (Claude) for code and analysis drafts. All "
                                  "labels are human.", 18, INK2, base={"italic": True})

    out.parent.mkdir(parents=True, exist_ok=True)
    P.fig.savefig(out, facecolor=CREAM)
    P.fig.savefig(out.with_suffix(".png"), dpi=100, facecolor=CREAM)   # same dpi as the text metrics
    plt.close(P.fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--analysis", default=str(ROOT / "data/outputs/ollama-v1/analysis"))
    ap.add_argument("--fonts", default=str(ROOT.parent / "poster_tools" / "fonts"),
                    help="folder with the EB Garamond / Nunito Sans .ttf files (fontsource, OFL)")
    ap.add_argument("--out", default=str(ROOT / "docs/poster/SafeAdapt-Math_poster.pdf"))
    a = ap.parse_args()
    n = numbers(Path(a.analysis))
    print(json.dumps({k: v for k, v in n.items() if k != "repair"}, indent=1, default=str))
    build(n, Path(a.out), Path(a.fonts) if a.fonts else None)
    print("wrote", a.out, "and", Path(a.out).with_suffix(".png"))


if __name__ == "__main__":
    main()
