"""Statistical tests for the UP-Fall and WESAD results.

Reads the out-of-fold probabilities saved by dusme_upfall_deneyi.py and stres_wesad_deneyi.py and reports:
subject-level cluster bootstrap confidence intervals, paired tests between configurations (window-level
McNemar, subject-level Wilcoxon signed-rank, trial-level exact McNemar), Holm correction within each
family, Wilson intervals for event recall, Poisson intervals for false-alarm rates, a sensitivity analysis of
the event rule (threshold and tolerance) and bootstrap intervals for the calibration error.
"""
import json
import os

import numpy as np
from scipy.stats import binomtest, chi2, wilcoxon
from sklearn.metrics import average_precision_score, f1_score

HERE = os.path.dirname(os.path.abspath(__file__))
B = 2000
rng = np.random.default_rng(42)


def ece(prob, yy, bins=10):
    e, edges = 0.0, np.linspace(0, 1, bins + 1)
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (prob >= lo) & ((prob < hi) if hi < 1 else (prob <= hi))
        if m.any():
            e += m.mean() * abs(prob[m].mean() - yy[m].mean())
    return e


def wilson(k, n, z=1.959964):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def poisson_ci(k, t):
    lo = 0.0 if k == 0 else chi2.ppf(0.025, 2 * k) / 2
    hi = chi2.ppf(0.975, 2 * k + 2) / 2
    return lo / t, hi / t


def mcnemar(a_ok, b_ok):
    b = int(np.sum(a_ok & ~b_ok))
    c = int(np.sum(~a_ok & b_ok))
    p = binomtest(min(b, c), b + c, 0.5).pvalue if b + c > 0 else 1.0
    return dict(a_only=b, b_only=c, p=float(p))


def holm(ps):
    order = np.argsort(ps)
    adj = np.empty(len(ps))
    run = 0.0
    for r, i in enumerate(order):
        run = max(run, (len(ps) - r) * ps[i])
        adj[i] = min(1.0, run)
    return adj.tolist()


def cluster_boot(y, groups, fn):
    subs = np.unique(groups)
    idx = {s: np.where(groups == s)[0] for s in subs}
    out = []
    for _ in range(B):
        pick = rng.choice(subs, len(subs), replace=True)
        ii = np.concatenate([idx[s] for s in pick])
        out.append(fn(ii))
    return np.percentile(out, [2.5, 97.5]).tolist()


def per_subject_f1(y, pred, groups):
    return np.array([f1_score(y[groups == s], pred[groups == s], zero_division=0) for s in np.unique(groups)])


res = {}

# ---------------------------------------------------------------- UP-Fall
d = np.load(os.path.join(HERE, "dusme_olasiliklar.npz"), allow_pickle=False)
y, groups, act, trial = d["y"], d["groups"], d["act"], d["trial"]
cfg = ["waist (vest/harness)", "neck (helmet)", "ankle (boot)", "wrist (glove)", "early fusion (all four)",
       "late fusion (all four)"]
P = {k: d[k] for k in cfg}
LATE = "late fusion (all four)"
up = {"configs": {}}
for k in cfg:
    pred = P[k] >= 0.5
    up["configs"][k] = dict(
        f1=float(f1_score(y, pred)),
        f1_ci=cluster_boot(y, groups, lambda ii: f1_score(y[ii], pred[ii])),
        pr_auc=float(average_precision_score(y, P[k])),
        pr_auc_ci=cluster_boot(y, groups, lambda ii: average_precision_score(y[ii], P[k][ii])))
comp, ps = {}, []
pl = P[LATE] >= 0.5
fl = per_subject_f1(y, pl, groups)
for k in [c for c in cfg if c != LATE]:
    pk = P[k] >= 0.5
    fk = per_subject_f1(y, pk, groups)
    w = wilcoxon(fl, fk)
    mc = mcnemar(pl == y, pk == y)
    comp[k] = dict(
        delta_f1=float(f1_score(y, pl) - f1_score(y, pk)),
        delta_f1_ci=cluster_boot(y, groups, lambda ii: f1_score(y[ii], pl[ii]) - f1_score(y[ii], pk[ii])),
        subjects_better=int(np.sum(fl > fk)), subjects_worse=int(np.sum(fl < fk)),
        wilcoxon_p=float(w.pvalue), mcnemar_window=mc)
    ps.append(w.pvalue)
for k, a in zip(comp, holm(ps)):
    comp[k]["wilcoxon_p_holm"] = a
up["late_vs"] = comp


