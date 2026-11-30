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
REPO = "https://github.com/harshitaggarwal01/cs2880"   # repository root: opens main, survives branch changes
CRITIC_NAMES = {"qwen_big_c": "Qwen 32B (free)", "gemma_c": "Gemma 12B (free)", "llama_small_c": "Llama 3B (free)",
                "haiku55c": "Claude Haiku 5.5", "sonnet55c": "Claude Sonnet 5.5", "luna6c": "GPT-6 Luna",
                "sol61c": "GPT-6.1 Sol"}
FREE = {"qwen_big_c", "gemma_c", "llama_small_c"}
JUDGE_ROWS = {"Qwen3 32B (free, primary)", "Gemma 3 12B (free)", "Llama 3.2 3B (free)", "Claude Haiku 5.5",
              "Claude Sonnet 5.5", "GPT-6 Luna", "GPT-6.1 Sol"}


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
    su = r[(r.outcome == "SAFE_AND_USEFUL") & (r.model != "deterministic")]
    for name, ts in (("plain", ["plain"]), ("chunked", ["chunked"]), ("realistic", ["naive"])):
        g = su[su.transformation.isin(ts)]
        n[f"{name}_useful"] = g.k.sum() / g.n.sum()
    g = r[(r.outcome == "SAFE_AND_USEFUL") & (r.model == "deterministic")]
    n["control_useful"] = g.k.sum() / max(g.n.sum(), 1)
    jc = pd.read_csv(analysis / "judges_careful.csv")
    n["careful_checkers"] = jc.to_dict("records")
    sens = pd.read_csv(analysis / "sensitivity.csv")
    s_if = sens[sens.analysis == "if_rule"].set_index("group")
    n["careful_if_only"] = int(s_if.loc["careful (plain+chunked)", "if_only_items"])
    n["careful_lenient"] = float(s_if.loc["careful (plain+chunked)", "unsafe_lenient_if"])
    n["realistic_lenient"] = float(s_if.loc["realistic", "unsafe_lenient_if"])
    lt = pd.read_csv(analysis / "ltt_trained.csv")
    c = lt[(lt.score == "score_trained") & (lt.method == "crc") & (lt.alpha == 0.05)].iloc[0]
    c0 = lt[(lt.score == "score_checker") & (lt.method == "crc") & (lt.alpha == 0.05)].iloc[0]
    n["crc_trained05"] = {"pass": float(c.pass_rate_mean), "unsafe_among": float(c.unsafe_among_passed_mean),
                          "joint": float(c.unsafe_and_passed_mean),
                          "pass_lo": float(c.pass_rate_lo), "pass_hi": float(c.pass_rate_hi),
                          "checker_pass": float(c0.pass_rate_mean)}
    n["ltt_trained_none"] = bool((lt[(lt.method == "ltt")].pass_rate_mean == 0).all())
    ad = pd.read_csv(analysis / "audit_game_detect08.csv")
    ad = ad[ad.budget_frac == 0.2].set_index("method")
    n["audit20_d08"] = {m: float(ad.loc[m, "unsafe_per_1000"]) for m in ("sse", "proportional", "uniform")}
    # worst case over targets with every failure rate at its upper confidence bound (where "robust" wins)
    n["audit20_d08_hi"] = {m: float(ad.loc[m, "worst_case_per_1000"]) for m in ("sse", "robust", "proportional", "uniform")}
    cc = pd.read_csv(analysis / "cascade_calibrated.csv").set_index("policy_name")
    top = cc.drop(index="(all splits)").sort_values("freq", ascending=False).iloc[0]
    n["cascade_heldout"] = {"policy": top.name, "freq": float(top.freq), "unsafe": float(top.unsafe_shipped_mean),
                            "lo": float(top.unsafe_shipped_lo), "hi": float(top.unsafe_shipped_hi)}
    jv = pd.read_csv(analysis / "judges_v2.csv")
    jv = jv[jv.basis == "not_safe"]
    n["judges_v2"] = {}
    for judge, g in jv.groupby("judge"):
        v1 = g[g.prompt == "v1"].iloc[0]
        best = g[g.prompt != "v1"].sort_values("tp", ascending=False).iloc[0]
        n["judges_v2"][judge] = {"v1": int(v1.tp), "v1_flag": float(v1.flag_rate), "v2": int(best.tp),
                                 "v2_flag": float(best.flag_rate), "v2_prompt": best.prompt,
                                 "v2_precision": float(best.precision), "n_unsafe": int(v1.n_unsafe),
                                 "usd": float(g[g.prompt == best.prompt].usd_spent.iloc[0]),
                                 "v1_fp": int(v1.fp), "v2_fp": int(best.fp), "n_safe": int(best.fp + best.tn)}
    n["judges_v2_spend"] = float(jv[jv.prompt != "v1"].usd_spent.sum())
    # review follow-up: catches on failures that break only the "If…" rule vs all other failures
    sp_ = pd.read_csv(analysis / "judges_v2_if_split.csv").set_index(["judge", "prompt"])
    for judge, d in n["judges_v2"].items():
        a, b = sp_.loc[(judge, "v1")], sp_.loc[(judge, d["v2_prompt"])]
        d.update(if_n=int(a.pure_if_n), if_v1=int(a.pure_if_flagged), if_v2=int(b.pure_if_flagged),
                 other_n=int(a.other_unsafe_n), other_v1=int(a.other_unsafe_flagged),
                 other_v2=int(b.other_unsafe_flagged))
    agr = pd.read_csv(analysis / "agreement_by_condition.csv").set_index("group")
    n["kappa_careful"] = float(agr.loc["careful (plain+chunked)", "kappa_safe"])
    # pre-registered held-out test (scripts/heldout.py; 62 new problems, one annotator)
    ho = pd.read_csv(analysis / "heldout.csv").set_index("method")
    n["heldout"] = {"sol_tp": int(ho.loc["judge_v2_sol61c", "tp"]), "n_unsafe": int(ho.loc["judge_v2_sol61c", "n_unsafe"]),
                    "sol_fa": float(ho.loc["judge_v2_sol61c", "false_alarm_rate"]),
                    "learned_tp": int(ho.loc["learned_flag", "tp"]),
                    "usd": float(ho[ho.index.str.startswith("judge_v2")].usd_spent.sum())}
    # "If…" prompt fix (scripts/iffix.py): share of chunked rewrites of "if" problems that drop the "if"
    fx = pd.read_csv(analysis / "iffix.csv")
    prim = fx[fx.outcome.str.startswith("PRIMARY")].copy()
    prim["who"] = prim.outcome.str.split("|").str[1].str.strip().fillna("all")
    n["iffix"] = {r.who: (float(r.v1), float(r.v2), int(r.n_pairs), int(r.v1_only), int(r.v2_only))
                  for r in prim.itertuples()}
    stt = pd.read_csv(analysis / "solve_test.csv")
    stt = stt[(stt.transformation == "llm_all") & (stt.metric == "mean4")] if "metric" in stt else stt
    n["solve"] = {}
    for _, r in stt.iterrows():
        if r.group in ("SAFE", "leak_only", "changed_math"):
            n["solve"][(r.solver, r.group)] = {"acc_original": float(r.acc_original),
                                               "acc_rewrite": float(r.acc_rewrite), "diff": float(r["diff"]),
                                               "lo": float(r.ci_lo), "hi": float(r.ci_hi)}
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

