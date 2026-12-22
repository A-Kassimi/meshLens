# Failure analysis of the 38 upper-jaw scans with round-trip agreement < 90 %

Inputs: `output_all_parts/batch_report.csv` (full 1,800-scan run) and the raw
3DTeethSeg'22 scans in `all_parts_data_from_web/`.

1. `failure_features.py OUT.csv [workers]` - raw-mesh features of the 38 failing
   scans and 76 random successful upper-jaw controls (random_state=0).
   Output: `results/failure_features.csv`.
2. `collapse_check.py results/failure_features.csv OUT.csv` - Stages 1-4 with the
   released code, then mean/p99 distance from each vertex of C to the nearest vertex
   of the simplified mesh, and largest/median face area.
   Output: `results/collapse_check.csv`.
3. `remedy_probe.py part:sample ...` - default decimation vs aggression=3 vs
   two-pass decimation on given scans (exploratory; run on 014996KX_upper,
   018VF1PV_upper and 01533UH2_upper).

Needs the released MeshLens code (`dental_prep`) on the path set at the top of the
scripts, and Trimesh with the fast-simplification backend.
4. `triangulation_quality.py results/failure_features.csv results/triangulation_quality.csv` -
   triangulation quality of the ORIGINAL meshes (same 38 failing / 76 control scans):
   face-area spread, share of the surface in triangles > 20x the median, share of sliver
   triangles (longest/shortest edge > 10), face density on teeth and gingiva, surface area.
   Result: sliver share 1.17 % vs 0.26 % (median; Mann-Whitney p = 3e-17; ROC AUC 0.99;
   > 0.75 % flags 34/38 failing and 3/76 controls); surface 10,987 vs 9,581 mm^2 (p = 4e-5);
   all scans strongly non-uniform (teeth ~5x denser than gingiva; > 60 % of the surface in
   triangles > 20x the median). Sliver share vs decimation deviation: Spearman rho = 0.52.
