#!/usr/bin/env python3
"""
Para cada (escora, cabeceo) se genera UNA malla; sobre ella se barren velocidad y deriva (leeway),
que solo cambian la dirección/valor del flujo libre (no requieren remallar).

  python3 scripts/run_navegacion.py --mesh medium --np 4 --V 8 --heel 0 10 --leeway 0 2 4 6 --pitch 1.2
  python3 scripts/run_navegacion.py --post-only

Convención (sistema del foil, X avance, +Y barlovento):
  el foil avanza con velocidad V a lo largo de su rumbo; deriva (leeway) beta = ángulo entre rumbo y
  trayectoria, hacia sotavento (-Y). Agua relativa al foil: U = V (-cos b, +sin b, 0).
  La fuerza lateral útil apunta a barlovento (+Y).
Salida: resultados_navegacion.csv con D (a lo largo del flujo), Fz (sustentación vertical),
  F_lat (horizontal, perpendicular al flujo, + barlovento), Fx, Fy, Fz globales y momento de cabeceo.
"""
import argparse, csv, math, re, shutil, subprocess, sys
from pathlib import Path

CASE = Path(__file__).resolve().parent.parent
PRESETS = {'coarse': (4, 5, 5, 3, 2), 'medium': (5, 6, 6, 4, 3), 'fine': (6, 7, 7, 4, 3),
           # foil como medium, estela como coarse (la malla medium completa, ~16 M celdas, no cabe en RAM)
           'mediumfoil': (5, 6, 6, 3, 2)}
RHO = 1000.0

def sh(cmd, cwd, log):
    print(f'  $ {cmd}   (log: {log})', flush=True)
    with open(Path(cwd) / log, 'w') as f:
        r = subprocess.run(cmd, shell=True, cwd=cwd, stdout=f, stderr=subprocess.STDOUT)
    if r.returncode:
        sys.exit(f'ERROR en "{cmd}". Revisa {Path(cwd) / log}')

def set_entry(path, key, value):
    txt = Path(path).read_text()
    txt, n = re.subn(rf'(^\s*{key}\s+)[^;]*;', rf'\g<1>{value};', txt, count=1, flags=re.M)
    if not n: sys.exit(f'No encontré "{key}" en {path}')
    Path(path).write_text(txt)

def tag(heel, pitch): return f'heel{heel:g}_pitch{pitch:g}'

def make_mesh(mesh, heel, pitch, np_):
    mdir = CASE / 'meshes' / mesh / tag(heel, pitch)
    if (mdir / 'polyMesh/owner').exists():
        print(f'Malla ya existe: {mdir}'); return mdir
    print(f'== Mallando {mesh} {tag(heel, pitch)}')
    s = CASE / 'system/meshSettings'
    set_entry(s, 'meshName', mesh)
    for k, v in zip(['foilLevelMin', 'foilLevelMax', 'featureLevel', 'wakeLevel', 'farWakeLevel'], PRESETS[mesh]):
        set_entry(s, k, v)
    for d in ['constant/polyMesh', 'constant/extendedFeatureEdgeMesh']:
        shutil.rmtree(CASE / d, ignore_errors=True)
    (CASE / 'constant/geometry').mkdir(parents=True, exist_ok=True)
    # RunFunctions omite un paso si ya existe su log.* -> se apartan los logs de la malla anterior
    old = CASE / '_to_delete' / 'logs_mallado_previos'
    for lf in ['log.blockMesh', 'log.surfaceFeatures', 'log.decomposePar', 'log.snappyHexMesh',
               'log.reconstructPar', 'log.checkMesh']:
        if (CASE / lf).exists():
            old.mkdir(parents=True, exist_ok=True); shutil.move(str(CASE / lf), str(old / lf))
    sh(f'python3 scripts/prepare_geometry.py data/hidrofoil_completo_mm.stl constant/geometry/foil.stl --heel {heel} --pitch {pitch}',
       CASE, 'log.geometry')
    sh(f'./Allmesh -np {np_}' if np_ > 1 else './Allmesh', CASE, f'log.Allmesh.{mesh}.{tag(heel, pitch)}')
    cm = (CASE / 'log.checkMesh').read_text()
    print('  ' + ('Mesh OK' if 'Mesh OK' in cm else 'ATENCION: checkMesh reporta fallas, revisa log.checkMesh'))
    mdir.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(mdir / 'polyMesh', ignore_errors=True)
    shutil.copytree(CASE / 'constant/polyMesh', mdir / 'polyMesh')
    for lf in ['log.geometry', 'log.blockMesh', 'log.surfaceFeatures', 'log.decomposePar', 'log.snappyHexMesh',
               'log.reconstructPar', 'log.checkMesh']:
        if (CASE / lf).exists(): shutil.move(str(CASE / lf), str(mdir / lf))   # logs de mallado junto a su malla
    return mdir