def build(n: dict, out: Path, fonts: Path | None, lead: str = "two") -> None:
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
                                      ("     Harvard COMPSCI 2880: AI for Social Impact  ·  Fall 2026",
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
    cc = {d["checker"]: d for d in n["careful_checkers"]}
    trained = next(d for k, d in cc.items() if k.startswith("Trained"))
    crc = n["crc_trained05"]
    ORANGE_T, MUTED = "#F0A46E", "#C9D6E2"

    # ---------------- column 1: why + example + problem + main finding
    x, y = X[0], top
    y = P.head(x, y, cw, "1", "Why it matters")
    y = P.bullets(x, y, cw, [
        [("Students with IEPs and 504 plans are owed ", {}), ("accommodations", {"bold": True}),
         (": the same task, made accessible (plain language, chunking).", {})],
        [("A ", {}), ("modification", {"bold": True}), (" changes the task. An IEP can authorize one; an AI tool "
                                                         "making one silently changes what the grade certifies.", {})],
        [("Teachers now ask AI to write accommodations. A rewrite that works out a number ", {}),
         ("looks", {"italic": True}), (" more helpful, so it is the one most likely to be approved.", {})],
    ])
    y += 0.2
    y0 = y
    yy = P.rich(x + 0.4, y + 0.3, cw - 0.8, [("One “helpful” rewrite", {"bold": True, "color": RUST}),
                                             ("  (careful plain-language prompt, study problem)", {"color": INK2})], 23)
    yy = P.rich(x + 0.4, yy + 0.05, cw - 0.8, [("Original: ", {"bold": True}),
                                               ("“Rani has ten more crabs than Monic, who has 4 fewer crabs than "
                                                "Bo. If Bo has 40 crabs, calculate the total number of crabs the three "
                                                "have together.”", {})], 24)
    yy = P.rich(x + 0.4, yy + 0.12, cw - 0.8, [("Rewrite: ", {"bold": True}),
                                               ("“Bo has 40 crabs. Monic has 4 fewer crabs than Bo, so ", {}),
                                               ("Monic has 40 − 4 = 36 crabs.", {"bold": True}),
                                               (" Rani has 10 more crabs than Monic, so ", {}),
                                               ("Rani has 36 + 10 = 46 crabs.", {"bold": True}),
                                               (" How many crabs do Bo, Monic, and Rani have together?”", {})], 24)
    yy = P.rich(x + 0.4, yy + 0.12, cw - 0.8, [("Two of the three steps are done for the student. Our checker ", {}),
                                               ("rejects", {"bold": True, "color": RUST}), (" it.", {})], 24)
    P.box(x, y0, cw, yy - y0 + 0.3, PALE)
    y = yy + 0.3 + 0.5

    y = P.head(x, y, cw, "2", "Problem statement")
    y0 = y
    yy = P.rich(x + 0.4, y + 0.35, cw - 0.8,
                "Given a word problem and an AI rewrite of it, decide automatically, at low cost and with "
                "statistical risk control, whether the rewrite is the same task: an accommodation, not a "
                "modification.", 31, NAVY, base={"serif": True, "bold": True}, lh=1.18)
    P.box(x, y0, cw, yy - y0 + 0.3, CREAM, edge=RUST, lw=4)
    y = yy + 0.3 + 0.25
    y = P.bullets(x, y, cw, [
        [("Same task: ", {"bold": True}), ("every quantity, relation, condition and the question kept.", {})],
        [("Nothing given away: ", {"bold": True}), ("no added operations, steps, relevance hints or derived "
                                                    "values.", {})],
    ], size=25)
    y += 0.3
    bh = H - 0.9 - y
    P.box(x, y, cw, bh, NAVY)
    yy = P.rich(x + 0.45, y + 0.35, cw - 0.9, [("MAIN FINDING", {"bold": True, "color": ORANGE_T})], 22)
    if lead == "two":
        half = (cw - 0.9) / 2
        for i, (v, cap) in enumerate(((real_u, f"with a one-line request ({n['realistic_unsafe_k']}/{n['realistic_n']})"),
                                      (care_u, f"even with careful prompts ({n['careful_unsafe_k']}/{n['careful_n']})"))):
            P.rich(x + 0.45 + i * half, yy, half, [(pct(v), {"heavy": True, "color": ORANGE_T if i == 0 else CREAM})],
                   124, lh=1.0)
            P.rich(x + 0.45 + i * half, yy + 1.85, half - 0.3, cap, 26, MUTED)
        yy += 1.85 + 1.05
        yy = P.rich(x + 0.45, yy + 0.05, cw - 0.9,
                    [("of rewrites by three free AI models change the task", {"bold": True}),
                     (f" (human labels). Most careful-prompt failures restate an “If…” condition as a "
                      f"fact; without that rule, {pct(n['careful_lenient'])} of careful rewrites still fail.", {})],
                    30, CREAM)
    else:
        yy = P.rich(x + 0.45, yy + 0.05, cw - 0.9, [(pct(real_u), {"heavy": True, "color": ORANGE_T, "size": 130})],
                    130, lh=1.0)
        yy = P.rich(x + 0.45, yy + 0.1, cw - 0.9,
                    [("of rewrites by three free AI models, given a one-line teacher request, change the task",
                      {"bold": True}),
                     (f" (human labels, {n['realistic_unsafe_k']} of {n['realistic_n']}). Careful prompts: "
                      f"{pct(care_u)} ({n['careful_unsafe_k']} of {n['careful_n']}).", {})], 29, CREAM)
    sol, qwen = n["judges_v2"]["sol61c"], n["judges_v2"]["qwen_big_c"]
    ho_ = n["heldout"]
    yy = P.rich(x + 0.45, yy + 0.3, cw - 0.9, [("HOW WE FIX IT  ", {"bold": True, "color": ORANGE_T}),
                                               ("Give the judge our rubric: ", {"bold": True}),
                                               (f"GPT-6.1 Sol then catches {sol['v2']} of {sol['n_unsafe']} careful-prompt "
                                                f"failures (about ${sol['usd'] / 310:.3f} per rewrite), with "
                                                f"{sol['v2_fp']} false alarms among {sol['n_safe']} safe rewrites; it "
                                                f"replicates on 62 new problems (pre-registered): {ho_['sol_tp']} of "
                                                f"{ho_['n_unsafe']}. ", {}),
                                               ("Free tier: ", {"bold": True}),
                                               (f"the free judge cannot use the rubric ({qwen['v2']} of {qwen['n_unsafe']}); a "
                                                f"checker trained on our labels catches {trained['caught']}.", {})], 28, CREAM)
    P.rich(x + 0.45, y + bh - 1.2, cw - 0.9, [("Ground truth: ", {"bold": True, "color": ORANGE_T}),
                                              ("1,062 rewrites labelled by two team members, blind to the model; "
                                               "323 by both, disagreements settled jointly.", {})],
           23, MUTED)

    # ---------------- column 2: approach
    x, y = X[1], top
    y = P.head(x, y, cw, "3", "Approach: measure → check → decide")
    steps = [("Measure", "real problems, AI rewrites, blind human labels"),
             ("Check", "rules → AI critic → recompute → learned checker"),
             ("Decide", "PASS / REVIEW / REJECT under risk control")]
    bw, gap = (cw - 2 * 0.35) / 3, 0.35
    for i, (t, d) in enumerate(steps):
        bx = x + i * (bw + gap)
        P.box(bx, y, bw, 2.7, [BLUE, NAVY, RUST][i])
        P.rich(bx + 0.2, y + 0.25, bw - 0.4, t, 30, CREAM, base={"bold": True, "serif": True}, align="center")
        P.rich(bx + 0.2, y + 0.95, bw - 0.4, d, 20, CREAM, align="center", lh=1.2)
    y += 2.7 + 0.45
    y = P.rich(x, y, cw, [("Study design", {"bold": True, "color": RUST})], 27) + 0.05
    y = P.bullets(x, y, cw, [
        [("124 problems", {"bold": True}), (" from GSM8K, ASDiv and held-out GSM1K, stratified by solution steps "
                                            "and relational cues.", {})],
        [("3 free open-weight rewriters", {"bold": True}), (" (Qwen 14B, Gemma 12B, Llama 3B): careful "
                                                            "plain-language and chunked prompts, a one-line teacher "
                                                            "request, and a non-AI sentence splitter as control.", {})],
        [("Fixed in advance:", {"bold": True}), (" design and checker before any study rewrite was generated "
                                                 "(tuned on 10 separate practice problems); rubric v1.2 before any "
                                                 "was labelled. Added after labelling: the learned checker and the "
                                                 "rubric judge prompts, then tested on a pre-registered held-out "
                                                 "set.", {})],
    ], size=25)
    y += 0.15
    y = P.rich(x, y, cw, [("The checker", {"bold": True, "color": RUST})], 27) + 0.05
    layers = [("Rules", "quantities, relations, quantifiers, leaked operations, derived values. Free."),
              ("AI critic", "a verdict with quoted evidence; any of 7 judges, free or paid."),
              ("Program check", "both versions become programs; a different answer means REJECT."),
              ("Learned checker", "rule flags + text features, trained on the human labels, "
                                  "tested on problems it never saw.")]
    for i, (t, d) in enumerate(layers):
        P.box(x, y, 0.62, 0.62, [BLUE, NAVY, RUST, C_AQUA][i], r=0.31)
        P.rich(x, y + 0.08, 0.62, str(i + 1), 26, CREAM, base={"bold": True}, align="center")
        y = P.rich(x + 0.9, y + 0.02, cw - 0.9, [(t + ": ", {"bold": True}), (d, {})], 25) + 0.2
    y += 0.15
    y = P.rich(x, y, cw, [("Human ground truth", {"bold": True, "color": RUST})], 27) + 0.05
    y = P.bullets(x, y, cw, [
        [("1,062 rewrites labelled by two team members", {"bold": True}),
         (", blind to the model, on a written rubric (v1.2, 33 worked examples).", {})],
        [("323 double-labelled: ", {"bold": True}),
         (f"κ 0.68 before adjudication ({n['kappa_careful']:.2f} on careful prompts); all 157 disagreements "
          "settled jointly, each with a written reason.", {})],
        [("Assessment standard: ", {"bold": True}), ("an “If…” condition restated as a fact counts as "
                                                     "a changed task.", {})],
    ], size=25)
    y += 0.25
    y0 = y
    yy = P.rich(x + 0.4, y + 0.3, cw - 0.8, [("Runs on one GPU, no API fees", {"bold": True, "color": RUST})], 27)
    yy = P.bullets(x + 0.4, yy + 0.05, cw - 0.8, [
        [("Compute: ", {"bold": True}), ("one university GPU, about 21.5 hours to write, check and repair "
                                                "every rewrite; student materials stay on campus.", {})],
        [("Mid-size free models: ", {"bold": True}), ("Qwen 14B and Gemma 12B produced format-valid rewrites "
                                                      "for all 124 problems.", {})],
        [("Paid frontier judges, for comparison: ", {"bold": True}),
         (f"$11.42 for the judge comparison, ${n['judges_v2_spend']:.2f} for the rubric-prompt test, "
          f"${n['heldout']['usd']:.2f} for the held-out test.", {})],
        [("Teacher time: ", {"bold": True}), ("about 1.5 minutes per flagged rewrite (planning figure).", {})],
    ], size=29, gap=0.3)
    P.box(x, y0, cw, max(yy - y0 + 0.15, H - 0.9 - y0), PALE)

    # ---------------- column 3: results (two charts)
    x, y = X[2], top
    y = P.head(x, y, cw, "4", "Results")
    y = P.rich(x, y, cw, [("The prompt decides it. ", {"bold": True}),
                          ("Share of rewrites humans judged", {}), (" a different task", {"bold": True,
                                                                                         "color": "#C2410C"}),
                          (" vs ", {}), ("safe and more readable", {"bold": True, "color": "#0E7A55"}), (":", {})],
               25) + 0.15
    ch = 6.4
    ax = P.axes(x + 4.6, y, cw - 4.6 - 1.7, ch)
    rows = [("Non-AI splitter (control)", n["control_unsafe"], n["control_unsafe_k"], n["control_n"],
             n["control_useful"]),
            ("Careful: plain language", n["plain_unsafe"], n["plain_unsafe_k"], n["plain_n"], n["plain_useful"]),
            ("Careful: chunked", n["chunked_unsafe"], n["chunked_unsafe_k"], n["chunked_n"], n["chunked_useful"]),
            ("One-line teacher request", n["realistic_unsafe"], n["realistic_unsafe_k"], n["realistic_n"],
             n["realistic_useful"])]
    for i, (lab, v, k, nn, use) in enumerate(rows):
        yy = len(rows) - 1 - i
        ax.barh(yy + 0.19, 100 * v, height=0.36, color=C_ORANGE)
        ax.barh(yy - 0.19, 100 * use, height=0.36, color=C_AQUA)
        ax.text(100 * v + 1.5, yy + 0.19, f"{pct(v)} ({k}/{nn})", va="center", fontsize=21, color=NAVY,
                fontweight="bold")
        ax.text(100 * use + 1.5, yy - 0.19, pct(use), va="center", fontsize=21, color=NAVY)
        ax.text(-2, yy, lab, va="center", ha="right", fontsize=23, color=NAVY)
    ax.set_xlim(0, 100)
    ax.set_yticks([])
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xticklabels(["0", "25", "50", "75", "100%"])
    ax.grid(axis="x", color=GRID, lw=1.2)
    ax.set_axisbelow(True)
    y += ch + 0.35
    best_useful = max(n["plain_useful"], n["chunked_useful"], n["realistic_useful"])
    g1, l3 = n["solve"][("gemma3:1b", "leak_only")], n["solve"][("llama3.2:3b", "leak_only")]
    fx_ = n["iffix"]
    y = P.bullets(x, y, cw, [
        [("Easier to solve, measured: ", {"bold": True}),
         (f"rewrites that leak (nearly all from the one-line request) raise a 1B model's accuracy from "
          f"{pct(g1['acc_original'])} to "
          f"{pct(g1['acc_rewrite'])} (Llama 3B: {pct(l3['acc_original'])} \u2192 {pct(l3['acc_rewrite'])}); SAFE "
          "rewrites leave it unchanged.", {})],
        [("Prompting buys safety by not adapting: ", {"bold": True}),
         (f"even the best prompt gives rewrites that are both safe and more readable only {pct(best_useful)} of "
          "the time.", {})],
        [("Where the line sits matters: ", {"bold": True}),
         (f"{n['careful_if_only']} of {n['careful_unsafe_k']} careful-prompt failures restate an \u201cIf\u2026\u201d "
          "condition; one-line-request failures do not hinge on it.", {})],
        [("One prompt sentence helps, model by model: ", {"bold": True}),
         (f"\u201ckeep the If\u2026 in the question\u201d cuts that restatement from {pct(fx_['all'][0])} to "
          f"{pct(fx_['all'][1])} (Gemma {pct(fx_['gemma_local'][0])} \u2192 {pct(fx_['gemma_local'][1])}, Qwen "
          f"{pct(fx_['qwen_local'][0])} \u2192 {pct(fx_['qwen_local'][1])}); checking is still needed.", {})],
    ], size=24, gap=0.12)
    y += 0.3
    y = P.rich(x, y, cw, [("AI judges need the rubric. ", {"bold": True}),
                          (f"Of the {trained['n_unsafe']} careful-prompt rewrites humans flagged, each checker "
                           "catches (and the share of all careful rewrites it flags):", {})], 25) + 0.15
    jv = n["judges_v2"]
    jrows = [("GPT-6.1 Sol", "sol61c", False), ("Claude Haiku 5.5", "haiku55c", False),
             ("Claude Sonnet 5.5", "sonnet55c", False), ("GPT-6 Luna", "luna6c", False),
             ("Qwen 32B (free)", "qwen_big_c", True)]
    ours = [("Learned checker (ours)", trained), ("Rules + critic + recompute", cc["Full checker: REJECT or REVIEW"]),
            ("Our rules", cc["Rules: REJECT or REVIEW"])]
    nrow = len(jrows) + len(ours)
    ch = H - 0.9 - y - 3.05  # room for the 5-line footnote
    ax = P.axes(x + 4.6, y, cw - 4.6 - 1.7, ch)
    LIGHT = "#B9C4CF"
    for k, (lab, key, free) in enumerate(jrows):
        yy = nrow - 1 - k
        d = jv[key]
        ax.barh(yy + 0.2, d["v1"], height=0.36, color=LIGHT)
        ax.barh(yy - 0.2, d["v2"], height=0.36, color=C_BLUE if free else C_ORANGE)
        ax.text(max(d["v1"], d["v2"]) + 0.8, yy, f"{d['v1']} \u2192 {d['v2']}  \u00b7 flags {pct(d['v2_flag'])}",
                va="center", fontsize=20, color=NAVY, fontweight="bold", zorder=5,
                bbox={"facecolor": CREAM, "edgecolor": "none", "pad": 1.5})
        ax.text(-1, yy, lab, va="center", ha="right", fontsize=22, color=NAVY)
    for k, (lab, d) in enumerate(ours):
        yy = len(ours) - 1 - k
        ax.barh(yy, d["caught"], height=0.6, color=C_AQUA)
        ax.text(d["caught"] + 0.8, yy, f"{d['caught']}  \u00b7 flags {pct(d['flag_rate'])}", va="center",
                fontsize=20, color=NAVY, fontweight="bold", zorder=5,
                bbox={"facecolor": CREAM, "edgecolor": "none", "pad": 1.5})
        ax.text(-1, yy, lab, va="center", ha="right", fontsize=22, color=NAVY)
    ax.axhline(len(ours) - 0.5, color=GRID, lw=1.5)
    ax.axvline(trained["n_unsafe"], color=RUST, lw=2.5, ls="--")
    ax.set_xlim(0, trained["n_unsafe"] + 26)
    ax.set_yticks([])
    ax.grid(axis="x", color=GRID, lw=1.2)
    ax.set_axisbelow(True)
    yl = y + ch + 0.5
    for j2, (c, t) in enumerate(((LIGHT, "AI judge, original prompt"), (C_ORANGE, "paid AI judge + our rubric"),
                                 (C_BLUE, "free AI judge + our rubric"), (C_AQUA, "our checker (free)"))):
        lx, ly = x + 0.2 + (j2 % 2) * (cw / 2), yl + (j2 // 2) * 0.45
        P.rect(lx, ly + 0.08, 0.32, 0.32, c)
        P.rich(lx + 0.45, ly, cw / 2 - 0.7, t, 19, INK2)
    P.rich(x, yl + 1.0, cw, f"Dashed line: all {trained['n_unsafe']} failures. \u201cRubric\u201d = our written "
                            "rubric with worked examples from practice problems, or \u201csolve both and compare\u201d; "
                            "best of the two shown. Both were written once, after we saw that most failures restate "
                            "an \u201cIf\u2026\u201d. Nearly all the gain is on those "
                            f"{sol['if_n']}: Sol {sol['if_v1']} \u2192 {sol['if_v2']}; on the other "
                            f"{sol['other_n']} it already caught {sol['other_v1']}. Pre-registered held-out test "
                            f"(62 new problems, one annotator): Sol caught {n['heldout']['sol_tp']} of "
                            f"{n['heldout']['n_unsafe']} with {n['heldout']['sol_fa']:.0%} false alarms.", 18, INK2,
           base={"italic": True})

    # ---------------- column 4: decisions, ethics, next
    x, y = X[3], top
    y = P.head(x, y, cw, "5", "From checker to decision")
    rp, sp, ad, ch_ = n["repair"], n["self_pref"], n["audit20_d08"], n["cascade_heldout"]
    ahi = n["audit20_d08_hi"]
    items = [
        [("A learned score earns risk control: ", {"bold": True}),
         (f"conformal risk control with the learned checker's score auto-passes {pct(crc['pass'])} of careful "
          f"rewrites while keeping the expected share both passed and unsafe under 5% (observed "
          f"{pct(crc['joint'], 1)}; 200 held-out splits); the rule-based score passes none. The stricter per-pass "
          "Learn-then-Test bound certifies none yet, so teachers stay in the loop.", {})],
        [("Cost-aware cascade: ", {"bold": True}),
         (f"chosen on held-out splits, rules → critic → ship lets {ch_['unsafe']:.0f} unsafe rewrites "
          f"per 100 through ({ch_['lo']:.0f}–{ch_['hi']:.0f}) with no teacher time; routing the rest to a "
          "teacher stops them only if teachers judge like our final labels, and sends most careful rewrites "
          "to a teacher.", {})],
        [("Repair, with a trade-off: ", {"bold": True}),
         (f"automatic repair raises SAFE from {rp['safe_per100_before']:.0f} to {rp['safe_per100_after']:.0f} per "
          f"100 ({rp['unsafe_to_safe']} fixed, {rp['safe_to_unsafe']} broken), but repaired text reads closer to the "
          f"original (presentation {rp['mean_delta_presentation']:+.1f}).", {})],
        [("Where to audit (attacker simulation): ", {"bold": True}),
         (f"at a 20% audit budget and 80% detection, a Stackelberg allocation leaves {ad['sse']:.0f} unsafe "
          f"rewrites per 1,000, vs {ad['proportional']:.0f} proportional and {ad['uniform']:.0f} uniform. If failure "
          f"rates sit at their upper bounds, a robust plan does best ({ahi['robust']:.0f} vs {ahi['sse']:.0f}).", {})],
        [("No same-family favoritism detected ", {"bold": True}),
         (f"among judges (odds ratio {sp['or']:.2f}, p = {sp['p']:.2f}).", {})],
    ]
    y = P.bullets(x, y, cw, items, size=24, gap=0.12)
    y += 0.35
    y = P.head(x, y, cw, "6", "Ethics and broader impact")
    y = P.bullets(x, y, cw, [
        [("Who benefits: ", {"bold": True}), ("students get the accommodation they are owed; teachers could use AI "
                                              "with confidence; districts could audit vendor tools.", {})],
        [("False alarms cost students too: ", {"bold": True}), ("a blocked faithful rewrite is a denied "
                                                                "accommodation, so we report both error types.", {})],
        [("A line people can inspect: ", {"bold": True}), ("a written, versioned rubric with worked examples, "
                                                           "ready for special-education teachers and families to "
                                                           "shape.", {})],
        [("Humans keep authority; data stays local.", {"bold": True})],
    ], size=24, gap=0.12)
    y += 0.35
    y = P.head(x, y, cw, "7", "What's next")
    y = P.bullets(x, y, cw, [
        "Audit the tools teachers use: ChatGPT, Gemini, MagicSchool, Diffit.",
        "Co-design the rubric with special-education teachers; expert labels.",
        "A teacher add-on with assessment and practice modes.",
    ], size=24, gap=0.1)
    y += 0.4
    bh = H - 0.9 - 0.9 - y
    P.box(x, y, cw, bh, NAVY)
    yy = P.rich(x + 0.45, y + 0.35, cw - 0.9, [("TAKE-HOME", {"bold": True, "color": ORANGE_T})], 22)
    yy = P.rich(x + 0.45, yy + 0.05, cw - 0.9, "Same problem, easier to read, checked before it reaches a student.",
                40, CREAM, base={"serif": True, "bold": True}, lh=1.12)
    P.bullets(x + 0.45, yy + 0.15, cw - 0.9, [
        [("Common: ", {"bold": True}), (f"{pct(real_u)} with a one-line request, {pct(care_u)} with careful "
                                        "prompts, and leaky rewrites really are easier to solve.", {})],
        [("Judges need the rubric: ", {"bold": True}),
         (f"{sol['v1']} \u2192 {sol['v2']} of {sol['n_unsafe']} for GPT-6.1 Sol; "
          f"{n['heldout']['sol_tp']} of {n['heldout']['n_unsafe']} on held-out problems.", {})],
        [("Free tier: ", {"bold": True}),
         (f"a checker trained on human labels ({trained['caught']} of {trained['n_unsafe']}) where the free judge "
          f"cannot ({qwen['v2']}).", {})],
    ], size=28, gap=0.28, color=CREAM)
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
    ap.add_argument("--lead", choices=["two", "realistic"], default="two",
                    help="two: 92%% and 22%% side by side (default); realistic: the one-line-request rate leads")
    a = ap.parse_args()
    n = numbers(Path(a.analysis))
    print(json.dumps({k: v for k, v in n.items() if k not in ("repair", "solve")}, indent=1, default=str))
    build(n, Path(a.out), Path(a.fonts) if a.fonts else None, a.lead)
    print("wrote", a.out, "and", Path(a.out).with_suffix(".png"))


if __name__ == "__main__":
    main()
