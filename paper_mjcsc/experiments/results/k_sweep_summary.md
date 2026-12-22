# K sweep: 300 scans (0 errors)

Jaws: {'lower': 150, 'upper': 150}

| Variant | Round-trip (%) | Boundary round-trip (%) | mIoU (%) | Published boundary measure (%) |
|---|---|---|---|---|
| 1-NN | 95.40 ± 3.93 | 58.70 ± 4.52 | 90.28 ± 7.68 | 100.00 ± 0.00 |
| KNN-unweighted-3 | 95.44 ± 3.93 | 59.06 ± 4.56 | 90.36 ± 7.69 | 83.72 ± 6.00 |
| KNN-unweighted-5 | 95.45 ± 3.90 | 59.09 ± 4.39 | 90.37 ± 7.66 | 82.21 ± 5.97 |
| KNN-unweighted-7 | 95.43 ± 3.92 | 59.01 ± 4.21 | 90.32 ± 7.69 | 81.14 ± 7.57 |
| KNN-unweighted-9 | 95.41 ± 3.92 | 58.92 ± 4.05 | 90.28 ± 7.69 | 79.72 ± 8.70 |
| KNN-weighted-3 | 95.46 ± 3.93 | 59.03 ± 4.61 | 90.40 ± 7.69 | 88.88 ± 6.09 |
| KNN-weighted-5 | 95.48 ± 3.91 | 59.10 ± 4.57 | 90.43 ± 7.68 | 89.46 ± 5.72 |
| KNN-weighted-7 | 95.48 ± 3.91 | 59.12 ± 4.54 | 90.43 ± 7.69 | 89.32 ± 8.04 |
| KNN-weighted-9 | 95.49 ± 3.91 | 59.13 ± 4.50 | 90.44 ± 7.68 | 88.95 ± 9.27 |

## Paired difference against 1-NN (percentage points, 95 % CI, Wilcoxon p, % of scans better)

| Variant | Round-trip | Boundary round-trip | mIoU |
|---|---|---|---|
| KNN-unweighted-3 | +0.043 [+0.038, +0.049], p=1.3e-38, 86% | +0.368 [+0.339, +0.397], p=1.0e-45, 91% | +0.078 [+0.066, +0.091], p=2.8e-30, 81% |
| KNN-unweighted-5 | +0.053 [+0.042, +0.064], p=1.3e-32, 87% | +0.395 [+0.347, +0.443], p=1.1e-36, 91% | +0.085 [+0.067, +0.102], p=5.3e-28, 80% |
| KNN-unweighted-7 | +0.034 [+0.016, +0.052], p=8.0e-28, 86% | +0.318 [+0.235, +0.401], p=1.5e-34, 91% | +0.036 [+0.005, +0.068], p=8.6e-19, 75% |
| KNN-unweighted-9 | +0.015 [-0.011, +0.041], p=1.4e-23, 80% | +0.224 [+0.112, +0.336], p=2.4e-31, 88% | -0.007 [-0.053, +0.039], p=3.1e-12, 70% |
| KNN-weighted-3 | +0.059 [+0.053, +0.065], p=3.8e-47, 94% | +0.333 [+0.309, +0.357], p=1.5e-47, 94% | +0.116 [+0.103, +0.128], p=2.5e-45, 93% |
| KNN-weighted-5 | +0.079 [+0.071, +0.088], p=1.3e-48, 96% | +0.402 [+0.378, +0.426], p=1.4e-49, 96% | +0.144 [+0.133, +0.155], p=6.9e-48, 95% |
| KNN-weighted-7 | +0.083 [+0.074, +0.092], p=5.0e-48, 97% | +0.423 [+0.397, +0.448], p=1.2e-47, 95% | +0.149 [+0.135, +0.162], p=1.6e-47, 97% |
| KNN-weighted-9 | +0.088 [+0.078, +0.099], p=8.3e-47, 97% | +0.432 [+0.401, +0.463], p=5.7e-45, 95% | +0.156 [+0.141, +0.170], p=4.2e-47, 96% |

## Pipeline default (weighted, K = 7) against neighbours

| a              | b                | measure     |    diff |      p |
|:---------------|:-----------------|:------------|--------:|-------:|
| KNN-weighted-7 | KNN-unweighted-7 | rt          |  0.0491 | 0.0000 |
| KNN-weighted-7 | KNN-unweighted-7 | rt_boundary |  0.1048 | 0.6168 |
| KNN-weighted-7 | KNN-unweighted-7 | miou        |  0.1123 | 0.0000 |
| KNN-weighted-7 | KNN-weighted-5   | rt          |  0.0040 | 0.0002 |
| KNN-weighted-7 | KNN-weighted-5   | rt_boundary |  0.0207 | 0.0006 |
| KNN-weighted-7 | KNN-weighted-5   | miou        |  0.0047 | 0.0706 |
| KNN-weighted-7 | KNN-weighted-9   | rt          | -0.0050 | 0.0000 |
| KNN-weighted-7 | KNN-weighted-9   | rt_boundary | -0.0095 | 0.0176 |
| KNN-weighted-7 | KNN-weighted-9   | miou        | -0.0069 | 0.0010 |
