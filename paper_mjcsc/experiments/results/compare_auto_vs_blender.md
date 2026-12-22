# Corrected in Blender (n=59) vs automatic (n=1741)

| Measure | Blender | Automatic | Difference | Mann-Whitney p |
|---|---|---|---|---|
| Round-trip (ref. C, %) | 96.35 ± 0.33 | 96.11 ± 0.97 | +0.24 | 2.4e-03 |
| Boundary agreement (ref. C, %) | 89.54 ± 1.60 | 90.07 ± 2.73 | -0.53 | 3.4e-03 |
| Output faces | 11990.03 ± 24.07 | 11993.26 ± 140.94 | -3.22 | 1.3e-01 |
| Processing time (s) | 42.47 ± 20.92 | 13.45 ± 7.78 | +29.02 | 1.7e-35 |
| Round-trip vs original (%) | 96.38 ± 1.39 | 96.13 ± 0.97 | +0.25 | 5.0e-11 |
| Round-trip vs original, teeth (%) | 96.25 ± 0.42 | 96.20 ± 1.33 | +0.05 | 2.9e-01 |
| Round-trip vs original, GT boundary (%) | 58.44 ± 2.54 | 59.51 ± 3.21 | -1.08 | 1.1e-04 |
| mIoU vs original (%) | 91.73 ± 1.97 | 91.67 ± 2.12 | +0.06 | 2.6e-01 |
| Distance original -> output (mm) | 0.75 ± 0.41 | 0.13 ± 0.09 | +0.62 | 3.1e-37 |
| Original vertices > 1 mm (%) | 9.29 ± 8.52 | 0.76 ± 1.28 | +8.53 | 1.6e-37 |

Quality gate: Blender 56/59, automatic 1623/1741, Fisher p = 0.79
Jaws: Blender {'upper': 54, 'lower': 5}, automatic {'lower': 895, 'upper': 846}

Manual editing time (authors' estimate): 7-20 min per scan; automatic: 13.45 s per scan -> 31-89 times faster; 59 scans manually: 6.88-19.67 h; 1,741 automatic: 6.51 h; 1,800 manually: 210-600 h
