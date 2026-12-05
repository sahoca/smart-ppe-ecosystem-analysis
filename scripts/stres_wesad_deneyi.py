"""Physiological-strain (stress) demonstration on WESAD chest data (Schmidt et al., 2018).

The RespiBAN chest unit (ECG, EDA, skin temperature, respiration, ACC at 700 Hz) is used
as a proxy for the instrumented vest. Binary task: stress vs. non-stress (baseline +
amusement), 60 s windows, leave-one-subject-out evaluation. Compares single-modality and
fused feature sets and reports calibration of the fused output. Features are used without
per-subject normalisation, so no statistic of the held-out subject enters training or
scaling; per-subject normalisation variants are reported only as a sensitivity analysis.
ECG, EDA and skin temperature are first resampled to the vest rates of Table 2 (250, 4 and 1 Hz).
Pickles are loaded with a restricted unpickler that only admits numpy array types.
Usage: python stres_wesad_deneyi.py /path/to/WESAD
"""
import io
import json
import os
import pickle
import sys

import numpy as np
from scipy.signal import butter, filtfilt, find_peaks, resample_poly
from sklearn.ensemble import RandomForestClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import accuracy_score, brier_score_loss, f1_score

HERE = os.path.dirname(os.path.abspath(__file__))
FS = 700
WIN = 60 * FS
STEP = 15 * FS
SEED = 42

ALLOWED = {("numpy.core.multiarray", "_reconstruct"), ("numpy._core.multiarray", "_reconstruct"),
           ("numpy", "ndarray"), ("numpy", "dtype"), ("numpy.core.multiarray", "scalar"),
           ("numpy._core.multiarray", "scalar")}


class SafeUnpickler(pickle.Unpickler):
    def find_class(self, module, name):
        if (module, name) in ALLOWED:
            return super().find_class(module, name)
        raise pickle.UnpicklingError(f"blocked: {module}.{name}")


def load(path):
    with open(path, "rb") as f:
        return SafeUnpickler(io.BytesIO(f.read()), encoding="latin1").load()


def bp(x, lo, hi, fs=FS, order=3):
    b, a = butter(order, [lo / (fs / 2), hi / (fs / 2)], btype="band")
    return filtfilt(b, a, x)


def lp(x, hi, fs=FS, order=3):
    b, a = butter(order, hi / (fs / 2), btype="low")
    return filtfilt(b, a, x)


FS_ECG, FS_EDA, FS_TMP = 250, 4, 1   # vest sampling rates of Table 2


def block_mean(x, k):
    n = len(x) // k
    return x[:n * k].reshape(n, k).mean(1)


def ecg_feats(ecg, fs=FS_ECG):
    f = bp(ecg, 5, 15, fs)
    pk, _ = find_peaks(f, distance=int(0.33 * fs), height=np.percentile(f, 90) * 0.5)
    rr = np.diff(pk) / fs
    rr = rr[(rr > 0.3) & (rr < 2.0)]
    if len(rr) < 10:
        return [np.nan] * 5
    d = np.diff(rr)
    return [60 / rr.mean(), rr.std(), np.sqrt(np.mean(d ** 2)), np.mean(np.abs(d) > 0.05), np.median(rr)]


def eda_feats(eda, fs=FS_EDA):
    x = lp(eda, 1.0, fs)
    t = np.arange(len(x)) / fs
    slope = np.polyfit(t, x, 1)[0]
    ph = x - lp(x, 0.05, fs)
    pk, _ = find_peaks(ph, prominence=0.01, distance=fs)
    return [x.mean(), x.std(), slope, len(pk), x.max() - x.min()]


def temp_feats(tmp, fs=FS_TMP):
    t = np.arange(len(tmp)) / fs
    return [tmp.mean(), tmp.std(), np.polyfit(t, tmp, 1)[0]]


def resp_feats(resp):
    x = bp(resp, 0.1, 0.7)
    pk, _ = find_peaks(x, distance=int(1.5 * FS))
    return [len(pk), x.std(), np.abs(x).mean()]


def acc_feats(acc):
    m = np.linalg.norm(acc, axis=1)
    return [m.mean(), m.std()]


root = sys.argv[1]
subs = sorted([d for d in os.listdir(root) if d.startswith("S") and os.path.isdir(os.path.join(root, d))],
              key=lambda s: int(s[1:]))
