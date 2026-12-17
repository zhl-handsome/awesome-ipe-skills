"""Configuration dataclasses + YAML load/save for pyvista-dem-render.

The Config tree mirrors the YAML schema 1:1.  A small recursive converter maps a
raw YAML dict onto the dataclasses so adding a field only requires adding it to
the dataclass (no hand-written field-by-field copy code).
"""

import dataclasses
from dataclasses import dataclass, field
from typing import List, Optional, Union, get_args, get_origin

import yaml


@dataclass
class ClimConfig:
    # percentile(1,99) over ALL frames: still a single fixed clim, but outliers
    # (a few flying particles) don't crush the whole bed into deep blue.
    mode: str = "percentile"            # percentile | global | manual
    min: Optional[float] = None
    max: Optional[float] = None
    low: float = 1.0
    high: float = 99.0


@dataclass
class FollowConfig:
    type: str = "particle_id"           # particle_id | particle_centroid | particle_type_centroid
    id: Optional[int] = None
    type_id: Optional[int] = None
    offset: List[float] = field(default_factory=lambda: [5.0, -3.0, 2.0])


@dataclass
class Keyframe:
    progress: float = 0.0
    position: Optional[List[float]] = None
    focal_point: Optional[List[float]] = None
    view_up: Optional[List[float]] = None
    parallel_scale: Optional[float] = None
    zoom: Optional[float] = None


@dataclass
class WallConfig:
    pattern: str = ""
    dynamic: bool = False
    sync: str = "hold_last"             # exact | nearest | hold_last
    color: str = "#c8cdd2"
    opacity: float = 0.5
    show_edges: bool = False
    edge_color: str = "black"
    line_width: float = 1.0


@dataclass
class ParticleConfig:
    pattern: str = ""
    timestep_regex: Optional[str] = None
    stride: int = 1                     # particle_stride: subsample within a file
    radius_array: str = "auto"          # auto | <array-name>
    constant_radius: Optional[float] = None
    radius_scale: float = 1.0
    render_mode: str = "gaussian"       # gaussian | sphere
    sphere_theta_resolution: int = 8
    sphere_phi_resolution: int = 8


@dataclass
class ScalarConfig:
    array: str = "auto"                 # auto -> velocity magnitude
    mode: str = "magnitude"             # magnitude | component | direct
    component: int = 0
    cmap: str = "jet"
    unit: Optional[str] = None
    clim: ClimConfig = field(default_factory=ClimConfig)


@dataclass
class CameraConfig:
    view: str = "+x"
    projection: str = "parallel"        # parallel | perspective
    zoom: float = 1.0
    parallel_scale: Optional[float] = None
    position: Optional[List[float]] = None
    focal_point: Optional[List[float]] = None
    view_up: Optional[List[float]] = None
    lock_up_axis: str = "z"
    allow_roll: bool = False
    mode: str = "fixed"                 # fixed | orbit | pan | dolly | follow | keyframes
    preset: Optional[str] = None        # scientific | turntable | scientific_intro | cinematic
    axis: str = "z"
    angle_start: float = 0.0
    angle_end: float = 360.0
    radius_scale: float = 1.5
    start_scale: Optional[float] = None
    end_scale: Optional[float] = None
    start_focal_point: Optional[List[float]] = None
    end_focal_point: Optional[List[float]] = None
    follow: FollowConfig = field(default_factory=FollowConfig)
    interpolation: str = "smoothstep"   # linear | smoothstep | smootherstep | catmull_rom
    keyframes: List[Keyframe] = field(default_factory=list)


@dataclass
class RenderConfig:
    background: str = "white"           # white | black | transparent
    resolution: List[int] = field(default_factory=lambda: [1920, 1080])
    fps: float = 30.0
    frame_stride: int = 1
    start_frame: Optional[int] = None
    end_frame: Optional[int] = None
    show_axes: bool = False
    show_scalar_bar: bool = True
    show_time: bool = False
    dt: Optional[float] = None
    time_scale: float = 1.0
    clip_bounds: Optional[List[float]] = None   # [xmin,xmax,ymin,ymax,zmin,zmax]


@dataclass
class OutputConfig:
    dir: str = "render"
    name: str = "animation"
    mp4: bool = True
    gif: bool = True
    gif_width: int = 1280
    gif_fps: float = 15.0
    gif_frame_stride: Optional[int] = None
    presentation: bool = False          # also render a camera-animated pass
    presentation_preset: str = "cinematic"
    keep_frames: bool = False
    off_screen: bool = True


@dataclass
class VectorConfig:
    factor: float = 0.075              # 箭头长度 = |v| * factor（世界坐标）
    tip_length: float = 0.3
    tip_radius: float = 0.12
    shaft_radius: float = 0.03


@dataclass
class TrailsConfig:
    id_array: str = "id"               # 跨帧连接颗粒的 id 数组名
    every: int = 5                     # 动画轨迹：每 N 颗取 1（=Mask Points）
    static_every: int = 10             # 静态总览：每 N 颗取 1
    window: int = 30                   # 滑窗帧数（=Max Track Length）
    line_width: float = 2.0
    static_line_width: float = 1.5
    dot_scale: float = 0.5             # 当前颗粒灰点的 radius scale_factor
    dot_color: str = "#9aa0a6"


@dataclass
class Config:
    mode: str = "color"                # color | vector | trails
    particles: ParticleConfig = field(default_factory=ParticleConfig)
    walls: List[WallConfig] = field(default_factory=list)
    scalar: ScalarConfig = field(default_factory=ScalarConfig)
    vector: VectorConfig = field(default_factory=VectorConfig)
    trails: TrailsConfig = field(default_factory=TrailsConfig)
    camera: CameraConfig = field(default_factory=CameraConfig)
    render: RenderConfig = field(default_factory=RenderConfig)
    output: OutputConfig = field(default_factory=OutputConfig)


def _convert(typ, value):
    """Recursively coerce a raw YAML value onto a dataclass field type."""
    origin = get_origin(typ)
    if origin is Union:
        args = [a for a in get_args(typ) if a is not type(None)]
        if value is None:
            return None
        return _convert(args[0], value)
    if origin is list:
        (elem,) = get_args(typ)
        return [_convert(elem, x) for x in value]
    if dataclasses.is_dataclass(typ):
        return _from(typ, value)
    return value


def _from(cls, data):
    if data is None:
        return cls()
    if not dataclasses.is_dataclass(cls):
        return data
    kw = {}
    for f in dataclasses.fields(cls):
        if f.name in data:
            kw[f.name] = _convert(f.type, data[f.name])
    return cls(**kw)


def _normalize(raw):
    """Pre-process YAML (e.g. accept dict form of clip_bounds)."""
    if isinstance(raw, dict):
        r = raw.get("render") or {}
        cb = r.get("clip_bounds")
        if isinstance(cb, dict):
            r["clip_bounds"] = [cb.get("xmin"), cb.get("xmax"), cb.get("ymin"),
                                cb.get("ymax"), cb.get("zmin"), cb.get("zmax")]
    return raw


def default_config() -> Config:
    return Config()


def load_config(path) -> Config:
    with open(path, "r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    return _from(Config, _normalize(raw))


def to_dict(cfg: Config) -> dict:
    return dataclasses.asdict(cfg)


def save_config(cfg: Config, path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        yaml.safe_dump(dataclasses.asdict(cfg), fh, sort_keys=False, default_flow_style=False)