# event-level strict rule, generalised to threshold and tolerance
def events(p, thr=0.5, tol=2):
    pk = p >= thr
    det_by_trial, fa, sec = {}, 0, 0.0
    for key in np.unique(trial):
        idx = np.where(trial == key)[0]
        z, lab = pk[idx], y[idx]
        alarm = np.zeros(len(z), bool)
        alarm[:-1] = z[:-1] & z[1:]
        on = np.where(alarm & ~np.r_[False, alarm[:-1]])[0]
        near = np.zeros(len(z), bool)
        for j in np.where(lab == 1)[0]:
            near[max(0, j - tol):j + tol + 1] = True
        if act[idx[0]] <= 5:
            det_by_trial[key] = bool(near[on].any()) if len(on) else False
            fa += int((~near[on]).sum()) if len(on) else 0
            sec += float((~near).sum())
        else:
            fa += len(on)
            sec += float(len(idx))
    return det_by_trial, fa, sec / 3600


ev = {}
dl, fal, hl = events(P[LATE])
keys = sorted(dl)
dlv = np.array([dl[k] for k in keys])
ev["late"] = dict(detected=int(dlv.sum()), trials=len(keys), recall_ci=list(wilson(dlv.sum(), len(keys))),
                  false_alarms=fal, hours=hl, fa_rate_ci=list(poisson_ci(fal, hl)))
ps, tmp = [], {}
for k in ["waist (vest/harness)", "neck (helmet)", "ankle (boot)", "wrist (glove)", "early fusion (all four)"]:
    dk, fak, hk = events(P[k])
    dkv = np.array([dk[t] for t in keys])
    mc = mcnemar(dlv, dkv)
    tmp[k] = dict(detected=int(dkv.sum()), recall_ci=list(wilson(dkv.sum(), len(keys))), false_alarms=fak,
                  fa_rate_ci=list(poisson_ci(fak, hk)), mcnemar_trials=mc,
                  fa_rate_ratio_p=float(binomtest(fal, fal + fak, hl / (hl + hk)).pvalue) if fal + fak else 1.0)
    ps.append(mc["p"])
for k, a in zip(tmp, holm(ps)):
    tmp[k]["mcnemar_p_holm"] = a
ev["others"] = tmp
grid = []
for thr in [0.3, 0.4, 0.5, 0.6, 0.7]:
    for tol in [1, 2, 3]:
        dd, f, h = events(P[LATE], thr, tol)
        grid.append(dict(threshold=thr, tolerance=tol, recall=float(np.mean(list(dd.values()))),
                         false_alarms=f, fa_per_h=f / h))
ev["sensitivity_late"] = grid
up["event_strict"] = ev
# calibration of the late-fusion output (isotonic, fitted inside the subject folds as in the main script)
from sklearn.isotonic import IsotonicRegression
from sklearn.model_selection import GroupKFold

cal = np.zeros(len(y))
for tr, te in GroupKFold(n_splits=5).split(y, y, groups):
    cal[te] = IsotonicRegression(out_of_bounds="clip").fit(P[LATE][tr], y[tr]).predict(P[LATE][te])
up["calibration"] = dict(
    ece_raw=float(ece(P[LATE], y)), ece_raw_ci=cluster_boot(y, groups, lambda ii: ece(P[LATE][ii], y[ii])),
    ece_iso=float(ece(cal, y)), ece_iso_ci=cluster_boot(y, groups, lambda ii: ece(cal[ii], y[ii])),
    ece_raw_15bins=float(ece(P[LATE], y, 15)), ece_iso_15bins=float(ece(cal, y, 15)))
res["upfall"] = up

# ---------------------------------------------------------------- WESAD
d = np.load(os.path.join(HERE, "stres_olasiliklar.npz"), allow_pickle=False)
y, g = d["y"], d["g"]
cfg = ["ECG (HRV)", "EDA + skin temperature", "Respiration + ACC", "Vest sensors (ECG + EDA + temperature)",
       "Fused (all chest modalities)"]
P = {k: d[k] for k in cfg}
VEST = "Vest sensors (ECG + EDA + temperature)"
ws = {"configs": {}}
for k in cfg:
    pred = P[k] >= 0.5
    ws["configs"][k] = dict(f1=float(f1_score(y, pred)),
                            f1_ci=cluster_boot(y, g, lambda ii: f1_score(y[ii], pred[ii])),
                            pr_auc=float(average_precision_score(y, P[k])))
