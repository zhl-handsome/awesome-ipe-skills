# render_visrtx.py — ANARI / VisRTX 渲染器

不安装 VisRTX SDK，直接复用 ParaView 6.2 自带的 ANARI 运行库：

```
ParaView 6.2/bin/
    anari.dll                     # ANARI 前端
    anari_library_visrtx.dll      # VisRTX 设备（OptiX）
```

Python 用 `ctypes` 调 C API，VTK 只在读 STL 时用一次。

## 场景结构

```
ANARI World
├── Surface(particle type 0)  -> Geometry "sphere"  (vertex.position, vertex.radius)
├── Surface(particle type 1)  -> Geometry "sphere"
├── Surface(walls)            -> Geometry "triangle" (vertex.position, primitive.index)
├── Light x3                  -> "directional" (direction, color, irradiance)
├── Camera                    -> "orthographic" (position, direction, up, height, aspect)
└── Renderer "quality"        -> pixelSamples, denoise, tonemap, cullTriangleBackfaces
```

## ANARI 0.15 枚举值（ParaView 6.2 内置版本）

| 名称 | 值 | 用途 |
|---|---:|---|
| `ANARI_STRING` | 101 | `tonemap` 等字符串参数 |
| `ANARI_DATA_TYPE` | 100 | `channel.color` 的参数类型 |
| `ANARI_BOOL` | 103 | `denoise` 等开关 |
| `ANARI_ARRAY1D` | 504 | 所有数组参数 |
| `ANARI_CAMERA` | 507 | `frame.camera` |
| `ANARI_FRAME` | 508 | |
| `ANARI_GEOMETRY` | 509 | `surface.geometry` |
| `ANARI_LIGHT` | 512 | `world.light` 数组元素类型 |
| `ANARI_SURFACE` | 515 | `world.surface` 数组元素类型 |
| `ANARI_WORLD` | 519 | `frame.world` |
| `ANARI_UINT32` | 1020 | `pixelSamples` |
| `ANARI_UINT32_VEC2` | 1021 | `frame.size` |
| `ANARI_UINT32_VEC3` | 1022 | 三角形 `primitive.index` |
| `ANARI_FLOAT32` | 1068 | `vertex.radius`、`aspect` |
| `ANARI_FLOAT32_VEC3` | 1070 | 位置、颜色、`irradiance` |
| `ANARI_FLOAT32_VEC4` | 1071 | `background` |
| `ANARI_UFIXED8_RGBA_SRGB` | 2003 | 色彩通道格式 |

这些数字来自 Khronos ANARI-SDK 的 `code_gen/api/*.json`。ParaView 的 SPDX 文件记录了
确切 commit；用同一 commit 的 `generate_headers.py` 可重新生成：

```bash
cd ANARI-SDK/code_gen
python generate_headers.py out/anari/frontend/anari_enums.h api/anari_core_1_0.json api/khr_frame_completion_callback.json
```

## 调用要点

```python
lib = CDLL(bin/"anari.dll")
lib.anariLoadLibrary(b"visrtx", status_cb, None)
dev = lib.anariNewDevice(lib_handle, b"default")

geom = lib.anariNewGeometry(dev, b"sphere")
anariSetParameter(dev, geom, b"vertex.position", ANARI_ARRAY1D, byref(pos_array))
anariSetParameter(dev, geom, b"vertex.radius",   ANARI_ARRAY1D, byref(rad_array))
anariCommitParameters(dev, geom)
```

- 数组用 `anariNewArray1D(dev, app_ptr, NULL, NULL, elementType, count, 0)`；
  应用内存必须保活（脚本用 `_keep` 列表持有 numpy 引用）。
- 对象参数（`surface.geometry`）传的是 **句柄指针的地址**（`byref(c_void_p(handle))`）。
- `anariMapFrame(dev, frame, "channel.color", &w, &h, &type)` 返回 RGBA8 指针，
  自下而上排列，需要翻转。

## 壁面法向

DEMMS 的 STL 是零厚度壳，三角形绕向不统一。渲染前按相机方向重新定向：

```python
n = cross(p1 - p0, p2 - p0)
if dot(n, view_dir) > 0:      # 法向背对相机
    faces = faces[:, [0, 2, 1]]
```

配合 `cullTriangleBackfaces = true`，黑面与阴影自交噪点都会消失。

## 性能复现

```bash
python render_visrtx.py --case <case> --step 3160000 --frames 5 \
    --res 1920 1080 --samples 8 --ssaa 2
```

参考（RTX 4090 D，1.17 M 颗粒）：

| 配置 | 耗时 |
|---|---|
| 8 spp + denoise + 2×SSAA，逐帧重建 BVH | 0.053–0.055 s/帧 |
| 16 spp 单帧（BVH 复用） | 0.03 s |
| legacy ASCII VTK 解析（1.17 M） | 1.35 s |

渲染器不是瓶颈；ASCII 解析才是。后续优化顺序：并行解析 / npy 缓存 → 二进制 VTP →
`NV_ARRAY_CUDA`（DEMMS GPU 缓冲直连 ANARI）。

## 速度矢量箭头

几何生成（不是 VisRTX 的职责）：

```python
pts, vec = read_flow_field("static-flow.vtk")
sel = sample_flow(pts, 2000)              # 分层抽样
L = |v| * 0.005                            # 箭头长度
shaft: cylinder(p, p + 0.7L·d, r=0.045L)
head : cone(p + 0.7L·d, p + L·d, r=0.14L → 0)
```

颜色：VisRTX `matte` 不支持逐原语颜色，按 jet 分 20 箱，每箱一个材质。
箭头材质用 `physicallyBased`：

```python
baseColor = (0,0,0)
emissive  = jet(bin)
opacity   = 0.5
alphaMode = "blend"
```

自发光的箭头不会被互相遮挡的阴影染黑，颜色与色标一致。
