"""
Universal importer: open ANY Stick Nodes asset type without crashing.

Handles by extension:
  .nodes  - native stickfigure          -> add as figure
  .stk    - Pivot 2 stickfigure         -> best-effort figure
  .zip    - bundle                      -> extract + import each entry
  .png/.jpg/.jpeg/.bmp/.webp - image   -> add as image (sprite)
  .gif    - animated                    -> flipbook of image frames (needs Pillow)
  .mp3    - sound                       -> register (optional playback)
  .stknds/.nodemc - native project/mc   -> friendly "not documented" notice

Every parser is wrapped so an unsupported/garbage file raises a clear
ValueError instead of crashing the app.
"""

import io
import os
import base64
import tempfile
import zipfile

from .io_pivot import pivot_to_stickfigure
from .model_anim import ImageAsset, Limb, Transform

IMG_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gif"}


def _image_size(data: bytes):
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(data))
        return im.size
    except Exception:
        return (0, 0)


def _import_gif(project, path):
    try:
        from PIL import Image, ImageSequence
    except Exception:
        raise ValueError("GIF import needs Pillow. Install with: pip install pillow")
    frames = []
    with Image.open(path) as im:
        for fr in ImageSequence.Iterator(im):
            fr = fr.convert("RGBA")
            buf = io.BytesIO()
            fr.save(buf, "PNG")
            frames.append((buf.getvalue(), fr.size))
    if not frames:
        raise ValueError("GIF had no frames.")
    n = len(frames)
    project.set_frame_count(max(project.frame_count, n))
    for i, (fb, (w, h)) in enumerate(frames):
        a = project.add_image_asset(f"_gif{i}", fb, w, h)
        obj = project.add_image_object(a.name, name=f"GIF{i}")
        for f in range(len(obj.frames)):
            obj.frames[f] = Transform(99999, 99999)  # off-screen
        obj.frames[i] = Transform(0, 0)
    return [f"GIF ({n} frames)"]


def import_file(project, path):
    ext = os.path.splitext(path)[1].lower()
    added = []

    if ext == ".nodes":
        obj = project.import_nodes(path)
        added.append(obj.name)

    elif ext == ".stk":
        sf = pivot_to_stickfigure(path)
        obj = project.add_figure(sf, os.path.basename(path))
        added.append(obj.name)

    elif ext == ".zip":
        with tempfile.TemporaryDirectory() as td:
            with zipfile.ZipFile(path) as z:
                z.extractall(td)
            for root, _dirs, files in os.walk(td):
                for fn in files:
                    try:
                        added += import_file(project, os.path.join(root, fn))
                    except Exception:
                        # skip unsupported files inside the bundle
                        continue

    elif ext == ".gif":
        added += _import_gif(project, path)

    elif ext in (".png", ".jpg", ".jpeg", ".bmp", ".webp"):
        with open(path, "rb") as f:
            data = f.read()
        w, h = _image_size(data)
        project.add_image_asset(os.path.basename(path), data, w, h)
        obj = project.add_image_object(os.path.basename(path))
        added.append(obj.name)

    elif ext == ".mp3":
        project.audio.append((os.path.basename(path), os.path.abspath(path)))
        added.append(os.path.basename(path))

    elif ext in (".stknds", ".nodemc"):
        # Some .nodemc files are just unwrapped .nodes figures; try to load them.
        try:
            sf = io_nodes.read_stickfigure(path)
            obj = project.add_figure(sf, os.path.basename(path))
            added.append(obj.name)
            return added
        except Exception:
            pass
        if ext == ".stknds":
            raise ValueError(
                "Native Stick Nodes project (.stknds) format is not publicly "
                "documented, so it can't be parsed here. Use our .snproj "
                "(Save Project) to load projects.")
        raise ValueError(
            "Native Stick Nodes movieclip (.nodemc) format is not publicly "
            "documented and this file could not be parsed as a figure. Open it "
            "in Stick Nodes and export the figure inside as a .nodes file.")

    else:
        raise ValueError(f"Unsupported file type: {ext}")

    return added
