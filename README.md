# Hydrofoil with NACA 63A210 wing — CAD and CFD

![Hydrofoil plan view](docs/drawings/plano_1_planta_en.png)

Carbon-fibre hydrofoil with a manta-style front wing (NACA 63A210 section, 900 mm span), modelled in
**FreeCAD** and analysed in **OpenFOAM 12** with leeway and heel.

**Author:** Reinaldo J. Betancourt C.

## Repository

| Folder | Contents |
|---|---|
| `cad/` | FreeCAD macro, STEP parts (wing, mast, fuselage, stabilizer, mounting plate), full assembly in STEP (mm), design parameters, NACA 63A210 coordinates |
| `cfd/case/` | OpenFOAM 12 case ready to run (the assembly as STL, in mm, is in `cfd/case/data/`) |
| `cfd/results/` | Forces of the sweep, force split by component, cavitation margin and figures |
| `docs/` | Design report (English and Spanish) and dimensioned drawings |

## Results (V = 8 m/s, pitch 1.2°, ≈3.2 M cells)

| Heel | Leeway | Lift [N] | Drag [N] | Side force [N] | L/D |
|---|---|---|---|---|---|
| 0° | 0° | 901.0 | 140.9 | −14.1 | 6.40 |
| 0° | 2° | 895.6 | 145.0 | 467.5 | 6.17 |
| 0° | 4° | 881.6 | 161.1 | 900.6 | 5.47 |
| 0° | 6° | 861.9 | 196.8 | 1271.4 | 4.38 |
| 10° | 0° | 932.6 | 162.9 | 160.5 | 5.72 |
| 10° | 2° | 968.4 | 171.9 | 640.6 | 5.63 |
| 10° | 4° | 990.0 | 192.2 | 1106.7 | 5.15 |
| 10° | 6° | 1004.5 | 230.5 | 1491.2 | 4.36 |

Steady incompressible RANS, k-ω SST turbulence model [2], ν = 1.14·10⁻⁶ m²/s.
Data: `cfd/results/resultados_navegacion.csv`.

![Forces vs leeway](cfd/results/figures/fuerzas_vs_deriva.png)

## Usage

**CAD:** in FreeCAD run `cad/crear_documento_freecad.FCMacro` (Macro ▸ Macros… ▸ Execute).
It loads all STEP parts and saves `Hidrofoil.FCStd` in the same folder.

**CFD:**
```sh
cd cfd/case
./Allrun 8      # number of processors
```

## Limitations

Design estimates, not a certified design: no free surface (slip lid at z = 0.80 m), no cavitation
model, rigid geometry.

## References

[1] I. H. Abbott and A. E. von Doenhoff, *Theory of Wing Sections*. New York: Dover, 1959.

[2] F. R. Menter, "Two-equation eddy-viscosity turbulence models for engineering applications,"
*AIAA J.*, vol. 32, no. 8, pp. 1598–1605, 1994.

## License

Design files, drawings and reports: CC BY 4.0 (`LICENSE`). Case files and scripts: MIT (`LICENSE-CODE`).
