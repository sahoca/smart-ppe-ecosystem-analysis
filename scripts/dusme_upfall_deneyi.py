"""Fall-detection demonstration on UP-Fall (Martinez-Villasenor et al., 2019).

UP-Fall IMU positions are mapped to PPE items of the proposed ecosystem:
belt -> vest hub / harness (waist), neck -> helmet/collar, ankle -> boot, wrist -> glove.
Compares single-device models, early fusion, late fusion and late fusion with one
device missing, using subject-wise cross-validation (no subject in both train and test).
Usage: python dusme_upfall_deneyi.py /path/CompleteDataSet.csv
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import f1_score, precision_score, recall_score, brier_score_loss
from sklearn.model_selection import GroupKFold

HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 42
FS = 20          # approx. sampling rate of UP-Fall IMUs (Hz)
WIN = 2 * FS     # 2 s window
STEP = FS        # 1 s step
DEVICES = {"waist (vest/harness)": 15, "neck (helmet)": 22, "ankle (boot)": 1, "wrist (glove)": 29}

raw = pd.read_csv(sys.argv[1], skiprows=[1], low_memory=False)
cols = raw.columns.tolist()


def feats(block):
    acc, gyr = block[:, :3], block[:, 3:6]
    am = np.linalg.norm(acc, axis=1)
    gm = np.linalg.norm(gyr, axis=1)
    sig = np.column_stack([acc, gyr, am, gm])
    f = [sig.mean(0), sig.std(0), sig.min(0), sig.max(0), sig.max(0) - sig.min(0)]
    f.append([np.abs(np.diff(am)).max(), np.abs(np.diff(gm)).max()])
    return np.concatenate(f)


X = {k: [] for k in DEVICES}
y, groups, trial = [], [], []
for (s, a, t), g in raw.groupby(["Subject", "Activity", "Trial"]):
    tags = g["Tag"].to_numpy()
    arrs = {k: g[cols[i:i + 6]].to_numpy(dtype=float) for k, i in DEVICES.items()}
    for st in range(0, len(g) - WIN + 1, STEP):
        w = slice(st, st + WIN)
        if any(np.isnan(arrs[k][w]).any() for k in DEVICES):
            continue
        for k in DEVICES:
            X[k].append(feats(arrs[k][w]))
        y.append(int(np.mean(tags[w] <= 5) >= 0.3))
        groups.append(s)
        trial.append((s, a, t))
X = {k: np.array(v) for k, v in X.items()}
y, groups = np.array(y), np.array(groups)
print(f"windows={len(y)}, fall windows={y.sum()}, subjects={len(set(groups))}")

gkf = GroupKFold(n_splits=5)
probs = {k: np.zeros(len(y)) for k in DEVICES}
probs["early fusion (all four)"] = np.zeros(len(y))
for tr, te in gkf.split(y, y, groups):
    for k in DEVICES:
        m = RandomForestClassifier(n_estimators=200, n_jobs=-1, random_state=SEED, class_weight="balanced")
        m.fit(X[k][tr], y[tr])
        probs[k][te] = m.predict_proba(X[k][te])[:, 1]
    Xa = np.hstack([X[k] for k in DEVICES])
    m = RandomForestClassifier(n_estimators=200, n_jobs=-1, random_state=SEED, class_weight="balanced")
    m.fit(Xa[tr], y[tr])
    probs["early fusion (all four)"][te] = m.predict_proba(Xa[te])[:, 1]

dev = list(DEVICES)
probs["late fusion (all four)"] = np.mean([probs[k] for k in dev], axis=0)
for k in dev:
    rest = [d for d in dev if d != k]
    probs[f"late fusion, {k.split(' ')[0]} missing"] = np.mean([probs[d] for d in rest], axis=0)

adl_hours = (y == 0).sum() * (STEP / FS) / 3600.0
res = {}
print("| Configuration | Precision | Recall | F1 | False alarms per ADL hour | Brier |")
print("|---|---|---|---|---|---|")
for k, p in probs.items():
    pred = (p >= 0.5).astype(int)
    fa = ((pred == 1) & (y == 0)).sum() / adl_hours
    fold_f1 = [f1_score(y[te], pred[te]) for _, te in gkf.split(y, y, groups)]
    r = dict(precision=precision_score(y, pred), recall=recall_score(y, pred), f1=f1_score(y, pred),
             fa_per_h=fa, brier=brier_score_loss(y, p), f1_fold_sd=float(np.std(fold_f1)))
    res[k] = r
    print(f"| {k} | {r['precision']:.3f} | {r['recall']:.3f} | {r['f1']:.3f} | {fa:.1f} | {r['brier']:.3f} | fold SD {r['f1_fold_sd']:.3f} |")

# calibration of the late-fusion output to a 0-100 score: isotonic fit inside CV
p = probs["late fusion (all four)"]
cal = np.zeros(len(y))
for tr, te in gkf.split(y, y, groups):
    iso = IsotonicRegression(out_of_bounds="clip").fit(p[tr], y[tr])
    cal[te] = iso.predict(p[te])


def ece(prob, yy, bins=10):
    e, edges = 0.0, np.linspace(0, 1, bins + 1)
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (prob >= lo) & (prob < hi if hi < 1 else prob <= hi)
        if m.any():
            e += m.mean() * abs(prob[m].mean() - yy[m].mean())
    return e


res["calibration"] = dict(ece_raw=ece(p, y), ece_isotonic=ece(cal, y),
                          brier_raw=brier_score_loss(y, p), brier_isotonic=brier_score_loss(y, cal))
print("calibration:", res["calibration"])
# event-level evaluation: alarm when two consecutive windows exceed 0.5
tri = pd.Series([f"{a}_{b}_{c}" for a, b, c in trial])
act = np.array([t[1] for t in trial])
ev = {}
for k in ["waist (vest/harness)", "neck (helmet)", "early fusion (all four)", "late fusion (all four)"]:
    pk = probs[k] >= 0.5
    det_falls = n_falls = adl_alarms = 0
    adl_sec = 0.0
    for key, idx in tri.groupby(tri).groups.items():
        idx = np.array(sorted(idx))
        z = pk[idx]
        alarm = z[1:] & z[:-1]
        onsets = int(np.sum(alarm[1:] & ~alarm[:-1]) + (alarm[0] if len(alarm) else 0))
        if act[idx[0]] <= 5:
            n_falls += 1
            det_falls += int(onsets > 0)
        else:
            adl_alarms += onsets
            adl_sec += len(idx) * STEP / FS
    ev[k] = dict(event_recall=det_falls / n_falls, false_alarms_per_adl_hour=adl_alarms / (adl_sec / 3600), fall_trials=n_falls,
                 adl_trial_hours=adl_sec / 3600)
    print("event-level", k, ev[k])
res["event_level"] = ev
# stricter event-level variant: an alarm onset in a fall trial counts as a detection only if it lies
# within +/- TOL windows of a fall-labelled window; every other alarm onset (pre-fall walking, post-fall
# lying, daily-activity trials) counts as a false alarm, and the exposure time includes the non-fall
# windows of fall trials.
TOL = 2
evs = {}
for k in ["waist (vest/harness)", "neck (helmet)", "early fusion (all four)", "late fusion (all four)"]:
    pk = probs[k] >= 0.5
    det = n_falls = fa = 0
    sec = 0.0
    for key, idx in tri.groupby(tri).groups.items():
        idx = np.array(sorted(idx))
        z, lab = pk[idx], y[idx]
        alarm = np.zeros(len(z), bool)
        alarm[:-1] = z[:-1] & z[1:]
        on = np.where(alarm & ~np.r_[False, alarm[:-1]])[0]
        near = np.zeros(len(z), bool)
        for j in np.where(lab == 1)[0]:
            near[max(0, j - TOL):j + TOL + 1] = True
        if act[idx[0]] <= 5:
            n_falls += 1
            det += int(near[on].any()) if len(on) else 0
            fa += int((~near[on]).sum()) if len(on) else 0
            sec += float((~near).sum()) * STEP / FS
        else:
            fa += len(on)
            sec += len(idx) * STEP / FS
    evs[k] = dict(event_recall=det / n_falls, false_alarms_per_hour=fa / (sec / 3600), false_alarms=int(fa),
                  hours=sec / 3600, tolerance_windows=TOL)
    print("event-level strict", k, evs[k])
res["event_level_strict"] = evs
res["meta"] = dict(windows=int(len(y)), fall_windows=int(y.sum()), subjects=int(len(set(groups))),
                   adl_hours=adl_hours)
json.dump(res, open(os.path.join(HERE, "dusme_sonuclar.json"), "w"), indent=1)
np.savez_compressed(os.path.join(HERE, "dusme_olasiliklar.npz"), y=y, groups=groups, act=act,
                    trial=np.array([f"{a}_{b}_{c}" for a, b, c in trial]),
                    **{k: v for k, v in probs.items()})
