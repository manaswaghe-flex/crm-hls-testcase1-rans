# Flow360 HRLES/DDES CL vs AoA with CfVec Bubbles

Repository: `/home/manaswaghe/VScode/tc1-hrles-hybridrans`

Lift source table: `results/hrles_errorbar_stats_last3ct.csv`

## Lift Values Used

| AoA | CL mean | CL min | CL max | case | source CSV |
| ---: | ---: | ---: | ---: | --- | --- |
| 10 | 1.2030503 | 1.1978302 | 1.2078748 | `CRM-HLS HRLES DDES meters AoA 10 400TPC 3500steps dtPerturbed` | `results/total_forces_aoa_10_case-c86e7a6d-ef7f-4ab2-be63-80112449db5d.csv` |
| 15 | 1.5021831 | 1.4900685 | 1.5126254 | `CRM-HLS HRLES DDES meters AoA 15 400TPC 3500steps dtPerturbed` | `results/total_forces_aoa_15_case-98b75fdf-f507-4b53-9efb-f626845458cf.csv` |
| 20 | 1.8091665 | 1.7986589 | 1.8175535 | `CRM-HLS HRLES DDES meters AoA 20 400TPC 3500steps dtPerturbed` | `results/total_forces_aoa_20_case-fb985faf-696f-4c98-833b-6c771864760f.csv` |
| 25 | 2.0969975 | 2.0852784 | 2.108376 | `CRM-HLS HRLES DDES meters AoA 25 400TPC 3500steps dtPerturbed` | `results/total_forces_aoa_25_case-7c0813fb-8490-469a-a78e-f3cb4058b349.csv` |
| 30 | 2.2826389 | 2.274338 | 2.2923974 | `CRM-HLS HRLES DDES meters AoA 30 400TPC 3500steps dtPerturbed` | `results/total_forces_aoa_30_case-649f918f-11e0-459f-8ffb-e680662e68ce.csv` |
| 35 | 1.55881 | 1.5276126 | 1.5778122 | `CRM-HLS HRLES DDES meters AoA 35 fork +4500steps total8000 extend-to-8000` | `results/total_forces_aoa_35_case-93a84659-26fa-4d3b-9491-d563ab938598.csv` |

## CfVec Images Used

| AoA | image | note | thumbnail |
| ---: | --- | --- | --- |
| 10 | `outputs/skin_friction/hrles/cfvec_views/top/tc1_hrles_aoa10_all_body_CfVec_top.png` | preferred | `outputs/lift_coefficients/hrles_lift_with_flowviz/thumbnails/tc1_hrles_aoa10_CfVec_top_thumbnail.png` |
| 15 | `outputs/skin_friction/hrles/cfvec_views/top/tc1_hrles_aoa15_all_body_CfVec_top.png` | preferred | `outputs/lift_coefficients/hrles_lift_with_flowviz/thumbnails/tc1_hrles_aoa15_CfVec_top_thumbnail.png` |
| 20 | `outputs/skin_friction/hrles/cfvec_views/top/tc1_hrles_aoa20_all_body_CfVec_top.png` | preferred | `outputs/lift_coefficients/hrles_lift_with_flowviz/thumbnails/tc1_hrles_aoa20_CfVec_top_thumbnail.png` |
| 25 | `outputs/skin_friction/hrles/cfvec_views/top/tc1_hrles_aoa25_all_body_CfVec_top.png` | preferred | `outputs/lift_coefficients/hrles_lift_with_flowviz/thumbnails/tc1_hrles_aoa25_CfVec_top_thumbnail.png` |
| 30 | `outputs/skin_friction/hrles/cfvec_views/top/tc1_hrles_aoa30_all_body_CfVec_top.png` | preferred | `outputs/lift_coefficients/hrles_lift_with_flowviz/thumbnails/tc1_hrles_aoa30_CfVec_top_thumbnail.png` |
| 35 | `outputs/skin_friction/hrles/cfvec_views/top/tc1_hrles_aoa35_all_body_CfVec_top.png` | preferred | `outputs/lift_coefficients/hrles_lift_with_flowviz/thumbnails/tc1_hrles_aoa35_CfVec_top_thumbnail.png` |

## Fallbacks / Warnings

- None

## Outputs

- PNG: `outputs/lift_coefficients/hrles_lift_with_flowviz/hrles_DDES_CL_vs_AoA_with_CfVec_bubbles.png`
- PDF: `outputs/lift_coefficients/hrles_lift_with_flowviz/hrles_DDES_CL_vs_AoA_with_CfVec_bubbles.pdf`
- Metadata: `outputs/lift_coefficients/hrles_lift_with_flowviz/hrles_DDES_CL_vs_AoA_with_CfVec_bubbles_metadata.csv`

## Interpretation

The plot shows the HRLES/DDES lift increase through AoA 30 and the drop at AoA 35, while the skin-friction thumbnails show the corresponding surface-flow state at each angle.

Note: the current HRLES top-view renders use the available scalar `Cf` field as a documented CfVec-style magnitude fallback because the selected surface files did not contain a `CfVec` vector array.
