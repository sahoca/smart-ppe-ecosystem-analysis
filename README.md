# Smart PPE Ecosystem: analysis scripts

Analysis code for the manuscript "An IoT-Based Smart Personal Protective Equipment Ecosystem for Proactive Occupational Safety: System Architecture and Quantitative Evaluation" (El-Cezerî Journal of Science and Engineering, manuscript 2049915, revision R1).

## Contents

| File | Purpose | Paper section |
|---|---|---|
| `scripts/ag_enerji_gecikme_analizi.py` | LoRaWAN time-on-air, duty cycle, pure-ALOHA capacity, link budget, latency and energy budgets; writes `sonuclar.md` | 4.1-4.4, Tables 3-6 |
| `scripts/dusme_upfall_deneyi.py` | Fall detection on UP-Fall: single devices, early and late fusion, missing devices, calibration, event-level evaluation (lenient and strict) | 4.5, Table 7 |
| `scripts/stres_wesad_deneyi.py` | Stress detection on WESAD chest signals resampled to the vest rates, leave-one-subject-out, calibration, normalisation sensitivity | 4.5, Table 8 |
| `scripts/sekiller_ciz.py` | Figures 1-4 | 3, 4 |
| `scripts/istatistik_testleri.py` | Subject-level bootstrap confidence intervals, Wilcoxon and McNemar tests with Holm correction, Wilson and Poisson intervals, threshold and tolerance sensitivity, isotonic and Platt calibration with slope and intercept, reliability diagrams, pilot precision | 4.5, 5, 6.1 |
| `scripts/kucuk_orman_deneyi.py` | Reduced random forests (number and depth of trees limited) on the same folds: late-fusion F1 and estimated model size per device | 3.4, 6.4 |
| `results/` | Outputs of the runs reported in the paper | |

## Data

The datasets are not included. Obtain them from their authors:

- UP-Fall Detection Dataset (Martínez-Villaseñor et al., 2019): `CompleteDataSet.csv`
- WESAD (Schmidt et al., 2018): the `WESAD/S*/S*.pkl` files

## Running

Python 3.13 with the packages in `requirements.txt`.

```bash
python scripts/ag_enerji_gecikme_analizi.py
python scripts/dusme_upfall_deneyi.py /path/to/CompleteDataSet.csv
python scripts/stres_wesad_deneyi.py /path/to/WESAD
python scripts/istatistik_testleri.py
python scripts/kucuk_orman_deneyi.py /path/to/CompleteDataSet.csv
python scripts/sekiller_ciz.py
```

Random seeds are fixed (42), so the reported numbers are reproduced exactly.

## Authors

Sahabettin Akça, Yakup Budak
