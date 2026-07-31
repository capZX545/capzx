"""
Render an animation Project (multiple characters + frames + movieclips + images).

`iter_scene_primitives` is the single source of truth consumed by both the
SVG renderer and the Qt painter, so on-screen and exported output match.
"""

import base64
import math

from .model import (
    NODE_ROOT, NODE_SEGMENT, NODE_ROUNDED_SEGMENT, NODE_CIRCLE,
    NODE_FILLED_CIRCLE, NODE_ELLIPSE, NODE_TRIANGLE, NODE_TRAPEZOID,
    NODE_POLYGON,
)
from .model_anim import Transform


def _node_color(pose, node):
    c = node.color if node.use_segment_color else pose.color
    return (c.red, c.green, c.blue)


def image_matrix(base, limb_tf, anchor, cx, cy):
    """Return SVG affine (a,b,c,d,e,f) mapping image pixels -> screen."""
    ax, ay = anchor

    def pipe(px, py):
        rx = (px - ax) * limb_tf.scale
        ry = (py - ay) * limb_tf.scale
        a = math.radians(limb_tf.rotation)
        c, s = math.cos(a), math.sin(a)
        X1 = rx * c - ry * s + ax + limb_tf.x
        Y1 = rx * s + ry * c + ay + limb_tf.y
        bx, by = base.apply(X1, Y1)
        return (cx + bx, cy + by)

    p0 = pipe(0, 0)
    pX = pipe(1, 0)
    pY = pipe(0, 1)
    e, f = p0
    return (pX[0] - e, pX[1] - f, pY[0] - e, pY[1] - f, e, f)


