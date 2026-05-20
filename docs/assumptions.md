# CRM-HLS Test Case 1 Assumptions and Workflow Notes

This document records project assumptions, implementation choices, and lessons learned while setting up Flow360 runs for CRM-HLS / HLPW6 Test Case 1.

The goal is to make the workflow reproducible for future developers and to document decisions that are not obvious from the scripts alone.

---

## 1. Test Case

This repository is for:

**CRM-HLS Test Case 1 — RANS**

The simulations use the CRM-HLS full-scale inch-based geometry and the official Test Case 1 flow/reference conditions. The solver used for this is flow360, with the solver version being "release-25.9"

### Flow conditions

- Mach number: `0.20`
- Chord Reynolds number: `3.55e6`
- Reference static temperature: `518.67 R`
- Reference static pressure: `14.696 psi`
- Angles of attack:
  - `10 deg`
  - `15 deg`
  - `20 deg`
  - `25 deg`
  - `30 deg`
  - `35 deg`

### Reference geometry

- Mean aerodynamic chord: `30 in`
- Reference semi-span: `72 in`
- Reference area: `2160 in^2`
- Moment reference center:
  - `x = 34.8082 in`
  - `y = 0.0 in`
  - `z = 0.0 in`

### Units

The mesh and reference geometry are treated as **full-scale inches**.

Flow360 mesh upload uses:

```python
length_unit="inch"
area=2160.0 * fl.u.inch**2
moment_center=[34.8082, 0.0, 0.0] * fl.u.inch
moment_length=[30.0, 72.0, 30.0] * fl.u.inch


