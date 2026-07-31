"""
File identification: tell what a Stick Nodes asset file actually is, and list
the figures contained inside it.

Detection strategy:
  * `.snproj` (our own project)  -> parsed, full inventory reported.
  * any file that parses as a `.nodes` Stickfigure (including some `.nodemc`
    files that are just unwrapped/renamed figures) -> reported as a figure.
  * `.stknds` / `.nodemc` native formats -> recognized by extension; reported
    as "native, not documented" with a friendly note (we cannot parse their
    proprietary bytes, but we recognize them and explain the workaround).
  * `.stk`, images, `.mp3`, `.zip` -> recognized by extension/content.

This powers both the "Identify" tool and the import dispatcher, so the app
never crashes on an unknown file.
"""

import json
import os

from . import io_nodes
from .model_anim import Project


def identify_file(path):
    ext = os.path.splitext(path)[1].lower()
    info = {"path": path, "name": os.path.basename(path), "ext": ext,
            "type": None, "loadable": False, "note": "", "details": {}}
    try:
        with open(path, "rb") as f:
            data = f.read()
    except Exception as e:
        info["note"] = f"Cannot read file: {e}"
        return info

    # 1. our own project
    if ext == ".snproj":
        try:
            p = Project.from_dict(json.loads(data.decode("utf-8")))
            info.update({"type": "project (SNClone .snproj)",
                         "loadable": True, "details": inventory(p)})
            return info
        except Exception as e:
            info["note"] = f"Project file could not be parsed: {e}"

    # 2. try to parse as a Stickfigure (works for .nodes and some .nodemc)
    try:
        sf = io_nodes.read_stickfigure(data)
        info["type"] = "figure (stickfigure)"
        info["loadable"] = True
        info["details"] = {"version": sf.version, "build": sf.build,
                          "nodes": len(sf.nodes),
                          "polyfills": len(sf.polyfills)}
        if ext == ".nodemc":
            info["note"] = ("Parsed successfully as a stickfigure despite the "
                            ".nodemc extension (likely an unwrapped/rename). "
                            "Imported as a figure.")
        return info
    except Exception:
        pass

    # 3. by extension
    if ext == ".nodemc":
        info["type"] = "movieclip (native .nodemc)"
        info["loadable"] = False
        info["note"] = ("Stick Nodes' native movieclip format is not publicly "
                        "documented, so it cannot be parsed here. Open it in "
                        "Stick Nodes and export the figure inside as a .nodes "
                        "file - that imports fully.")
        return info
    if ext == ".stknds":
        info["type"] = "project (native .stknds)"
        info["loadable"] = False
        info["note"] = ("Stick Nodes' native project format is not publicly "
                        "documented. Use our .snproj (Save Project) to load "
                        "projects here.")
        return info
    if ext == ".stk":
        info["type"] = "figure (Pivot 2 .stk, best-effort)"
        info["loadable"] = "import"
        info["note"] = "Import with 'Import Anything' to attempt conversion."
        return info
    if ext in (".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gif"):
        info["type"] = "image"
        info["loadable"] = "import"
        return info
    if ext == ".mp3":
        info["type"] = "audio"
        info["loadable"] = "import"
        return info
    if ext == ".zip":
        info["type"] = "archive (zip bundle)"
        info["loadable"] = "import"
        info["note"] = "Extract and import each contained asset."
        return info
    info["type"] = "unknown"
    info["note"] = "Unrecognized file type."
    return info


def inventory(project):
    inv = {"frame_count": project.frame_count,
           "object_count": len(project.objects),
           "figures": [], "movieclips": list(project.movieclips.keys()),
           "images": list(project.images.keys()), "audio": len(project.audio)}
    for o in project.objects:
        n = None
        if o.kind == "figure" and o.frames:
            n = len(o.frames[0].nodes)
        inv["figures"].append({"name": o.name, "kind": o.kind, "nodes": n})
    return inv


def summarize(info):
    lines = [
        f"File : {info['name']}  ({info['ext']})",
        f"Type : {info['type']}",
        f"Loadable: {info['loadable']}",
    ]
    if info.get("details"):
        lines.append("Details: " + json.dumps(info["details"], ensure_ascii=False))
    if info.get("note"):
        lines.append("Note: " + info["note"])
    return "\n".join(lines)
