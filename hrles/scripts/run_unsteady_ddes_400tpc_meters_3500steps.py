import flow360 as fl
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PROJECT_ID = "prj-28f73a2f-547a-4f1c-a9ae-b5391dd7c8a8"
EXPECTED_MESH_ID = "vm-b5aaf082-acac-4fb8-82bc-b8efbd192046"

project = fl.Project.from_cloud(PROJECT_ID)
mesh_object = project.volume_mesh

print(f"Using project ID: {PROJECT_ID}")
print(f"Expected existing volume mesh ID: {EXPECTED_MESH_ID}")
print("Project volume mesh object:")
print(mesh_object)

# Run one unsteady HRLES/DDES case for each AoA.
AOA_LIST = [10, 15, 20, 25, 30, 35]

# Operating condition in SI units.
MACH = 0.2
RE_MESH_UNIT = 4742293.10577451
TEMPERATURE = 288.15

# 400 timesteps per chord.
STEP_SIZE = 0.00002749776
STEPS = 3500
MAX_PSEUDO_STEPS = 50


submitted_cases = []

for aoa in AOA_LIST:
    with fl.SI_unit_system:
        time_stepping = fl.Unsteady(
            max_pseudo_steps=MAX_PSEUDO_STEPS,
            steps=STEPS,
            step_size=STEP_SIZE * fl.u.s,
            CFL=fl.AdaptiveCFL(),
            order_of_accuracy=2,
        )

        turbulence_model = fl.SpalartAllmaras(
            absolute_tolerance=1e-8,
            relative_tolerance=1e-2,
            linear_solver=fl.LinearSolver(max_iterations=25),
            hybrid_model=fl.DetachedEddySimulation(
                shielding_function="DDES",
            ),
            rotation_correction=True,
            equation_evaluation_frequency=1,
        )

        volume_outputs = fl.VolumeOutput(
            name="volume_outputs",
            output_fields=[
                "primitiveVars",
                "vorticity",
                "qcriterion",
                "SpalartAllmaras_hybridModel",
            ],
            output_format="tecplot",
            frequency=100,
        )

        surface_outputs = fl.SurfaceOutput(
            name="surface_outputs",
            surfaces=[
                mesh_object["3"],
                mesh_object["4"],
                mesh_object["5"],
                mesh_object["6"],
            ],
            output_fields=[
                "Cp",
                "Cf",
                "yPlus",
                "wall_shear_stress_magnitude",
            ],
            output_format="tecplot",
            frequency=100,
        )

        iso_surface = fl.IsosurfaceOutput(
            name="qcriterion_isosurface",
            isosurfaces=[
                fl.Isosurface(
                    name="Isosurface_Q_criterion",
                    iso_value=1e-6,
                    field="qcriterion",
                ),
            ],
            output_format="tecplot",
            output_fields=["Mach"],
            frequency=20,
            frequency_offset=0,
        )

        params = fl.SimulationParams(
            time_stepping=time_stepping,
            operating_condition=fl.AerospaceCondition.from_mach_reynolds(
                mach=MACH,
                reynolds_mesh_unit=RE_MESH_UNIT,
                project_length_unit=1.0 * fl.u.m,
                alpha=aoa * fl.u.deg,
                beta=0.0 * fl.u.deg,
                temperature=TEMPERATURE * fl.u.K,
            ),
            reference_geometry=fl.ReferenceGeometry(
                area=1.3935456 * fl.u.m**2,
                moment_center=[0.88412828, 0.0, 0.0] * fl.u.m,
                # HLPW6 TC1:
                # CMx and CMz use reference semi-span = 1.8288 m.
                # CMy uses MAC = 0.762 m.
                moment_length=[1.8288, 0.762, 1.8288] * fl.u.m,
            ),
            models=[
                fl.Wall(
                    surfaces=[
                        mesh_object["3"],
                        mesh_object["4"],
                        mesh_object["5"],
                        mesh_object["6"],
                    ],
                ),
                fl.Freestream(
                    surfaces=[
                        mesh_object["1"],
                    ],
                ),
                fl.SlipWall(
                    surfaces=[
                        mesh_object["2"],
                    ],
                ),
                fl.Fluid(
                    navier_stokes_solver=fl.NavierStokesSolver(
                        absolute_tolerance=1e-10,
                        relative_tolerance=1e-2,
                        linear_solver=fl.LinearSolver(max_iterations=35),
                        kappa_MUSCL=-1,
                        numerical_dissipation_factor=1.0,
                    ),
                    turbulence_model_solver=turbulence_model,
                ),
            ],
            outputs=[
                volume_outputs,
                surface_outputs,
                iso_surface,
            ],
        )

    case = project.run_case(
        params=params,
        name=f"CRM-HLS HRLES DDES meters AoA {aoa} 400TPC 3500steps dtPerturbed",
    )

    submitted_cases.append((aoa, case.id))
    print(f"Submitted AoA {aoa} case ID: {case.id}")

print("\nSubmitted cases:")
for aoa, case_id in submitted_cases:
    print(f"AoA {aoa}: {case_id}")
