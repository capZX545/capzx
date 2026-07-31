"""
Qt (QPainter) renderer for a Stickfigure.

Reuses the exact same geometry math as the model so the on-screen figure
matches the SVG/export output.
"""

from .model import (
    NODE_ROOT, NODE_SEGMENT, NODE_ROUNDED_SEGMENT, NODE_CIRCLE,
    NODE_FILLED_CIRCLE, NODE_ELLIPSE, NODE_TRIANGLE, NODE_TRAPEZOID,
    NODE_POLYGON, COLOR_DEFAULT,
)


def _color(sf, node):
    from .model import Color
    c = node.color if node.use_segment_color else sf.color
    return (c.red, c.green, c.blue)


def paint(painter, sf, width, height, selected=None):
    """Paint the whole figure fit into (width, height)."""
    import math
    # bounds
    xs, ys = [], []
    for di, node in sf.nodes.items():
        if node.node_type == NODE_ROOT:
            continue
        s = sf.get_global_start(di)
        e = sf.get_global_end(di)
        xs += [s[0], e[0]]
        ys += [s[1], e[1]]
        if node.node_type in (NODE_CIRCLE, NODE_FILLED_CIRCLE, NODE_ELLIPSE):
            r = max(node.thickness, 1) / 2.0
            xs += [e[0] - r, e[0] + r]
            ys += [e[1] - r, e[1] + r]
    if not xs:
        xs, ys = [-100, 100], [-100, 100]
    minx, maxx = min(xs), max(xs)
    miny, maxy = min(ys), max(ys)
    pad = 40
    minx -= pad; maxx += pad; miny -= pad; maxy += pad
    vbw = max(maxx - minx, 1.0)
    vbh = max(maxy - miny, 1.0)
    sxz = width / vbw
    syz = height / vbh
    z = min(sxz, syz)

    def tx(x):
        return (x - minx) * z + (width - vbw * z) / 2.0

    def ty(y):
        return (y - miny) * z + (height - vbh * z) / 2.0

    from PyQt6.QtGui import QColor, QPen, QBrush
    from PyQt6.QtCore import Qt

    painter.fillRect(0, 0, width, height, QColor(255, 255, 255))

    for di, node in sf.nodes.items():
        if node.node_type == NODE_ROOT:
            continue
        s = sf.get_global_start(di)
        e = sf.get_global_end(di)
        r, g, b = _color(sf, node)
        col = QColor(r, g, b)
        t = max(node.thickness * z, 1.0)

        if node.node_type in (NODE_SEGMENT, NODE_ROUNDED_SEGMENT):
            pen = QPen(col, t)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap
                           if node.node_type == NODE_ROUNDED_SEGMENT
                           else Qt.PenCapStyle.FlatCap)
            painter.setPen(pen)
            painter.drawLine(tx(s[0]), ty(s[1]), tx(e[0]), ty(e[1]))
        elif node.node_type in (NODE_CIRCLE, NODE_FILLED_CIRCLE, NODE_ELLIPSE):
            rad = t / 2.0
            pen = QPen(col, max(2 * z, 1.0))
            if node.node_type == NODE_FILLED_CIRCLE:
                painter.setBrush(QBrush(col))
                painter.setPen(pen)
            else:
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(pen)
            painter.drawEllipse(tx(e[0]) - rad, ty(e[1]) - rad, rad * 2, rad * 2)
        elif node.node_type == NODE_TRIANGLE:
            h = t / 2.0
            pen = QPen(col, max(2 * z, 1.0))
            painter.setBrush(QBrush(col))
            painter.setPen(pen)
            pts = [
                (tx(s[0]), ty(s[1] - h)), (tx(s[0]), ty(s[1] + h)),
                (tx(e[0]), ty(e[1])),
            ]
            from PyQt6.QtGui import QPolygonF
            from PyQt6.QtCore import QPointF
            painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))
        elif node.node_type in (NODE_TRAPEZOID, NODE_POLYGON):
            h = t / 2.0
            pen = QPen(col, max(2 * z, 1.0))
            painter.setBrush(QBrush(col))
            painter.setPen(pen)
            from PyQt6.QtGui import QPolygonF
            from PyQt6.QtCore import QPointF
            pts = [
                (tx(s[0] - h), ty(s[1])), (tx(s[0] + h), ty(s[1])),
                (tx(e[0] + h), ty(e[1])), (tx(e[0] - h), ty(e[1])),
            ]
            painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))
        else:
            pen = QPen(col, t)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawLine(tx(s[0]), ty(s[1]), tx(e[0]), ty(e[1]))

        if selected is not None and di == selected:
            from PyQt6.QtGui import QColor
            painter.setPen(QPen(QColor(255, 0, 0), max(2 * z, 1.5)))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(tx(e[0]) - 5, ty(e[1]) - 5, 10, 10)


