"""把 DEMMS 末帧 VTK 转成"查看器数据"（紧凑二进制 + 元数据），供 three.js InstancedMesh 渲染。

输出 JSON（内嵌进 HTML）：
  { n, pos_b64, rad_b64, speed_b64, speed_range, vmax, bounds, stl_b64[], stl_names[] }
  pos: float32 × 3n（米）
  rad: float32 × n（米，真实颗粒半径）
  speed: float32 × n（m/s）
  stl*: 每个 STL 的原始字节（base64），由 three.js 的 STLLoader 解析

与 8095 页面一致的方案：全量颗粒 + 真实半径 + 速度着色。
"""

import glob
import json
import os
import sys
import base64

import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'demms-particle-render')))
from demms_vtk_tolerant import read_particle_vtk_tolerant


def find_last_vtk(case_dir):
    for cand in (os.path.join(case_dir, 'run'), os.path.join(case_dir, 'dem', 'run')):
        if os.path.isdir(cand):
            vtks = sorted(glob.glob(os.path.join(cand, 'particle-*.vtk')),
                          key=lambda p: int(os.path.basename(p).split('-')[-1].split('.')[0]))
            if vtks:
                return vtks[-1]
    return None


def main():
    case_dir = sys.argv[1]
    out_json = sys.argv[2]
    stl_dir = sys.argv[3] if len(sys.argv) > 3 else case_dir
    vtk = find_last_vtk(case_dir)
    if not vtk:
        raise SystemExit('无 VTK: %s' % case_dir)
    dat = read_particle_vtk_tolerant(vtk)
    pos = dat['pos'].astype(np.float32)
    vel = dat['velocity']
    sca = dat['scalars']
    rad = sca.get('radius')
    if rad is None:
        rad = np.full(len(pos), 0.005, np.float32)
    rad = rad.astype(np.float32)
    speed = np.linalg.norm(vel, axis=1).astype(np.float32) if vel is not None else np.zeros(len(pos), np.float32)

    stls = sorted(glob.glob(os.path.join(stl_dir, '*.stl')))
    data = {
        'n': int(len(pos)),
        'pos_b64': base64.b64encode(pos.tobytes()).decode('ascii'),
        'rad_b64': base64.b64encode(rad.tobytes()).decode('ascii'),
        'speed_b64': base64.b64encode(speed.tobytes()).decode('ascii'),
        'speed_range': [0.0, float(np.percentile(speed, 99.5)) if speed.any() else 1.0],
        'radius_min': float(rad.min()), 'radius_max': float(rad.max()),
        'bounds': [float(pos[:, 0].min()), float(pos[:, 0].max()),
                   float(pos[:, 1].min()), float(pos[:, 1].max()),
                   float(pos[:, 2].min()), float(pos[:, 2].max())],
        'stl_names': [os.path.basename(s) for s in stls],
        'stl_b64': [base64.b64encode(open(s, 'rb').read()).decode('ascii') for s in stls],
        'vtk': os.path.basename(vtk),
    }
    with open(out_json, 'w', encoding='utf-8') as f:
        json.dump(data, f)
    print('查看器数据: %s  n=%d 速度 0~%.2f  m/s  半径 %.4f~%.4f  STL=%d  (%.1f MB)' % (
        os.path.basename(out_json), data['n'], data['speed_range'][1],
        data['radius_min'], data['radius_max'], len(stls), os.path.getsize(out_json) / 1048576))


if __name__ == '__main__':
    main()
