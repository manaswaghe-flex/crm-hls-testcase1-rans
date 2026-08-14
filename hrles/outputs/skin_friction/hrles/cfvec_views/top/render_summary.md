# HRLES/DDES CfVec Top-View Render Summary

Renderer: ParaView pvpython offscreen.

Color map/range: turbo-style preset if available; fixed `CfVec` scalar bar range `0.0..0.008`.

Camera/view: top XY view, white background, horizontal bottom scalar bar, matching the RANS FlowViz style.

Note: the provided HRLES surface files expose `Cf`, `Cp`, `yPlus`, and `wall_shear_stress_magnitude`; no `CfVec` vector array was found in the selected files. The renders therefore use scalar `Cf` as a documented CfVec-style magnitude fallback while preserving the requested filenames and scalar-bar label.

| AoA | Status | Field used | Output | Source selection |
| --- | --- | --- | --- | --- |
| 10 | written | Cf_fallback | outputs/skin_friction/hrles/cfvec_views/top/tc1_hrles_aoa10_all_body_CfVec_top.png | selected base surface_3/4/5/6 pvtu files; surface_3.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude; surface_4.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude; surface_5.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude; surface_6.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude |
| 15 | written | Cf_fallback | outputs/skin_friction/hrles/cfvec_views/top/tc1_hrles_aoa15_all_body_CfVec_top.png | selected base surface_3/4/5/6 pvtu files; surface_3.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude; surface_4.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude; surface_5.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude; surface_6.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude |
| 20 | written | Cf_fallback | outputs/skin_friction/hrles/cfvec_views/top/tc1_hrles_aoa20_all_body_CfVec_top.png | selected base surface_3/4/5/6 pvtu files; surface_3.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude; surface_4.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude; surface_5.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude; surface_6.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude |
| 25 | written | Cf_fallback | outputs/skin_friction/hrles/cfvec_views/top/tc1_hrles_aoa25_all_body_CfVec_top.png | selected base surface_3/4/5/6 pvtu files; surface_3.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude; surface_4.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude; surface_5.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude; surface_6.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude |
| 30 | written | Cf_fallback | outputs/skin_friction/hrles/cfvec_views/top/tc1_hrles_aoa30_all_body_CfVec_top.png | selected latest complete time snapshot: 7000; surface_3_time_7000.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude; surface_4_time_7000.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude; surface_5_time_7000.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude; surface_6_time_7000.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude |
| 35 | written | Cf_fallback | outputs/skin_friction/hrles/cfvec_views/top/tc1_hrles_aoa35_all_body_CfVec_top.png | selected base surface_3/4/5/6 pvtu files; surface_3.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude; surface_4.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude; surface_5.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude; surface_6.pvtu: WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude |

## Source Files

### AoA 10

- Output: `outputs/skin_friction/hrles/cfvec_views/top/tc1_hrles_aoa10_all_body_CfVec_top.png`
- Sources: `skin friction/10 aoa hybrid/surface_3.pvtu; skin friction/10 aoa hybrid/surface_4.pvtu; skin friction/10 aoa hybrid/surface_5.pvtu; skin friction/10 aoa hybrid/surface_6.pvtu`
- Arrays: `surface_3.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude | surface_4.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude | surface_5.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude | surface_6.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude`

### AoA 15

- Output: `outputs/skin_friction/hrles/cfvec_views/top/tc1_hrles_aoa15_all_body_CfVec_top.png`
- Sources: `skin friction/15 aoa hybrid/surface_3.pvtu; skin friction/15 aoa hybrid/surface_4.pvtu; skin friction/15 aoa hybrid/surface_5.pvtu; skin friction/15 aoa hybrid/surface_6.pvtu`
- Arrays: `surface_3.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude | surface_4.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude | surface_5.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude | surface_6.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude`

### AoA 20

- Output: `outputs/skin_friction/hrles/cfvec_views/top/tc1_hrles_aoa20_all_body_CfVec_top.png`
- Sources: `skin friction/20 aoa hybrid/surface_3.pvtu; skin friction/20 aoa hybrid/surface_4.pvtu; skin friction/20 aoa hybrid/surface_5.pvtu; skin friction/20 aoa hybrid/surface_6.pvtu`
- Arrays: `surface_3.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude | surface_4.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude | surface_5.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude | surface_6.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude`

### AoA 25

- Output: `outputs/skin_friction/hrles/cfvec_views/top/tc1_hrles_aoa25_all_body_CfVec_top.png`
- Sources: `skin friction/25 aoa hybrid/surface_3.pvtu; skin friction/25 aoa hybrid/surface_4.pvtu; skin friction/25 aoa hybrid/surface_5.pvtu; skin friction/25 aoa hybrid/surface_6.pvtu`
- Arrays: `surface_3.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude | surface_4.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude | surface_5.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude | surface_6.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude`

### AoA 30

- Output: `outputs/skin_friction/hrles/cfvec_views/top/tc1_hrles_aoa30_all_body_CfVec_top.png`
- Sources: `skin friction/30 aoa hybrid/surface_3_time_7000.pvtu; skin friction/30 aoa hybrid/surface_4_time_7000.pvtu; skin friction/30 aoa hybrid/surface_5_time_7000.pvtu; skin friction/30 aoa hybrid/surface_6_time_7000.pvtu`
- Arrays: `surface_3_time_7000.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude | surface_4_time_7000.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude | surface_5_time_7000.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude | surface_6_time_7000.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude`

### AoA 35

- Output: `outputs/skin_friction/hrles/cfvec_views/top/tc1_hrles_aoa35_all_body_CfVec_top.png`
- Sources: `skin friction/35 aoa hybrid/surface_3.pvtu; skin friction/35 aoa hybrid/surface_4.pvtu; skin friction/35 aoa hybrid/surface_5.pvtu; skin friction/35 aoa hybrid/surface_6.pvtu`
- Arrays: `surface_3.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude | surface_4.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude | surface_5.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude | surface_6.pvtu: Cf,Cp,yPlus,wall_shear_stress_magnitude`
