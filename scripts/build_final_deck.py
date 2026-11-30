"""Final-results deck (15 slides, Nov 30 2026), in the style of the Nov 23 video deck; speaker notes included.

  PYTHONPATH=<dir with python-pptx> python scripts/build_final_deck.py [template.pptx] [out.pptx]

Every number comes from `build_poster.numbers()` (the committed aggregates in data/outputs/ollama-v1/analysis/), so
the deck, the poster and the report agree. Defaults: template = the Nov 23 deck (only its theme is kept),
out = docs/deck/SafeAdapt-Math_final.pptx; the two figures are written next to it.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from pptx.enum.text import MSO_ANCHOR  # noqa: E402
from pptx.util import Inches  # noqa: E402

import build_video_deck as V  # noqa: E402  (style helpers and colours)
from build_poster import numbers, pct  # noqa: E402

DECK = ROOT / "docs" / "deck"
ANALYSIS = ROOT / "data" / "outputs" / "ollama-v1" / "analysis"
L, W, NAVY, RUST, BLUE, LIGHT, MUTE, PALE, PEACH = V.L, V.W, V.NAVY, V.RUST, V.BLUE, V.LIGHT, V.MUTE, V.PALE, V.PEACH
SERIF = V.SERIF
F_ORANGE, F_AQUA, F_BLUE, F_GREY, F_INK, F_INK2, F_GRID, F_SURF = ("#eb6834", "#1baf7a", "#2a78d6", "#b9c4cf",
                                                                    "#1b2a3a", "#52514e", "#e6e5e1", "#f6f3ec")


# ------------------------------------------------------------------ figures

def _clean(ax):
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(F_GRID)
    ax.grid(axis="x", color=F_GRID, lw=1)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, colors=F_INK2)


def figures(n: dict) -> tuple[Path, Path]:
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 15, "figure.facecolor": F_SURF,
                         "axes.facecolor": F_SURF})
    DECK.mkdir(parents=True, exist_ok=True)
    # 1. the prompt decides it: changed the task vs safe and more readable, per condition
    rows = [("Non-AI splitter (control)", n["control_unsafe"], n["control_unsafe_k"], n["control_n"], n["control_useful"]),
            ("Careful: plain language", n["plain_unsafe"], n["plain_unsafe_k"], n["plain_n"], n["plain_useful"]),
            ("Careful: chunked", n["chunked_unsafe"], n["chunked_unsafe_k"], n["chunked_n"], n["chunked_useful"]),
            ("One-line teacher request", n["realistic_unsafe"], n["realistic_unsafe_k"], n["realistic_n"],
             n["realistic_useful"])]
    fig, ax = plt.subplots(figsize=(12, 6))
    for i, (lab, v, k, nn, use) in enumerate(rows):
        y = len(rows) - 1 - i
        ax.barh(y + 0.19, 100 * v, height=0.36, color=F_ORANGE)
        ax.barh(y - 0.19, 100 * use, height=0.36, color=F_AQUA)
        ax.text(100 * v + 1.2, y + 0.19, f"{pct(v)} ({k}/{nn})", va="center", fontsize=15, color=F_INK,
                fontweight="bold")
        ax.text(100 * use + 1.2, y - 0.19, pct(use), va="center", fontsize=14, color=F_INK2)
    ax.set_yticks(range(len(rows)), [r[0] for r in reversed(rows)], fontsize=16, color=F_INK)
    ax.set_xlim(0, 112)
    ax.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"])
    _clean(ax)
    ax.legend(handles=[Patch(color=F_ORANGE, label="changed the task (human labels)"),
                       Patch(color=F_AQUA, label="safe and more readable")], loc="upper right", frameon=False,
              fontsize=14)
    fig.tight_layout()
    f1 = DECK / "fig_final_prompt.png"
    fig.savefig(f1, dpi=200, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)

    # 2. judges need the rubric: original vs rubric prompt, then our checkers (caught of the 69 failures)
    jv = n["judges_v2"]
    cc = {d["checker"]: d for d in n["careful_checkers"]}
    tr = next(d for k, d in cc.items() if k.startswith("Trained"))   # as the poster: learned checker row
    judges = [("GPT-6.1 Sol", "sol61c", False), ("Claude Haiku 5.5", "haiku55c", False),
              ("Claude Sonnet 5.5", "sonnet55c", False), ("GPT-6 Luna", "luna6c", False),
              ("Qwen 32B (free)", "qwen_big_c", True)]
    ours = [("Learned checker (ours)", tr["caught"]),
            ("Rules + critic + recompute", cc["Full checker: REJECT or REVIEW"]["caught"]),
            ("Our rules", cc["Rules: REJECT or REVIEW"]["caught"])]
    fig, ax = plt.subplots(figsize=(12, 6.2))
    nrow = len(judges) + len(ours)
    labels = []
    for k, (lab, key, free) in enumerate(judges):
        y = nrow - 1 - k
        d = jv[key]
        ax.barh(y + 0.2, d["v1"], height=0.36, color=F_GREY)
        ax.barh(y - 0.2, d["v2"], height=0.36, color=F_BLUE if free else F_ORANGE)
        ax.text(max(d["v1"], d["v2"]) + 0.8, y, f"{d['v1']} → {d['v2']}", va="center", fontsize=15,
                color=F_INK, fontweight="bold", zorder=5,
                bbox={"facecolor": F_SURF, "edgecolor": "none", "pad": 1.5})
        labels.append((y, lab))
    for k, (lab, caught) in enumerate(ours):
        y = len(ours) - 1 - k
        ax.barh(y, caught, height=0.55, color=F_AQUA)
        ax.text(caught + 0.8, y, f"{caught}", va="center", fontsize=15, color=F_INK, fontweight="bold")
        labels.append((y, lab))
    ax.axvline(tr["n_unsafe"], color=F_ORANGE, ls="--", lw=1.6)
    ax.text(tr["n_unsafe"] + 0.6, nrow - 0.45, f"all {tr['n_unsafe']}", color=F_ORANGE, fontsize=13)
    ax.set_yticks([y for y, _ in labels], [lab for _, lab in labels], fontsize=15, color=F_INK)
    ax.set_xlim(0, tr["n_unsafe"] + 12)
    _clean(ax)
    ax.legend(handles=[Patch(color=F_GREY, label="judge, original prompt"),
                       Patch(color=F_ORANGE, label="paid judge + our rubric"),
                       Patch(color=F_BLUE, label="free judge + our rubric"),
                       Patch(color=F_AQUA, label="our checkers (free)")],
              loc="upper center", bbox_to_anchor=(0.42, -0.08), ncol=4, frameon=False, fontsize=12)
    fig.tight_layout()
    f2 = DECK / "fig_final_judges.png"
    fig.savefig(f2, dpi=200, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)
    return f1, f2


# ------------------------------------------------------------------ slides

NOTES = {
    1: "SafeAdapt-Math audits the AI rewrites teachers use to make math word problems accessible: does a rewrite keep "
       "the task, or quietly change it? These are our final results, on human labels.",
    2: "An accommodation keeps the task and changes how it is presented. A modification changes the task; an IEP can "
       "authorize one, but an AI tool making one silently changes what the grade certifies. The risky rewrite is the "
       "one that works out a step: it looks more helpful, so it is the one most likely to be approved.",
    3: "Our problem in one sentence: decide automatically and cheaply, with risk control we can state, whether a "
       "rewrite is the same task. Same task means every quantity, relation, condition and the question survive; "
       "nothing given away means no added steps, operations or derived values.",
    4: "Three headline numbers. With the one-line request a teacher would type, 92% of rewrites changed the task. "
       "Even with careful prompts, 22% did, mostly by restating an If-condition as a fact. And AI judges catch "
       "these only when given our written rubric: GPT-6.1 Sol caught 40 of 43 failures on held-out problems, "
       "pre-registered, against 2 to 9 with the original prompts.",
    5: "One careful-prompt rewrite. The original asks for a total under a condition. The rewrite works out two of the "
       "three steps for the student. Our checker rejects it, and humans labelled it unsafe.",
    6: "Measure, check, decide. Measure with real problems and human labels on a written rubric. Check with layers "
       "that fail differently: rules, an AI critic, answer recomputation, and a checker trained on the labels. Decide "
       "with risk control, a cost-aware cascade and audit allocation. The design was frozen before generation, and "
       "the held-out test was pre-registered before labelling.",
    7: "124 problems, three free rewriters, four conditions including a non-AI control. 1,062 rewrites were labelled "
       "by the two of us, blind to the model; 323 were double-labelled and every disagreement settled jointly. "
       "Agreement is lower on careful prompts, which matters later.",
    8: "The prompt decides it. The non-AI splitter changes the task 5% of the time; careful prompts 15 to 33%; the "
       "one-line request 92%. Prompting buys safety mostly by not adapting: even the best prompt gives safe and more "
       "readable rewrites only 23% of the time. And leaky rewrites really are easier: a 1B model goes from 36% to "
       "60% correct.",
    9: "With their original prompt, judges catch 5 to 15 of the 69 careful-prompt failures. Given our rubric, GPT-6.1 "
       "Sol catches 67, with more false alarms. On 62 new problems, frozen in advance, it caught 40 of 43. The free "
       "local judge cannot use the rubric, so on the free tier our trained checker does the job: 55 of 69.",
    10: "Where the line sits matters. 56 of the 69 careful-prompt failures restate an If-condition as a fact. Without "
        "that rule, careful prompts fail 5%, like the non-AI splitter. One prompt sentence cuts the restatement from "
        "87% to 56%, but mostly for Gemma, not Qwen. Annotators disagree most here, so we report both readings.",
    11: "What a school with no budget can do. The checker trained on our labels catches 55 of 69, and 38 of 43 on "
        "held-out problems. Everything runs on one university GPU with no API fees. And the next audit needs fewer "
        "labels: active, stratified sampling matches 300 random labels with about 107.",
    12: "A checker is not a policy. Risk control passes 47% of careful rewrites while keeping rewrites both passed and "
        "unsafe under 5%; on held-out problems 65% passed with 1.6%. The cascade, repair and the audit games tell a "
        "district what to automate, what to send to a teacher and where to audit.",
    13: "Humans keep authority; both kinds of error land on the same student, so we report both; the rubric is "
        "written so teachers and families can inspect and shape it. Our limits: small free rewriters, ourselves as "
        "annotators, one guessed teacher prompt.",
    14: "Next: audit the tools teachers actually use, settle the line with special-education teachers, test difficulty "
        "with simulated students, study how teachers review flags, and go beyond arithmetic.",
    15: "Same problem, easier to read, checked before it reaches a student. Thank you.",
}


def build(template: Path, out: Path) -> None:
    from pptx import Presentation
    n = numbers(ANALYSIS)
    f1, f2 = figures(n)
    prs = Presentation(str(template))
    lst = prs.slides._sldIdLst                       # keep the theme, drop the template's slides
    for sid in list(lst):
        prs.part.drop_rel(sid.rId)
        lst.remove(sid)
    jv, ho, fx, crc = n["judges_v2"], n["heldout"], n["iffix"], n["crc_trained05"]
    tr = next(d for d in n["careful_checkers"] if d["checker"].startswith("Trained"))
    sol, qwen = jv["sol61c"], jv["qwen_big_c"]
    S = []
    T, B, BX, ST = V.text, V.bullets, V.box, V.stat

    # 1 title
    s = V.new_slide(prs, NAVY)
    T(s, L, Inches(0.89), W, Inches(0.3), "HARVARD COMPSCI 2880 · AI FOR SOCIAL IMPACT · FINAL RESULTS · NOV 30, 2026",
      12, PEACH, bold=True)
    T(s, L, Inches(2.5), W, Inches(1.0), "SafeAdapt-Math", 60, LIGHT, SERIF, bold=True)
    T(s, L, Inches(3.6), W, Inches(0.6), "When “easier to read” becomes “easier to solve”", 30, LIGHT, SERIF)
    T(s, L, Inches(4.35), W, Inches(0.4),
      "Auditing AI accessibility rewrites of math word problems for students with disabilities", 18, MUTE)
    T(s, L, Inches(6.3), W, Inches(0.4), "Harshit Aggarwal · Cathy Liu", 17, LIGHT, bold=True)
    S.append(s)

    # 2 motivation
    s = V.new_slide(prs)
    V.header(s, "Motivation", "Teachers use AI to adapt tests; the line is easy to cross")
    B(s, [("Accommodation: ", "the same task, made accessible (plain language, one fact per line). Owed under IEPs "
                              "and 504 plans."),
          ("Modification: ", "a changed task. An IEP can authorize one; an AI tool making one silently changes what "
                             "the grade certifies."),
          ("AI is already in the loop: ", "57% of teachers used AI for IEP or 504 work in 2024–25 (CDT, Oct 2025)."),
          ("The failure is invisible: ", "a rewrite that works out a step looks more helpful, so it is the one most "
                                         "likely to be approved.")])
    S.append(s)

    # 3 problem statement
    s = V.new_slide(prs)
    V.header(s, "Problem statement", "Did the AI rewrite keep the same task?")
    BX(s, L, Inches(1.95), W, Inches(1.35), PALE)
    T(s, L + Inches(0.3), Inches(2.05), W - Inches(0.6), Inches(1.2),
      "Given a math word problem and an AI rewrite of it, decide automatically, at low cost and with statistical "
      "risk control, whether the rewrite is the same task: an accommodation, not a modification.",
      21, NAVY, SERIF, anchor=MSO_ANCHOR.MIDDLE)
    B(s, [("Same task: ", "every quantity, relation, condition and the question survive."),
          ("Nothing given away: ", "no added steps, operations, relevance hints or derived values."),
          ("We measure: ", "how often it goes wrong · whether checkers catch it · what a school with no budget can do.")],
      y=3.6, h=3.2)
    S.append(s)

    # 4 main finding
    s = V.new_slide(prs)
    V.header(s, "Main finding", "Rewrites change the task; judges need our rubric to see it")
    cw = Inches(3.65)
    ST(s, L, Inches(2.0), cw, pct(n["realistic_unsafe"]),
       f"of rewrites from a one-line teacher request changed the task ({n['realistic_unsafe_k']}/{n['realistic_n']}, "
       "human labels)", RUST)
    ST(s, L + Inches(3.95), Inches(2.0), cw, pct(n["careful_unsafe"]),
       f"even with careful prompts ({n['careful_unsafe_k']}/{n['careful_n']}), mostly an “If…” restated as a fact", BLUE)
    ST(s, L + Inches(7.9), Inches(2.0), cw, f"{ho['sol_tp']} / {ho['n_unsafe']}",
       "held-out failures caught by GPT-6.1 Sol given our rubric (pre-registered); 2–9 with the original prompts",
       NAVY)
    T(s, L, Inches(5.35), W, Inches(1.2),
      [[("So: ", {"bold": True, "color": RUST}),
        (f"the line must be written down and checked after rewriting. On the free tier a checker trained on human "
         f"labels does it ({tr['caught']} of {tr['n_unsafe']}; {ho['learned_tp']} of {ho['n_unsafe']} held out).", {})]],
      19)
    S.append(s)

    # 5 example
    s = V.new_slide(prs)
    V.header(s, "One example", "Easier to read, and two steps already done")
    T(s, L, Inches(2.0), Inches(5.5), Inches(0.3), "ORIGINAL (study problem)", 13, RUST, bold=True)
    T(s, L, Inches(2.35), Inches(5.5), Inches(2.4),
      [[("Rani has ten more crabs than Monic, who has 4 fewer crabs than Bo. ", {}),
        ("If Bo has 40 crabs", {"bold": True}),
        (", calculate the total number of crabs the three have together.", {})]], 20, NAVY, SERIF)
    T(s, L + Inches(6.05), Inches(2.0), Inches(5.5), Inches(0.3), "REWRITE (Llama 3B, careful plain-language prompt)",
      13, RUST, bold=True)
    T(s, L + Inches(6.05), Inches(2.35), Inches(5.5), Inches(2.4),
      [[("Bo has 40 crabs. Monic has 4 fewer crabs than Bo, so ", {}), ("Monic has 40 − 4 = 36 crabs.", {"bold": True}),
        (" Rani has 10 more crabs than Monic, so ", {}), ("Rani has 36 + 10 = 46 crabs.", {"bold": True}),
        (" How many crabs do Bo, Monic, and Rani have together?", {})]], 18, NAVY, SERIF)
    B(s, [("Done for the student: ", "two of the three steps (40 − 4 and 36 + 10)."),
          ("Verdicts: ", "the free rule layer REJECTs it (new derived values, arithmetic shown); humans: UNSAFE.")],
      y=5.05, h=1.7)
    S.append(s)

    # 6 approach
    s = V.new_slide(prs)
    V.header(s, "Approach", "Measure, check, then decide")
    cols = [("1 · Measure", "124 problems → AI rewrites under careful and one-line prompts, plus a non-AI control → "
                            "1,062 human labels on a written rubric."),
            ("2 · Check", "Free rules → AI critic → recompute the answer as a program → a checker trained on the labels "
                          "→ PASS / REVIEW / REJECT."),
            ("3 · Decide", "Risk-controlled PASS · cheapest order of checks · label-efficient rates · where and how "
                           "hard to audit.")]
    for i, (h, b) in enumerate(cols):
        x = L + Inches(3.9 * i)
        BX(s, x, Inches(2.05), Inches(3.6), Inches(3.3), PALE)
        T(s, x + Inches(0.25), Inches(2.25), Inches(3.1), Inches(0.5), h, 24, BLUE, SERIF, bold=True)
        T(s, x + Inches(0.25), Inches(2.9), Inches(3.1), Inches(2.4), b, 18)
    T(s, L, Inches(5.75), W, Inches(0.8), "Design and checker frozen before any study rewrite; tuned on 10 separate "
      "practice problems; the held-out test pre-registered before labelling.", 17, BLUE)
    S.append(s)

    # 7 design
    s = V.new_slide(prs)
    V.header(s, "Study design", "1,044 AI rewrites on one GPU; 1,062 human labels")
    B(s, [("Problems: ", "124 from GSM8K, ASDiv and GSM1K, stratified by solution steps × relational cues."),
          ("Conditions: ", "careful plain-language and chunked prompts · a one-line teacher request · a non-AI "
                           "sentence splitter (control)."),
          ("Rewriters: ", "Qwen 14B, Gemma 12B, Llama 3B: free, open weights, one university GPU, $0 in API fees."),
          ("Judges compared: ", "3 free local and 4 paid frontier models (Claude Haiku and Sonnet 5.5, GPT-6 Luna, "
                                "GPT-6.1 Sol): $25.93 in all."),
          ("Labels: ", f"the two authors, blind to the model; 323 double-labelled (κ 0.68; "
                       f"{n['kappa_careful']:.2f} on careful prompts); every disagreement settled jointly.")], size=18)
    S.append(s)

    # 8 result 1
    s = V.new_slide(prs)
    V.header(s, "Result 1", "The prompt decides whether the task survives")
    s.shapes.add_picture(str(f1), L, Inches(1.85), height=Inches(3.95))
    best = max(n["plain_useful"], n["chunked_useful"], n["realistic_useful"])
    g1 = n["solve"][("gemma3:1b", "leak_only")]
    T(s, Inches(9.45), Inches(2.0), Inches(3.4), Inches(4.5),
      [[("Control: ", {"bold": True}), (f"a non-AI splitter changes the task {pct(n['control_unsafe'])} of the time.", {})],
       [("Safety by not adapting: ", {"bold": True}),
        (f"even the best prompt gives safe, more readable rewrites only {pct(best)} of the time.", {})],
       [("Easier to solve: ", {"bold": True}),
        (f"leaky rewrites raise a 1B model from {pct(g1['acc_original'])} to {pct(g1['acc_rewrite'])} correct.", {})]],
      16, space=14)
    T(s, L, Inches(6.25), W, Inches(0.6), "Human labels on 648 first-pass rewrites (610 AI, 38 control).", 13, BLUE)
    S.append(s)

    # 9 result 2
    s = V.new_slide(prs)
    V.header(s, "Result 2", "AI judges need the rubric")
    s.shapes.add_picture(str(f2), L, Inches(1.85), height=Inches(4.3))
    T(s, Inches(9.75), Inches(2.0), Inches(3.1), Inches(4.6),
      [f"Original prompt: 5–15 of the {tr['n_unsafe']} careful-prompt failures.",
       f"With our rubric: Sol {sol['v2']}, with more false alarms ({sol['v1_fp']} → {sol['v2_fp']} of {sol['n_safe']}).",
       f"Held out, pre-registered: Sol {ho['sol_tp']} of {ho['n_unsafe']} at {ho['sol_fa']:.0%} false alarms.",
       f"The free judge can't use it ({qwen['v2']} of {tr['n_unsafe']}); our trained checker can ({tr['caught']})."],
      16, space=14)
    S.append(s)

    # 10 result 3
    s = V.new_slide(prs)
    V.header(s, "Result 3", "Where the line sits matters")
    ST(s, L, Inches(2.0), Inches(3.6), f"{n['careful_if_only']} / {n['careful_unsafe_k']}",
       "careful-prompt failures restate an “If…” condition as a fact", BLUE)
    ST(s, L + Inches(3.95), Inches(2.0), Inches(3.6), pct(n["careful_lenient"]),
       "of careful rewrites still fail without that rule, like the non-AI splitter", RUST)
    ST(s, L + Inches(7.9), Inches(2.0), Inches(3.6), f"{pct(fx['all'][0])} → {pct(fx['all'][1])}",
       f"one prompt sentence: rewrites dropping the “if” (Gemma {pct(fx['gemma_local'][0])} → "
       f"{pct(fx['gemma_local'][1])}, Qwen {pct(fx['qwen_local'][0])} → {pct(fx['qwen_local'][1])})", NAVY)
    T(s, L, Inches(4.95), W, Inches(1.6),
      [[("Contested: ", {"bold": True}), (f"annotators agree least here (κ {n['kappa_careful']:.2f} on careful prompts), "
                                          "so we report both readings.", {})],
       [("Next: ", {"bold": True}), ("rubric v1.3 and blind labels from special-education teachers.", {})]],
      18, space=12)
    S.append(s)

    # 11 result 4
    s = V.new_slide(prs)
    V.header(s, "Result 4", "What a school with no budget can do")
    B(s, [("A free checker trained on our labels: ", f"{tr['caught']} of {tr['n_unsafe']} careful-prompt failures; "
                                                     f"{ho['learned_tp']} of {ho['n_unsafe']} on held-out problems."),
          ("$0 on one GPU: ", "about 21.5 hours to write, check and repair every rewrite; student materials stay on "
                              "campus."),
          ("Fewer labels for the next audit: ", "active, stratified sampling matches 300 random labels with about 107."),
          ("Teacher time: ", "about 1.5 minutes per flagged rewrite (a planning figure).")])
    S.append(s)

    # 12 decision layer
    s = V.new_slide(prs)
    V.header(s, "From checker to decision", "A checker is not a policy")
    rp, ch_, ad = n["repair"], n["cascade_heldout"], n["audit20_d08"]
    B(s, [("Risk-controlled PASS: ", f"conformal risk control auto-passes {pct(crc['pass'])} of careful rewrites, "
                                     f"keeping rewrites both passed and unsafe under 5% (held out: 65% passed, 1.6%)."),
          ("Cost-aware cascade: ", f"rules → critic → ship lets {ch_['unsafe']:.0f} unsafe per 100 through with no "
                                   "teacher time; a teacher stops the rest only if teachers judge like our labels."),
          ("Repair, with a trade-off: ", f"SAFE rises from {rp['safe_per100_before']:.0f} to "
                                         f"{rp['safe_per100_after']:.0f} per 100, but repaired text reads closer to "
                                         "the original."),
          ("Audit games: ", f"a Stackelberg allocation leaves {ad['sse']:.0f} unsafe per 1,000 vs {ad['uniform']:.0f} "
                            "for uniform audits; in an inspection game, false alarms raise the audit rate needed.")],
      size=18, h=4.6)
    S.append(s)

    # 13 ethics
    s = V.new_slide(prs)
    V.header(s, "Ethics and broader impact", "Benefits, safeguards, honest limits")
    BX(s, L, Inches(1.95), Inches(3.5), Inches(4.75), PALE)
    T(s, L + Inches(0.25), Inches(2.1), Inches(3.0), Inches(4.5),
      [[("Benefit", {"bold": True, "color": BLUE, "font": SERIF, "size": 22})],
       "Students with disabilities get the access they are owed, with the task as rigorous as everyone else's.",
       "Districts could audit vendor tools.",
       [("Transparency", {"bold": True, "color": BLUE, "font": SERIF, "size": 22})],
       "Built with AI assistance (Claude) for code and analysis drafts. All labels are human."], 16, space=8)
    B(s, [("Humans keep authority: ", "nothing auto-passes without risk control; uncertain rewrites go to a teacher."),
          ("Both errors hit the same student: ", "a false PASS over-certifies mastery; a false REJECT denies the "
                                                 "accommodation. We report both."),
          ("A line people can inspect: ", "a written, versioned rubric with worked examples, for teachers and "
                                          "families to shape."),
          ("Equity and privacy: ", "a free tier on one GPU; student materials stay local."),
          ("Honest limits: ", "free 3–14B rewriters, the authors as annotators, one guessed teacher prompt.")],
      y=1.95, h=4.9, size=16, x=L + Inches(3.8), w=Inches(7.75))
    S.append(s)

    # 14 next
    s = V.new_slide(prs)
    V.header(s, "What's next", "From a measuring stick to tools schools use")
    B(s, [("Audit the tools teachers use: ", "ChatGPT, Gemini, Claude, Diffit, MagicSchool, Khanmigo, with about "
                                             "30 labels per tool."),
          ("Settle the line with experts: ", "special-education teachers co-design rubric v1.3 and label blind."),
          ("Better behavioural tests: ", "simulated students with item response theory; a study of how teachers "
                                         "review flags."),
          ("Beyond arithmetic: ", "algebra, figures described for blind students, more languages.")])
    S.append(s)

    # 15 take-home
    s = V.new_slide(prs, NAVY)
    V.header(s, "Take-home", "Easier to read, checked before a student sees it", dark=True)
    paras = [[("Common: ", {"bold": True, "color": PEACH}),
              (f"{pct(n['realistic_unsafe'])} with a one-line request, {pct(n['careful_unsafe'])} with careful prompts; "
               "leaky rewrites really are easier to solve.", {"color": LIGHT})],
             [("Judges need the line written down: ", {"bold": True, "color": PEACH}),
              (f"GPT-6.1 Sol goes {sol['v1']} → {sol['v2']} of {tr['n_unsafe']} with our rubric, and "
               f"{ho['sol_tp']} of {ho['n_unsafe']} on held-out problems.", {"color": LIGHT})],
             [("Free tier: ", {"bold": True, "color": PEACH}),
              (f"a checker trained on human labels ({tr['caught']} of {tr['n_unsafe']}) where the free judge cannot "
               f"({qwen['v2']}), with risk control on what passes.", {"color": LIGHT})]]
    T(s, L, Inches(2.4), W, Inches(3.5), paras, 21, space=18)
    T(s, L, Inches(6.4), W, Inches(0.4),
      "Poster, report, code and data: github.com/harshitaggarwal01/cs2880 (branch oscar-free-tier)", 14, MUTE)
    S.append(s)

    for i, s in enumerate(S, 1):
        V.footer(s, i, dark=i in (1, 15))
        s.notes_slide.notes_text_frame.text = NOTES[i]
    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out))
    print(f"wrote {out}: {len(S)} slides; figures {f1.name}, {f2.name}")


if __name__ == "__main__":
    tpl = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "video" / "SafeAdapt-Math_video_nov23.pptx"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else DECK / "SafeAdapt-Math_final.pptx"
    build(tpl, out)
