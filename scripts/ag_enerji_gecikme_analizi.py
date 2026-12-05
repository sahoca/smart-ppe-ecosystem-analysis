"""Smart PPE ecosystem: analytical network, energy and latency budgets (R1 revision).

All numbers are computed from closed-form protocol relations (Semtech LoRa
time-on-air, ETSI EN 300 220 duty cycle, pure-ALOHA collision model,
log-distance path loss) and from the stated design assumptions below.
Outputs: markdown tables (stdout + sonuclar.md) and figures in ../sekiller.
"""
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "..", "sekiller")
os.makedirs(FIG, exist_ok=True)
out = []


def emit(s=""):
    print(s)
    out.append(s)


# ---------------------------------------------------------------- LoRa ToA
def toa_lora(frm_payload, sf, bw=125e3, cr=1, preamble=8, crc=1, ih=0):
    """Time on air (s) of a LoRaWAN uplink; PHY payload = 13 B MAC overhead + FRMPayload."""
    pl = frm_payload + 13
    de = 1 if (bw == 125e3 and sf >= 11) else 0
    tsym = (2 ** sf) / bw
    tpre = (preamble + 4.25) * tsym
    num = 8 * pl - 4 * sf + 28 + 16 * crc - 20 * ih
    n_payload = 8 + max(math.ceil(num / (4 * (sf - 2 * de))) * (cr + 4), 0)
    return tpre + n_payload * tsym


SNR_REQ = {7: -7.5, 8: -10.0, 9: -12.5, 10: -15.0, 11: -17.5, 12: -20.0}


def sensitivity(sf, bw=125e3, nf=6.0):
    return -174 + 10 * math.log10(bw) + nf + SNR_REQ[sf]


STATUS_B = 24   # periodic status: risk index, 7 PPE states, battery, position cell
ALERT_B = 12    # critical alert: type, score, position, timestamp
STATUS_PERIOD = 60.0
DUTY = 0.01

emit("## T-A. LoRaWAN time-on-air and duty-cycle limits (EU863-870, 125 kHz, CR 4/5)")
emit("| SF | ToA status 24 B (ms) | ToA alert 12 B (ms) | Min. interval at 1% (s) | Sensitivity (dBm) |")
emit("|---|---|---|---|---|")
toa_tab = {}
for sf in range(7, 13):
    t_s = toa_lora(STATUS_B, sf)
    t_a = toa_lora(ALERT_B, sf)
    toa_tab[sf] = (t_s, t_a)
    emit(f"| SF{sf} | {t_s*1e3:.1f} | {t_a*1e3:.1f} | {t_s*(1/DUTY):.1f} | {sensitivity(sf):.1f} |")

# ---------------------------------------------------------------- capacity
P_TARGET = 0.90
G_MAX = -math.log(P_TARGET) / 2.0      # pure ALOHA: P_success = exp(-2G)
CHANNELS = 3
ALERT_RATE = 1 / 600.0                 # assume an alert-class message every 10 min per worker (pessimistic)
emit()
emit(f"## T-B. Workers per gateway (pure ALOHA, {CHANNELS} channels, success >= {P_TARGET:.0%}, single SF)")
emit("| SF | Status every 60 s + alerts | Status every 30 s + alerts | Device duty cycle used (60 s) |")
emit("|---|---|---|---|")
cap = {}
for sf in range(7, 13):
    t_s, t_a = toa_tab[sf]
    row = []
    for per in (60.0, 30.0):
        load_per_worker = t_s / per + t_a * ALERT_RATE  # Erlang per worker
        n = G_MAX * CHANNELS / load_per_worker
        row.append(n)
    cap[sf] = row[0]
    dc = (t_s / 60.0 + t_a * ALERT_RATE) * 100
    emit(f"| SF{sf} | {row[0]:.0f} | {row[1]:.0f} | {dc:.2f}% |")

# ---------------------------------------------------------------- link budget
TX_DBM = 14.0
G_TX = -3.0       # compact on-body antenna
L_BODY = 5.0      # body shadowing
G_RX = 6.0        # gateway antenna
L_CABLE = 2.0
MARGIN = 10.0     # shadowing / fading margin
PL_1M = 20 * math.log10(4 * math.pi * 868e6 / 3e8)
emit()
emit(f"## T-C. Link budget and range (log-distance model, PL(1 m) = {PL_1M:.1f} dB, margin {MARGIN:.0f} dB)")
emit("| SF | MAPL (dB) | n = 2.5 open site (m) | n = 3.0 typical site (m) | n = 3.5 dense steel/indoor (m) |")
emit("|---|---|---|---|---|")
rng = {}
for sf in range(7, 13):
    mapl = TX_DBM + G_TX - L_BODY + G_RX - L_CABLE - MARGIN - sensitivity(sf)
    ds = [10 ** ((mapl - PL_1M) / (10 * n)) for n in (2.5, 3.0, 3.5)]
    rng[sf] = ds
    emit(f"| SF{sf} | {mapl:.1f} | {ds[0]:.0f} | {ds[1]:.0f} | {ds[2]:.0f} |")

