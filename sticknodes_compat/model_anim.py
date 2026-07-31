"""
Animation project model: a scene made of multiple characters (layers),
each with a frame-by-frame pose, plus reusable MovieClips, image sprites,
and image cut-out rigs.

Supported asset types (matching Stick Nodes):
  .nodes  - native stickfigure          (full support, tested)
  .stk    - Pivot 2 stickfigure          (best-effort import)
  .zip    - bundle of the above          (extracted + imported)
  images  - PNG/JPG backgrounds/sprites  (full support)
  .gif    - imported as a MovieClip       (via Pillow if available)
  .mp3    - sound (registered, optional playback)
  .stknds / .nodemc - native project / movieclip (NOT publicly documented;
            we keep our own `.snproj` for full project save and show a
            friendly notice instead of crashing)

Pose frames are stored as deep-copied Stickfigures (figure/movieclip) or
Transforms (image/rig), serialized via the tested `.nodes` binary format for
stickfigures and base64 for images/transforms.
"""

import base64
import json
import math

from .model import Stickfigure, Color, NODE_ROOT


def _sf_to_b64(sf):
    from . import io_nodes
    return base64.b64encode(io_nodes.write_stickfigure(sf)).decode("ascii")


def _b64_to_sf(b64):
    from . import io_nodes
    return io_nodes.read_stickfigure(base64.b64decode(b64))


def _tf_to_b64(tf):
    return base64.b64encode(json.dumps(tf.to_dict()).encode()).decode()


def _b64_to_tf(b64):
    return Transform.from_dict(json.loads(base64.b64decode(b64)))


def _img_mime(data: bytes):
    if data[:4] == b"\x89PNG":
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:4] in (b"GIF8",):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return "image/png"


class Transform:
    """Per-object placement on the canvas (model space, origin at center)."""

    def __init__(self, x=0.0, y=0.0, scale=1.0, rotation=0.0):
        self.x = x
        self.y = y
        self.scale = scale
        self.rotation = rotation

    def clone(self):
        return Transform(self.x, self.y, self.scale, self.rotation)

    def to_dict(self):
        return {"x": self.x, "y": self.y,
                "scale": self.scale, "rotation": self.rotation}

    @classmethod
    def from_dict(cls, d):
        return cls(d.get("x", 0.0), d.get("y", 0.0),
                   d.get("scale", 1.0), d.get("rotation", 0.0))

    def apply(self, px, py):
        s = self.scale
        rx, ry = px * s, py * s
        a = math.radians(self.rotation)
        c, sn = math.cos(a), math.sin(a)
        X = rx * c - ry * sn
        Y = rx * sn + ry * c
        return (X + self.x, Y + self.y)


class ImageAsset:
    """A raster image (background or sprite source)."""

    def __init__(self, name, data: bytes, width=0, height=0):
        self.name = name
        self.data = data               # raw image bytes (png/jpeg/...)
        self.width = width
        self.height = height

    @property
    def mime(self):
        return _img_mime(self.data)

    def to_dict(self):
        return {"name": self.name,
                "data": base64.b64encode(self.data).decode(),
                "width": self.width, "height": self.height}

    @classmethod
    def from_dict(cls, d):
        return cls(d["name"], base64.b64decode(d["data"]),
                   d.get("width", 0), d.get("height", 0))


class Limb:
    """One cut-out piece of an image (e.g. an arm, a leg, the head)."""

    def __init__(self, name, polygon, anchor, frames=None):
        self.name = name
        self.polygon = polygon          # [(x,y), ...] in image pixels
        self.anchor = anchor            # (x,y) pivot in image pixels
        self.frames = frames or [Transform()]   # per timeline frame

    def to_dict(self):
        return {"name": self.name,
                "polygon": self.polygon,
                "anchor": self.anchor,
                "frames": [_tf_to_b64(f) for f in self.frames]}

    @classmethod
    def from_dict(cls, d):
        return cls(d["name"], [tuple(p) for p in d["polygon"]],
                   tuple(d["anchor"]),
                   [_b64_to_tf(b) for b in d.get("frames", [])])


