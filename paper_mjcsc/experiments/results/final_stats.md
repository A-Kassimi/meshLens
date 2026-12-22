# Final dataset: 1800 scans (1741 automatic, 59 corrected in Blender)

## Table 2 (sizes; raw = original scans)
- orig_v: mean 115,966 ± 33,023; min 13,034; max 259,938
- orig_f: mean 230,916 ± 66,164; min 25,940; max 519,453
- final_verts: mean 6,078 ± 87; min 5,881; max 8,524
- final_faces: mean 11,993 ± 139; min 11,734; max 17,023
- size reduction (mean raw faces / mean output faces): 19.3x
- outputs > 12,500 faces: 2; within ±250 of 12,000: 1795

## Table 2 (outcome by preparation route)
- processed: automatic 1741, manual 59, all 1800 (100.0%)
- suitable (labels, size, all checks): automatic 1619, manual 56, all 1675 (93.1%)
- labels and size preserved, topological check failed: automatic 118, manual 3, all 121 (6.7%)
- flagged (round-trip < 90 % or > 12,500 faces): automatic 4, manual 0, all 4 (0.2%)
- flagged scans that pass the quality gate: 4

## Quality gate
- pass: 1679 (93.3%); upper 94.9%, lower 91.7%
- partition-jaw min 86.0% ((np.int64(1), 'lower')), max 97.3%

## Table 3 (label agreement, reference C)
- roundtrip_acc: upper 96.18 ± 1.26, lower 96.06 ± 0.50, all 96.12 ± 0.96; median all 96.19, upper 96.32, lower 96.07
- boundary_acc: upper 89.79 ± 3.51, lower 90.32 ± 1.48, all 90.05 ± 2.71; median all 90.18, upper 90.02, lower 90.33
- interior_acc: upper 100.00 ± 0.00, lower 100.00 ± 0.00, all 100.00 ± 0.00; median all 100.00, upper 100.00, lower 100.00

## Table 4 percentiles (boundary / round-trip)
- P1: 86.03 / 93.63
- P5: 87.42 / 95.27
- P25: 89.11 / 95.91
- P50: 90.18 / 96.19
- P75: 91.16 / 96.49
- P95: 92.66 / 96.92
- P99: 93.82 / 97.30
- Pearson r(rt, boundary) = 0.44; Spearman rho = 0.01
- partition median range roundtrip_acc: upper 0.13 pp, lower 0.08 pp
- partition median range boundary_acc: upper 0.44 pp, lower 0.33 pp
- rt < 90 %: 4 ({'upper': 4}); samples: ['LGADV15G_upper', 'VEAVRKX3_upper', '01F737KT_upper', '0EAKT1CU_upper']; their rt: [89.32, 73.29, 76.57, 88.76]
- boundary exactly 0/50/100: 2

## Processing time (1,741 automatic scans; the 59 corrected scans are timed separately)
- mean 13.45 ± 7.78 s, median 12.0 s, total 6.51 h; upper median 14.7 s, lower 10.3 s
- main group n=1685 (96.8%): 0.067 s per 1,000 faces, R2=0.89; slow group n=56 (3.2%)
- 10,000 scans at mean time: 37.4 h
- corrected scans, sequential timing (n=9): 22.85 ± 6.95 s (includes ICP alignment)

## The 59 scans edited in Blender: automatic run vs after correction (reference C)
- Round-trip (%): automatic 83.52 ± 11.00 (median 85.17, min 64.47) -> Blender 96.35 ± 0.33 (median 96.40, min 95.54)
- Boundary (%): automatic 85.25 ± 21.72 (median 89.47, min 0.00) -> Blender 89.54 ± 1.60 (median 89.64, min 85.32)
- Output faces: automatic 13879.46 ± 3741.48 (median 12000.00, min 11719.00) -> Blender 11990.03 ± 24.07 (median 11999.00, min 11892.00)
- Time (s): automatic 20.53 ± 9.41 (median 18.52, min 4.26) -> Blender 42.47 ± 20.92 (median 38.34, min 15.73)
- rt < 90: automatic 34 -> Blender 0; faces > 12,500: 21 -> 0; quality pass: 56 -> 56; boundary in {0,50,100}: 27 -> 0
- paired rt gain: mean 12.82 pp, median 11.62; Wilcoxon p = 7.3e-11
- for reference, the 1,741 automatic scans: rt 96.11 ± 0.97 (median 96.18), boundary 90.07 ± 2.73, quality pass 93.2%, rt<90: 4, faces>12,500: 2