# ---------------------------------------------------------------- latency
emit()
emit("## T-D. End-to-end latency budget for a critical alert")
emit("Path 1 (sensor to worker's own haptic/acoustic alarm), all on the body-area network:")
p1 = [
    ("Sampling at 100 Hz (worst-case wait for next sample)", 10.0),
    ("On-device decision after the analysis window closes (int8 model, Cortex-M4F, assumed)", 15.0),
    ("BLE event packet to vest hub (connection interval 15 ms, worst case + 1 retry)", 30.0),
    ("Hub fusion rule / score update", 2.0),
    ("Hub drives the vest haptic motor (local GPIO)", 1.0),
]
emit("| Stage | Estimated worst case (ms) |")
emit("|---|---|")
for s, v in p1:
    emit(f"| {s} | {v:.0f} |")
p1_tot = sum(v for _, v in p1)
emit(f"| **Total estimated post-window budget** | **{p1_tot:.0f}** |")
emit("Notes: when the detecting device drives its own actuator, the BLE stages drop out and the path is about 25 ms. "
     "A secondary warning on the helmet buzzer is delivered at the helmet's next listening event: with a 15 ms "
     "interval and peripheral latency 29 this adds up to 450 ms (or 15 ms if the helmet runs with peripheral latency 0). "
     "From the onset of a fall, the 2 s analysis window, its 1 s step and the two-window confirmation rule of the "
     "dataset evaluation add about 3-4 s before the decision.")

emit()
emit("Path 2 (sensor to supervisor's mobile application) over LoRaWAN:")
t_a7 = toa_tab[7][1] * 1e3
body = p1_tot - 1.0
p2_fixed = body + t_a7 + 100 + 150 + 500
emit(f"Single successful unconfirmed uplink at SF7: about {p2_fixed:.0f} ms "
     f"(body path {body:.0f} + ToA {t_a7:.0f} + backhaul 100 + network/application server 150 + push 500, assumed).")

# confirmed alerts: a retry may only be sent after the ACK timeout AND the duty-cycle off-time of the sub-band
off7 = t_a7 / 1000 * (1 / 0.01 - 1)
T_retry = max(3.0, off7)
emit(f"Confirmed alert at SF7: off-time after a 12-byte alert at 1% = {off7:.1f} s, so retries are spaced "
     f"{T_retry:.1f} s apart (ACK timeout 3 s would violate the duty cycle). ACK downlinks are assumed to be received.")
emit("| Channel load G per channel | P(success, 1 attempt) | P(delivered within 3 attempts) | Mean added delay of delivered alerts (s) |")
emit("|---|---|---|---|")
retry_tab = {}
for g in (0.01, 0.05, 0.10, 0.20):
    p = math.exp(-2 * g)
    p3 = 1 - (1 - p) ** 3
    mean_d = sum(k * T_retry * (1 - p) ** k * p for k in range(3)) / p3
    retry_tab[g] = (p, p3, mean_d)
    emit(f"| {g:.2f} | {p:.3f} | {p3:.4f} | {mean_d:.2f} |")
emit("Status messages use 868.1/868.3/868.5 MHz (868.0-868.6 MHz sub-band, 1%); alerts use 867.1-867.9 MHz "
     "(865-868 MHz sub-band, 1%), each with its own duty-cycle budget (ETSI EN 300 220).")

