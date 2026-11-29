"""Inspection game: can a district's audits, run with a measured checker, make careful prompting the vendor's
best response?  (POLICY SIMULATION)

  python src/inspection_game.py --run data/outputs/ollama-v1 [--boot 10000] [--no-write]
  python src/inspection_game.py --synthetic

THIS IS A POLICY SIMULATION. b (the vendor's private gain per rewrite from the one-line request), F (the penalty per
penalised flag) and the audit cost are ASSUMPTIONS; results are reported as curves over them, never as point claims.
Only the unsafe rates and the checkers' confusion counts are measured (aggregate CSVs of one study, 610 AI rewrites).

Model (per rewrite; docs/methods/inspection_game.md has the derivations).
  Vendor effort e in {C = careful prompt (plain / chunked), N = one-line teacher request}; a mixed vendor sends a
  share q of rewrites through N. Unsafe rate u_e (measured). The vendor gains b per rewrite from N.
  The district audits a share p of rewrites. An audited rewrite is flagged with probability r_e (checker recall on
  unsafe rewrites of condition e) or a_e (false-alarm rate on safe ones). The vendor pays F per true flag and phi*F per
  false alarm: phi = 1 penalises every checker flag (no human confirmation), phi = 0 only flags a human confirms as
  unsafe (a confirmer matching the study's labels).
    penalised flags per audited rewrite   pi_e(phi) = u_e r_e + phi (1 - u_e) a_e = (tp_e + phi fp_e) / n_e
    deterrence margin                     m(phi)    = pi_N(phi) - pi_C(phi)
    careful is a best response iff  p F m >= b,  i.e.  p >= p* = (b/F) / m   (no audit rate <= 1 deters if b/F > m)
  Perfect checker (r = 1, a = 0): m = u_N - u_C, so p* = b / (F (u_N - u_C)).
  Catching careful-prompt failures (u_C r_C) and false alarms on careful rewrites ((1 - u_C) a_C) both shrink m: the
  careful vendor is penalised too. With phi = 1 the careful vendor's penalty is u_C r_C / precision_C, a share
  (1 - precision_C) of it from false alarms. So precision on careful rewrites, not only recall, sets p*.

  Costly audits (Avenhaus, von Stengel & Zamir 2002). An audit costs kappa (in units of the harm of one unsafe rewrite
  reaching a student); lam is the value of one safe accommodation delivered. Every flagged rewrite is withheld: a
  flagged unsafe one averts its harm, a flagged safe one loses its accommodation. Auditing a condition-e rewrite is
  worth G_e = u_e r_e - lam (1 - u_e) a_e. District loss = unsafe reaching + lam (1 - safe delivered) + kappa p.
    simultaneous moves (Nash): if p* <= 1 and G_C < kappa < G_N the equilibrium is mixed with p = p* and the vendor
      cutting corners on a share q* = (kappa - G_C) / (G_N - G_C) of rewrites; kappa <= G_C -> audit all, careful;
      kappa >= G_N -> no audits, one-line. If p* > 1 the vendor uses the one-line request whatever the district does.
    inspector leadership (the district announces p and the vendor best-responds): the district picks the best of
      p = 0, p = p* and p = 1 given the vendor's response; never worse for the district than Nash.

Sources (all aggregate; no per-item labels are read):
  rates.csv (unsafe = not SAFE, AI rewriters only; careful = plain + chunked, naive = one-line request);
  layer_ablations.csv (rules / full free checker / Qwen critic, subsets constrained = careful, realistic = naive);
  judges_v2.csv (judges on careful rewrites, basis not_safe); train_checker.csv (learned checker, careful only);
  critic_matrix/critic_matrix.csv (judges on all 610: naive = all minus careful); judges_careful.csv (Llama judge,
  and cross-checks); judges_v2_if_split.csv (lenient "If..." reading, judges only).
Naive-condition detection is NOT measured for the learned checker or for the rubric prompts of the GPT-6.1 Sol judge;
those rows borrow a stated naive confusion (column naive_source) and carry a best-case bound (perfect naive detection).
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

from evaluate import BASELINE, SEED, md, write_analysis

B_BOOT = 10_000
CAREFUL_T = ("plain", "chunked")
NAIVE_T = ("naive",)
PHIS = (0.0, 1.0)
B_OVER_F = (0.01, 0.02, 0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 1.0)
KAPPAS = (0.02, 0.1, 0.3, 0.6, 1.0)
ACCOMMODATION_VALUES = (0.0, 0.5)
EQ_B_OVER_F = (0.05, 0.2, 0.5)


# ------------------------------------------------------------------ primitives

@dataclass(frozen=True)
class Confusion:
    """Checker outcome counts on one condition: tp/fn on unsafe rewrites, fp/tn on safe ones."""
    tp: int
    fn: int
    fp: int
    tn: int

    def __post_init__(self):
        if min(self.tp, self.fn, self.fp, self.tn) < 0:
            raise ValueError(f"negative count in {self}")
        if self.n == 0:
            raise ValueError("empty confusion table")

    @property
    def n(self) -> int:
        return self.tp + self.fn + self.fp + self.tn

    @property
    def unsafe(self) -> int:
        return self.tp + self.fn

    @property
    def u(self) -> float:
        return self.unsafe / self.n

    @property
    def recall(self) -> float:
        return self.tp / self.unsafe if self.unsafe else float("nan")

    @property
    def fpr(self) -> float:
        safe = self.fp + self.tn
        return self.fp / safe if safe else float("nan")

    @property
    def flag_rate(self) -> float:
        return (self.tp + self.fp) / self.n

    @property
    def precision(self) -> float:
        k = self.tp + self.fp
        return self.tp / k if k else float("nan")

    def penalised(self, phi: float) -> float:
        """pi(phi) = u r + phi (1 - u) a: penalised flags per audited rewrite."""
        return (self.tp + phi * self.fp) / self.n


@dataclass(frozen=True)
class Rates:
    """Condition-level rates: unsafe share u, recall r, false-alarm rate a; _c careful, _n one-line request."""
    u_c: float
    r_c: float
    a_c: float
    u_n: float
    r_n: float
    a_n: float

    def __post_init__(self):
        for k, v in self.__dict__.items():
            if not (0.0 <= v <= 1.0):
                raise ValueError(f"{k} = {v} outside [0, 1]")

    @classmethod
    def from_confusions(cls, careful: Confusion, naive: Confusion) -> "Rates":
        nz = lambda x: 0.0 if math.isnan(x) else x          # recall/fpr undefined only when its weight u or 1-u is 0
        return cls(careful.u, nz(careful.recall), nz(careful.fpr), naive.u, nz(naive.recall), nz(naive.fpr))

    def penalised(self, cond: str, phi: float) -> float:
        u, r, a = (self.u_c, self.r_c, self.a_c) if cond == "C" else (self.u_n, self.r_n, self.a_n)
        return u * r + phi * (1.0 - u) * a

    def margin(self, phi: float) -> float:
        """m(phi) = pi_N(phi) - pi_C(phi): extra penalised flags per audit from switching to the one-line request."""
        return self.penalised("N", phi) - self.penalised("C", phi)

    def caught(self, cond: str) -> float:
        """g_e = u_e r_e: unsafe rewrites withheld per audit of a condition-e rewrite."""
        return self.u_c * self.r_c if cond == "C" else self.u_n * self.r_n

    @property
    def delta_u(self) -> float:
        return self.u_n - self.u_c


def min_audit_rate(b_over_f: float, margin: float) -> float:
    """p* = (b/F) / m: the smallest audit share at which careful prompting is a (weak) best response.

    0 when b <= 0 (careful already weakly preferred if m >= 0); inf when m <= 0 and b > 0 (no audit rate deters).
    Values above 1 mean "not deterrable with this F": even auditing every rewrite leaves the one-line request better.
    """
    if b_over_f < 0:
        raise ValueError("b/F must be >= 0")
    if b_over_f == 0:
        return 0.0 if margin >= 0 else float("inf")
    return b_over_f / margin if margin > 0 else float("inf")


def margin_closed_form_common(delta_u: float, recall: float, fpr: float, phi: float) -> float:
    """Condition-independent error rates (r_N = r_C = r, a_N = a_C = a): m = (u_N - u_C)(r - phi a).

    With phi = 1 the factor is Youden's J = TPR - FPR; with phi = 0 it is the recall alone.
    """
    return delta_u * (recall - phi * fpr)


# ------------------------------------------------------------------ equilibria with costly audits

def outcomes(rt: Rates, p: float, q: float) -> tuple[float, float]:
    """(unsafe rewrites reaching students, safe accommodations delivered) per rewrite, at audit share p and one-line
    share q. Every flagged rewrite is withheld (the district does not ship what its checker flags)."""
    unsafe = q * rt.u_n * (1 - p * rt.r_n) + (1 - q) * rt.u_c * (1 - p * rt.r_c)
    delivered = q * (1 - rt.u_n) * (1 - p * rt.a_n) + (1 - q) * (1 - rt.u_c) * (1 - p * rt.a_c)
    return unsafe, delivered


def audit_value(rt: Rates, cond: str, lam: float = 0.0) -> float:
    """G_e = u_e r_e - lam (1 - u_e) a_e: harm averted by auditing one condition-e rewrite, net of the value lam of
    each safe accommodation a false alarm withholds (harm units). The audit cost kappa is subtracted separately."""
    u, a = (rt.u_c, rt.a_c) if cond == "C" else (rt.u_n, rt.a_n)
    return rt.caught(cond) - lam * (1 - u) * a


def _loss(rt: Rates, p: float, q: float, kappa: float, lam: float) -> tuple[float, float, float]:
    """District loss = unsafe reaching students + lam x (rewrites that deliver no safe accommodation) + kappa p."""
    unsafe, delivered = outcomes(rt, p, q)
    return unsafe + lam * (1 - delivered) + kappa * p, unsafe, delivered


def nash(rt: Rates, b_over_f: float, kappa: float, phi: float, lam: float = 0.0) -> dict:
    """Simultaneous-move inspection game (no commitment). Requires G_N > G_C (true for every checker here).

    Vendor: one-line share q in [0, 1]; district: audit share p in [0, 1] at cost kappa per audit; lam is the value of
    one safe accommodation delivered (both in units of the harm of one unsafe rewrite reaching a student).
    Returns regime, p, q, unsafe_reaching and safe_delivered (per rewrite), loss.
    """
    gC, gN = audit_value(rt, "C", lam), audit_value(rt, "N", lam)
    if gN <= gC:
        raise ValueError("nash() assumes auditing is worth more against the one-line request (G_N > G_C)")
    ps = min_audit_rate(b_over_f, rt.margin(phi))
    if ps > 1:                                  # careful is never a best response: one-line whatever the district does
        q = 1.0
        p, regime = (1.0, "undeterrable; audit all") if gN > kappa else (0.0, "undeterrable; no audit")
    elif ps == 0:                               # b = 0: careful weakly dominant
        q = 0.0
        p, regime = (1.0, "careful; audit all") if gC > kappa else (0.0, "careful; no audit")
    elif kappa <= gC:
        p, q, regime = 1.0, 0.0, "audit all; careful"
    elif kappa >= gN:
        p, q, regime = 0.0, 1.0, "no audit; one-line"
    else:
        p, q, regime = ps, (kappa - gC) / (gN - gC), "mixed"
    loss, unsafe, delivered = _loss(rt, p, q, kappa, lam)
    return {"regime": regime, "p": p, "q": q, "unsafe_reaching": unsafe, "safe_delivered": delivered, "loss": loss,
            "pstar": ps}


def leadership(rt: Rates, b_over_f: float, kappa: float, phi: float, lam: float = 0.0) -> dict:
    """Inspector leadership: the district commits to p, the vendor best-responds (ties broken for the district).

    Loss is linear in p on each side of p*, so the optimum is among p = 0, p = p* and p = 1.
    Returns p, effort ("careful" / "one-line"), unsafe_reaching, safe_delivered, loss.
    """
    ps = min_audit_rate(b_over_f, rt.margin(phi))
    cands = []
    for p in sorted({0.0, 1.0} | ({ps} if ps <= 1 else set())):
        if p > ps:
            efforts = ("careful",)
        elif p < ps:
            efforts = ("one-line",)
        else:
            efforts = ("careful", "one-line")
        for e in efforts:
            cands.append((*_loss(rt, p, 0.0 if e == "careful" else 1.0, kappa, lam), p, e))
    loss, unsafe, delivered, p, e = min(cands, key=lambda t: (t[0] - 1e-12 * (t[4] == "careful"), t[3]))
    return {"p": p, "effort": e, "unsafe_reaching": unsafe, "safe_delivered": delivered, "loss": loss, "pstar": ps}


# ------------------------------------------------------------------ checkers and uncertainty

@dataclass(frozen=True)
class Checker:
    key: str
    name: str
    careful: Confusion
    naive: Confusion
    naive_source: str = "measured"
    label_reading: str = "strict"

    @property
    def rates(self) -> Rates:
        return Rates.from_confusions(self.careful, self.naive)

    @property
    def naive_measured(self) -> bool:
        return not self.naive_source.startswith("assumed")

    def margin(self, phi: float) -> float:
        return self.naive.penalised(phi) - self.careful.penalised(phi)

    def best_case_margin(self, phi: float) -> float:
        """Margin if the checker caught every unsafe one-line rewrite and (phi > 0) flagged every safe one: an upper
        bound on m that uses only the measured careful-condition counts, hence a lower bound on p*."""
        return self.naive.u + phi * (1 - self.naive.u) - self.careful.penalised(phi)


def boot_margins(ch: Checker, phis=PHIS, b: int = B_BOOT, seed: int = SEED) -> dict[float, np.ndarray]:
    """Item-level bootstrap from aggregate counts: resampling items with replacement within a condition is a
    multinomial draw over the four confusion cells. Conditions are independent samples. Items are treated as iid
    (no clustering by source problem: intervals are somewhat too narrow)."""
    rng = np.random.default_rng(seed)

    def draw(c: Confusion) -> np.ndarray:
        return rng.multinomial(c.n, np.array([c.tp, c.fn, c.fp, c.tn], float) / c.n, size=b)

    cc, cn = draw(ch.careful), draw(ch.naive)
    return {phi: (cn[:, 0] + phi * cn[:, 2]) / ch.naive.n - (cc[:, 0] + phi * cc[:, 2]) / ch.careful.n
            for phi in phis}


def _ci(x: np.ndarray, level: float = 0.95) -> tuple[float, float]:
    lo, hi = np.quantile(x, [(1 - level) / 2, (1 + level) / 2])
    return float(lo), float(hi)


def _pstar_ci(b_over_f: float, m_lo: float, m_hi: float) -> tuple[float, float]:
    """p* = (b/F)/m is decreasing in m, so its percentile interval is the margin interval inverted."""
    return min_audit_rate(b_over_f, m_hi), min_audit_rate(b_over_f, m_lo)


# ------------------------------------------------------------------ loaders (aggregate CSVs only)

def _count(x: float, what: str) -> int:
    k = round(float(x))
    if abs(float(x) - k) > 1e-6:
        raise ValueError(f"{what}: {x} is not a whole count")
    return int(k)


def _one(d: pd.DataFrame, mask, what: str) -> pd.Series:
    r = d[mask]
    if len(r) != 1:
        raise ValueError(f"{what}: expected one row, found {len(r)}")
    return r.iloc[0]


def load_unsafe_counts(rates_csv: str | Path) -> dict[str, tuple[int, int]]:
    """{condition: (n, unsafe)} from rates.csv: outcome SAFE, AI rewriters only, unsafe = n - k."""
    d = pd.read_csv(rates_csv)
    d = d[(d["outcome"] == "SAFE") & (d["model"] != BASELINE)]
    out = {}
    for cond, ts in (("careful", CAREFUL_T), ("naive", NAIVE_T)):
        s = d[d["transformation"].isin(ts)]
        if s.empty:
            raise ValueError(f"rates.csv has no rows for {ts}")
        n, safe = int(s["n"].sum()), int(s["k"].sum())
        out[cond] = (n, n - safe)
    return out


def _ablation(d: pd.DataFrame, layers: str, subset: str, op: str) -> Confusion:
    r = _one(d, (d["layers"] == layers) & (d["subset"] == subset) & (d["operating_point"] == op),
             f"layer_ablations {layers}/{subset}/{op}")
    return Confusion(int(r["tp"]), int(r["fn"]), int(r["fp"]), int(r["tn"]))


def _judge_v2(d: pd.DataFrame, judge: str, prompt: str, basis: str = "not_safe") -> Confusion:
    r = _one(d, (d["judge"] == judge) & (d["prompt"] == prompt) & (d["basis"] == basis),
             f"judges_v2 {judge}/{prompt}/{basis}")
    return Confusion(int(r["tp"]), int(r["fn"]), int(r["fp"]), int(r["tn"]))


def _from_rates(n: int, n_unsafe: int, recall: float, flag_rate: float, what: str) -> Confusion:
    tp, flagged = _count(recall * n_unsafe, what + " tp"), _count(flag_rate * n, what + " flagged")
    fp = flagged - tp
    return Confusion(tp, n_unsafe - tp, fp, n - n_unsafe - fp)


def _learned(d: pd.DataFrame, method: str = "checker@matched_det_only_any") -> Confusion:
    r = _one(d, d["method"] == method, f"train_checker {method}")
    return _from_rates(int(r["n"]), int(r["n_unsafe"]), r["recall_unsafe"], r["flag_rate"], method)


def _judges_careful(d: pd.DataFrame, checker: str) -> Confusion:
    r = _one(d, d["checker"] == checker, f"judges_careful {checker}")
    return _from_rates(int(r["n"]), int(r["n_unsafe"]), r["recall"], r["flag_rate"], checker)


def _critic_all(d: pd.DataFrame, critic: str, basis: str = "critic_verdict") -> Confusion:
    r = _one(d, (d["kind"] == "critic") & (d["critic"] == critic) & (d["basis"] == basis), f"critic_matrix {critic}")
    return _from_rates(int(r["n"]), int(r["n_unsafe"]), r["recall_unsafe"], r["review_rate"], critic)


def _minus(a: Confusion, b: Confusion) -> Confusion:
    return Confusion(a.tp - b.tp, a.fn - b.fn, a.fp - b.fp, a.tn - b.tn)


def lenient_careful(row: pd.Series) -> Confusion:
    """Careful-condition counts under the lenient "If..." reading: the 'If...'-only failures become SAFE, so flags on
    them become false alarms (judges_v2_if_split.csv, basis not_safe)."""
    unsafe, tp = int(row["other_unsafe_n"]), int(row["other_unsafe_flagged"])
    safe = int(row["safe_n"]) + int(row["pure_if_n"])
    fp = int(row["safe_flagged"]) + int(row["pure_if_flagged"])
    return Confusion(tp, unsafe - tp, fp, safe - fp)


def load_checkers(analysis: str | Path) -> tuple[list[Checker], dict[str, tuple[int, int]], list[str]]:
    """Checkers with careful and naive confusions from the aggregate CSVs, unit counts, and consistency problems."""
    A = Path(analysis)
    units = load_unsafe_counts(A / "rates.csv")
    abl = pd.read_csv(A / "layer_ablations.csv")
    jv2 = pd.read_csv(A / "judges_v2.csv")
    tc = pd.read_csv(A / "train_checker.csv")
    jc = pd.read_csv(A / "judges_careful.csv")
    cm = pd.read_csv(A / "critic_matrix" / "critic_matrix.csv")
    split = pd.read_csv(A / "judges_v2_if_split.csv")

    rules_rej_n = _ablation(abl, "det", "realistic", "FLAG_REJECT")
    sol_v1_c = _judge_v2(jv2, "sol61c", "v1")
    sol_n = _minus(_critic_all(cm, "sol61c"), sol_v1_c)
    qwen_c = _judge_v2(jv2, "qwen_big_c", "v1")
    llama_c = _judges_careful(jc, "Llama 3.2 3B (free)")
    (nc, uc), (nn, un) = units["careful"], units["naive"]
    derived = "derived: critic_matrix (all 610) minus judges_v2 careful"
    ch = [
        Checker("rules_reject", "Rules: REJECT", _ablation(abl, "det", "constrained", "FLAG_REJECT"), rules_rej_n),
        Checker("rules_any", "Rules: REJECT or REVIEW", _ablation(abl, "det", "constrained", "FLAG_ANY"),
                _ablation(abl, "det", "realistic", "FLAG_ANY")),
        Checker("full_reject", "Full free checker: REJECT",
                _ablation(abl, "det+critic+program", "constrained", "FLAG_REJECT"),
                _ablation(abl, "det+critic+program", "realistic", "FLAG_REJECT")),
        Checker("full_any", "Full free checker: REJECT or REVIEW",
                _ablation(abl, "det+critic+program", "constrained", "FLAG_ANY"),
                _ablation(abl, "det+critic+program", "realistic", "FLAG_ANY")),
        Checker("learned", "Learned checker (at rules' REJECT-or-REVIEW flag rate)", _learned(tc), rules_rej_n,
                "assumed: = Rules REJECT on one-line rewrites (learned checker scored on careful items only)"),
        Checker("qwen_judge", "Qwen3 32B judge (free), original prompt", qwen_c,
                _ablation(abl, "critic", "realistic", "FLAG_ANY")),
        Checker("sol_v1", "GPT-6.1 Sol judge, original prompt", sol_v1_c, sol_n, derived),
        Checker("sol_v2s", "GPT-6.1 Sol judge, rubric (solve both)", _judge_v2(jv2, "sol61c", "v2s"), sol_n,
                "assumed: = Sol original prompt on one-line rewrites (rubric prompts run on careful items only)"),
        Checker("sol_v2f", "GPT-6.1 Sol judge, rubric + examples", _judge_v2(jv2, "sol61c", "v2f"), sol_n,
                "assumed: = Sol original prompt on one-line rewrites (rubric prompts run on careful items only)"),
        Checker("llama_judge", "Llama 3.2 3B judge (free), original prompt [low-precision example]", llama_c,
                _minus(_critic_all(cm, "llama_small_c"), llama_c), derived),
        Checker("perfect", "Reference: perfect checker", Confusion(uc, 0, 0, nc - uc), Confusion(un, 0, 0, nn - un),
                "reference"),
        Checker("flag_all", "Reference: flags everything", Confusion(uc, 0, nc - uc, 0), Confusion(un, 0, nn - un, 0),
                "reference"),
    ]
    for key, judge, prompt in (("qwen_judge", "qwen_big_c", "v1"), ("sol_v1", "sol61c", "v1"),
                               ("sol_v2s", "sol61c", "v2s"), ("sol_v2f", "sol61c", "v2f")):
        base = next(c for c in ch if c.key == key)
        row = _one(split, (split["judge"] == judge) & (split["prompt"] == prompt), f"if_split {judge}/{prompt}")
        src = base.naive_source + "; one-line counts kept at strict labels"
        ch.append(replace(base, careful=lenient_careful(row), naive_source=src, label_reading="lenient_if"))
    return ch, units, consistency_checks(ch, units, abl, jc, sol_v1_c, cm)


def consistency_checks(ch: list[Checker], units: dict, abl: pd.DataFrame, jc: pd.DataFrame,
                       sol_v1_c: Confusion, cm: pd.DataFrame) -> list[str]:
    """Cross-file checks; returns a list of problems (empty when the sources agree)."""
    bad = []
    for c in ch:
        if c.label_reading == "strict" and (c.careful.n, c.careful.unsafe) != units["careful"]:
            bad.append(f"{c.key}: careful (n, unsafe) {(c.careful.n, c.careful.unsafe)} != rates.csv {units['careful']}")
        if (c.naive.n, c.naive.unsafe) != units["naive"]:
            bad.append(f"{c.key}: naive (n, unsafe) {(c.naive.n, c.naive.unsafe)} != rates.csv {units['naive']}")
    qwen_derived = _minus(_critic_all(cm, "qwen_big_c"), next(c for c in ch if c.key == "qwen_judge").careful)
    if qwen_derived != _ablation(abl, "critic", "realistic", "FLAG_ANY"):
        bad.append(f"Qwen naive: critic_matrix minus careful {qwen_derived} != layer_ablations critic/realistic")
    pairs = {"rules_reject": "Rules: REJECT", "rules_any": "Rules: REJECT or REVIEW",
             "full_reject": "Full checker: REJECT", "full_any": "Full checker: REJECT or REVIEW",
             "qwen_judge": "Qwen3 32B (free, primary)", "sol_v1": "GPT-6.1 Sol",
             "learned": "Trained checker (leave-problem-out, same flag rate as rules)"}
    for key, name in pairs.items():
        c = next(x for x in ch if x.key == key and x.label_reading == "strict")
        r = jc[jc["checker"] == name]
        if len(r) != 1:
            bad.append(f"judges_careful: no unique row {name!r}")
            continue
        r = r.iloc[0]
        if int(r["caught"]) != c.careful.tp or abs(float(r["flag_rate"]) - c.careful.flag_rate) > 1e-9:
            bad.append(f"{key}: careful counts disagree with judges_careful.csv")
    if sol_v1_c != next(c for c in ch if c.key == "sol_v1").careful:
        bad.append("sol_v1 careful mismatch")
    return bad


def synthetic_checkers() -> list[Checker]:
    """Planted example (no data needed): unsafe 20% careful / 90% one-line on 300 + 300 rewrites."""
    def conf(n, unsafe, r, a):
        tp, fp = round(r * unsafe), round(a * (n - unsafe))
        return Confusion(tp, unsafe - tp, fp, n - unsafe - fp)
    return [Checker("perfect", "perfect", conf(300, 60, 1, 0), conf(300, 270, 1, 0), "reference"),
            Checker("precise", "high precision, low careful recall", conf(300, 60, .1, .02), conf(300, 270, .98, .6)),
            Checker("sensitive", "high careful recall, low precision", conf(300, 60, .9, .4), conf(300, 270, 1, 1)),
            Checker("flag_all", "flags everything", conf(300, 60, 1, 1), conf(300, 270, 1, 1), "reference")]


# ------------------------------------------------------------------ tables

def margin_table(checkers: list[Checker], phis=PHIS, b: int = B_BOOT, seed: int = SEED) -> pd.DataFrame:
    rows = []
    for c in checkers:
        boots = boot_margins(c, phis, b, seed)
        cc, cn = c.careful, c.naive
        for phi in phis:
            m = c.margin(phi)
            lo, hi = _ci(boots[phi])
            pen_c = cc.penalised(phi)
            rows.append({
                "table": "margin", "checker": c.key, "checker_name": c.name, "label_reading": c.label_reading,
                "naive_source": c.naive_source, "phi": phi,
                "n_careful": cc.n, "unsafe_careful": cc.unsafe, "tp_careful": cc.tp, "fp_careful": cc.fp,
                "n_naive": cn.n, "unsafe_naive": cn.unsafe, "tp_naive": cn.tp, "fp_naive": cn.fp,
                "u_careful": cc.u, "u_naive": cn.u, "recall_careful": cc.recall, "fpr_careful": cc.fpr,
                "precision_careful": cc.precision, "flag_rate_careful": cc.flag_rate,
                "recall_naive": cn.recall, "fpr_naive": cn.fpr, "flag_rate_naive": cn.flag_rate,
                "penalty_careful": pen_c, "penalty_careful_from_caught": cc.tp / cc.n,
                "penalty_careful_from_false_alarms": phi * cc.fp / cc.n,
                "false_alarm_share_of_careful_penalty": (phi * cc.fp / cc.n) / pen_c if pen_c > 0 else 0.0,
                "penalty_naive": cn.penalised(phi),
                "margin": m, "margin_lo": lo, "margin_hi": hi, "margin_best_case": c.best_case_margin(phi),
                "delta_u": cn.u - cc.u,
                "audit_multiplier_vs_perfect": (cn.u - cc.u) / m if m > 0 else float("inf"),
                "max_deterrable_b_over_F": max(m, 0.0),
            })
    return pd.DataFrame(rows)


def threshold_table(margins: pd.DataFrame, grid=B_OVER_F) -> pd.DataFrame:
    rows = []
    for _, r in margins.iterrows():
        for bf in grid:
            ps = min_audit_rate(bf, r["margin"])
            lo, hi = _pstar_ci(bf, r["margin_lo"], r["margin_hi"])
            rows.append({"table": "threshold", "checker": r["checker"], "checker_name": r["checker_name"],
                         "label_reading": r["label_reading"], "naive_source": r["naive_source"], "phi": r["phi"],
                         "b_over_F": bf, "pstar": ps, "pstar_lo": lo, "pstar_hi": hi,
                         "pstar_best_case": min_audit_rate(bf, r["margin_best_case"]),
                         "deterrable": bool(ps <= 1)})
    return pd.DataFrame(rows)


def equilibrium_table(checkers: list[Checker], phis=PHIS, bfs=EQ_B_OVER_F, kappas=KAPPAS,
                      lams=ACCOMMODATION_VALUES) -> pd.DataFrame:
    rows = []
    for c in checkers:
        if c.label_reading != "strict":
            continue
        rt = c.rates
        for phi in phis:
            for bf in bfs:
                for k in kappas:
                    for lam in lams:
                        ne, ld = nash(rt, bf, k, phi, lam), leadership(rt, bf, k, phi, lam)
                        rows.append({
                            "table": "equilibrium", "checker": c.key, "checker_name": c.name,
                            "label_reading": c.label_reading, "naive_source": c.naive_source, "phi": phi,
                            "b_over_F": bf, "kappa": k, "accommodation_value": lam, "pstar": ne["pstar"],
                            "nash_regime": ne["regime"], "nash_p": ne["p"], "nash_q_oneline": ne["q"],
                            "nash_unsafe_per_1000": 1000 * ne["unsafe_reaching"],
                            "nash_safe_delivered_per_1000": 1000 * ne["safe_delivered"], "nash_loss": ne["loss"],
                            "commit_p": ld["p"], "commit_effort": ld["effort"],
                            "commit_unsafe_per_1000": 1000 * ld["unsafe_reaching"],
                            "commit_safe_delivered_per_1000": 1000 * ld["safe_delivered"], "commit_loss": ld["loss"]})
    return pd.DataFrame(rows)


def analyse(checkers: list[Checker], b: int = B_BOOT, seed: int = SEED, phis=PHIS) -> pd.DataFrame:
    m = margin_table(checkers, phis, b, seed)
    return pd.concat([m, threshold_table(m), equilibrium_table(checkers, phis)], ignore_index=True)


# ------------------------------------------------------------------ report

def _fmt_p(x: float) -> str:
    return "never" if not math.isfinite(x) else (f"{x:.2f}" if x <= 1 else f">1 ({x:.2f})")


def summary(out: pd.DataFrame, show_bf=(0.05, 0.2, 0.5)) -> str:
    m = out[(out["table"] == "margin") & (out["label_reading"] == "strict")]
    t = out[(out["table"] == "threshold") & (out["label_reading"] == "strict")]
    parts = []
    w = m.pivot_table(index="checker", columns="phi", values=["margin", "margin_lo", "margin_hi"], sort=False)
    d = m[m["phi"] == m["phi"].min()][["checker", "checker_name", "naive_source", "recall_careful",
                                        "precision_careful", "flag_rate_careful", "flag_rate_naive"]].copy()
    for phi in sorted(m["phi"].unique()):
        d[f"m(phi={phi:g}) [95% CI]"] = [f"{w.loc[k, ('margin', phi)]:.3f} [{w.loc[k, ('margin_lo', phi)]:.3f}, "
                                          f"{w.loc[k, ('margin_hi', phi)]:.3f}]" for k in d["checker"]]
    d["naive"] = d.pop("naive_source").str.split(":").str[0]
    parts.append("### Deterrence margin m = penalised flags per audit, one-line minus careful\n\n" + md(d))
    rows = []
    for k, g in t.groupby("checker", sort=False):
        row = {"checker": k}
        for phi in sorted(g["phi"].unique()):
            for bf in show_bf:
                r = g[(g["phi"] == phi) & np.isclose(g["b_over_F"], bf)].iloc[0]
                row[f"phi={phi:g}, b/F={bf:g}"] = (f"{_fmt_p(r['pstar'])} [{_fmt_p(r['pstar_lo'])}-"
                                                   f"{_fmt_p(r['pstar_hi'])}]")
        rows.append(row)
    parts.append("### Minimum audit share p* = (b/F)/m [95% bootstrap CI]\n\n" + md(pd.DataFrame(rows)))
    e = out[(out["table"] == "equilibrium") & np.isclose(out["b_over_F"], 0.2) & np.isclose(out["kappa"], 0.3)
            & np.isclose(out["accommodation_value"], 0.5)]
    if not e.empty:
        parts.append("### Costly audits at b/F = 0.2, kappa = 0.3 (audit cost / harm of one unsafe rewrite), "
                     "safe accommodation worth 0.5 harm\n\n" +
                     md(e[["checker", "phi", "pstar", "nash_regime", "nash_p", "nash_q_oneline",
                           "nash_unsafe_per_1000", "nash_safe_delivered_per_1000", "commit_p", "commit_effort",
                           "commit_unsafe_per_1000", "commit_safe_delivered_per_1000"]]))
    lm = out[(out["table"] == "margin") & (out["label_reading"] == "lenient_if")]
    if not lm.empty:
        parts.append("### Lenient \"If...\" reading (judges only; careful unsafe = non-'If' failures)\n\n" +
                     md(lm[["checker", "phi", "u_careful", "tp_careful", "fp_careful", "margin", "margin_lo",
                            "margin_hi"]]))
    return "\n\n".join(parts)


# ------------------------------------------------------------------ cli

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", help="run directory with analysis/ (e.g. data/outputs/ollama-v1)")
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--boot", type=int, default=B_BOOT)
    ap.add_argument("--phis", default=",".join(f"{p:g}" for p in PHIS),
                    help="false-alarm penalty weights, comma-separated (0 = confirmed flags only, 1 = every flag)")
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()
    if not args.synthetic and not args.run:
        ap.error("give --run or --synthetic")
    phis = tuple(float(x) for x in args.phis.split(","))
    if args.synthetic:
        checkers = synthetic_checkers()
    else:
        checkers, units, problems = load_checkers(Path(args.run) / "analysis")
        if problems:
            raise SystemExit("inconsistent sources:\n  " + "\n  ".join(problems))
        print(f"unsafe (rates.csv): careful {units['careful'][1]}/{units['careful'][0]}, "
              f"one-line {units['naive'][1]}/{units['naive'][0]}; cross-file checks passed\n")
    out = analyse(checkers, args.boot, SEED, phis)
    print("## Inspection game (policy simulation; b, F, audit cost are assumptions)\n")
    print(summary(out), "\n")
    if args.run and not args.no_write:
        print(f"written: {write_analysis(Path(args.run) / 'analysis', 'inspection_game', out)}")


if __name__ == "__main__":
    main()