## Agreement with the original labels (raw reference), automatic vs Blender-corrected
- rt_raw: all 96.14 ± 0.98 (median 96.22) | automatic 96.13 ± 0.97 | Blender 96.38 ± 1.39 (median 96.64)
- rt_raw_teeth: all 96.20 ± 1.31 (median 96.34) | automatic 96.20 ± 1.33 | Blender 96.25 ± 0.42 (median 96.22)
- rt_raw_boundary: all 59.48 ± 3.19 (median 59.00) | automatic 59.51 ± 3.21 | Blender 58.44 ± 2.54 (median 57.94)
- miou_raw: all 91.67 ± 2.11 (median 91.94) | automatic 91.67 ± 2.12 | Blender 91.73 ± 1.97 (median 92.03)
- fwd_agree: all 99.22 ± 0.18 (median 99.22) | automatic 99.22 ± 0.18 | Blender 99.25 ± 0.15 (median 99.26)
- dist_mean: all 0.15 ± 0.16 (median 0.12) | automatic 0.13 ± 0.09 | Blender 0.75 ± 0.41 (median 0.66)
- removed_share: all 1.04 ± 2.49 (median 0.59) | automatic 0.76 ± 1.28 | Blender 9.29 ± 8.52 (median 6.80)
- removed_teeth_share: all 0.04 ± 1.01 (median 0.00) | automatic 0.04 ± 1.03 | Blender 0.04 ± 0.30 (median 0.00)
- teeth classes lost: 2 in 1 scans; rt_raw < 90: 5

## The 59 scans: centroid alignment (first version) vs ICP alignment, against the original scans
- rt_raw: centroid 94.46 ± 2.37 -> ICP 96.38 ± 1.39
- rt_raw_teeth: centroid 93.12 ± 2.73 -> ICP 96.25 ± 0.42
- rt_raw_boundary: centroid 55.27 ± 1.62 -> ICP 58.44 ± 2.54
- miou_raw: centroid 86.42 ± 5.56 -> ICP 91.73 ± 1.97
- fwd_agree: centroid 98.95 ± 0.41 -> ICP 99.25 ± 0.15
- dist_mean: centroid 1.18 ± 0.56 -> ICP 0.75 ± 0.41
- removed_share: centroid 24.31 ± 19.99 -> ICP 9.29 ± 8.52
- removed_teeth_share: centroid 23.31 ± 19.62 -> ICP 0.04 ± 0.30

## Boundary errors in millimetres (raw vertices whose transferred label differs from the ground truth)
- wrong_share: mean 3.859, median 3.780, P5 3.022, P95 4.796
- wrong_d_median: mean 0.015, median 0.000, P5 0.000, P95 0.084
- wrong_d_p95: mean 0.382, median 0.306, P5 0.223, P95 0.409
- wrong_d_max: mean 1.287, median 0.791, P5 0.544, P95 2.457
- wrong_within_05: mean 98.768, median 99.434, P5 97.432, P95 99.939
- wrong_within_10: mean 99.669, median 100.000, P5 99.768, P95 100.000
- wrong_within_20: mean 99.754, median 100.000, P5 99.973, P95 100.000
- bnd_assd: mean 0.125, median 0.118, P5 0.080, P95 0.171
- bnd_hd95: mean 0.421, median 0.402, P5 0.321, P95 0.516
- edge_raw_median: mean 0.186, median 0.171, P5 0.159, P95 0.215
- edge_out_median: mean 0.809, median 0.812, P5 0.648, P95 0.972
- without the 4 flagged scans (n=1796): wrong_within_10 mean 99.74, median 100.00; wrong_d_p95 median 0.306; bnd_assd mean 0.123; bnd_hd95 mean 0.416; teeth_lost 0