# ---------------------------------------------------------------- energy
emit()
emit("## T-E. Energy budget and expected battery life (average currents, representative component classes)")
BLE_PERIPH = 0.15   # mA, 15 ms interval with peripheral latency, 1 Hz feature packets
devices = {
    "Smart helmet": (500, [("MCU (inference 5% duty)", 0.30), ("BLE peripheral", BLE_PERIPH),
                           ("6-axis IMU 100 Hz", 0.55), ("ToF proximity 4 Hz", 1.50),
                           ("Wear + chin-strap switch", 0.03), ("Buzzer/LED/haptic (1% duty)", 0.70)]),
    "Smart mask": (200, [("MCU", 0.20), ("BLE peripheral", BLE_PERIPH),
                         ("In-mask humidity/temperature/pressure 25 Hz", 0.10),
                         ("Differential pressure across filter, 1 Hz", 0.10), ("Wear sensor", 0.02)]),
    "Smart vest (hub)": (3000, [("MCU fusion (20% duty)", 1.00), ("BLE central, 8 links", 5.00),
                                ("LoRa Class A uplinks", 0.10), ("ECG front end", 0.17),
                                ("Skin temperature + EDA", 0.12), ("6-axis IMU 100 Hz", 0.55),
                                ("Electrochemical CO/H2S/O2 + AFE", 0.10),
                                ("PM sensor, 10% duty", 6.00), ("UWB tag, 1 Hz ranging", 0.30),
                                ("Haptic motor (1% duty)", 0.70)]),
    "Safety harness": (300, [("MCU", 0.15), ("BLE peripheral", BLE_PERIPH),
                             ("Strain gauge + ADC, 10% duty", 0.15), ("Barometer 10 Hz", 0.05),
                             ("Hook / anchor status", 0.01)]),
    "Safety boot (each)": (500, [("MCU", 0.20), ("BLE peripheral", BLE_PERIPH),
                                 ("6-axis IMU 100 Hz", 0.55), ("8-cell pressure insole 50 Hz", 0.50)]),
    "Safety glasses": (100, [("MCU", 0.15), ("BLE peripheral", BLE_PERIPH),
                             ("IR wear sensor", 0.05), ("Ambient light", 0.01)]),
    "Glove (each)": (150, [("MCU", 0.20), ("BLE peripheral", BLE_PERIPH),
                           ("Accelerometer 1.6 kHz (HAV)", 0.20), ("FSR grip", 0.10),
                           ("Contact temperature", 0.05)]),
}
USABLE = 0.8
OVERHEAD = 1.15
emit("| Device | Battery (mAh) | Average current (mA) | Expected life (h) | Shifts of 12 h |")
emit("|---|---|---|---|---|")
life = {}
for name, (cap_mah, parts) in devices.items():
    i = sum(v for _, v in parts) * OVERHEAD
    h = cap_mah * USABLE / i
    life[name] = h
    emit(f"| {name} | {cap_mah} | {i:.2f} | {h:.0f} | {h/12:.1f} |")
emit()
emit("### T-E1. Component-level average currents before the 15% overhead (supplementary)")
emit("| Device | Component | Average current (mA) |")
emit("|---|---|---|")
for name, (cap_mah, parts) in devices.items():
    for comp, v in parts:
        emit(f"| {name} | {comp} | {v:.2f} |")
emit("Assumptions: 80% usable capacity, 15% regulator/leakage overhead. "
     "Vest with LoRa Class C (continuous receive, about 4.6 mA) instead of Class A: "
     f"{3000*USABLE/((sum(v for _, v in devices['Smart vest (hub)'][1])+4.6)*OVERHEAD):.0f} h.")
emit()
emit("Sensitivity: doubling every current still leaves the shortest-lived device at "
     f"{min(life.values())/2:.0f} h, i.e. more than one 12-hour shift.")

with open(os.path.join(HERE, "sonuclar.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(out) + "\n")

# ---------------------------------------------------------------- figures
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 10})
fig, ax = plt.subplots(1, 2, figsize=(9, 3.4))
sfs = list(range(7, 13))
for k, (n, ls) in enumerate(((2.5, "-"), (3.0, "--"), (3.5, ":"))):
    ax[0].plot(sfs, [rng[s][k] / 1000 for s in sfs], ls, marker="o", color="k", label=f"n = {n}")
ax[0].set_xlabel("Spreading factor")
ax[0].set_ylabel("Range with 10 dB margin (km)")
ax[0].set_title("(a) Link-budget range")
ax[0].legend(frameon=False)
ax[0].grid(alpha=0.3)
ax[1].bar([f"SF{s}" for s in sfs], [cap[s] for s in sfs], color="0.55", edgecolor="k")
ax[1].set_yscale("log")
ax[1].set_ylabel("Workers per gateway (P$_s$ $\\geq$ 0.9)")
ax[1].set_title("(b) Gateway capacity, status every 60 s")
ax[1].grid(alpha=0.3, axis="y")
plt.tight_layout()
plt.savefig(os.path.join(FIG, "fig_lorawan_range_capacity.png"), dpi=300)
print("figures written")
