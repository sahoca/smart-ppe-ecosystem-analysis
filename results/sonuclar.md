## T-A. LoRaWAN time-on-air and duty-cycle limits (EU863-870, 125 kHz, CR 4/5)
| SF | ToA status 24 B (ms) | ToA alert 12 B (ms) | Min. interval at 1% (s) | Sensitivity (dBm) |
|---|---|---|---|---|
| SF7 | 82.2 | 61.7 | 8.2 | -124.5 |
| SF8 | 143.9 | 113.2 | 14.4 | -127.0 |
| SF9 | 267.3 | 205.8 | 26.7 | -129.5 |
| SF10 | 493.6 | 411.6 | 49.4 | -132.0 |
| SF11 | 1069.1 | 823.3 | 106.9 | -134.5 |
| SF12 | 1974.3 | 1482.8 | 197.4 | -137.0 |

## T-B. Workers per gateway (pure ALOHA, 3 channels, success >= 90%, single SF)
| SF | Status every 60 s + alerts | Status every 30 s + alerts | Device duty cycle used (60 s) |
|---|---|---|---|
| SF7 | 107 | 56 | 0.15% |
| SF8 | 61 | 32 | 0.26% |
| SF9 | 33 | 17 | 0.48% |
| SF10 | 18 | 9 | 0.89% |
| SF11 | 8 | 4 | 1.92% |
| SF12 | 4 | 2 | 3.54% |

## T-C. Link budget and range (log-distance model, PL(1 m) = 31.2 dB, margin 10 dB)
| SF | MAPL (dB) | n = 2.5 open site (m) | n = 3.0 typical site (m) | n = 3.5 dense steel/indoor (m) |
|---|---|---|---|---|
| SF7 | 124.5 | 5404 | 1290 | 464 |
| SF8 | 127.0 | 6804 | 1563 | 547 |
| SF9 | 129.5 | 8565 | 1894 | 644 |
| SF10 | 132.0 | 10783 | 2294 | 760 |
| SF11 | 134.5 | 13575 | 2779 | 895 |
| SF12 | 137.0 | 17090 | 3367 | 1055 |