comp, ps = {}, []
pv = P[VEST] >= 0.5
fv = per_subject_f1(y, pv, g)
for k in ["ECG (HRV)", "EDA + skin temperature", "Fused (all chest modalities)"]:
    pk = P[k] >= 0.5
    fk = per_subject_f1(y, pk, g)
    w = wilcoxon(fv, fk)
    comp[k] = dict(
        delta_f1=float(f1_score(y, pv) - f1_score(y, pk)),
        delta_f1_ci=cluster_boot(y, g, lambda ii: f1_score(y[ii], pv[ii]) - f1_score(y[ii], pk[ii])),
        subjects_better=int(np.sum(fv > fk)), subjects_worse=int(np.sum(fv < fk)),
        wilcoxon_p=float(w.pvalue), mcnemar_window=mcnemar(pv == y, pk == y))
    ps.append(w.pvalue)
for k, a in zip(comp, holm(ps)):
    comp[k]["wilcoxon_p_holm"] = a
ws["vest_vs"] = comp
res["wesad"] = ws
# ---------------------------------------------------------------- calibration: isotonic vs Platt, slope and intercept
from sklearn.linear_model import LogisticRegression


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def slope_intercept(p, yy):
    m = LogisticRegression(C=1e6).fit(logit(p).reshape(-1, 1), yy)
    return float(m.coef_[0, 0]), float(m.intercept_[0])


def calibrate(p, yy, splits):
    iso, pl = np.zeros(len(yy)), np.zeros(len(yy))
    for tr, te in splits:
        iso[te] = IsotonicRegression(out_of_bounds="clip").fit(p[tr], yy[tr]).predict(p[te])
        m = LogisticRegression(C=1e6).fit(logit(p[tr]).reshape(-1, 1), yy[tr])
        pl[te] = m.predict_proba(logit(p[te]).reshape(-1, 1))[:, 1]
    out = {}
    for name, q in [("raw", p), ("isotonic", iso), ("platt", pl)]:
        sl, ic = slope_intercept(q, yy)
        out[name] = dict(ece=float(ece(q, yy)), brier=float(np.mean((q - yy) ** 2)), slope=sl, intercept=ic)
    return out, iso


from sklearn.model_selection import LeaveOneGroupOut

du = np.load(os.path.join(HERE, "dusme_olasiliklar.npz"), allow_pickle=False)
yu, gu = du["y"], du["groups"]
cal_up, iso_up = calibrate(du[LATE], yu, list(GroupKFold(n_splits=5).split(yu, yu, gu)))
cal_ws, iso_ws = calibrate(P[VEST], y, list(LeaveOneGroupOut().split(y, y, g)))
res["calibration_compare"] = {"upfall_late": cal_up, "wesad_vest": cal_ws}

# effect sizes (matched-pairs rank-biserial correlation) for the subject-level Wilcoxon tests


def rank_biserial(a, b):
    d = a - b
    d = d[d != 0]
    from scipy.stats import rankdata
    r = rankdata(np.abs(d))
    return float((r[d > 0].sum() - r[d < 0].sum()) / r.sum())


fl_ = per_subject_f1(yu, du[LATE] >= 0.5, gu)
for k in up["late_vs"]:
    up["late_vs"][k]["rank_biserial"] = rank_biserial(fl_, per_subject_f1(yu, du[k] >= 0.5, gu))
for k in ws["vest_vs"]:
    ws["vest_vs"][k]["rank_biserial"] = rank_biserial(fv, per_subject_f1(y, P[k] >= 0.5, g))

# precision of the pilot false-alarm estimate: 1,000 worker-hours at the target rate of one per 8-h shift
lam = 1000 / 8
lo, hi = poisson_ci(int(lam), 1.0)
res["pilot_power"] = dict(worker_hours=1000, expected_false_alarms=lam, ci_low=lo, ci_high=hi,
                          rel_low=lo / lam - 1, rel_high=hi / lam - 1)

# reliability diagrams (supplementary figure)
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

fig, axs = plt.subplots(1, 2, figsize=(8, 3.6))
for ax, (title, p_raw, p_iso, yy) in zip(axs, [("UP-Fall, late fusion", du[LATE], iso_up, yu),
                                                ("WESAD, vest sensors", P[VEST], iso_ws, y)]):
    edges = np.linspace(0, 1, 11)
    for q, lab, mk in [(p_raw, "uncalibrated", "o"), (p_iso, "isotonic", "s")]:
        xs, ys = [], []
        for lo_, hi_ in zip(edges[:-1], edges[1:]):
            m = (q >= lo_) & ((q < hi_) if hi_ < 1 else (q <= hi_))
            if m.sum() >= 5:
                xs.append(q[m].mean())
                ys.append(yy[m].mean())
        ax.plot(xs, ys, marker=mk, label=lab)
    ax.plot([0, 1], [0, 1], "k--", lw=0.8)
    ax.set_title(title, fontsize=10)
    ax.set_xlabel("Mean predicted probability")
    ax.set_ylabel("Observed frequency")
    ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(os.path.join(HERE, "Ek_Sekil_S1_guvenilirlik.png"), dpi=200)

