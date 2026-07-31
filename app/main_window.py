#!/usr/bin/env python3
"""
Desktop animation editor for Stick Nodes-compatible assets.

Features:
  * Multiple characters (layers): add / remove / reorder / show-hide.
  * Frame-by-frame animation with per-frame pose editing + auto-tween.
  * MovieClips (reusable animated figures) + instances.
  * Image sprites + image cut-out rigs (select parts of a photo to animate).
  * Universal import: .nodes, .stk (Pivot 2, best-effort), .zip, images,
    .gif, .mp3  (native .stknds/.nodemc show a friendly notice).
  * Vector overlays: rectangle / ellipse / text.
  * Grid + snap, dark theme, keyboard shortcuts, right-click menu.
  * Project save/load (.snproj); export SVG / PNG / GIF.

Platform: Windows / Linux (Python 3 + PyQt6).
Run:  python -m app.main_window
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFileDialog,
    QMessageBox, QListWidget, QListWidgetItem, QDockWidget, QLabel, QLineEdit,
    QPushButton, QFormLayout, QSpinBox, QDoubleSpinBox, QComboBox, QCheckBox,
    QFrame, QInputDialog, QSizePolicy, QMenu,
)
from PyQt6.QtGui import QPainter, QImage, QColor, QTransform, QContextMenuEvent
from PyQt6.QtCore import Qt, QTimer, QPointF

from sticknodes_compat.model_anim import (
    Project, SceneObject, Limb, Transform,
)
from sticknodes_compat.render_scene import image_matrix
from sticknodes_compat.defaults import default_stickman
from sticknodes_compat import io_nodes, render_svg, render_scene, import_any
from sticknodes_compat.model import (
    NODE_TYPE_NAMES, NODE_ROOT,
    NODE_ROUNDED_SEGMENT, NODE_SEGMENT, NODE_CIRCLE, NODE_TRIANGLE,
    NODE_FILLED_CIRCLE, NODE_ELLIPSE, NODE_TRAPEZOID, NODE_POLYGON,
)
from sticknodes_compat.render_qt import paint_scene

NODE_TYPES = [
    NODE_ROUNDED_SEGMENT, NODE_SEGMENT, NODE_CIRCLE, NODE_TRIANGLE,
    NODE_FILLED_CIRCLE, NODE_ELLIPSE, NODE_TRAPEZOID, NODE_POLYGON,
]

DARK_THEME = """
QMainWindow, QWidget { background:#1e1e22; color:#e6e6e6; }
QDockWidget { background:#26262b; }
QListWidget { background:#2b2b31; border:1px solid #3a3a42; }
QPushButton { background:#3a3a44; border:1px solid #4a4a55; padding:4px 8px; }
QPushButton:hover { background:#4a4a57; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox { background:#2b2b31; border:1px solid #4a4a55; }
QLabel { color:#cfcfcf; }
"""


# --------------------------------------------------------------------------
# Canvas
# --------------------------------------------------------------------------
class SceneCanvas(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.project = None
        self.frame = 0
        self.onion = 0
        self.selected = None          # (obj_index, node_di) or (obj_index, limb_idx as ('L', idx))
        self.show_grid = True
        self.snap = False
        self.grid_size = 40
        self.cutout_mode = False
        self.cutout_obj = None
        self.cutout_points = []       # image-space polygon points
        self.setMinimumSize(500, 400)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Expanding)

    def set_project(self, p):
        self.project = p
        self.selected = None
        self.cutout_mode = False
        self.update()

    def set_frame(self, f):
        self.frame = f
        self.update()

    def set_onion(self, o):
        self.onion = o
        self.update()

    def _snap(self, v):
        return round(v / self.grid_size) * self.grid_size if self.snap else v

    def screen_to_image(self, obj, sx, sy):
        tf = self.project.get_pose(obj, self.frame) or Transform()
        m = image_matrix(Transform(), tf, (0, 0),
                         self.width() / 2, self.height() / 2)
        a, b, c, d, e, f = m
        det = a * d - b * c
        if abs(det) < 1e-6:
            return (0, 0)
        ix = (d * (sx - e) - c * (sy - f)) / det
        iy = (-b * (sx - e) + a * (sy - f)) / det
        return (ix, iy)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.project is None:
            painter.fillRect(0, 0, self.width(), self.height(),
                             Qt.GlobalColor.white)
            return
        paint_scene(painter, self.project, self.frame,
                    self.width(), self.height(), self.onion)
        # grid on top
        if self.show_grid:
            painter.setPen(QColor(120, 120, 140, 60))
            for x in range(0, self.width(), self.grid_size):
                painter.drawLine(x, 0, x, self.height())
            for y in range(0, self.height(), self.grid_size):
                painter.drawLine(0, y, self.width(), y)
        # selection marker
        if self.selected is not None:
            self._draw_selection(painter)
        # cutout in progress
        if self.cutout_mode and len(self.cutout_points) >= 2:
            painter.setPen(QColor(0, 255, 120))
            pts = [QPointF(*self._img_to_screen(p)) for p in self.cutout_points]
            for i in range(len(pts) - 1):
                painter.drawLine(pts[i], pts[i + 1])
            for p in pts:
                painter.drawEllipse(int(p.x()) - 3, int(p.y()) - 3, 6, 6)

    def _img_to_screen(self, p):
        tf = self.project.get_pose(self.cutout_obj, self.frame) or Transform()
        m = image_matrix(Transform(), tf, (0, 0),
                         self.width() / 2, self.height() / 2)
        a, b, c, d, e, f = m
        return (a * p[0] + c * p[1] + e, b * p[0] + d * p[1] + f)

    def _draw_selection(self, painter):
        oi = self.selected[0]
        obj = self.project.objects[oi]
        painter.setPen(QColor(255, 0, 0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if isinstance(self.selected[1], tuple) and self.selected[1][0] == "L":
            limb = obj.limbs[self.selected[1][1]]
            cx, cy = limb.anchor
            X, Y = self._limb_to_screen(obj, limb, cx, cy)
            painter.drawEllipse(int(X) - 6, int(Y) - 6, 12, 12)
        else:
            di = self.selected[1]
            pose = self.project.get_pose(obj, self.frame)
            if pose is not None and di in pose.nodes:
                e = pose.get_global_end(di)
                X, Y = obj.transform.apply(e[0], e[1])
                painter.drawEllipse(int(self.width() / 2 + X) - 6,
                                   int(self.height() / 2 + Y) - 6, 12, 12)

    def _limb_to_screen(self, obj, limb, px, py):
        pose = self.project.get_pose(obj, self.frame)
        base = pose.base if hasattr(pose, "base") else Transform()
        tf = None
        for l, t in pose.limbs:
            if l is limb:
                tf = t
                break
        m = image_matrix(base, tf, limb.anchor,
                         self.width() / 2, self.height() / 2)
        return (m[0] * px + m[2] * py + m[4], m[1] * px + m[3] * py + m[5])

    def mousePressEvent(self, event):
        if self.project is None:
            return
        x, y = event.position().x(), event.position().y()
        if self.cutout_mode and self.cutout_obj is not None:
            if event.button() == Qt.MouseButton.RightButton:
                self.finish_cutout()
                return
            ix, iy = self.screen_to_image(self.cutout_obj, x, y)
            self.cutout_points.append((ix, iy))
            self.update()
            return
        # normal selection
        if event.button() == Qt.MouseButton.LeftButton:
            sel = self._pick(x, y)
            if sel is not None:
                self.selected = sel
                self.update()
                if self.parent_window:
                    self.parent_window.on_selected(sel)

    def finish_cutout(self):
        if len(self.cutout_points) < 3 or self.cutout_obj is None:
            self.cutout_mode = False
            self.cutout_points = []
            return
        cx = sum(p[0] for p in self.cutout_points) / len(self.cutout_points)
        cy = sum(p[1] for p in self.cutout_points) / len(self.cutout_points)
        limb = Limb("part", list(self.cutout_points), (cx, cy),
                    frames=[Transform()])
        obj = self.cutout_obj
        if obj.kind == "image":
            obj.kind = "rig"
            obj.limbs = [limb]
        elif obj.kind == "rig":
            obj.limbs.append(limb)
        self.cutout_points = []
        self.cutout_mode = False
        if self.parent_window:
            self.parent_window.refresh_all()
        self.update()

    def _pick(self, x, y):
        best, best_d = None, 1e9
        for oi, obj in enumerate(self.project.objects):
            if not obj.visible:
                continue
            pose = self.project.get_pose(obj, self.frame)
            if pose is None:
                continue
            if obj.kind == "rig":
                for li, (limb, tf) in enumerate(pose.limbs):
                    X, Y = self._limb_to_screen(obj, limb, *limb.anchor)
                    d = (X - x) ** 2 + (Y - y) ** 2
                    if d < best_d:
                        best_d, best = d, (oi, ("L", li))
                continue
            for di, node in pose.nodes.items():
                if node.node_type == NODE_ROOT:
                    continue
                e = pose.get_global_end(di)
                X, Y = obj.transform.apply(e[0], e[1])
                sx = self.width() / 2 + X
                sy = self.height() / 2 + Y
                d = (sx - x) ** 2 + (sy - y) ** 2
                if d < best_d:
                    best_d, best = d, (oi, di)
        if best is not None and best_d < 400:
            return best
        return None

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.addAction("Delete selected object",
                      lambda: self.parent_window.delete_selected_object())
        menu.addAction("Add frame", lambda: self.parent_window.add_frame())
        menu.addAction("Duplicate frame",
                      lambda: self.parent_window.duplicate_frame())
        menu.addAction("Toggle grid", lambda: self.parent_window.toggle_grid())
        menu.exec(event.globalPos())


# --------------------------------------------------------------------------
# Layers panel
# --------------------------------------------------------------------------
class LayersPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.main = parent
        layout = QVBoxLayout()
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self._sel)
        layout.addWidget(self.list)

        btn_row = QHBoxLayout()
        self.add_btn = QPushButton("+ Figure")
        self.add_btn.setMenu(self._make_add_menu())
        self.imp_btn = QPushButton("Import .nodes")
        self.imp_btn.clicked.connect(self._import)
        btn_row.addWidget(self.add_btn)
        btn_row.addWidget(self.imp_btn)
        layout.addLayout(btn_row)

        row2 = QHBoxLayout()
        self.up = QPushButton("Up"); self.up.clicked.connect(lambda: self._move(-1))
        self.down = QPushButton("Down"); self.down.clicked.connect(lambda: self._move(1))
        self.vis = QPushButton("Show/Hide"); self.vis.clicked.connect(self._vis)
        self.rm = QPushButton("Remove"); self.rm.clicked.connect(self._remove)
        row2.addWidget(self.up); row2.addWidget(self.down)
        row2.addWidget(self.vis); row2.addWidget(self.rm)
        layout.addLayout(row2)
        self.setLayout(layout)

    def _make_add_menu(self):
        m = QMenu(self)
        m.addAction("New default figure", self._new_fig)
        m.addAction("Import image...", self._import_image)
        m.addAction("Add rectangle", self._add_rect)
        m.addAction("Add text", self._add_text)
        m.addAction("Create cut-out from selected image", self._cutout)
        m.addAction("Save selected as MovieClip...", self._save_mc)
        m.addAction("Add MovieClip instance...", self._add_mc)
        return m

    def _new_fig(self):
        self.main.project.add_figure(default_stickman())
        self.main.refresh_all()

    def _import(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Import .nodes", "", "Stick Nodes (*.nodes)")
        if path:
            try:
                self.main.project.import_nodes(path)
                self.main.refresh_all()
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))

    def _import_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Import image", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.webp)")
        if not path:
            return
        try:
            self.main.add_image_from_path(path)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def _add_rect(self):
        self.main.project.add_shape("rect")
        self.main.refresh_all()

    def _add_text(self):
        self.main.project.add_shape("text", text="Text")
        self.main.refresh_all()

    def _cutout(self):
        row = self.list.currentRow()
        if row < 0:
            QMessageBox.information(self, "Info", "Select an image first.")
            return
        obj = self.main.project.objects[row]
        if obj.kind not in ("image", "rig"):
            QMessageBox.information(self, "Info",
                                    "Select an image/sprite object first.")
            return
        self.main.canvas.cutout_obj = obj
        self.main.canvas.cutout_mode = True
        self.main.canvas.cutout_points = []
        QMessageBox.information(
            self, "Cut-out",
            "Click to add polygon points around a body part, then "
            "right-click to finish. Each finished piece becomes an animatable "
            "limb of the rig.")

    def _save_mc(self):
        if not self.main.selected or not isinstance(self.main.selected[1], int):
            QMessageBox.information(self, "Info", "Select a figure node first.")
            return
        oi = self.main.selected[0]
        obj = self.main.project.objects[oi]
        if obj.kind != "figure":
            QMessageBox.information(self, "Info", "Select a figure first.")
            return
        name, ok = QInputDialog.getText(self, "MovieClip name", "Name:")
        if ok and name:
            self.main.project.add_movieclip(name, [f.clone() for f in obj.frames])
            self.main.refresh_all()

    def _add_mc(self):
        names = list(self.main.project.movieclips.keys())
        if not names:
            QMessageBox.information(self, "Info", "No MovieClips yet.")
            return
        name, ok = QInputDialog.getItem(self, "Add MovieClip", "MovieClip:",
                                        names, 0, False)
        if ok and name:
            self.main.project.add_movieclip_instance(name)
            self.main.refresh_all()

    def _sel(self, row):
        if row < 0:
            return
        self.main.selected_obj = row
        self.main.selected = None
        self.main.on_selected((row, None))

    def _remove(self):
        row = self.list.currentRow()
        if row >= 0:
            self.main.project.remove_object(row)
            self.main.selected = None
            self.main.refresh_all()

    def _move(self, d):
        row = self.list.currentRow()
        if row >= 0:
            self.main.project.move_object(row, d)
            self.main.refresh_all()

    def _vis(self):
        row = self.list.currentRow()
        if row >= 0:
            o = self.main.project.objects[row]
            o.visible = not o.visible
            self.main.refresh_all()

    def rebuild(self):
        self.list.blockSignals(True)
        self.list.clear()
        for o in self.main.project.objects:
            tag = {"figure": "fig", "movieclip": "clip",
                   "image": "img", "rig": "rig", "shape": "shp"}.get(o.kind, "?")
            item = QListWidgetItem(f"[{tag}] {o.name}"
                                   + ("" if o.visible else "  (hidden)"))
            self.list.addItem(item)
        self.list.blockSignals(False)


# --------------------------------------------------------------------------
# Properties panel
# --------------------------------------------------------------------------
class PropertiesPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.main = parent
        layout = QFormLayout()
        self.obj_box = QFrame(); obj_l = QFormLayout()
        self.ox = QDoubleSpinBox(); self.ox.setRange(-5000, 5000)
        self.oy = QDoubleSpinBox(); self.oy.setRange(-5000, 5000)
        self.oscale = QDoubleSpinBox(); self.oscale.setRange(0.05, 20)
        self.orot = QDoubleSpinBox(); self.orot.setRange(-360, 360)
        self.ovis = QCheckBox("Visible")
        for w in (self.ox, self.oy, self.oscale, self.orot):
            w.valueChanged.connect(self._apply_obj)
        self.ovis.stateChanged.connect(self._apply_obj)
        obj_l.addRow("Pos X", self.ox); obj_l.addRow("Pos Y", self.oy)
        obj_l.addRow("Scale", self.oscale); obj_l.addRow("Rotation", self.orot)
        obj_l.addRow("", self.ovis)
        self.obj_box.setLayout(obj_l)
        layout.addRow("OBJECT", self.obj_box)

        self.limb_box = QFrame(); lb_l = QFormLayout()
        self.lx = QDoubleSpinBox(); self.lx.setRange(-5000, 5000)
        self.ly = QDoubleSpinBox(); self.ly.setRange(-5000, 5000)
        self.lscale = QDoubleSpinBox(); self.lscale.setRange(0.05, 20)
        self.lrot = QDoubleSpinBox(); self.lrot.setRange(-360, 360)
        for w in (self.lx, self.ly, self.lscale, self.lrot):
            w.valueChanged.connect(self._apply_limb)
        lb_l.addRow("Limb X", self.lx); lb_l.addRow("Limb Y", self.ly)
        lb_l.addRow("Limb Scale", self.lscale)
        lb_l.addRow("Limb Rot", self.lrot)
        self.limb_box.setLayout(lb_l)
        layout.addRow("LIMB", self.limb_box)

        self.node_box = QFrame(); n_l = QFormLayout()
        self.type_cb = QComboBox()
        self.type_cb.addItems([NODE_TYPE_NAMES[t] for t in NODE_TYPES])
        self.nlen = QDoubleSpinBox(); self.nlen.setRange(-2000, 2000)
        self.nang = QDoubleSpinBox(); self.nang.setRange(-360, 360)
        self.nthick = QSpinBox(); self.nthick.setRange(1, 400)
        self.nstatic = QComboBox(); self.nstatic.addItems(["No", "Yes"])
        # QComboBox uses currentIndexChanged; spinboxes use valueChanged
        self.type_cb.currentIndexChanged.connect(self._apply_node)
        self.nlen.valueChanged.connect(self._apply_node)
        self.nang.valueChanged.connect(self._apply_node)
        self.nthick.valueChanged.connect(self._apply_node)
        self.nstatic.currentIndexChanged.connect(self._apply_node)
        n_l.addRow("Type", self.type_cb)
        n_l.addRow("Length", self.nlen)
        n_l.addRow("Angle", self.nang)
        n_l.addRow("Thickness", self.nthick)
        n_l.addRow("Static", self.nstatic)
        self.node_box.setLayout(n_l)
        layout.addRow("NODE", self.node_box)

        self.setLayout(layout)
        self._obj = None
        self._node_di = None
        self._limb = None

    def load_obj(self, obj):
        self._obj = obj
        self._node_di = None
        self._limb = None
        self.ox.setValue(obj.transform.x)
        self.oy.setValue(obj.transform.y)
        self.oscale.setValue(obj.transform.scale)
        self.orot.setValue(obj.transform.rotation)
        self.ovis.setChecked(obj.visible)
        self.node_box.setEnabled(False)
        self.limb_box.setEnabled(False)

    def load_limb(self, obj, limb):
        self._obj = obj
        self._node_di = None
        self._limb = limb
        tf = self._limb_frame(obj, limb)
        self.lx.setValue(tf.x); self.ly.setValue(tf.y)
        self.lscale.setValue(tf.scale); self.lrot.setValue(tf.rotation)
        self.limb_box.setEnabled(True)
        self.node_box.setEnabled(False)

    def load_node(self, obj, di):
        self._obj = obj
        self._node_di = di
        self._limb = None
        self.ox.setValue(obj.transform.x)
        self.oy.setValue(obj.transform.y)
        self.oscale.setValue(obj.transform.scale)
        self.orot.setValue(obj.transform.rotation)
        self.ovis.setChecked(obj.visible)
        pose = self.main.project.get_pose(obj, self.main.current_frame)
        if pose is None or di not in pose.nodes:
            self.node_box.setEnabled(False)
            return
        n = pose.nodes[di]
        self.node_box.setEnabled(True)
        self.type_cb.setCurrentIndex(
            NODE_TYPES.index(n.node_type) if n.node_type in NODE_TYPES else 0)
        self.nlen.setValue(n.length)
        self.nang.setValue(n.local_angle)
        self.nthick.setValue(n.thickness)
        self.nstatic.setCurrentIndex(1 if n.is_static else 0)

    def _limb_frame(self, obj, limb):
        pose = self.main.project.get_pose(obj, self.main.current_frame)
        for l, t in pose.limbs:
            if l is limb:
                return t
        return limb.frames[0]

    def _apply_obj(self, *_):
        if self._obj is None:
            return
        o = self._obj
        o.transform.x = self.ox.value()
        o.transform.y = self.oy.value()
        o.transform.scale = self.oscale.value()
        o.transform.rotation = self.orot.value()
        o.visible = self.ovis.isChecked()
        self.main.canvas.update()
        self.main.layers.rebuild()

    def _apply_limb(self, *_):
        if self._obj is None or self._limb is None:
            return
        tf = self._limb_frame(self._obj, self._limb)
        tf.x = self.lx.value()
        tf.y = self.ly.value()
        tf.scale = self.lscale.value()
        tf.rotation = self.lrot.value()
        self.main.canvas.update()

    def _apply_node(self, *_):
        if self._obj is None or self._node_di is None:
            return
        pose = self.main.project.get_pose(self._obj, self.main.current_frame)
        if pose is None or self._node_di not in pose.nodes:
            return
        n = pose.nodes[self._node_di]
        n.node_type = NODE_TYPES[self.type_cb.currentIndex()]
        n.length = self.nlen.value()
        n.local_angle = self.nang.value()
        n.thickness = self.nthick.value()
        n.is_static = self.nstatic.currentIndex() == 1
        self.main.canvas.update()


# --------------------------------------------------------------------------
# Timeline panel
# --------------------------------------------------------------------------
class TimelinePanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.main = parent
        layout = QVBoxLayout()
        ctrls = QHBoxLayout()
        self.add_f = QPushButton("+ Frame")
        self.dup_f = QPushButton("Duplicate")
        self.del_f = QPushButton("Delete")
        self.tween_f = QPushButton("Tween")
        self.play = QPushButton("Play")
        self.fps = QSpinBox(); self.fps.setRange(1, 60); self.fps.setValue(12)
        self.fps.valueChanged.connect(lambda v: setattr(self.main.project, "fps", v))
        self.onion = QCheckBox("Onion")
        self.onion.stateChanged.connect(
            lambda s: self.main.set_onion(1 if s == 2 else 0))
        for w in (self.add_f, self.dup_f, self.del_f, self.tween_f,
                  self.play, self.fps, self.onion):
            ctrls.addWidget(w)
        layout.addLayout(ctrls)

        self.frames = QListWidget()
        self.frames.setFlow(QListWidget.Flow.LeftToRight)
        self.frames.setFixedHeight(46)
        self.frames.currentRowChanged.connect(self._sel_frame)
        layout.addWidget(self.frames)
        self.setLayout(layout)

    def _sel_frame(self, row):
        if row >= 0:
            self.main.set_frame(row)

    def rebuild(self):
        self.frames.blockSignals(True)
        self.frames.clear()
        for i in range(self.main.project.frame_count):
            self.frames.addItem(QListWidgetItem(f"#{i}"))
        self.frames.blockSignals(False)
        if 0 <= self.main.current_frame < self.main.project.frame_count:
            self.frames.setCurrentRow(self.main.current_frame)


# --------------------------------------------------------------------------
# Main window
# --------------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.project = None
        self.current_frame = 0
        self.onion = 0
        self.selected = None
        self.selected_obj = -1
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)

        self.setWindowTitle("Stick Nodes Clone — Animation Editor (personal)")
        self.resize(1280, 800)

        self.canvas = SceneCanvas(self)
        self.canvas.parent_window = self
        self.setCentralWidget(self.canvas)

        self.layers = LayersPanel(self)
        left = QDockWidget("Layers / Characters", self)
        left.setWidget(self.layers)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, left)

        self.props = PropertiesPanel(self)
        right = QDockWidget("Properties", self)
        right.setWidget(self.props)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, right)

        self.timeline = TimelinePanel(self)
        bottom = QDockWidget("Timeline", self)
        bottom.setWidget(self.timeline)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, bottom)

        self._build_menu()
        self._new()

    def _build_menu(self):
        bar = self.menuBar()
        f = bar.addMenu("File")
        f.addAction("New", self._new)
        f.addAction("Open Project...", self._open_proj)
        f.addAction("Save Project...", self._save_proj)
        f.addSeparator()
        f.addAction("Import Anything...", self._import_any)
        f.addAction("Import Image...", self._import_image)
        f.addSeparator()
        f.addAction("Identify file...", self._identify)
        f.addSeparator()
        f.addAction("Export current frame SVG...", self._exp_svg)
        f.addAction("Export all frames SVG...", self._exp_svg_frames)
        f.addAction("Export PNG sequence...", self._exp_png)
        f.addAction("Export GIF...", self._exp_gif)
        f.addSeparator()
        f.addAction("Exit", self.close)

        e = bar.addMenu("Edit")
        e.addAction("Tween (prev -> current)", self._tween)
        e.addAction("Break Apart selected MovieClip", self._break_apart)
        e.addAction("Delete selected object", self.delete_selected_object)

        v = bar.addMenu("View")
        self.act_grid = v.addAction("Grid", self.toggle_grid)
        self.act_grid.setCheckable(True)
        self.act_grid.setChecked(True)
        self.act_snap = v.addAction("Snap to grid", self.toggle_snap)
        self.act_snap.setCheckable(True)

    # ---- project ops ----
    def _new(self):
        self.project = Project()
        self.project.add_figure(default_stickman(), "Hero")
        self.current_frame = 0
        self.selected = None
        self.canvas.set_project(self.project)
        self.refresh_all()

    def _open_proj(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Project", "", "SN Project (*.snproj)")
        if path:
            try:
                self.project = Project.load(path)
                self.current_frame = 0
                self.selected = None
                self.canvas.set_project(self.project)
                self.refresh_all()
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))

    def _save_proj(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Project", "", "SN Project (*.snproj)")
        if path:
            if not path.endswith(".snproj"):
                path += ".snproj"
            self.project.save(path)

    def _import_any(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Anything", "",
            "All (*.*);;Stick (*.nodes *.stk);;Zip (*.zip);;"
            "Images (*.png *.jpg *.jpeg *.bmp *.webp *.gif);;Audio (*.mp3)")
        if path:
            try:
                added = import_any.import_file(self.project, path)
                # PNG/JPG sizes: re-read with Qt to set w/h
                self._fix_image_sizes()
                self.refresh_all()
                QMessageBox.information(self, "Imported",
                                        "Added: " + ", ".join(added))
            except Exception as e:
                QMessageBox.warning(self, "Import", str(e))

    def _import_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Import image", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.webp)")
        if path:
            self.add_image_from_path(path)

    def _identify(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Identify file", "", "All files (*.*)")
        if not path:
            return
        from sticknodes_compat import identify
        info = identify.identify_file(path)
        QMessageBox.information(self, "Identify", identify.summarize(info))

    def add_image_from_path(self, path):
        with open(path, "rb") as f:
            data = f.read()
        w = h = 0
        # try to get size from Qt
        img = QImage()
        if img.loadFromData(data):
            w, h = img.width(), img.height()
        name = os.path.basename(path)
        self.project.add_image_asset(name, data, w, h)
        self.project.add_image_object(name)
        self.refresh_all()

    def _fix_image_sizes(self):
        for asset in self.project.images.values():
            if asset.width and asset.height:
                continue
            img = QImage()
            if img.loadFromData(asset.data):
                asset.width, asset.height = img.width(), img.height()

    # ---- frame / playback ----
    def set_frame(self, f):
        self.current_frame = f % max(1, self.project.frame_count)
        self.canvas.set_frame(self.current_frame)
        self.timeline.rebuild()
        self._reload_props_for_frame()

    def _tick(self):
        self.set_frame((self.current_frame + 1) % self.project.frame_count)

    def set_onion(self, o):
        self.onion = o
        self.canvas.set_onion(o)

    def add_frame(self):
        self.project.add_frame()
        self.refresh_all()

    def duplicate_frame(self):
        self.project.duplicate_frame(self.current_frame)
        self.refresh_all()

    def delete_frame(self):
        self.project.delete_frame(self.current_frame)
        self.refresh_all()

    def _tween(self):
        if self.current_frame == 0:
            QMessageBox.information(self, "Tween",
                                    "Go to a later frame first, then Tween "
                                    "fills from the previous keyframe.")
            return
        self.project.tween(self.current_frame - 1, self.current_frame)
        self.refresh_all()

    def _break_apart(self):
        sel = self.selected
        if sel is not None and isinstance(sel[1], int):
            oi = sel[0]
            obj = self.project.objects[oi]
            if obj.kind == "movieclip":
                self.project.break_apart_movieclip(clip_name=obj.clip_name)
                self.refresh_all()
                QMessageBox.information(
                    self, "Break Apart",
                    f"MovieClip '{obj.clip_name}' expanded into an editable "
                    f"multi-frame figure on the canvas.")
                return
        QMessageBox.information(self, "Break Apart",
                                "Select a MovieClip instance first "
                                "(click one in the Layers list).")

    def toggle_grid(self):
        self.canvas.show_grid = not self.canvas.show_grid
        self.act_grid.setChecked(self.canvas.show_grid)
        self.canvas.update()

    def toggle_snap(self):
        self.canvas.snap = not self.canvas.snap
        self.act_snap.setChecked(self.canvas.snap)

    # ---- selection wiring ----
    def on_selected(self, sel):
        self.selected = sel
        if sel is None:
            return
        oi = sel[0]
        obj = self.project.objects[oi]
        if isinstance(sel[1], tuple) and sel[1][0] == "L":
            self.props.load_limb(obj, obj.limbs[sel[1][1]])
        elif isinstance(sel[1], int):
            self.props.load_node(obj, sel[1])
        else:
            self.props.load_obj(obj)

    def delete_selected_object(self):
        if self.selected_obj >= 0:
            self.project.remove_object(self.selected_obj)
            self.selected = None
            self.refresh_all()

    # ---- refresh ----
    def refresh_all(self):
        self.layers.rebuild()
        if self.current_frame >= self.project.frame_count:
            self.current_frame = 0
        self.timeline.rebuild()
        self.canvas.update()
        if 0 <= self.selected_obj < len(self.project.objects):
            self.layers.list.setCurrentRow(self.selected_obj)

    def _reload_props_for_frame(self):
        if self.selected is not None:
            self.on_selected(self.selected)

    # ---- export ----
    def _render_frame_to_image(self, frame, w, h):
        img = QImage(w, h, QImage.Format.Format_ARGB32)
        img.fill(QColor(self.project.background))
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint_scene(p, self.project, frame, w, h, 0)
        p.end()
        return img

    def _exp_svg(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export SVG", "", "SVG (*.svg)")
        if path:
            if not path.endswith(".svg"):
                path += ".svg"
            svg = render_scene.render_scene_svg(
                self.project, self.current_frame,
                background=self.project.background)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(svg)

    def _exp_svg_frames(self):
        d = QFileDialog.getExistingDirectory(self, "Export SVG frames")
        if d:
            for f in range(self.project.frame_count):
                svg = render_scene.render_scene_svg(
                    self.project, f, background=self.project.background)
                with open(os.path.join(d, f"frame_{f:03d}.svg"),
                          "w", encoding="utf-8") as fh:
                    fh.write(svg)

    def _exp_png(self):
        d = QFileDialog.getExistingDirectory(self, "Export PNG sequence")
        if not d:
            return
        w, h = self.project.width, self.project.height
        for f in range(self.project.frame_count):
            self._render_frame_to_image(f, w, h).save(
                os.path.join(d, f"frame_{f:03d}.png"))

    def _exp_gif(self):
        d = QFileDialog.getExistingDirectory(self, "Export GIF")
        if not d:
            return
        try:
            from PIL import Image
        except Exception:
            QMessageBox.critical(self, "Missing dependency",
                                 "Pillow is required for GIF export.")
            return
        w, h = self.project.width, self.project.height
        tmp = tempfile.mkdtemp()
        paths = []
        for f in range(self.project.frame_count):
            img = self._render_frame_to_image(f, w, h)
            p = os.path.join(tmp, f"f{f:03d}.png")
            img.save(p)
            paths.append(p)
        frames = [Image.open(p).convert("RGB") for p in paths]
        out = os.path.join(d, "animation.gif")
        frames[0].save(out, save_all=True, append_images=frames[1:],
                       duration=int(1000 / max(1, self.project.fps)), loop=0)
        QMessageBox.information(self, "Exported", f"Saved {out}")

    # ---- keyboard shortcuts ----
    def keyPressEvent(self, event):
        k = event.key()
        if k == Qt.Key.Key_Space:
            self.toggle_play()
        elif k == Qt.Key.Key_Left:
            self.set_frame(self.current_frame - 1)
        elif k == Qt.Key.Key_Right:
            self.set_frame(self.current_frame + 1)
        elif k == Qt.Key.Key_Delete:
            self.delete_selected_object()
        elif k == Qt.Key.Key_G:
            self.toggle_grid()
        elif k == Qt.Key.Key_S and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self._save_proj()
        else:
            super().keyPressEvent(event)

    def toggle_play(self):
        if self.timer.isActive():
            self.timer.stop()
            self.timeline.play.setText("Play")
        else:
            self.timer.setInterval(int(1000 / max(1, self.project.fps)))
            self.timer.start()
            self.timeline.play.setText("Stop")


def run():
    app = QApplication(sys.argv)
    app.setStyleSheet(DARK_THEME)
    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    run()