## T-D. End-to-end latency budget for a critical alert
Path 1 (sensor to worker's own haptic/acoustic alarm), all on the body-area network:
| Stage | Estimated worst case (ms) |
|---|---|
| Sampling at 100 Hz (worst-case wait for next sample) | 10 |
| On-device decision after the analysis window closes (int8 model, Cortex-M4F, assumed) | 15 |
| BLE event packet to vest hub (connection interval 15 ms, worst case + 1 retry) | 30 |
| Hub fusion rule / score update | 2 |
| Hub drives the vest haptic motor (local GPIO) | 1 |
| **Total estimated post-window budget** | **58** |
Notes: when the detecting device drives its own actuator, the BLE stages drop out and the path is about 25 ms. A secondary warning on the helmet buzzer is delivered at the helmet's next listening event: with a 15 ms interval and peripheral latency 29 this adds up to 450 ms (or 15 ms if the helmet runs with peripheral latency 0). From the onset of a fall, the 2 s analysis window, its 1 s step and the two-window confirmation rule of the dataset evaluation add about 2-3 s before the decision.

Path 2 (sensor to supervisor's mobile application) over LoRaWAN:
Single successful unconfirmed uplink at SF7: about 869 ms (body path 57 + ToA 62 + backhaul 100 + network/application server 150 + push 500, assumed).
Confirmed alert at SF7: off-time after a 12-byte alert at 1% = 6.1 s, so retries are spaced 6.1 s apart (ACK timeout 3 s would violate the duty cycle). ACK downlinks are assumed to be received.
| Channel load G per channel | P(success, 1 attempt) | P(delivered within 3 attempts) | Mean added delay of delivered alerts (s) |
|---|---|---|---|
| 0.01 | 0.980 | 1.0000 | 0.12 |
| 0.05 | 0.905 | 0.9991 | 0.63 |
| 0.10 | 0.819 | 0.9940 | 1.24 |
| 0.20 | 0.670 | 0.9642 | 2.32 |
Status messages use 868.1/868.3/868.5 MHz (868.0-868.6 MHz sub-band, 1%); alerts use 867.1-867.9 MHz (865-868 MHz sub-band, 1%), each with its own duty-cycle budget (ETSI EN 300 220).

## T-E. Energy budget and expected battery life (average currents, representative component classes)
| Device | Battery (mAh) | Average current (mA) | Expected life (h) | Shifts of 12 h |
|---|---|---|---|---|
| Smart helmet | 500 | 3.71 | 108 | 9.0 |
| Smart mask | 200 | 0.66 | 244 | 20.3 |
| Smart vest (hub) | 3000 | 16.15 | 149 | 12.4 |
| Safety harness | 300 | 0.59 | 409 | 34.1 |
| Safety boot (each) | 500 | 1.61 | 248 | 20.7 |
| Safety glasses | 100 | 0.41 | 193 | 16.1 |
| Glove (each) | 150 | 0.81 | 149 | 12.4 |

### T-E1. Component-level average currents before the 15% overhead (supplementary)
| Device | Component | Average current (mA) |
|---|---|---|
| Smart helmet | MCU (inference 5% duty) | 0.30 |
| Smart helmet | BLE peripheral | 0.15 |
| Smart helmet | 6-axis IMU 100 Hz | 0.55 |
| Smart helmet | ToF proximity 4 Hz | 1.50 |
| Smart helmet | Wear + chin-strap switch | 0.03 |
| Smart helmet | Buzzer/LED/haptic (1% duty) | 0.70 |
| Smart mask | MCU | 0.20 |
| Smart mask | BLE peripheral | 0.15 |
| Smart mask | In-mask humidity/temperature/pressure 25 Hz | 0.10 |
| Smart mask | Differential pressure across filter, 1 Hz | 0.10 |
| Smart mask | Wear sensor | 0.02 |
| Smart vest (hub) | MCU fusion (20% duty) | 1.00 |
| Smart vest (hub) | BLE central, 8 links | 5.00 |
| Smart vest (hub) | LoRa Class A uplinks | 0.10 |
| Smart vest (hub) | ECG front end | 0.17 |
| Smart vest (hub) | Skin temperature + EDA | 0.12 |
| Smart vest (hub) | 6-axis IMU 100 Hz | 0.55 |
| Smart vest (hub) | Electrochemical CO/H2S/O2 + AFE | 0.10 |
| Smart vest (hub) | PM sensor, 10% duty | 6.00 |
| Smart vest (hub) | UWB tag, 1 Hz ranging | 0.30 |
| Smart vest (hub) | Haptic motor (1% duty) | 0.70 |
| Safety harness | MCU | 0.15 |
| Safety harness | BLE peripheral | 0.15 |
| Safety harness | Strain gauge + ADC, 10% duty | 0.15 |
| Safety harness | Barometer 10 Hz | 0.05 |
| Safety harness | Hook / anchor status | 0.01 |
| Safety boot (each) | MCU | 0.20 |
| Safety boot (each) | BLE peripheral | 0.15 |
| Safety boot (each) | 6-axis IMU 100 Hz | 0.55 |
| Safety boot (each) | 8-cell pressure insole 50 Hz | 0.50 |
| Safety glasses | MCU | 0.15 |
| Safety glasses | BLE peripheral | 0.15 |
| Safety glasses | IR wear sensor | 0.05 |
| Safety glasses | Ambient light | 0.01 |
| Glove (each) | MCU | 0.20 |
| Glove (each) | BLE peripheral | 0.15 |
| Glove (each) | Accelerometer 1.6 kHz (HAV) | 0.20 |
| Glove (each) | FSR grip | 0.10 |
| Glove (each) | Contact temperature | 0.05 |
Assumptions: 80% usable capacity, 15% regulator/leakage overhead. Vest with LoRa Class C (continuous receive, about 4.6 mA) instead of Class A: 112 h.

Sensitivity: doubling every current still leaves the shortest-lived device at 54 h, i.e. more than one 12-hour shift.