def run_case(mesh, heel, pitch, V, beta, np_, iters):
    mdir = CASE / 'meshes' / mesh / tag(heel, pitch)
    run = CASE / 'runs' / mesh / f'{tag(heel, pitch)}_V{V:g}_b{beta:g}'
    if (run / 'DONE').exists():
        print(f'== {run.name}: ya calculado'); return run
    print(f'== Corriendo {run.name}')
    shutil.rmtree(run, ignore_errors=True); run.mkdir(parents=True)
    for d in ['0', 'system']: shutil.copytree(CASE / d, run / d)
    (run / 'constant').mkdir()
    for f in ['physicalProperties', 'momentumTransport']: shutil.copy(CASE / 'constant' / f, run / 'constant' / f)
    shutil.copytree(mdir / 'polyMesh', run / 'constant/polyMesh')
    b = math.radians(beta)
    ux, uy = -V * math.cos(b), V * math.sin(b)
    k = 1.5 * (0.005 * V) ** 2                      # intensidad de turbulencia 0.5 %
    om = math.sqrt(k) / (0.5477 * 0.05)             # escala de longitud 5 cm
    (run / '0/include/flowConditions').write_text(
        'FoamFile { format ascii; class dictionary; object flowConditions; }\n'
        f'Uinf ({ux:.6f} {uy:.6f} 0);\nturbulentKE {k:.6g};\nturbulentOmega {om:.6g};\n')
    set_entry(run / 'system/controlDict', 'endTime', iters)
    set_entry(run / 'system/controlDict', 'writeInterval', iters)   # escribir campos al final aunque iters < 500
    if np_ > 1:
        set_entry(run / 'system/decomposeParDict', 'numberOfSubdomains', np_)
        sh('decomposePar -force', run, 'log.decomposePar')
        sh(f'mpirun -np {np_} foamRun -parallel', run, 'log.foamRun')
        sh('reconstructPar -latestTime', run, 'log.reconstructPar')
    else:
        sh('foamRun', run, 'log.foamRun')
    (run / 'DONE').write_text('ok')
    return run

def read_forces(run):
    f = next((run / 'postProcessing/forces').glob('*/forces.dat'))
    rows = []
    for line in f.read_text().splitlines():
        if line.startswith('#') or not line.strip(): continue
        v = [float(x) for x in re.findall(r'[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?', line)]
        rows.append(v)       # t, Fp(3), Fv(3), Mp(3), Mv(3)
    return rows

def coeffs(run, heel, pitch, V, beta, window=0.2):
    rows = read_forces(run)
    k = max(1, int(len(rows) * window)); w = rows[-k:]
    avg = lambda i: sum(r[i] for r in w) / k
    Fx, Fy, Fz = avg(1) + avg(4), avg(2) + avg(5), avg(3) + avg(6)
    My = avg(8) + avg(11)
    b = math.radians(beta)
    e = (-math.cos(b), math.sin(b))                  # dirección del flujo
    n = (math.sin(b), math.cos(b))                   # horizontal, perpendicular al flujo, + barlovento
    D = Fx * e[0] + Fy * e[1]
    Flat = Fx * n[0] + Fy * n[1]
    fzs = [r[3] + r[6] for r in w]
    osc = (max(fzs) - min(fzs)) / 2 / abs(Fz) * 100 if Fz else float('nan')
    return dict(heel_deg=heel, pitch_deg=pitch, V_ms=V, leeway_deg=beta, D_N=D, Fz_N=Fz, Flat_N=Flat,
                Fx_N=Fx, Fy_N=Fy, My_Nm=My, L_over_D=(Fz / D if D else float('nan')),
                osc_Fz_pct=osc, iters=int(rows[-1][0]))

def post(mesh):
    out = []
    for run in sorted((CASE / 'runs' / mesh).glob('heel*_V*_b*')):
        m = re.match(r'heel([-\d.]+)_pitch([-\d.]+)_V([\d.]+)_b([-\d.]+)', run.name)
        if m and (run / 'postProcessing').exists():
            out.append(coeffs(run, *map(float, m.groups())))
    if not out: sys.exit('No hay corridas con resultados.')
    f = CASE / 'resultados_navegacion.csv'
    with open(f, 'w', newline='') as fh:
        wr = csv.DictWriter(fh, fieldnames=list(out[0].keys())); wr.writeheader(); wr.writerows(out)
    print(f'\n{"heel":>5} {"V":>4} {"beta":>5} {"Fz[N]":>8} {"D[N]":>8} {"Flat[N]":>8} {"L/D":>6} {"osc%":>5}')
    for r in out:
        print(f'{r["heel_deg"]:5g} {r["V_ms"]:4g} {r["leeway_deg"]:5g} {r["Fz_N"]:8.1f} {r["D_N"]:8.1f} {r["Flat_N"]:8.1f} {r["L_over_D"]:6.1f} {r["osc_Fz_pct"]:5.2f}')
    print(f'\nGuardado: {f}')

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--mesh', default='medium', choices=list(PRESETS))
    ap.add_argument('--np', type=int, default=4)
    ap.add_argument('--V', type=float, nargs='+', default=[8.0])
    ap.add_argument('--heel', type=float, nargs='+', default=[0.0])
    ap.add_argument('--leeway', type=float, nargs='+', default=[0.0, 2.0, 4.0, 6.0])
    ap.add_argument('--pitch', type=float, default=1.2)
    ap.add_argument('--iters', type=int, default=1500)
    ap.add_argument('--post-only', action='store_true')
    a = ap.parse_args()
    if not a.post_only:
        for h in a.heel:
            make_mesh(a.mesh, h, a.pitch, a.np)
            for V in a.V:
                for b in a.leeway:
                    run_case(a.mesh, h, a.pitch, V, b, a.np, a.iters)
    post(a.mesh)
