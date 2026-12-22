# Outputs vs original (raw) scans: all 1800 scans

| Measure | Upper (n=900) | Lower (n=900) | All (n=1800) |
|---|---|---|---|
| Round-trip vs raw, all vertices (%) | 96.13 ± 1.30 (median 96.31) | 96.03 ± 0.81 (median 96.09) | 96.08 ± 1.08 (median 96.19) |
| Round-trip vs raw, tooth vertices (%) | 95.85 ± 1.86 (median 96.19) | 96.35 ± 0.97 (median 96.43) | 96.10 ± 1.51 (median 96.31) |
| Round-trip vs raw, gingiva vertices (%) | 96.32 ± 1.10 (median 96.46) | 95.34 ± 1.31 (median 95.46) | 95.83 ± 1.30 (median 95.98) |
| Round-trip vs raw, ground-truth boundary (%) | 58.00 ± 2.74 (median 57.87) | 60.75 ± 3.15 (median 60.41) | 59.37 ± 3.26 (median 58.94) |
| Mean IoU vs raw (%) | 91.23 ± 2.88 (median 91.78) | 91.77 ± 2.00 (median 91.99) | 91.50 ± 2.49 (median 91.88) |
| Output label = nearest raw label (%) | 99.27 ± 0.19 (median 99.27) | 99.15 ± 0.19 (median 99.16) | 99.21 ± 0.20 (median 99.21) |
| Mean distance raw -> output surface (mm) | 0.19 ± 0.27 (median 0.11) | 0.14 ± 0.18 (median 0.13) | 0.16 ± 0.23 (median 0.12) |
| P95 distance raw -> output surface (mm) | 0.55 ± 1.63 (median 0.10) | 0.14 ± 0.56 (median 0.09) | 0.34 ± 1.23 (median 0.10) |
| Raw vertices > 1 mm from output (%) | 2.02 ± 6.09 (median 0.49) | 1.05 ± 5.16 (median 0.70) | 1.53 ± 5.66 (median 0.59) |
| Raw tooth vertices > 1 mm (%) | 1.29 ± 6.52 (median 0.00) | 0.31 ± 4.27 (median 0.00) | 0.80 ± 5.53 (median 0.00) |
| Raw gingiva vertices > 1 mm (%) | 2.78 ± 6.08 (median 1.00) | 2.29 ± 5.86 (median 1.91) | 2.53 ± 5.98 (median 1.36) |

- scans with round-trip vs raw < 90 %: 8 (upper 4, lower 4)
- scans that lost >= 1 tooth class: 1 (classes lost: 2)
- scans with > 5 % of raw tooth vertices farther than 1 mm: 47
- round-trip vs raw percentiles P1/P5/P25/P50/P75/P95/P99: 93.38/94.87/95.89/96.19/96.50/96.95/97.35
