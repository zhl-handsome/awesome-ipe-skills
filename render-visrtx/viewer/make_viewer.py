"""生成交互式末帧查看器 HTML：three.js + InstancedMesh（全量颗粒、真实半径）+ OrbitControls。

数据来自 make_viewer_data.py 生成的 JSON（内嵌 HTML）。
用法：python make_viewer.py <viewer_data.json> <out.html> --case <case> [--title ...]
"""

import argparse
import html as htmlmod
import json
import os
import pathlib
import re

WEB = pathlib.Path(r'D:\demms-agent\mto-agent\web')

TITLES = {
    '01-rock-crusher': ('岩石破碎机', '沿 X，Z 向上 +45°'),
    '02-sag-mill': ('半自磨机', '沿 Y，Z 向上'),
    '03-ribbon-mixer': ('带状搅拌釜', '沿 Z，Y 向上 +45°'),
    '04-conveyor-hopper': ('料斗+皮带输送', '沿 Y，Z 向上'),
    '05-rotary-drum-baffle': ('挡板回转筒', '沿 Y，Z 向上 +12°'),
    '06-planetary-mixer-6dof': ('6DOF 行星搅拌机', '沿 X，Y 向上'),
    '07-fluidized-bed-cfd-dem': ('三维流化床（CFD↔DEM）', '沿 Y，Z 向上'),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('data')
    ap.add_argument('out')
    ap.add_argument('--case', default='')
    ap.add_argument('--title', default='')
    args = ap.parse_args()

    d = json.loads(pathlib.Path(args.data).read_text(encoding='utf-8'))
    title, hint = TITLES.get(args.case, (args.title or 'DEMMS 末帧', ''))
    if args.title:
        title = args.title

    three_js = (WEB / 'three.min.js').read_text(encoding='utf-8', errors='replace')
    orbit_js = (WEB / 'OrbitControls.js').read_text(encoding='utf-8', errors='replace')

    # 内嵌数据（base64 已无引号问题）；单独放 JSON 里
    payload = {k: d[k] for k in ('n', 'pos_b64', 'rad_b64', 'speed_b64', 'speed_range',
                                 'radius_min', 'radius_max', 'bounds', 'stl_names', 'stl_b64', 'vtk')}

    page = '''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(title)s — 交互查看器</title>
<style>
*{box-sizing:border-box}
body{margin:0;font-family:"Microsoft YaHei","Noto Sans CJK SC",system-ui,sans-serif;background:#f5f4f0;color:#1f2328}
header{padding:9px 16px;background:#fff;border-bottom:1px solid #d6dbe2;display:flex;align-items:center;gap:12px;flex-wrap:wrap}
h1{font-size:1.1em;margin:0}
.hint{color:#64748b;font-size:.82em}
#stage{width:100vw;height:calc(100vh - 46px);display:block}
#legend{position:fixed;right:12px;top:64px;display:flex;flex-direction:column;align-items:flex-end;font-size:11px;color:#334155;pointer-events:none}
#legend .tick{height:18px;display:flex;align-items:center;gap:5px}
#legend .sw{width:13px;height:13px;border:1px solid #94a3b8}
#toolbar{position:fixed;left:12px;bottom:12px;display:flex;gap:6px;flex-wrap:wrap;align-items:center;background:rgba(255,255,255,.9);padding:6px 8px;border:1px solid #d6dbe2;border-radius:8px;font-size:12px}
#toolbar label{display:flex;align-items:center;gap:4px}
</style></head><body>
<header><h1>%(title)s</h1><span class="hint">%(hint)s · 全量颗粒（真实半径）+ 壁面 STL · 左键旋转 / 滚轮缩放 / 右键平移</span></header>
<canvas id="stage"></canvas>
<div id="toolbar">
  <label><input type="checkbox" id="cbWalls" checked>壁面</label>
  <label><input type="checkbox" id="cbParts" checked>颗粒</label>
  <label><input type="checkbox" id="cbRot">自动旋转</label>
  <button id="btnReset" style="font-size:12px;padding:3px 9px;border:1px solid #cbd5e1;border-radius:6px;background:#f8fafc;cursor:pointer">重置视角</button>
  <span id="stat" style="color:#64748b"></span>
</div>
<div id="legend"></div>
<script>%(three)s</script>
<script>%(orbit)s</script>
<script>
const DATA = %(data)s;

const cv = document.getElementById('stage');
const renderer = new THREE.WebGLRenderer({canvas: cv, antialias: true, alpha: true});
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight - 46);
renderer.setClearColor(0xf5f4f0, 1);
renderer.localClippingEnabled = false;

const scene = new THREE.Scene();
const bg = new THREE.Color(0xf5f4f0);
scene.background = bg;

const bounds = DATA.bounds;
const centerV = new THREE.Vector3(
  (bounds[0]+bounds[1])/2, (bounds[2]+bounds[3])/2, (bounds[4]+bounds[5])/2);
const sizeV = new THREE.Vector3(
  bounds[1]-bounds[0], bounds[3]-bounds[2], bounds[5]-bounds[4]);
const maxDim = Math.max(sizeV.x, sizeV.y, sizeV.z) || 1;
const scaleUnit = 1.0;   // 场景以米为单位，相机距离按 maxDim 自适应

const camera = new THREE.PerspectiveCamera(38, innerWidth/(innerHeight-46), maxDim/1000, maxDim*50);
camera.position.set(centerV.x + maxDim*0.75, centerV.y - maxDim*0.9, centerV.z + maxDim*0.65);
const controls = new THREE.OrbitControls(camera, renderer.domElement);
controls.target.copy(centerV);
controls.enableDamping = true;
controls.dampingFactor = 0.08;
controls.autoRotateSpeed = 1.1;
controls.minDistance = maxDim * 0.05;
controls.maxDistance = maxDim * 20;

scene.add(new THREE.HemisphereLight(0xffffff, 0x9aa4b2, 1.1));
const dl1 = new THREE.DirectionalLight(0xffffff, 1.1); dl1.position.set(1.5, 2.2, 1.2); scene.add(dl1);
const dl2 = new THREE.DirectionalLight(0xffffff, 0.45); dl2.position.set(-1.5, 0.8, -1.2); scene.add(dl2);

function b64ToF32(b64) {
  const bin = atob(b64);
  const buf = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) buf[i] = bin.charCodeAt(i);
  return new Float32Array(buf.buffer);
}

// turbo 色带（与 VisRTX 一致）
function turbo(t) {
  t = Math.max(0, Math.min(1, t));
  const stops = [[0,0.19,0.07,0.23],[0.12,0.27,0.25,0.75],[0.25,0.15,0.62,0.86],
    [0.37,0.10,0.83,0.65],[0.50,0.42,0.90,0.30],[0.62,0.74,0.87,0.18],
    [0.75,0.96,0.55,0.15],[0.87,0.96,0.26,0.19],[1,0.72,0.11,0.04]];
  let i = 0;
  while (i < stops.length - 2 && t > stops[i+1][0]) i++;
  const a = stops[i], b = stops[i+1];
  const k = (t - a[0]) / ((b[0]-a[0]) || 1);
  return [a[1]+(b[1]-a[1])*k, a[2]+(b[2]-a[2])*k, a[3]+(b[3]-a[3])*k];
}

const wallGroup = new THREE.Group();
const partGroup = new THREE.Group();
scene.add(wallGroup, partGroup);

// ---- 壁面 STL ----
function parseSTL(buf) {
  // 支持 binary STL（84 字节头 + 50 字节/三角）与 ASCII STL
  const dv = new DataView(buf);
  const nTri = dv.getUint32(80, true);
  if (buf.byteLength === 84 + nTri*50) {
    const pos = new Float32Array(nTri*9);
    const nor = new Float32Array(nTri*9);
    let off = 84;
    for (let i = 0; i < nTri; i++) {
      const nx = dv.getFloat32(off, true), ny = dv.getFloat32(off+4, true), nz = dv.getFloat32(off+8, true);
      off += 12;
      for (let k = 0; k < 3; k++) {
        pos[i*9+k*3] = dv.getFloat32(off, true);
        pos[i*9+k*3+1] = dv.getFloat32(off+4, true);
        pos[i*9+k*3+2] = dv.getFloat32(off+8, true);
        nor[i*9+k*3] = nx; nor[i*9+k*3+1] = ny; nor[i*9+k*3+2] = nz;
        off += 12;
      }
      off += 2;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
    return g;
  }
  // ASCII
  const txt = new TextDecoder().decode(buf);
  const vs = [];
  const re = /vertex\\s+([-\\d.eE+]+)\\s+([-\\d.eE+]+)\\s+([-\\d.eE+]+)/g;
  let m;
  while ((m = re.exec(txt))) vs.push(parseFloat(m[1]), parseFloat(m[2]), parseFloat(m[3]));
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(vs), 3));
  g.computeVertexNormals();
  return g;
}

function b64ToBuf(b64) {
  const bin = atob(b64);
  const buf = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) buf[i] = bin.charCodeAt(i);
  return buf.buffer;
}

DATA.stl_b64.forEach(function (b64, idx) {
  try {
    const g = parseSTL(b64ToBuf(b64));
    const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({
      color: 0xa6aab2, transparent: true, opacity: 0.16, roughness: 0.85,
      metalness: 0.0, side: THREE.DoubleSide, depthWrite: false }));
    m.name = DATA.stl_names[idx] || ('wall-' + idx);
    wallGroup.add(m);
  } catch (e) { console.warn('STL 解析失败', e); }
});

// ---- 颗粒：InstancedMesh，真实半径 ----
(function () {
  const n = DATA.n;
  const pos = b64ToF32(DATA.pos_b64);
  const rad = b64ToF32(DATA.rad_b64);
  const spd = b64ToF32(DATA.speed_b64);
  const s0 = DATA.speed_range[0], s1 = DATA.speed_range[1];

  const seg = n <= 30000 ? [10, 8] : [6, 4];
  const geo = new THREE.SphereGeometry(1, seg[0], seg[1]);
  const mat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.55, metalness: 0.0 });
  const mesh = new THREE.InstancedMesh(geo, mat, n);
  const M = new THREE.Matrix4();
  const q = new THREE.Quaternion();
  const p = new THREE.Vector3();
  const s = new THREE.Vector3();
  const c = new THREE.Color();
  let rmin = DATA.radius_min, rmax = DATA.radius_max;
  for (let i = 0; i < n; i++) {
    const r = rad[i] || 0.005;
    p.set(pos[i*3], pos[i*3+1], pos[i*3+2]);
    s.set(r, r, r);
    M.compose(p, q, s);
    mesh.setMatrixAt(i, M);
    const t = s1 > s0 ? (spd[i] - s0) / (s1 - s0) : 0;
    const col = turbo(t);
    c.setRGB(col[0], col[1], col[2]);
    mesh.setColorAt(i, c);
  }
  mesh.instanceMatrix.needsUpdate = true;
  if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  mesh.userData = { pos: pos, rad: rad };
  partGroup.add(mesh);
  document.getElementById('stat').textContent = n + ' 颗 · 真实半径 ' + (rmin*1000).toFixed(1) + '~' + (rmax*1000).toFixed(1) + ' mm';
})();

// ---- 图例 ----
(function () {
  const el = document.getElementById('legend');
  const s1 = DATA.speed_range[1];
  const N = 8;
  for (let i = N; i >= 0; i--) {
    const v = s1 * i / N;
    const col = turbo(s1 > 0 ? i / N : 0);
    const rgb = 'rgb(' + Math.round(col[0]*255) + ',' + Math.round(col[1]*255) + ',' + Math.round(col[2]*255) + ')';
    el.insertAdjacentHTML('beforeend',
      '<div class="tick"><span>' + v.toFixed(2) + '</span><span class="sw" style="background:' + rgb + '"></span></div>');
  }
  el.insertAdjacentHTML('afterbegin', '<div style="margin-bottom:2px">|v| (m/s)</div>');
})();

document.getElementById('cbWalls').onchange = function (e) { wallGroup.visible = e.target.checked; };
document.getElementById('cbParts').onchange = function (e) { partGroup.visible = e.target.checked; };
document.getElementById('cbRot').onchange = function (e) { controls.autoRotate = e.target.checked; };
document.getElementById('btnReset').onclick = function () {
  camera.position.set(centerV.x + maxDim*0.75, centerV.y - maxDim*0.9, centerV.z + maxDim*0.65);
  controls.target.copy(centerV);
  controls.update();
};

addEventListener('resize', function () {
  const h = innerHeight - 46;
  renderer.setSize(innerWidth, h);
  camera.aspect = innerWidth / h;
  camera.updateProjectionMatrix();
});

(function loop() {
  controls.update();
  renderer.render(scene, camera);
  requestAnimationFrame(loop);
})();
window.__viewerReady = true;
</script>
</body></html>''' % {
        'title': htmlmod.escape(title), 'hint': htmlmod.escape(hint),
        'three': three_js, 'orbit': orbit_js,
        'data': json.dumps(payload),
    }
    pathlib.Path(args.out).write_text(page, encoding='utf-8')
    print('查看器: %s (%.1f MB)' % (args.out, os.path.getsize(args.out) / 1048576))


if __name__ == '__main__':
    main()