class SceneObject:
    """A character/asset placed in the scene.

    kind:
      'figure'    -> frames: List[Stickfigure]
      'movieclip' -> shares project.movieclips[clip_name].frames
      'image'     -> frames: List[Transform] (whole-image sprite)
      'rig'       -> image_name + limbs (each limb has frames: List[Transform])
    """

    def __init__(self, name, kind="figure", clip_name=None, frames=None,
                 transform=None, visible=True, opacity=1.0, z=0,
                 image_name=None, limbs=None,
                 shape_type="rect", text="", rect=None, color="#000000"):
        self.name = name
        self.kind = kind
        self.clip_name = clip_name
        self.frames = frames or []
        self.transform = transform or Transform()
        self.visible = visible
        self.opacity = opacity
        self.z = z
        self.image_name = image_name      # for 'image' and 'rig'
        self.limbs = limbs or []          # for 'rig'
        self.shape_type = shape_type      # 'rect' | 'ellipse' | 'text'
        self.text = text
        self.rect = rect or [0, 0, 100, 100]
        self.color = color

    def to_dict(self):
        d = {
            "name": self.name,
            "kind": self.kind,
            "visible": self.visible,
            "opacity": self.opacity,
            "z": self.z,
            "transform": self.transform.to_dict(),
        }
        if self.kind == "movieclip":
            d["clip_name"] = self.clip_name
        elif self.kind == "image":
            d["image_name"] = self.image_name
            d["frames"] = [_tf_to_b64(f) for f in self.frames]
        elif self.kind == "rig":
            d["image_name"] = self.image_name
            d["limbs"] = [l.to_dict() for l in self.limbs]
        elif self.kind == "shape":
            d["shape_type"] = self.shape_type
            d["text"] = self.text
            d["rect"] = self.rect
            d["color"] = self.color
            d["frames"] = [_tf_to_b64(f) for f in self.frames]
        else:  # figure
            d["frames"] = [_sf_to_b64(f) for f in self.frames]
        return d

    @classmethod
    def from_dict(cls, d):
        t = Transform.from_dict(d.get("transform", {}))
        kind = d.get("kind", "figure")
        if kind == "movieclip":
            return cls(d["name"], kind="movieclip", clip_name=d.get("clip_name"),
                       transform=t, visible=d.get("visible", True),
                       opacity=d.get("opacity", 1.0), z=d.get("z", 0))
        if kind == "image":
            return cls(d["name"], kind="image",
                       frames=[_b64_to_tf(b) for b in d.get("frames", [])],
                       transform=t, visible=d.get("visible", True),
                       opacity=d.get("opacity", 1.0), z=d.get("z", 0),
                       image_name=d.get("image_name"))
        if kind == "rig":
            return cls(d["name"], kind="rig",
                       transform=t, visible=d.get("visible", True),
                       opacity=d.get("opacity", 1.0), z=d.get("z", 0),
                       image_name=d.get("image_name"),
                       limbs=[Limb.from_dict(l) for l in d.get("limbs", [])])
        if kind == "shape":
            return cls(d["name"], kind="shape",
                       frames=[_b64_to_tf(b) for b in d.get("frames", [])],
                       transform=t, visible=d.get("visible", True),
                       opacity=d.get("opacity", 1.0), z=d.get("z", 0),
                       shape_type=d.get("shape_type", "rect"),
                       text=d.get("text", ""),
                       rect=d.get("rect", [0, 0, 100, 100]),
                       color=d.get("color", "#000000"))
        frames = [_b64_to_sf(b) for b in d.get("frames", [])]
        return cls(d["name"], kind="figure", frames=frames, transform=t,
                   visible=d.get("visible", True),
                   opacity=d.get("opacity", 1.0), z=d.get("z", 0))


class MovieClip:
    """A reusable animated stickfigure (its own frame sequence)."""

    def __init__(self, name, frames=None):
        self.name = name
        self.frames = frames or []

    def to_dict(self):
        return {"name": self.name,
                "frames": [_sf_to_b64(f) for f in self.frames]}

    @classmethod
    def from_dict(cls, d):
        return cls(d["name"], [_b64_to_sf(b) for b in d.get("frames", [])])


class RigPose:
    """Resolved pose of a rig at a given frame (base + per-limb transforms)."""

    def __init__(self, base: Transform, limbs):
        self.base = base
        self.limbs = limbs   # list of (Limb, Transform)


