# Hybrid Submission Status

`004_FlexCompute_Flow360/004_TC1_H_01/FM.dat` is retained for provenance only.
It is **not a final submission lock**.

The file was generated from shorter histories than the longest completed
histories represented by `hrles/results/unsteady_total_forces_all_aoa.csv`.
Recomputing into `/tmp` during handoff validation produced the following
last-3-CT values without modifying the retained FM file:

| AoA | Retained FM CL | Longest-completed CL | Retained FM CD | Longest-completed CD | Retained FM CMy | Longest-completed CMy |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 1.20305026 | 1.21038821 | 0.14767639 | 0.14613320 | -0.10678156 | -0.10587305 |
| 15 | 1.50218307 | 1.51532449 | 0.20676296 | 0.20492220 | -0.07221356 | -0.07330190 |
| 20 | 1.80916648 | 1.83088001 | 0.28321247 | 0.28248973 | -0.05723496 | -0.06156614 |
| 25 | 2.09699748 | 2.11727977 | 0.37312655 | 0.37019721 | -0.05429197 | -0.05632306 |
| 30 | 2.28263887 | 2.28964849 | 0.44642116 | 0.44204202 | -0.01946567 | -0.02104591 |
| 35 | 1.55880999 | 1.49912894 | 0.65311591 | 0.63177924 | 0.08626407 | 0.08259350 |

The production-extension and matched-time-step cases recorded in
`../../run_submission/` may supersede even the longest-completed values above.
Before submission:

1. query every configured extension;
2. pull and validate completed histories;
3. rebuild the stitched temporal-convergence analysis;
4. select a defensible transient cutoff and averaging window;
5. export into staging and review the diagnostic CSV;
6. replace this draft only after an explicit lock decision.
