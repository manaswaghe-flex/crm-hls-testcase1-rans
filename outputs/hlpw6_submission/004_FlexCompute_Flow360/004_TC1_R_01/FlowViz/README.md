# FlowViz

These are supplementary FlowViz skin-friction / CfVec surface visualization figures.

The numeric HLPW6 submission files remain in the parent directory.

This directory includes the finest available grid from each of the four grid families, for AoA 10, 15, 20, 25, 30, and 35 deg. Top view only is included.

Family mapping:

- `01/`: Family 1 = `R.1.TC1.01` HeldenMesh fixed, grid `3f`
- `02/`: Family 2 = `R.2.TC1.02` HeldenMesh adaptive, grid `4f`
- `03/`: Family 3 = `R.1.TC1.03` Pointwise F1, grid `F1_D`
- `04/`: Family 4 = `R.1.TC1.04` Pointwise F2, grid `F2_D` / nominal submitted grid

Figure filenames encode family, grid type, AoA, quantity, and view:

```text
family1_helden_fixed_aoa10_cfvec_top.png
family2_helden_adaptive_aoa10_cfvec_top.png
family3_pointwise_f1_aoa10_cfvec_top.png
family4_pointwise_f2_aoa10_cfvec_top.png
```

Current relative paths, original generated-cache source paths, and checksums are
listed in `flowviz_manifest.csv`. The original source cache is intentionally not
tracked; the 24 checked images in this directory are the durable copies.

No raw Flow360 files, VTU/PVTU files, tarballs, convergence plots, residual plots, force plots, CL/CD plots, or mesh images are included.
