#!/usr/bin/env python3
"""
Uso: python3 prepare_geometry.py ENTRADA_mm.stl SALIDA_m.stl --heel 10 --pitch 1.2
Ejes: X avance, Y envergadura (+Y barlovento), Z arriba.
  pitch > 0 = morro arriba (borde de ataque del ala sube), rotación alrededor del eje Y por el origen
              del mástil (borde de ataque del mástil, x=0.10 m, z=0).
  heel  > 0 = la parte superior del mástil se inclina hacia +Y (barlovento); rotación alrededor del eje X.
Se escala x0.001 (mm -> m). Lee STL binario o ASCII; escribe ASCII.
"""
import argparse, struct, sys
import numpy as np

def read_stl(path):
    b = open(path, 'rb').read()
    if not b[:5] == b'solid' or (len(b) - 84) == struct.unpack('<I', b[80:84])[0] * 50:
        n = struct.unpack('<I', b[80:84])[0]
        d = np.frombuffer(b[84:84 + 50 * n], dtype=np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]))
        return d['v'].astype(float)
    tri = []
    for line in b.decode().splitlines():
        s = line.split()
        if s and s[0] == 'vertex': tri.append([float(x) for x in s[1:4]])
    return np.array(tri).reshape(-1, 3, 3)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('inp'); ap.add_argument('out')
    ap.add_argument('--heel', type=float, default=0.0)
    ap.add_argument('--pitch', type=float, default=0.0)
    a = ap.parse_args()
    v = read_stl(a.inp) * 1e-3
    pivot = np.array([0.10, 0.0, 0.0])
    v = v - pivot
    th = np.radians(-a.pitch)            # rotación +Y de -pitch => morro (+X) sube
    Ry = np.array([[np.cos(th), 0, np.sin(th)], [0, 1, 0], [-np.sin(th), 0, np.cos(th)]])
    ph = np.radians(-a.heel)             # rotación +X de -heel => el tope (+Z) se va a +Y
    Rx = np.array([[1, 0, 0], [0, np.cos(ph), -np.sin(ph)], [0, np.sin(ph), np.cos(ph)]])
    v = v @ Ry.T @ Rx.T + pivot
    # comprobación de signos con vector de prueba
    nose = np.array([1.0, 0, 0]) @ Ry.T @ Rx.T; top = np.array([0, 0, 1.0]) @ Ry.T @ Rx.T
    if a.pitch > 0 and nose[2] <= 0: sys.exit('signo de pitch incorrecto')
    if a.heel > 0 and top[1] <= 0: sys.exit('signo de heel incorrecto')
    with open(a.out, 'w') as f:
        f.write('solid foil\n')
        for t in v:
            n = np.cross(t[1] - t[0], t[2] - t[0]); l = np.linalg.norm(n)
            n = n / l if l > 0 else n
            f.write(f' facet normal {n[0]:.6e} {n[1]:.6e} {n[2]:.6e}\n  outer loop\n')
            for p in t: f.write(f'   vertex {p[0]:.7e} {p[1]:.7e} {p[2]:.7e}\n')
            f.write('  endloop\n endfacet\n')
        f.write('endsolid foil\n')
    mn, mx = v.reshape(-1, 3).min(0), v.reshape(-1, 3).max(0)
    print(f'{len(v)} triangulos; bbox min {mn.round(3)} max {mx.round(3)} m')

if __name__ == '__main__':
    main()