class Project:
    def __init__(self):
        self.width = 1280
        self.height = 720
        self.fps = 12
        self.frame_count = 1
        self.background = "#ffffff"
        self.movieclips = {}
        self.images = {}
        self.audio = []      # list of (name, path) - sounds (optional playback)
        self.objects = []

    # ---- frame bookkeeping for all kinds --------------------------------
    def _grow(self, obj, n):
        if obj.kind == "figure":
            while len(obj.frames) < n:
                obj.frames.append(obj.frames[-1].clone()
                                  if obj.frames else Stickfigure())
        elif obj.kind in ("image", "shape"):
            while len(obj.frames) < n:
                obj.frames.append(obj.frames[-1].clone()
                                  if obj.frames else Transform())
        elif obj.kind == "rig":
            for limb in obj.limbs:
                while len(limb.frames) < n:
                    limb.frames.append(limb.frames[-1].clone()
                                       if limb.frames else Transform())

    def _shrink(self, obj, n):
        if obj.kind == "figure":
            while len(obj.frames) > n:
                obj.frames.pop()
        elif obj.kind in ("image", "shape"):
            while len(obj.frames) > n:
                obj.frames.pop()
        elif obj.kind == "rig":
            for limb in obj.limbs:
                while len(limb.frames) > n:
                    limb.frames.pop()

    # ---- adding / removing characters ------------------------------------
    def add_figure(self, sf, name=None):
        obj = SceneObject(name or f"Figure {len(self.objects) + 1}",
                          kind="figure", frames=[sf.clone()])
        self._grow(obj, self.frame_count)
        self.objects.append(obj)
        return obj

    def add_image_object(self, image_name, name=None):
        obj = SceneObject(name or f"Image {len(self.objects) + 1}",
                          kind="image", image_name=image_name,
                          frames=[Transform()])
        self._grow(obj, self.frame_count)
        self.objects.append(obj)
        return obj

    def add_rig(self, image_name, limbs, name=None):
        obj = SceneObject(name or f"Rig {len(self.objects) + 1}",
                          kind="rig", image_name=image_name, limbs=limbs)
        self._grow(obj, self.frame_count)
        self.objects.append(obj)
        return obj

    def add_shape(self, shape_type, text="", rect=None, color="#ffd54a",
                 name=None):
        rect = list(rect or [0, 0, 140, 90])
        obj = SceneObject(name or f"{shape_type} {len(self.objects) + 1}",
                          kind="shape", shape_type=shape_type, text=text,
                          rect=rect, color=color, frames=[Transform()])
        self._grow(obj, self.frame_count)
        self.objects.append(obj)
        return obj

    def import_nodes(self, path, name=None):
        from . import io_nodes
        return self.add_figure(io_nodes.load_nodes_file(path), name)

    def add_image_asset(self, name, data: bytes, width=0, height=0):
        self.images[name] = ImageAsset(name, data, width, height)
        return self.images[name]

    def add_movieclip(self, name, frames):
        self.movieclips[name] = MovieClip(name, frames)

    def add_movieclip_instance(self, clip_name, name=None):
        if clip_name not in self.movieclips:
            return None
        obj = SceneObject(name or f"Clip:{clip_name}", kind="movieclip",
                          clip_name=clip_name)
        self.objects.append(obj)
        return obj

    def break_apart_movieclip(self, clip_name):
        """Expand a MovieClip into an editable multi-frame figure in the scene.

        The new figure keeps every keyframe of the movieclip so each part/limb
        can be edited independently (Stick Nodes' 'Break Apart' behaviour).
        The original MovieClip asset is left untouched.
        """
        mc = self.movieclips.get(clip_name)
        if not mc or not mc.frames:
            return None
        n = max(self.frame_count, len(mc.frames))
        self.set_frame_count(n)
        obj = SceneObject(name=f"Broken:{clip_name}", kind="figure",
                          frames=[f.clone() for f in mc.frames])
        self._grow(obj, self.frame_count)
        self.objects.append(obj)
        return obj

    def remove_object(self, idx):
        if 0 <= idx < len(self.objects):
            del self.objects[idx]

    def move_object(self, idx, delta):
        n = len(self.objects)
        j = max(0, min(n - 1, idx + delta))
        if j != idx:
            self.objects[idx], self.objects[j] = self.objects[j], self.objects[idx]

    # ---- pose access ------------------------------------------------------
    def get_pose(self, obj, frame):
        if obj.kind == "movieclip":
            mc = self.movieclips.get(obj.clip_name)
            if not mc or not mc.frames:
                return None
            return mc.frames[frame % len(mc.frames)]
        if obj.kind in ("image", "shape"):
            if not obj.frames:
                return None
            return obj.frames[frame % len(obj.frames)]
        if obj.kind == "rig":
            base = obj.transform
            limbs = []
            for limb in obj.limbs:
                tf = limb.frames[frame % len(limb.frames)] if limb.frames else Transform()
                limbs.append((limb, tf))
            return RigPose(base, limbs)
        if not obj.frames:
            return None
        return obj.frames[frame % len(obj.frames)]

    # ---- frame operations -------------------------------------------------
    def add_frame(self):
        self.frame_count += 1
        for obj in self.objects:
            self._grow(obj, self.frame_count)

    def duplicate_frame(self, frame):
        self.frame_count += 1
        for obj in self.objects:
            if obj.kind == "figure" and obj.frames:
                i = min(frame, len(obj.frames) - 1)
                obj.frames.insert(i + 1, obj.frames[i].clone())
            elif obj.kind == "image" and obj.frames:
                i = min(frame, len(obj.frames) - 1)
                obj.frames.insert(i + 1, obj.frames[i].clone())
            elif obj.kind == "rig":
                for limb in obj.limbs:
                    if limb.frames:
                        i = min(frame, len(limb.frames) - 1)
                        limb.frames.insert(i + 1, limb.frames[i].clone())

    def delete_frame(self, frame):
        if self.frame_count <= 1:
            return
        for obj in self.objects:
            if obj.kind in ("figure", "image"):
                if len(obj.frames) > 1:
                    del obj.frames[min(frame, len(obj.frames) - 1)]
            elif obj.kind == "rig":
                for limb in obj.limbs:
                    if len(limb.frames) > 1:
                        del limb.frames[min(frame, len(limb.frames) - 1)]
        self.frame_count -= 1

    def set_frame_count(self, n):
        n = max(1, n)
        for obj in self.objects:
            self._grow(obj, n)
            self._shrink(obj, n)
        self.frame_count = n

    # ---- auto-tween (interpolate between two keyframes) -----------------
    def tween(self, frame_a, frame_b):
        """Linearly interpolate every object's frames in (a, b)."""
        fa, fb = sorted((frame_a, frame_b))
        if fb - fa < 2:
            return
        for obj in self.objects:
            seq = self._seq(obj)
            if seq is None:
                continue
            pa = self.get_frame(seq, fa)
            pb = self.get_frame(seq, fb)
            for f in range(fa + 1, fb):
                t = (f - fa) / (fb - fa)
                self.set_frame(seq, f, _interp(pa, pb, t))

    def _seq(self, obj):
        # returns the mutable list of frame-poses for this object
        if obj.kind in ("figure", "image"):
            return obj.frames
        if obj.kind == "rig":
            return None  # rig limbs handled separately
        return None

    def get_frame(self, seq, f):
        return seq[f % len(seq)]

    def set_frame(self, seq, f, value):
        if f < len(seq):
            seq[f] = value

    # ---- (de)serialization ------------------------------------------------
    def to_dict(self):
        return {
            "format": "snproj",
            "version": 2,
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "frame_count": self.frame_count,
            "background": self.background,
            "images": {k: v.to_dict() for k, v in self.images.items()},
            "movieclips": {k: v.to_dict() for k, v in self.movieclips.items()},
            "objects": [o.to_dict() for o in self.objects],
        }

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def from_dict(cls, d):
        p = cls()
        p.width = d.get("width", 1280)
        p.height = d.get("height", 720)
        p.fps = d.get("fps", 12)
        p.frame_count = d.get("frame_count", 1)
        p.background = d.get("background", "#ffffff")
        p.images = {k: ImageAsset.from_dict(v)
                    for k, v in d.get("images", {}).items()}
        p.movieclips = {k: MovieClip.from_dict(v)
                        for k, v in d.get("movieclips", {}).items()}
        p.objects = [SceneObject.from_dict(o) for o in d.get("objects", [])]
        # make sure frame lengths line up
        for o in p.objects:
            if o.kind in ("figure", "image"):
                p._grow(o, p.frame_count)
                p._shrink(o, p.frame_count)
            elif o.kind == "rig":
                p._grow(o, p.frame_count)
                p._shrink(o, p.frame_count)
        return p

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as f:
            return cls.from_dict(json.load(f))