res["meta"] = dict(bootstrap=B, resampling_unit="subject", seed=42)

json.dump(res, open(os.path.join(HERE, "istatistik_sonuclar.json"), "w"), indent=1)


def f(a):
    return f"[{a[0]:.3f}, {a[1]:.3f}]"


lines = ["UP-Fall, window level (95% CI: subject cluster bootstrap)"]
for k, r in up["configs"].items():
    lines.append(f"  {k}: F1 {r['f1']:.3f} {f(r['f1_ci'])}, PR-AUC {r['pr_auc']:.3f} {f(r['pr_auc_ci'])}")
for k, r in up["late_vs"].items():
    lines.append(f"  late - {k}: dF1 {r['delta_f1']:+.3f} {f(r['delta_f1_ci'])}, subjects +{r['subjects_better']}/-{r['subjects_worse']}, "
                 f"Wilcoxon p={r['wilcoxon_p']:.4f} (Holm {r['wilcoxon_p_holm']:.4f}), McNemar p={r['mcnemar_window']['p']:.2e}")
e = up["event_strict"]["late"]
lines.append(f"UP-Fall, strict event level: late fusion {e['detected']}/{e['trials']} {f(e['recall_ci'])}, "
             f"{e['false_alarms']} FA in {e['hours']:.2f} h, rate CI {f(e['fa_rate_ci'])}")
for k, r in up["event_strict"]["others"].items():
    lines.append(f"  {k}: {r['detected']}/{e['trials']} {f(r['recall_ci'])}, {r['false_alarms']} FA, McNemar p={r['mcnemar_trials']['p']:.4f} "
                 f"(Holm {r['mcnemar_p_holm']:.4f}), FA rate p={r['fa_rate_ratio_p']:.4f}")
lines.append("  sensitivity (threshold, tolerance): " + "; ".join(
    f"{s['threshold']}/{s['tolerance']}: {s['recall']:.3f}, {s['false_alarms']} FA" for s in up["event_strict"]["sensitivity_late"]))
c = up["calibration"]
lines.append(f"  calibration ECE raw {c['ece_raw']:.4f} {f(c['ece_raw_ci'])}, isotonic {c['ece_iso']:.4f} {f(c['ece_iso_ci'])}, "
             f"15 bins {c['ece_raw_15bins']:.4f}/{c['ece_iso_15bins']:.4f}")
lines.append("WESAD (LOSO, 95% CI: subject cluster bootstrap)")
for k, r in ws["configs"].items():
    lines.append(f"  {k}: F1 {r['f1']:.3f} {f(r['f1_ci'])}, PR-AUC {r['pr_auc']:.3f}")
for k, r in ws["vest_vs"].items():
    lines.append(f"  vest - {k}: dF1 {r['delta_f1']:+.3f} {f(r['delta_f1_ci'])}, subjects +{r['subjects_better']}/-{r['subjects_worse']}, "
                 f"Wilcoxon p={r['wilcoxon_p']:.4f} (Holm {r['wilcoxon_p_holm']:.4f}), McNemar p={r['mcnemar_window']['p']:.2e}")
for k, r in up["late_vs"].items():
    lines.append(f"  effect size late - {k}: rank-biserial {r['rank_biserial']:+.2f}")
for k, r in ws["vest_vs"].items():
    lines.append(f"  effect size vest - {k}: rank-biserial {r['rank_biserial']:+.2f}")
for k, v in res["calibration_compare"].items():
    lines.append(f"Calibration {k}: " + "; ".join(
        f"{n} ECE {c['ece']:.4f} Brier {c['brier']:.4f} slope {c['slope']:.2f} intercept {c['intercept']:+.2f}" for n, c in v.items()))
pp = res["pilot_power"]
lines.append(f"Pilot: {pp['expected_false_alarms']:.0f} expected false alarms in 1000 h, exact 95% CI {pp['ci_low']:.0f}-{pp['ci_high']:.0f} "
             f"({100 * pp['rel_low']:+.0f}% / {100 * pp['rel_high']:+.0f}%)")
open(os.path.join(HERE, "istatistik_cikti.txt"), "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
