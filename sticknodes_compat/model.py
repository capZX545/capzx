"""
Data model for Stick Nodes `.nodes` stickfigures.

This is a clean-room, from-scratch implementation of the Stick Nodes asset
format, reverse-engineered from the publicly documented binary layout
(referenced via the MIT-licensed `sticknodes-rs` project). It is NOT a copy of
Stick Nodes' proprietary source code.

Coordinate / color conventions follow the original app:
  * Colors are stored little-endian as (alpha, blue, green, red) bytes.
  * Node angles are in DEGREES; segment endpoints are computed with standard
    trig (x = length*cos, y = length*sin).
"""

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional

# --------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------

# Highest version/build this implementation intentionally supports. Files
# newer than this are treated as zlib-compressed (matching the reference lib).
SUPPORTED_APP_VERSION = 423   # 4.2.3
SUPPORTED_APP_BUILD = 72

# NodeType (stored as i8)
NODE_ROOT = -1
NODE_ROUNDED_SEGMENT = 0
NODE_SEGMENT = 1
NODE_CIRCLE = 2
NODE_TRIANGLE = 3
NODE_FILLED_CIRCLE = 4
NODE_ELLIPSE = 5
NODE_TRAPEZOID = 6
NODE_POLYGON = 7

NODE_TYPE_NAMES = {
    NODE_ROOT: "RootNode",
    NODE_ROUNDED_SEGMENT: "RoundedSegment",
    NODE_SEGMENT: "Segment",
    NODE_CIRCLE: "Circle",
    NODE_TRIANGLE: "Triangle",
    NODE_FILLED_CIRCLE: "FilledCircle",
    NODE_ELLIPSE: "Ellipse",
    NODE_TRAPEZOID: "Trapezoid",
    NODE_POLYGON: "Polygon",
}

# GradientMode (i8)
GRAD_SIDEWAYS = 0
GRAD_NORMAL = 1

# AngleLockMode (i8)
ANGLE_LOCK_NONE = 0
ANGLE_LOCK_ABSOLUTE = 1
ANGLE_LOCK_RELATIVE = 2

# TriangleType (i8)
TRI_ISOCELES = 0
TRI_RIGHT = 1

# ConnectorMethod (i8)
CONNECTOR_BY_PERCENT = 0
CONNECTOR_BY_VALUE = 1


# --------------------------------------------------------------------------
# Color  (ABGR byte order, matching the file layout)
# --------------------------------------------------------------------------

class Color:
    __slots__ = ("alpha", "blue", "green", "red")

    def __init__(self, red=0, green=0, blue=0, alpha=255):
        # accept both (red,green,blue,alpha) and keyword forms
        self.red = red
        self.green = green
        self.blue = blue
        self.alpha = alpha

    # file layout order: alpha, blue, green, red
    @classmethod
    def from_abgr_bytes(cls, alpha, blue, green, red):
        c = cls.__new__(cls)
        c.alpha, c.blue, c.green, c.red = alpha, blue, green, red
        return c

    def to_abgr_bytes(self):
        return (self.alpha, self.blue, self.green, self.red)

    def to_hex(self):
        return "#%02X%02X%02X%02X" % (self.red, self.green, self.blue, self.alpha)

    def to_rgba_f32(self):
        return [self.red / 255.0, self.green / 255.0,
                self.blue / 255.0, self.alpha / 255.0]

    def __eq__(self, other):
        return (isinstance(other, Color)
                and self.alpha == other.alpha and self.blue == other.blue
                and self.green == other.green and self.red == other.red)

    def __repr__(self):
        return f"Color(r={self.red},g={self.green},b={self.blue},a={self.alpha})"


COLOR_DEFAULT = Color(32, 32, 32, 255)            # stickfigure base color
COLOR_DEFAULT_GRADIENT = Color(128, 128, 128, 255)


# --------------------------------------------------------------------------
# Connector / Polyfill data
# --------------------------------------------------------------------------

@dataclass
class ConnectorData:
    local_x: float = 0.0
    local_y: float = 0.0
    percent: float = 0.0
    percent_default: float = 0.0
    value: float = 0.0
    method: int = CONNECTOR_BY_PERCENT
    reversed: bool = False
    smart_stretch_ancestral_value: float = 1.0
    end_node_draw_index: int = 0


@dataclass
class Polyfill:
    anchor_node_draw_index: int = 0
    color: Color = field(default_factory=lambda: Color(255, 255, 255, 255))
    use_polyfill_color: bool = False
    attached_node_draw_indices: List[int] = field(default_factory=list)


# --------------------------------------------------------------------------
# Node
# --------------------------------------------------------------------------

