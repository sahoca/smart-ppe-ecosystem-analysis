"""Reduced random forests for the microcontroller on UP-Fall.

Same windows, features and subject-wise folds as dusme_upfall_deneyi.py, with the number
and depth of trees limited. Memory is estimated for a C array layout with 8 bytes per
internal node (feature index, float32 threshold, child offset) and 2 bytes per leaf
(fall probability as uint16).
Usage: python kucuk_orman_deneyi.py /path/CompleteDataSet.csv
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score
from sklearn.model_selection import GroupKFold

HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 42
FS = 20
WIN = 2 * FS
STEP = FS
DEVICES = {"waist (vest/harness)": 15, "neck (helmet)": 22, "ankle (boot)": 1, "wrist (glove)": 29}
CONFIGS = [(200, None), (50, 10), (50, 8), (30, 8), (20, 6)]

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
y, groups = [], []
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
X = {k: np.array(v) for k, v in X.items()}
y, groups = np.array(y), np.array(groups)
splits = list(GroupKFold(n_splits=5).split(y, y, groups))

res = {}
for n, d in CONFIGS:
    probs = {k: np.zeros(len(y)) for k in DEVICES}
    mem = {k: [] for k in DEVICES}
    for tr, te in splits:
        for k in DEVICES:
            m = RandomForestClassifier(n_estimators=n, max_depth=d, n_jobs=-1, random_state=SEED,
                                       class_weight="balanced").fit(X[k][tr], y[tr])
            probs[k][te] = m.predict_proba(X[k][te])[:, 1]
            leaves = sum(int((e.tree_.children_left == -1).sum()) for e in m.estimators_)
            nodes = sum(int(e.tree_.node_count) for e in m.estimators_)
            mem[k].append(8 * (nodes - leaves) + 2 * leaves)
    late = np.mean([probs[k] for k in DEVICES], axis=0)
    name = f"{n} trees, depth {'unlimited' if d is None else d}"
    res[name] = dict(
        f1_late=float(f1_score(y, late >= 0.5)),
        f1_single={k: float(f1_score(y, probs[k] >= 0.5)) for k in DEVICES},
        kb_per_device_max=float(max(np.mean(v) for v in mem.values()) / 1024),
        kb_per_device_mean=float(np.mean([np.mean(v) for v in mem.values()]) / 1024),
    )
    print(name, json.dumps(res[name]))

with open(os.path.join(HERE, "kucuk_orman_sonuclar.json"), "w") as f:
    json.dump(res, f, indent=1)
