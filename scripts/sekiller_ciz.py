"""Draw revised figures for R1: architecture, PPE placement, fusion pipeline."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Circle, Ellipse

FIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sekiller")
os.makedirs(FIG, exist_ok=True)
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 9})


def box(ax, x, y, w, h, text, fc="white", fs=8, bold=False, ec="k", lw=0.9):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fc, ec=ec, lw=lw))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", wrap=True)


def arrow(ax, x1, y1, x2, y2, text="", style="-|>", ls="-", color="k", fs=7, off=(0, 0.12)):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle=style, lw=1.0, ls=ls, color=color))
    if text:
        ax.text((x1 + x2) / 2 + off[0], (y1 + y2) / 2 + off[1], text, ha="center", va="bottom",
                fontsize=fs, color=color)


# ------------------------------------------------------------ Figure 1: architecture
fig, ax = plt.subplots(figsize=(10, 6.2))
ax.set_xlim(0, 20)
ax.set_ylim(0, 12.4)
ax.axis("off")
# layer bands
for x0, w, lab in ((0.1, 4.6, "DEVICE LAYER (on body)"), (5.0, 5.2, "BODY-AREA EDGE (vest hub)"),
                   (10.5, 3.6, "NETWORK LAYER"), (14.4, 5.5, "SERVER: INTELLIGENCE + APPLICATION")):
    ax.add_patch(FancyBboxPatch((x0, 0.2), w, 11.6, boxstyle="round,pad=0.02,rounding_size=0.15",
                                fc="0.96", ec="0.6", lw=0.8, ls="--"))
    ax.text(x0 + w / 2, 11.95, lab, ha="center", va="bottom", fontsize=8.5, fontweight="bold")
ppe = [("Smart helmet", "IMU, ToF, wear, chin strap,\nbuzzer/LED"),
       ("Smart mask", "in-mask RH/T/pressure,\nfilter dP, wear"),
       ("Safety glasses", "IR wear, light"),
       ("Safety harness", "strain, barometer,\nhook/anchor state"),
       ("Safety boots (L/R)", "IMU, pressure insole"),
       ("Gloves (L/R)", "1.6 kHz accel (HAV),\nFSR, contact temp.")]
ys = [10.2, 8.5, 6.8, 5.1, 3.4, 1.7]
for (n, s), y in zip(ppe, ys):
    box(ax, 0.3, y - 0.65, 4.2, 1.35, "", fs=7.2)
    ax.text(0.45, y + 0.05, f"{n}\n{s}", ha="left", va="center", fontsize=7.0)
    box(ax, 3.7, y + 0.15, 0.7, 0.42, "edge", fc="0.85", fs=6)
    arrow(ax, 4.5, y, 5.35, 6.0 + (y - 6) * 0.12)
ax.text(7.65, 10.55, "BLE 5 star topology, vest = central (15 ms interval)", ha="center", fontsize=6.8, style="italic")
# vest hub
box(ax, 5.3, 2.0, 4.7, 8.2, "", fc="white", lw=1.3)
ax.text(7.65, 9.8, "Smart vest = body-area hub", ha="center", fontsize=8.5, fontweight="bold")
ax.text(7.65, 9.05, "ECG, skin T, EDA, IMU, UWB tag,\nbreathing-zone CO/H$_2$S/O$_2$, PM", ha="center", fontsize=7)
box(ax, 5.55, 7.55, 4.2, 1.2, "M4 Anomaly detection (falls, fainting)\non device + hub, ~58 ms after window", fc="0.88", fs=7.2)
box(ax, 5.55, 6.15, 4.2, 1.2, "M5 PPE compliance: deterministic rules\n(contact, strap, hook) -> separate alert", fc="0.88", fs=7.2)
box(ax, 5.55, 4.75, 4.2, 1.2, "Hybrid fusion: calibrated module outputs\n+ rule overrides -> risk index 0-100", fc="0.88", fs=6.8)
box(ax, 5.55, 2.35, 4.2, 2.0, "Local warning to the worker\n(haptic vest, helmet buzzer/LED)\nno network dependency", fc="0.75", fs=7.4, bold=True)
arrow(ax, 7.65, 4.75, 7.65, 4.35)
# network
box(ax, 10.7, 8.2, 3.2, 1.8, "LoRaWAN Class A\nSF7-SF9, EU863-870\nalert sub-band separate", fs=7.2)
box(ax, 10.7, 2.4, 3.2, 1.6, "Alternative bearer:\nprivate LTE/5G or Wi-Fi\n(where deployed)", fs=7.2)
box(ax, 10.7, 5.3, 3.2, 1.9, "LoRa gateway(s) / LTE\nor Wi-Fi access point\n+ network server\n(UWB anchors indoor)", fs=7.2)
arrow(ax, 10.0, 8.9, 10.7, 9.1)
arrow(ax, 10.0, 3.4, 10.7, 3.2)
arrow(ax, 12.3, 8.2, 12.3, 7.2)
arrow(ax, 12.3, 4.0, 12.3, 5.3)
# server
box(ax, 14.6, 9.0, 5.1, 1.4, "M1 Composite risk index (history, trends)", fc="0.88", fs=7.3)
box(ax, 14.6, 7.4, 5.1, 1.4, "M2 Equipment wear (harness arrest\nevents, load cycles, inspection)", fc="0.88", fs=7.3)
box(ax, 14.6, 5.8, 5.1, 1.4, "M3 Fatigue index (HRV, gait, grip, temp.)", fc="0.88", fs=7.3)
box(ax, 14.6, 3.6, 5.1, 1.8, "Encrypted time-series store,\nrole-based access, audit log", fs=7.3)
box(ax, 14.6, 1.0, 5.1, 2.2, "Supervisor mobile app + dashboard\n(digital-twin risk map)", fc="0.75", fs=7.5, bold=True)
arrow(ax, 13.9, 6.25, 14.6, 4.6)
# downlink
ax.annotate("", xy=(10.0, 2.2), xytext=(14.6, 1.4),
            arrowprops=dict(arrowstyle="-|>", lw=1.0, ls="--", color="k", connectionstyle="arc3,rad=-0.25"))
ax.text(11.5, 0.55, "downlink: evacuation / stop-work command\n(next RX window, Class A)", fontsize=6.8, ha="center")
plt.savefig(os.path.join(FIG, "fig1_architecture_r1.png"), dpi=300, bbox_inches="tight")
plt.close()

# ------------------------------------------------------------ Figure 2: PPE placement on body
fig, ax = plt.subplots(figsize=(7.2, 6.4))
ax.set_xlim(-6, 6)
ax.set_ylim(-0.5, 11)
ax.axis("off")
k = dict(color="0.3", lw=3, solid_capstyle="round")
ax.add_patch(Circle((0, 9.3), 0.7, fc="white", ec="0.3", lw=2))
ax.add_patch(Ellipse((0, 9.95), 1.9, 0.75, fc="0.65", ec="k"))           # helmet
ax.add_patch(FancyBboxPatch((-0.55, 8.75), 1.1, 0.35, boxstyle="round,pad=0.02", fc="0.45", ec="k"))  # mask
ax.plot([-0.45, 0.45], [9.35, 9.35], color="k", lw=2.5)                   # glasses
ax.add_patch(FancyBboxPatch((-1.1, 5.0), 2.2, 3.4, boxstyle="round,pad=0.05", fc="0.8", ec="k"))  # vest
ax.plot([-1.0, 1.0], [5.6, 7.8], color="k", lw=1.5, ls="--")             # harness strap
ax.plot([1.0, -1.0], [5.6, 7.8], color="k", lw=1.5, ls="--")
ax.plot([-1.1, -2.2, -2.6], [8.2, 6.6, 5.0], **k)
ax.plot([1.1, 2.2, 2.6], [8.2, 6.6, 5.0], **k)
for xg in (-2.6, 2.6):
    ax.add_patch(Circle((xg, 4.8), 0.32, fc="0.55", ec="k"))           # gloves
ax.plot([-0.6, -0.8, -0.9], [5.0, 2.6, 0.6], **k)
ax.plot([0.6, 0.8, 0.9], [5.0, 2.6, 0.6], **k)
for xb in (-1.0, 1.0):
    ax.add_patch(FancyBboxPatch((xb - 0.45, 0.1), 0.9, 0.5, boxstyle="round,pad=0.02", fc="0.35", ec="k"))
labels = [((0.9, 10.1), (2.6, 10.4), "Smart helmet: IMU, ToF proximity,\nwear + chin-strap switch, buzzer/LED"),
          ((0.5, 9.35), (2.6, 9.25), "Safety glasses: IR wear sensor, light"),
          ((0.55, 8.9), (2.6, 8.2), "Smart mask: in-mask RH/T/pressure,\nfilter differential pressure, wear"),
          ((-1.0, 7.4), (-5.9, 7.6), "Smart vest (hub): ECG, skin T, EDA, IMU,\nbreathing-zone CO/H$_2$S/O$_2$, PM, UWB,\nhaptic motor, BLE central + LoRa"),
          ((-0.6, 6.4), (-5.9, 5.6), "Harness: strain gauge, barometer,\nhook + anchor contact"),
          ((-2.6, 4.6), (-5.9, 3.8), "Gloves: 1.6 kHz accelerometer,\nFSR grip, contact temperature"),
          ((1.0, 0.4), (2.6, 1.2), "Boots: IMU, 8-cell pressure insole")]
for (xy, xyt, t) in labels:
    ax.annotate(t, xy=xy, xytext=xyt, fontsize=7.6, va="center",
                arrowprops=dict(arrowstyle="-", lw=0.7, color="0.2"))
plt.savefig(os.path.join(FIG, "fig2_ppe_placement.png"), dpi=300, bbox_inches="tight")
plt.close()

# ------------------------------------------------------------ Figure 3: fusion and score
fig, ax = plt.subplots(figsize=(10, 4.2))
ax.set_xlim(0, 20)
ax.set_ylim(0, 8.4)
ax.axis("off")
cols = [(0.2, "Per-device\nwindows"), (4.3, "Device-level\nfeatures / models"), (8.6, "Module outputs\n(calibrated)"),
        (13.0, "Hybrid fusion"), (17.0, "Output to\nworker / supervisor")]
for x, t in cols:
    ax.text(x + 1.4, 8.0, t, ha="center", fontsize=8, fontweight="bold")
inputs = ["Helmet/boots/vest IMU\n100 Hz, 2 s window", "Vest ECG 250 Hz,\nEDA 4 Hz, skin T 1 Hz,\n60 s window", "Gas 1 Hz, PM 1 min in 10,\n10 s mean",
          "Wear, strap, hook,\nlink status (events)"]
mods = ["Fall / fainting\nclassifier (edge)", "Physiological strain\nclassifier", "Exposure vs. limit\n(TWA, STEL, ceiling)", "Compliance\nrules"]
probs = ["p$_{fall}$ (Platt)", "p$_{strain}$ (Platt)", "e$_j$ = C$_j$ / limit$_j$\n(gas, PM)", "Compliance alert\n(not a term of R)"]
for i in range(4):
    y = 6.1 - i * 1.7
    box(ax, 0.2, y, 2.9, 1.25, inputs[i], fs=7)
    box(ax, 4.3, y, 2.9, 1.25, mods[i], fc="0.88", fs=7.2)
    box(ax, 8.6, y, 2.9, 1.25, probs[i], fs=7.5)
    arrow(ax, 3.1, y + 0.62, 4.3, y + 0.62)
    arrow(ax, 7.2, y + 0.62, 8.6, y + 0.62)
    if i < 3:
        arrow(ax, 11.5, y + 0.62, 13.0, 4.4)
box(ax, 13.0, 2.4, 3.3, 4.0,
    "Risk index R = 100 x\n[1 - prod(1 - w$_i$ q$_i$)]\n(heuristic, w$_i$ = 1 initially)\n\nOverrides: R = 100 if\nfall detected, gas >= limit\nor harness unhooked\nat height\n\nMissing device: term\ndropped, flag 'degraded'", fs=7.2)
box(ax, 17.0, 4.6, 2.8, 1.6, "Worker: haptic +\nbuzzer if R >= 70", fc="0.75", fs=7.3)
box(ax, 17.0, 2.5, 2.8, 1.5, "Supervisor if R >= 40:\nR, top factor", fc="0.75", fs=7.3)
box(ax, 17.0, 0.55, 2.8, 1.5, "Worker + supervisor:\ncompliance alert", fc="0.75", fs=7.3)
arrow(ax, 16.3, 5.0, 17.0, 5.3)
arrow(ax, 16.3, 3.2, 17.0, 3.25)
arrow(ax, 11.5, 1.3, 17.0, 1.3)
arrow(ax, 11.5, 2.0, 13.0, 2.8, ls="--")
ax.text(14.65, 2.25, "override: harness unhooked at height", fontsize=6.6, ha="center", va="top", style="italic")
plt.savefig(os.path.join(FIG, "fig3_fusion_pipeline.png"), dpi=300, bbox_inches="tight")
plt.close()
print("ok")