def iter_scene_primitives(project, frame, width, height, onion=0):
    cx, cy = width / 2.0, height / 2.0

    def tf_point(obj, px, py):
        X, Y = obj.transform.apply(px, py)
        return (cx + X, cy + Y)

    def emit(obj, pose, alpha):
        for di, node in pose.nodes.items():
            if node.node_type == NODE_ROOT:
                continue
            s = pose.get_global_start(di)
            e = pose.get_global_end(di)
            ts = tf_point(obj, s[0], s[1])
            te = tf_point(obj, e[0], e[1])
            r, g, b = _node_color(pose, node)
            t = max(node.thickness, 1)
            if node.node_type in (NODE_SEGMENT, NODE_ROUNDED_SEGMENT):
                yield {"shape": "line", "points": [ts, te],
                       "color": (r, g, b), "alpha": alpha, "thickness": t,
                       "round": node.node_type == NODE_ROUNDED_SEGMENT}
            elif node.node_type in (NODE_CIRCLE, NODE_FILLED_CIRCLE, NODE_ELLIPSE):
                rad = t / 2.0
                yield {"shape": "circle", "center": te, "radius": rad,
                       "color": (r, g, b), "alpha": alpha,
                       "fill": node.node_type == NODE_FILLED_CIRCLE}
            elif node.node_type == NODE_TRIANGLE:
                h = t / 2.0
                yield {"shape": "polygon",
                       "points": [(ts[0], ts[1] - h), (ts[0], ts[1] + h), te],
                       "color": (r, g, b), "alpha": alpha}
            elif node.node_type in (NODE_TRAPEZOID, NODE_POLYGON):
                h = t / 2.0
                yield {"shape": "polygon",
                       "points": [(ts[0] - h, ts[1]), (ts[0] + h, ts[1]),
                                 (te[0] + h, te[1]), (te[0] - h, te[1])],
                       "color": (r, g, b), "alpha": alpha}
            else:
                yield {"shape": "line", "points": [ts, te],
                       "color": (r, g, b), "alpha": alpha, "thickness": t,
                       "round": True}
        for pf in pose.polyfills:
            pts = []
            anchor = pf.anchor_node_draw_index
            if anchor in pose.nodes:
                a = pose.get_global_end(anchor)
                pts.append(tf_point(obj, a[0], a[1]))
            for idx in pf.attached_node_draw_indices:
                if idx in pose.nodes:
                    a = pose.get_global_end(idx)
                    pts.append(tf_point(obj, a[0], a[1]))
            if len(pts) >= 3:
                c = pf.color
                yield {"shape": "polygon", "points": pts,
                       "color": (c.red, c.green, c.blue),
                       "alpha": alpha * 0.85, "polyfill": True}

    def emit_raster(obj, asset, matrix, polygon, alpha):
        if polygon:
            poly = [(matrix[0] * x + matrix[2] * y + matrix[4],
                     matrix[1] * x + matrix[3] * y + matrix[5])
                    for (x, y) in polygon]
        else:
            poly = None
        yield {"shape": "raster" if poly is None else "raster_clip",
               "image": asset, "matrix": matrix, "polygon": poly,
               "alpha": alpha}

    for obj in sorted(project.objects, key=lambda o: o.z):
        if not obj.visible:
            continue
        asset = project.images.get(obj.image_name) if obj.image_name else None

        if obj.kind == "image":
            if asset is None:
                continue
            tf = project.get_pose(obj, frame) or Transform()
            poly = [(0, 0), (asset.width, 0),
                    (asset.width, asset.height), (0, asset.height)]
            m = image_matrix(Transform(), tf, (0, 0), cx, cy)
            yield from emit_raster(obj, asset, m, poly, obj.opacity)
            if onion > 0:
                for off in (-1, 1):
                    tf2 = project.get_pose(obj, frame + off)
                    if tf2:
                        m2 = image_matrix(Transform(), tf2, (0, 0), cx, cy)
                        yield from emit_raster(obj, asset, m2, poly,
                                               obj.opacity * 0.2)
            continue

        if obj.kind == "rig":
            if asset is None:
                continue
            pose = project.get_pose(obj, frame)
            if pose is None:
                continue
            for limb, tf in pose.limbs:
                m = image_matrix(pose.base, tf, limb.anchor, cx, cy)
                yield from emit_raster(obj, asset, m, list(limb.polygon),
                                      obj.opacity)
            if onion > 0:
                rp2 = project.get_pose(obj, frame + off) if False else None
                for off in (-1, 1):
                    rp2 = project.get_pose(obj, frame + off)
                    if rp2:
                        for j, (limb, tf2) in enumerate(rp2.limbs):
                            m2 = image_matrix(pose.base, tf2, limb.anchor, cx, cy)
                            yield from emit_raster(obj, asset, m2,
                                                  list(limb.polygon),
                                                  obj.opacity * 0.2)
            continue

        if obj.kind == "shape":
            tf = project.get_pose(obj, frame) or Transform()
            m = image_matrix(Transform(), tf, (0, 0), cx, cy)
            yield {"shape": "vector", "vtype": obj.shape_type, "rect": obj.rect,
                   "text": obj.text, "color": obj.color, "matrix": m,
                   "alpha": obj.opacity}
            if onion > 0:
                for off in (-1, 1):
                    tf2 = project.get_pose(obj, frame + off)
                    if tf2:
                        m2 = image_matrix(Transform(), tf2, (0, 0), cx, cy)
                        yield {"shape": "vector", "vtype": obj.shape_type,
                               "rect": obj.rect, "text": obj.text,
                               "color": obj.color, "matrix": m2,
                               "alpha": obj.opacity * 0.2}
            continue

        # figure / movieclip
        pose = project.get_pose(obj, frame)
        if pose is None:
            continue
        yield from emit(obj, pose, obj.opacity)
        if onion > 0:
            for off in (-1, 1):
                p2 = project.get_pose(obj, frame + off)
                if p2 is not None:
                    yield from emit(obj, p2, obj.opacity * 0.2)


def _img_data_uri(asset):
    b64 = base64.b64encode(asset.data).decode()
    return f"data:{asset.mime};base64,{b64}"


