"""ParaView 5.13 + VisRTX 光追渲染 DEMMS 颗粒 + STL 壁面（直接按投影包围盒定取景）。

用法：
    DISPLAY=:2 pvpython render_visrtx.py <run_dir> <out.png> [step|-] [WxH]

环境变量：
    VIEW_AXIS x/y/z  视线轴（默认：最短轴）
    VIEW_UP   x/y/z  上方向（默认 z）
    TILT      度     倾斜角（默认 0，围绕 up 轴旋转视线与 up）
    SPP       每像素采样（默认 64）
    WALL      1/0    是否画壁面（默认 1）
    WALL_OPACITY 壁面不透明度（默认 0.22）
    FILL      目标画面占比（默认 0.88）

严格按"合并包围盒 8 角点在相机 right/up 方向的投影半宽"设 CameraParallelScale，
再渲染一次；不依赖自动拟合，也不怕壁面比颗粒大。
"""

import glob
import json
import math
import os
import sys

import numpy as np

from paraview.simple import *


def pick_frame(run_dir, step):
    files = sorted(glob.glob(os.path.join(run_dir, 'particle-*.vtk')),
                   key=lambda p: int(os.path.basename(p).split('-')[-1].split('.')[0]))
    if not files:
        raise SystemExit('没有 VTK: %s' % run_dir)
    if step is None:
        return files[-1]
    for f in files:
        if int(os.path.basename(f).split('-')[-1].split('.')[0]) == int(step):
            return f
    raise SystemExit('找不到 step=%s' % step)


def project_extent(bounds, vdir, up):
    """把 8 个角点投到 right/up，返回半宽、半高。"""
    right = np.cross(vdir, up)
    if np.linalg.norm(right) < 1e-9:
        right = np.array([0.0, 1.0, 0.0])
    right /= np.linalg.norm(right)
    up_p = np.cross(right, vdir)
    up_p /= np.linalg.norm(up_p)
    center = np.array([(bounds[0] + bounds[1]) / 2, (bounds[2] + bounds[3]) / 2,
                       (bounds[4] + bounds[5]) / 2])
    corners = np.array([[bounds[0], bounds[2], bounds[4]], [bounds[0], bounds[2], bounds[5]],
                        [bounds[0], bounds[3], bounds[4]], [bounds[0], bounds[3], bounds[5]],
                        [bounds[1], bounds[2], bounds[4]], [bounds[1], bounds[2], bounds[5]],
                        [bounds[1], bounds[3], bounds[4]], [bounds[1], bounds[3], bounds[5]]])
    rel = corners - center
    half_w = float(np.abs(rel @ right).max())
    half_h = float(np.abs(rel @ up_p).max())
    return half_w, half_h, center