F = {"ECG (HRV)": [], "EDA + skin temperature": [], "Respiration + ACC": []}
y, g, lab3 = [], [], []
for s in subs:
    d = load(os.path.join(root, s, f"{s}.pkl"))
    c = d["signal"]["chest"]
    lab = np.asarray(d["label"]).ravel()
    ecg, eda = c["ECG"].ravel(), c["EDA"].ravel()
    tmp, resp, acc = c["Temp"].ravel(), c["Resp"].ravel(), c["ACC"]
    ecg_v = resample_poly(ecg, 5, 14)            # 700 -> 250 Hz
    eda_v = block_mean(eda, FS // FS_EDA)         # 700 -> 4 Hz
    tmp_v = block_mean(tmp, FS // FS_TMP)         # 700 -> 1 Hz
    for st in range(0, len(lab) - WIN, STEP):
        w = slice(st, st + WIN)
        r = lambda fs: slice(int(st * fs / FS), int(st * fs / FS) + int(WIN * fs / FS))
        vals, cnt = np.unique(lab[w], return_counts=True)
        maj = vals[np.argmax(cnt)]
        if cnt.max() < 0.9 * WIN or maj not in (1, 2, 3):
            continue
        F["ECG (HRV)"].append(ecg_feats(ecg_v[r(FS_ECG)]))
        F["EDA + skin temperature"].append(eda_feats(eda_v[r(FS_EDA)]) + temp_feats(tmp_v[r(FS_TMP)]))
        F["Respiration + ACC"].append(resp_feats(resp[w]) + acc_feats(acc[w]))
        y.append(int(maj == 2))
        g.append(s)
        lab3.append(int(maj))
    print(s, "windows so far", len(y), flush=True)

y, g, lab3 = np.array(y), np.array(g), np.array(lab3)


def clean(X):
    """Replace non-finite values (e.g. flat respiration windows) and clip extreme magnitudes."""
    X = np.array(X, dtype=float)
    X[~np.isfinite(X)] = np.nan
    return np.clip(np.nan_to_num(X), -1e10, 1e10)


def subject_norm(X, ref):
    """Per-subject z-normalisation using the windows selected by `ref` (sensitivity analysis only)."""
    X = np.array(X, dtype=float)
    for s in np.unique(g):
        m, r = g == s, (g == s) & ref
        mu, sd = X[r].mean(0), X[r].std(0)
        X[m] = (X[m] - mu) / np.where(sd > 0, sd, 1)
    return X


F = {k: clean(v) for k, v in F.items()}
F["Vest sensors (ECG + EDA + temperature)"] = np.hstack([F["ECG (HRV)"], F["EDA + skin temperature"]])
F["Fused (all chest modalities)"] = np.hstack([F["ECG (HRV)"], F["EDA + skin temperature"], F["Respiration + ACC"]])


def loso(X):
    p = np.zeros(len(y))
    for s in np.unique(g):
        te, tr = g == s, g != s
        m = RandomForestClassifier(n_estimators=300, n_jobs=-1, random_state=SEED, class_weight="balanced",
                                   min_samples_leaf=2)
        m.fit(X[tr], y[tr])
        p[te] = m.predict_proba(X[te])[:, 1]
    return p


def ece(prob, yy, bins=10):
    e, edges = 0.0, np.linspace(0, 1, bins + 1)
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (prob >= lo) & ((prob < hi) if hi < 1 else (prob <= hi))
        if m.any():
            e += m.mean() * abs(prob[m].mean() - yy[m].mean())
    return e


res = {}
print("| Feature set | Accuracy | F1 (stress) | Macro F1 | Brier | F1 per subject, mean (SD) |")
print("|---|---|---|---|---|---|")
P = {}
for k, X in F.items():
    p = loso(X)
    P[k] = p
    pr = (p >= 0.5).astype(int)
    per_subj = [f1_score(y[g == s_], pr[g == s_]) for s_ in np.unique(g)]
    r = dict(acc=accuracy_score(y, pr), f1=f1_score(y, pr), macro_f1=f1_score(y, pr, average="macro"),
             brier=brier_score_loss(y, p), f1_subject_mean=float(np.mean(per_subj)), f1_subject_sd=float(np.std(per_subj)))
    res[k] = r
    print(f"| {k} | {r['acc']:.3f} | {r['f1']:.3f} | {r['macro_f1']:.3f} | {r['brier']:.3f} | {r['f1_subject_mean']:.3f} ({r['f1_subject_sd']:.3f}) |")

for key, name in [("Fused (all chest modalities)", "calibration"), ("Vest sensors (ECG + EDA + temperature)", "calibration_vest")]:
    p = P[key]
    cal = np.zeros(len(y))
    for s in np.unique(g):
        te, tr = g == s, g != s
        cal[te] = IsotonicRegression(out_of_bounds="clip").fit(p[tr], y[tr]).predict(p[te])
    res[name] = dict(ece_raw=ece(p, y), ece_isotonic=ece(cal, y), brier_raw=brier_score_loss(y, p),
                     brier_isotonic=brier_score_loss(y, cal))
Xf = F["Fused (all chest modalities)"]
sens = {}
for name, ref in [("baseline-period normalisation", lab3 == 1), ("whole-session normalisation", np.ones(len(y), bool))]:
    ps = loso(subject_norm(Xf, ref))
    sens[name] = dict(acc=accuracy_score(y, ps >= 0.5), f1=f1_score(y, ps >= 0.5), brier=brier_score_loss(y, ps))
res["sensitivity_fused"] = sens
print(sens)
res["meta"] = dict(windows=int(len(y)), stress_windows=int(y.sum()), subjects=int(len(np.unique(g))))
print(res["calibration"], res["calibration_vest"], res["meta"])
json.dump(res, open(os.path.join(HERE, "stres_sonuclar.json"), "w"), indent=1)
np.savez_compressed(os.path.join(HERE, "stres_olasiliklar.npz"), y=y, g=g, lab3=lab3, **{k: v for k, v in P.items()})