def render_scene_svg(project, frame, width=None, height=None, onion=0,
                      background=None):
    w = width or project.width
    h = height or project.height
    bg = background or project.background
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" '
             f'xmlns:xlink="http://www.w3.org/1999/xlink" '
             f'viewBox="0 0 {w} {h}" width="{w}" height="{h}">']
    parts.append(f'<rect x="0" y="0" width="{w}" height="{h}" fill="{bg}"/>')
    clip_id = 0
    for p in iter_scene_primitives(project, frame, w, h, onion):
        a = p["alpha"]
        if p["shape"] in ("line", "circle", "polygon"):
            col = "#%02X%02X%02X" % p["color"]
            if p["shape"] == "line":
                cap = "round" if p.get("round") else "butt"
                parts.append(
                    f'<line x1="{p["points"][0][0]:.2f}" y1="{p["points"][0][1]:.2f}" '
                    f'x2="{p["points"][1][0]:.2f}" y2="{p["points"][1][1]:.2f}" '
                    f'stroke="{col}" stroke-width="{p["thickness"]:.2f}" '
                    f'stroke-linecap="{cap}" stroke-opacity="{a:.3f}"/>')
            elif p["shape"] == "circle":
                fill = col if p["fill"] else "none"
                parts.append(
                    f'<circle cx="{p["center"][0]:.2f}" cy="{p["center"][1]:.2f}" '
                    f'r="{p["radius"]:.2f}" fill="{fill}" stroke="{col}" '
                    f'stroke-width="2" fill-opacity="{a:.3f}" '
                    f'stroke-opacity="{a:.3f}"/>')
            else:
                pts = " ".join(f"{x:.2f},{y:.2f}" for x, y in p["points"])
                parts.append(
                    f'<polygon points="{pts}" fill="{col}" '
                    f'fill-opacity="{a:.3f}" stroke="{col}" '
                    f'stroke-opacity="{a:.3f}"/>')
        elif p["shape"] in ("raster", "raster_clip"):
            asset = p["image"]
            uri = _img_data_uri(asset)
            a_, b_, c_, d_, e_, f_ = p["matrix"]
            transform = f"matrix({a_:.4f},{b_:.4f},{c_:.4f},{d_:.4f},{e_:.2f},{f_:.2f})"
            if p["shape"] == "raster_clip" and p["polygon"]:
                cid = f"cp{clip_id}"; clip_id += 1
                pp = " ".join(f"{x:.2f},{y:.2f}" for x, y in p["polygon"])
                parts.append(f'<clipPath id="{cid}"><polygon points="{pp}"/>'
                             f'</clipPath>')
                parts.append(
                    f'<image xlink:href="{uri}" x="0" y="0" '
                    f'width="{asset.width}" height="{asset.height}" '
                    f'transform="{transform}" clip-path="url(#{cid})" '
                    f'opacity="{a:.3f}"/>')
            else:
                parts.append(
                    f'<image xlink:href="{uri}" x="0" y="0" '
                    f'width="{asset.width}" height="{asset.height}" '
                    f'transform="{transform}" opacity="{a:.3f}"/>')
        elif p["shape"] == "vector":
            a_, b_, c_, d_, e_, f_ = p["matrix"]
            transform = f"matrix({a_:.4f},{b_:.4f},{c_:.4f},{d_:.4f},{e_:.2f},{f_:.2f})"
            col = p["color"]
            x, y, w, h = p["rect"]
            if p["vtype"] == "ellipse":
                parts.append(
                    f'<ellipse cx="{x + w/2:.2f}" cy="{y + h/2:.2f}" '
                    f'rx="{w/2:.2f}" ry="{h/2:.2f}" fill="{col}" '
                    f'transform="{transform}" opacity="{a:.3f}"/>')
            elif p["vtype"] == "text":
                parts.append(
                    f'<text x="{x:.2f}" y="{y + h:.2f}" fill="{col}" '
                    f'font-size="{h:.1f}" transform="{transform}" '
                    f'opacity="{a:.3f}">{p["text"]}</text>')
            else:
                parts.append(
                    f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" '
                    f'height="{h:.2f}" fill="{col}" transform="{transform}" '
                    f'opacity="{a:.3f}"/>')
    parts.append("</svg>")
    return "\n".join(parts)