# ---- interpolation helpers ------------------------------------------------
def _interp_stickfigure(a: Stickfigure, b: Stickfigure, t: float):
    out = a.clone()
    for di, node in out.nodes.items():
        na = a.nodes.get(di)
        nb = b.nodes.get(di)
        if na is None or nb is None:
            continue
        node.length = _lerp(na.length, nb.length, t)
        node.local_angle = _lerp_ang(na.local_angle, nb.local_angle, t)
        node.thickness = int(round(_lerp(na.thickness, nb.thickness, t)))
        node.scale = _lerp(na.scale, nb.scale, t)
        node.local_x = _lerp(na.local_x, nb.local_x, t)
        node.local_y = _lerp(na.local_y, nb.local_y, t)
    return out


def _interp(a, b, t):
    if isinstance(a, Stickfigure) and isinstance(b, Stickfigure):
        return _interp_stickfigure(a, b, t)
    if isinstance(a, Transform) and isinstance(b, Transform):
        return Transform(_lerp(a.x, b.x, t), _lerp(a.y, b.y, t),
                         _lerp(a.scale, b.scale, t),
                         _lerp(a.rotation, b.rotation, t))
    return a


def _lerp(a, b, t):
    return a + (b - a) * t


def _lerp_ang(a, b, t):
    # shortest-path angle interpolation
    d = ((b - a + 180) % 360) - 180
    return a + d * t