def paint_scene(painter, project, frame, width, height, onion=0):
    """Paint the whole animated scene (all characters) at `frame`."""
    from PyQt6.QtGui import (QColor, QPen, QBrush, QPolygonF, QPixmap,
                             QTransform, QPainterPath, QByteArray)
    from PyQt6.QtCore import Qt, QPointF

    painter.fillRect(0, 0, width, height, QColor(project.background))

    for p in __import__("sticknodes_compat.render_scene",
                        fromlist=["iter_scene_primitives"]
                        ).iter_scene_primitives(project, frame, width, height, onion):
        r, g, b = p["color"]
        col = QColor(r, g, b, int(max(0.0, min(1.0, p["alpha"])) * 255))
        if p["shape"] == "line":
            pen = QPen(col, max(p["thickness"], 1.0))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap
                           if p.get("round") else Qt.PenCapStyle.FlatCap)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawLine(p["points"][0][0], p["points"][0][1],
                             p["points"][1][0], p["points"][1][1])
        elif p["shape"] == "circle":
            rad = p["radius"]
            if p["fill"]:
                painter.setBrush(QBrush(col))
            else:
                painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(col, 2))
            painter.drawEllipse(p["center"][0] - rad, p["center"][1] - rad,
                                rad * 2, rad * 2)
        elif p["shape"] == "polygon":
            pts = [QPointF(x, y) for x, y in p["points"]]
            painter.setBrush(QBrush(col))
            painter.setPen(QPen(col, 1))
            painter.drawPolygon(QPolygonF(pts))
        elif p["shape"] in ("raster", "raster_clip"):
            pm = QPixmap()
            pm.loadFromData(QByteArray(p["image"].data))
            if pm.isNull():
                return
            a_, b_, c_, d_, e_, f_ = p["matrix"]
            tr = QTransform(a_, b_, c_, d_, e_, f_)
            painter.save()
            if p["shape"] == "raster_clip" and p["polygon"]:
                path = QPainterPath()
                path.addPolygon(QPolygonF([QPointF(x, y) for x, y in p["polygon"]]))
                painter.setClipPath(path)
            painter.setOpacity(p["alpha"])
            painter.setTransform(tr)
            painter.drawPixmap(0, 0, pm)
            painter.restore()
        elif p["shape"] == "vector":
            a_, b_, c_, d_, e_, f_ = p["matrix"]
            tr = QTransform(a_, b_, c_, d_, e_, f_)
            painter.save()
            painter.setOpacity(p["alpha"])
            painter.setTransform(tr)
            col = QColor(p["color"])
            x, y, w, h = p["rect"]
            if p["vtype"] == "ellipse":
                painter.setBrush(QBrush(col))
                painter.setPen(QPen(col))
                painter.drawEllipse(int(x), int(y), int(w), int(h))
            elif p["vtype"] == "text":
                painter.setPen(QPen(col))
                painter.drawText(int(x), int(y + h), p["text"])
            else:
                painter.setBrush(QBrush(col))
                painter.setPen(QPen(col))
                painter.drawRect(int(x), int(y), int(w), int(h))
            painter.restore()