def main():
    run_dir, out_png = sys.argv[1], sys.argv[2]
    step = int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3] != '-' else None
    size = sys.argv[4] if len(sys.argv) > 4 else '1920x1080'
    W, H = [int(x) for x in size.split('x')]

    path = pick_frame(run_dir, step)
    print('渲染:', os.path.basename(path))

    view = CreateRenderView()
    view.ViewSize = [W, H]
    view.Background = [1.0, 1.0, 1.0]
    view.Background2 = [1.0, 1.0, 1.0]
    view.OrientationAxesVisibility = 1
    view.OrientationAxesLabelColor = [0.1, 0.1, 0.1]
    view.OrientationAxesInteractivity = 0

    # ---- 颗粒 ----
    reader = LegacyVTKReader(FileNames=[path])
    calc = Calculator(Input=reader)
    calc.ResultArrayName = 'speed'
    calc.Function = 'mag(velocity)'
    calc.AttributeType = 'Point Data'
    calc.UpdatePipeline()

    glyph = Glyph(Input=calc, GlyphType='Sphere')
    glyph.GlyphType.Radius = 1.0
    glyph.ScaleArray = ['POINTS', 'radius']
    glyph.ScaleFactor = 1.0
    glyph.GlyphMode = 'All Points'

    disp = Show(glyph, view)
    ColorBy(disp, ('POINTS', 'speed'))
    lut = GetColorTransferFunction('speed')
    lut.ApplyPreset('Turbo', True)
    vmax = calc.PointData['speed'].GetRange()[1]
    lut.RescaleTransferFunction(0.0, max(vmax, 1e-3))

    # ---- 壁面 STL ----
    stl_dir = os.path.dirname(run_dir.rstrip('/'))
    stls = sorted(glob.glob(os.path.join(stl_dir, '*.stl')))
    use_wall = os.environ.get('WALL', '1') == '1'
    wall_op = float(os.environ.get('WALL_OPACITY', '0.22'))
    wall_sources = []
    if use_wall:
        for s in stls:
            r = STLReader(FileNames=[s])
            d = Show(r, view)
            d.Representation = 'Surface'
            d.Opacity = wall_op
            d.DiffuseColor = [0.62, 0.65, 0.70]
            d.Specular = 0.08
            d.Ambient = 0.25
            wall_sources.append(r)

    # ---- 合并包围盒 ----
    b = list(calc.GetDataInformation().GetBounds())
    for r in wall_sources:
        rb = r.GetDataInformation().GetBounds()
        b = [min(b[0], rb[0]), max(b[1], rb[1]), min(b[2], rb[2]), max(b[3], rb[3]),
             min(b[4], rb[4]), max(b[5], rb[5])]
    ex, ey, ez = b[1] - b[0], b[3] - b[2], b[5] - b[4]
    ext = {'x': ex, 'y': ey, 'z': ez}

    axis = os.environ.get('VIEW_AXIS', '') or min(ext, key=ext.get)
    up_name = os.environ.get('VIEW_UP', 'z')
    if up_name == axis:
        up_name = 'y' if axis != 'y' else 'z'
    tilt = float(os.environ.get('TILT', '0'))
    fill = float(os.environ.get('FILL', '0.88'))

    # 视线/上方向向量（含倾斜：绕 up 轴转 tilt）
    vdir = np.zeros(3); vdir[{'x': 0, 'y': 1, 'z': 2}[axis]] = 1.0
    up = np.zeros(3); up[{'x': 0, 'y': 1, 'z': 2}[up_name]] = 1.0
    if tilt:
        a = math.radians(tilt)
        c, s = math.cos(a), math.sin(a)
        # 绕 up 轴旋转 vdir
        vdir = vdir * c + np.cross(up, vdir) * s + up * np.dot(up, vdir) * (1 - c)
        vdir /= np.linalg.norm(vdir)

    half_w, half_h, center = project_extent(b, vdir, up)
    aspect = W / float(H)
    # 平行投影：parallel_scale 控制画布整个高度；宽度受 aspect 约束
    scale = max(half_h, half_w / aspect) / fill

    # ---- 质量（先开光追，再设相机，否则 Render 会重设相机参数） ----
    view.EnableRayTracing = 1
    view.BackEnd = 'VisRTX'
    spp = int(os.environ.get('SPP', '64'))
    for prop, val in (('SamplesPerPixel', spp), ('Denoise', 1), ('Shadows', 1),
                      ('UseAmbientOcclusion', 1), ('AmbientSamples', 32), ('LightScale', 1.1)):
        try:
            setattr(view, prop, val)
        except Exception:
            pass

    dist = 3.0 * max(ex, ey, ez)
    pos = center + vdir * dist
    view.CameraPosition = pos.tolist()
    view.CameraFocalPoint = center.tolist()
    view.CameraViewUp = up.tolist()
    view.CameraParallelProjection = 1
    view.CameraParallelScale = scale
    print('SPP=%s  scale=%.3f (half_w=%.3f half_h=%.3f)  axis=%s up=%s tilt=%.0f' % (
        view.SamplesPerPixel, scale, half_w, half_h, axis, up_name, tilt))

    Render(view)
    # ParaView 的 Render 会把相机按包围盒重设一次；这里再压回去，然后正式出图
    view.CameraPosition = pos.tolist()
    view.CameraFocalPoint = center.tolist()
    view.CameraViewUp = up.tolist()
    view.CameraParallelProjection = 1
    view.CameraParallelScale = scale
    Render(view)
    print('Render后回读: scale=%s' % view.CameraParallelScale)
    SaveScreenshot(out_png, view, ImageResolution=[W, H], TransparentBackground=1)
    json.dump({'clim': [0.0, round(vmax, 6)], 'axis': axis, 'up': up_name, 'tilt': tilt,
               'bounds': [round(x, 5) for x in b], 'size': [W, H], 'spp': spp,
               'wall': use_wall, 'parallel_scale': round(scale, 4)},
              open(out_png + '.json', 'w'))
    print('写出:', out_png, os.path.getsize(out_png), 'bytes  CLIM', round(vmax, 3))


if __name__ == '__main__':
    main()