@dataclass
class Node:
    node_type: int = NODE_ROUNDED_SEGMENT
    draw_order_index: int = 0
    is_static: bool = False
    is_stretchy: bool = False
    is_floaty: bool = False
    is_smart_stretch: bool = False
    do_not_apply_smart_stretch: bool = False
    smart_stretch_reset_impulse: bool = False
    use_segment_color: bool = False
    use_circle_outline: bool = False
    circle_is_hollow: bool = False
    use_gradient: bool = False
    reverse_gradient: bool = False
    gradient_mode: int = GRAD_NORMAL
    use_segment_scale: bool = False
    local_x: float = 0.0
    local_y: float = 0.0
    scale: float = 1.0
    default_length: float = 0.0
    length: float = 0.0
    default_thickness: int = 32
    thickness: int = 32
    segment_curve_radius_and_default_curve_radius: int = 0
    curve_circulization: bool = False
    segment_curve_polyfill_precision: int = 1
    half_arc: bool = False
    triangle_type: int = TRI_ISOCELES
    triangle_flipped: bool = False
    right_triangle_direction: int = 0
    triangle_upside_down: bool = False
    trapezoid_thickness_start: float = 32.0
    trapezoid_thickness_end: float = 16.0
    use_trapezoid_thickness_start: bool = True
    use_trapezoid_thickness_end: bool = True
    trapezoid_top_thickness_ratio: float = -1.0
    trapezoid_is_rounded_start: bool = False
    trapezoid_is_rounded_end: bool = False
    num_polygon_vertices: int = 5
    default_local_angle: float = 0.0
    local_angle: float = 0.0
    default_angle: float = 0.0
    color: Color = field(default_factory=lambda: Color(32, 32, 32, 255))
    gradient_color: Color = field(default_factory=lambda: Color(128, 128, 128, 255))
    circle_outline_color: Color = field(default_factory=lambda: Color(128, 128, 128, 255))
    is_angle_locked: bool = False
    angle_lock_is_main_node: bool = False
    angle_lock_offset_minuend: float = 0.0
    angle_lock_offset_subtrahend: float = 0.0
    angle_lock_offset: float = 0.0
    angle_lock_relative_start: float = 0.0
    angle_lock_stickfigure_start: float = 0.0
    angle_lock_relative_multiplier: int = 1
    angle_lock_mode: int = ANGLE_LOCK_NONE
    is_drag_locked: bool = False
    drag_lock_angle: float = 0.0
    smart_stretch_multiplier: float = 1.0
    connector_data: Optional[ConnectorData] = None

    @staticmethod
    def new_root():
        n = Node()
        n.node_type = NODE_ROOT
        n.draw_order_index = 0
        return n

    @staticmethod
    def default_node():
        return Node()


# --------------------------------------------------------------------------
# Stickfigure  (tree of nodes + geometry helpers)
# --------------------------------------------------------------------------

class Stickfigure:
    def __init__(self, version=SUPPORTED_APP_VERSION, build=SUPPORTED_APP_BUILD):
        self.version = version
        self.build = build
        self.scale = 1.0
        self.color = Color(32, 32, 32, 255)
        self.nodes: Dict[int, Node] = {}
        self.children: Dict[int, List[int]] = {}
        self.parent: Dict[int, Optional[int]] = {}
        self.polyfills: List[Polyfill] = []
        # draw-index bookkeeping used while building from a file
        self._next_draw_index = 0

    # ---- tree construction -------------------------------------------------
    def add_root(self):
        root = Node.new_root()
        self.nodes[0] = root
        self.children[0] = []
        self.parent[0] = None
        self._next_draw_index = 1
        return 0

    def add_node(self, node: Node, parent_draw_index: int,
                 draw_index: Optional[int] = None) -> int:
        if draw_index is None:
            draw_index = self._next_draw_index
            self._next_draw_index += 1
        node.draw_order_index = draw_index
        self.nodes[draw_index] = node
        self.children.setdefault(draw_index, [])
        self.parent[draw_index] = parent_draw_index
        self.children.setdefault(parent_draw_index, []).append(draw_index)
        return draw_index

    # ---- ancestor / geometry helpers --------------------------------------
    def get_parents_recursive(self, draw_index: int) -> List[int]:
        result = []
        cur = self.parent.get(draw_index)
        while cur is not None:
            result.append(cur)
            cur = self.parent.get(cur)
        result.reverse()
        return result

    def get_global_angle(self, draw_index: int) -> float:
        total = 0.0
        for anc in self.get_parents_recursive(draw_index):
            total += self.nodes[anc].local_angle
        total += self.nodes[draw_index].local_angle
        return total

    def _length_angle_to_xy(self, draw_index: int):
        node = self.nodes[draw_index]
        if node.node_type == NODE_ROOT:
            return (0.0, 0.0)
        angle = math.radians(self.get_global_angle(draw_index))
        return (node.length * math.cos(angle), node.length * math.sin(angle))

    def get_local_position(self, draw_index: int):
        node = self.nodes[draw_index]
        if node.node_type == NODE_ROOT:
            return (0.0, 0.0)
        return self._length_angle_to_xy(draw_index)

    def get_global_start(self, draw_index: int):
        node = self.nodes[draw_index]
        gx, gy = 0.0, 0.0
        for anc in self.get_parents_recursive(draw_index):
            anc_node = self.nodes[anc]
            scale_factor = node.scale if anc_node.use_segment_scale else 1.0
            lx, ly = self.get_local_position(anc)
            gx += lx * scale_factor
            gy += ly * scale_factor
        return (gx, gy)

    def get_global_end(self, draw_index: int):
        node = self.nodes[draw_index]
        sx, sy = self.get_global_start(draw_index)
        scale_factor = node.scale if node.use_segment_scale else 1.0
        lx, ly = self.get_local_position(draw_index)
        return (sx + lx * scale_factor, sy + ly * scale_factor)

    # ---- connector helpers -------------------------------------------------
    def get_nodes_with_connector(self) -> List[int]:
        return [di for di, n in self.nodes.items() if n.connector_data is not None]

    def clone(self):
        import copy
        return copy.deepcopy(self)

    def __repr__(self):
        return (f"Stickfigure(v={self.version}.{self.build}, "
                f"nodes={len(self.nodes)}, polyfills={len(self.polyfills)})")
