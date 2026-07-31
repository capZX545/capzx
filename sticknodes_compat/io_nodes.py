"""
Read/write Stick Nodes `.nodes` binary files.

Faithful port of the documented binary layout. All multi-byte values are
little-endian. Colors are stored as (alpha, blue, green, red).

Compression rule (matches the reference library): the body is zlib-compressed
iff version < 160 or version > SUPPORTED_APP_VERSION (423). Modern files
(160..423) are stored uncompressed.
"""

import io
import struct
import zlib

from .model import (
    SUPPORTED_APP_VERSION, Color, Node, Polyfill, ConnectorData, Stickfigure,
    NODE_ROOT, GRAD_NORMAL, ANGLE_LOCK_NONE, ANGLE_LOCK_ABSOLUTE,
    ANGLE_LOCK_RELATIVE, TRI_ISOCELES, TRI_RIGHT,
)

# ---- low level readers ----------------------------------------------------

def _i8(r):  return struct.unpack('<b', r.read(1))[0]
def _u8(r):  return r.read(1)[0]
def _i16(r): return struct.unpack('<h', r.read(2))[0]
def _i32(r): return struct.unpack('<i', r.read(4))[0]
def _f32(r): return struct.unpack('<f', r.read(4))[0]


def _read_color(r):
    a = _u8(r); b = _u8(r); g = _u8(r); rd = _u8(r)
    return Color.from_abgr_bytes(a, b, g, rd)


def _read_connector(r, version, build):
    cd = ConnectorData()
    cd.local_x = _f32(r)
    cd.local_y = _f32(r)
    cd.percent = _f32(r)
    if build >= 44:
        cd.percent_default = _f32(r)
    cd.value = _f32(r)
    cd.method = _i32(r)
    cd.reversed = _u8(r) != 0
    if build >= 65:
        cd.smart_stretch_ancestral_value = _f32(r)
    return cd


# ---- header ----------------------------------------------------------------

def _read_header(r):
    version = _i32(r)
    build = 0
    if version >= 403:
        build = _i32(r)
    scale = _f32(r)
    color = _read_color(r)
    return version, build, scale, color


def _is_compressed(version):
    return version < 160 or version > SUPPORTED_APP_VERSION


# ---- node read -------------------------------------------------------------

def _read_node(r, version, build, is_connector):
    node = Node()

    if is_connector:
        node.connector_data = _read_connector(r, version, build)

    node.node_type = _i8(r)
    node.draw_order_index = _i32(r)
    node.is_static = _u8(r) != 0
    node.is_stretchy = _u8(r) != 0
    if version >= 403 and build >= 48:
        node.is_floaty = _u8(r) != 0
    if version >= 248:
        node.is_smart_stretch = _u8(r) != 0
    if version >= 252:
        node.do_not_apply_smart_stretch = _u8(r) != 0
    if version >= 403 and build >= 50:
        node.smart_stretch_reset_impulse = _u8(r) != 0

    node.use_segment_color = _u8(r) != 0
    if version >= 256:
        node.use_circle_outline = _u8(r) != 0
    if version >= 403 and build >= 21:
        node.circle_is_hollow = _u8(r) != 0
    if version >= 176:
        node.use_gradient = _u8(r) != 0
        node.reverse_gradient = _u8(r) != 0
    if version >= 403 and build >= 20:
        node.gradient_mode = _i16(r)
    node.use_segment_scale = _u8(r) != 0

    node.local_x = _f32(r)
    node.local_y = _f32(r)
    node.scale = _f32(r)
    node.default_length = _f32(r)
    node.length = _f32(r)
    node.default_thickness = _i32(r)
    node.thickness = _i32(r)

    if version >= 320:
        node.segment_curve_radius_and_default_curve_radius = _i32(r)
    if version >= 403 and build >= 20:
        node.curve_circulization = _u8(r) != 0
    if version >= 403 and build >= 21:
        node.segment_curve_polyfill_precision = _i16(r)
    if version >= 256:
        node.half_arc = _u8(r) != 0
        node.right_triangle_direction = _i16(r)
    if version >= 300:
        node.triangle_upside_down = _u8(r) != 0
    if version >= 403 and build >= 36:
        if build < 64:
            node.trapezoid_thickness_start = float(_i32(r))
            node.trapezoid_thickness_end = float(_i32(r))
        else:
            node.trapezoid_thickness_start = _f32(r)
            node.trapezoid_thickness_end = _f32(r)
    if version >= 403 and build == 36:
        r.read(8)  # two reserved i32
    if version >= 256 and build != 36:
        node.trapezoid_top_thickness_ratio = _f32(r)
    if version >= 403 and build >= 36:
        node.trapezoid_is_rounded_start = _u8(r) != 0
        node.trapezoid_is_rounded_end = _u8(r) != 0
    if version >= 256:
        node.num_polygon_vertices = _i16(r)
    if version >= 248:
        node.default_local_angle = _f32(r)
    node.local_angle = _f32(r)
    if version >= 248:
        node.default_angle = _f32(r)

    node.color = _read_color(r)
    if version >= 176:
        node.gradient_color = _read_color(r)
    if version >= 256:
        node.circle_outline_color = _read_color(r)

    if version >= 403 and build >= 39:
        node.is_angle_locked = _u8(r) != 0
        if build <= 50:
            node.is_angle_locked = False
    if version >= 403 and 39 <= build <= 50:
        r.read(4)  # reserved f32
    if version >= 403 and build >= 51:
        node.angle_lock_is_main_node = _u8(r) != 0
        if build < 56:
            node.angle_lock_is_main_node = not node.angle_lock_is_main_node
    if version >= 403 and 51 <= build <= 56:
        node.angle_lock_offset_minuend = _f32(r)
        node.angle_lock_offset_subtrahend = _f32(r)
    if version >= 403 and build >= 57:
        node.angle_lock_offset = _f32(r)
    if version >= 403 and build >= 63:
        node.angle_lock_relative_start = _f32(r)
    if version >= 403 and build >= 67:
        node.angle_lock_stickfigure_start = _f32(r)
    if version >= 403 and build >= 63:
        node.angle_lock_relative_multiplier = _i8(r)
    if version >= 403 and build >= 39:
        if build <= 40:
            node.is_drag_locked = _i16(r) != 0
        else:
            node.is_drag_locked = _u8(r) != 0
    if version >= 403 and 41 <= build <= 45:
        r.read(2)  # reserved i16
    if version >= 403 and build >= 46:
        node.drag_lock_angle = _f32(r)
    if version >= 403 and build >= 41:
        node.smart_stretch_multiplier = _f32(r)
    if version >= 403 and 41 <= build <= 45:
        r.read(1)  # reserved u8

    # reconstruct logical fields from stored derived fields
    d = node.right_triangle_direction
    if d == -1:
        node.triangle_type = TRI_RIGHT
        node.triangle_flipped = True
    elif d == 1:
        node.triangle_type = TRI_RIGHT
        node.triangle_flipped = False
    else:
        node.triangle_type = TRI_ISOCELES
        node.triangle_flipped = False

    if node.is_angle_locked:
        node.angle_lock_mode = (ANGLE_LOCK_ABSOLUTE
                                if node.angle_lock_is_main_node
                                else ANGLE_LOCK_RELATIVE)
    else:
        node.angle_lock_mode = ANGLE_LOCK_NONE

    # number of children + (optional) connector booleans for children
    num_children = _i32(r)
    child_flags = []
    if version >= 403 and build > 38:
        child_flags = [_i32(r) != 0 for _ in range(num_children)]
    return node, num_children, child_flags


def _read_polyfill(r):
    pf = Polyfill()
    pf.anchor_node_draw_index = _i32(r)
    pf.color = _read_color(r)
    pf.use_polyfill_color = _u8(r) != 0
    n = _i32(r)
    pf.attached_node_draw_indices = [_i32(r) for _ in range(n)]
    return pf


# ---- top-level read --------------------------------------------------------

def read_stickfigure(data: bytes):
    # quick header peek to decide compression
    try:
        hdr = _read_header(io.BytesIO(data))
        version = hdr[0]
    except Exception:
        version = SUPPORTED_APP_VERSION

    compressed = _is_compressed(version)
    body = data
    if compressed:
        try:
            body = zlib.decompress(data)
        except Exception:
            # fallback: header was uncompressed, body compressed
            pass

    r = io.BytesIO(body)
    version, build, scale, color = _read_header(r)

    sf = Stickfigure(version=version, build=build)
    sf.scale = scale
    sf.color = color

    # recursive read of the node tree (root first)
    def read_children(parent_draw_index, count, flags):
        for i in range(count):
            is_conn = flags[i] if i < len(flags) else False
            node, num_children, child_flags = _read_node(r, version, build, is_conn)
            di = node.draw_order_index
            if parent_draw_index == -1:
                sf.nodes[0] = node
                sf.children[0] = []
                sf.parent[0] = None
                sf._next_draw_index = 1
            else:
                sf.add_node(node, parent_draw_index, di)
            read_children(di, num_children, child_flags)

    read_children(-1, 1, [False])

    if version >= 230:
        n_poly = _i32(r)
        sf.polyfills = [_read_polyfill(r) for _ in range(n_poly)]

    if version >= 403 and build >= 38:
        n_conn = _i32(r)
        for _ in range(n_conn):
            my_idx = _i32(r)
            end_idx = _i32(r)
            if my_idx in sf.nodes and sf.nodes[my_idx].connector_data is not None:
                sf.nodes[my_idx].connector_data.end_node_draw_index = end_idx

    return sf


# ===========================================================================
# WRITING
# ===========================================================================

def _w_i8(b, v):  b += struct.pack('<b', v)
def _w_u8(b, v):  b += struct.pack('<B', v)
def _w_i16(b, v): b += struct.pack('<h', v)
def _w_i32(b, v): b += struct.pack('<i', v)
def _w_f32(b, v): b += struct.pack('<f', v)


def _write_color(b, c):
    a, bl, g, rd = c.to_abgr_bytes()
    _w_u8(b, a); _w_u8(b, bl); _w_u8(b, g); _w_u8(b, rd)


def _write_connector(b, cd, version, build):
    _w_f32(b, cd.local_x)
    _w_f32(b, cd.local_y)
    _w_f32(b, cd.percent)
    if build >= 44:
        _w_f32(b, cd.percent_default)
    _w_f32(b, cd.value)
    _w_i32(b, cd.method)
    _w_u8(b, 1 if cd.reversed else 0)
    if build >= 65:
        _w_f32(b, cd.smart_stretch_ancestral_value)


def _write_node(b, sf, draw_index):
    node = sf.nodes[draw_index]
    version = sf.version
    build = sf.build

    # derive fields the way Stick Nodes expects them on write
    if node.triangle_type == TRI_RIGHT:
        node.right_triangle_direction = -1 if node.triangle_flipped else 1
    else:
        node.right_triangle_direction = 0

    if node.node_type != NODE_ROOT:
        if node.angle_lock_mode == ANGLE_LOCK_ABSOLUTE:
            node.is_angle_locked = True
            node.angle_lock_is_main_node = True
            node.angle_lock_relative_start = 0.0
            node.angle_lock_stickfigure_start = 0.0
        elif node.angle_lock_mode == ANGLE_LOCK_RELATIVE:
            node.is_angle_locked = True
            node.angle_lock_is_main_node = False
            parent = sf.parent.get(draw_index)
            if parent is not None and parent in sf.nodes:
                node.angle_lock_relative_start = sf.get_global_angle(parent)
            root = sf.nodes.get(0)
            node.angle_lock_stickfigure_start = root.local_angle if root else 0.0
        else:
            node.is_angle_locked = False
            node.angle_lock_is_main_node = False
            node.angle_lock_relative_start = 0.0
            node.angle_lock_stickfigure_start = 0.0
        node.angle_lock_offset_minuend = sf.get_global_angle(draw_index)
        p = sf.parent.get(draw_index)
        node.angle_lock_offset_subtrahend = sf.get_global_angle(p) if p is not None else 0.0
        node.angle_lock_offset = (node.angle_lock_offset_minuend
                                  - node.angle_lock_offset_subtrahend)

    if version >= 403 and build >= 38 and node.connector_data is not None:
        _write_connector(b, node.connector_data, version, build)

    _w_i8(b, node.node_type)
    _w_i32(b, node.draw_order_index)
    _w_u8(b, 1 if node.is_static else 0)
    _w_u8(b, 1 if node.is_stretchy else 0)
    if version >= 403 and build >= 48:
        _w_u8(b, 1 if node.is_floaty else 0)
    if version >= 248:
        _w_u8(b, 1 if node.is_smart_stretch else 0)
    if version >= 252:
        _w_u8(b, 1 if node.do_not_apply_smart_stretch else 0)
    if version >= 403 and build >= 50:
        _w_u8(b, 1 if node.smart_stretch_reset_impulse else 0)

    _w_u8(b, 1 if node.use_segment_color else 0)
    if version >= 256:
        _w_u8(b, 1 if node.use_circle_outline else 0)
    if version >= 403 and build >= 21:
        _w_u8(b, 1 if node.circle_is_hollow else 0)
    if version >= 176:
        _w_u8(b, 1 if node.use_gradient else 0)
        _w_u8(b, 1 if node.reverse_gradient else 0)
    if version >= 403 and build >= 20:
        _w_i16(b, node.gradient_mode)
    _w_u8(b, 1 if node.use_segment_scale else 0)

    _w_f32(b, node.local_x)
    _w_f32(b, node.local_y)
    _w_f32(b, node.scale)
    _w_f32(b, node.default_length)
    _w_f32(b, node.length)
    _w_i32(b, node.default_thickness)
    _w_i32(b, node.thickness)

    if version >= 320:
        _w_i32(b, node.segment_curve_radius_and_default_curve_radius)
    if version >= 403 and build >= 20:
        _w_u8(b, 1 if node.curve_circulization else 0)
    if version >= 403 and build >= 21:
        _w_i16(b, node.segment_curve_polyfill_precision)
    if version >= 256:
        _w_u8(b, 1 if node.half_arc else 0)
        _w_i16(b, node.right_triangle_direction)
    if version >= 300:
        _w_u8(b, 1 if node.triangle_upside_down else 0)
    if version >= 403 and build >= 36:
        if build < 64:
            _w_i32(b, int(node.trapezoid_thickness_start))
            _w_i32(b, int(node.trapezoid_thickness_end))
        else:
            _w_f32(b, node.trapezoid_thickness_start)
            _w_f32(b, node.trapezoid_thickness_end)
    if version >= 403 and build == 36:
        b += b'\x00\x00\x00\x00\x00\x00\x00\x00'
    if version >= 256 and build != 36:
        _w_f32(b, node.trapezoid_top_thickness_ratio)
    if version >= 403 and build >= 36:
        _w_u8(b, 1 if node.trapezoid_is_rounded_start else 0)
        _w_u8(b, 1 if node.trapezoid_is_rounded_end else 0)
    if version >= 256:
        _w_i16(b, node.num_polygon_vertices)
    if version >= 248:
        _w_f32(b, node.default_local_angle)
    _w_f32(b, node.local_angle)
    if version >= 248:
        _w_f32(b, node.default_angle)

    _write_color(b, node.color)
    if version >= 176:
        _write_color(b, node.gradient_color)
    if version >= 256:
        _write_color(b, node.circle_outline_color)

    if version >= 403 and build >= 39:
        _w_u8(b, 1 if node.is_angle_locked else 0)
    if version >= 403 and 39 <= build <= 50:
        b += b'\x00\x00\x00\x00'
    if version >= 403 and build >= 51:
        main = node.angle_lock_is_main_node
        if build < 56:
            main = not main
        _w_u8(b, 1 if main else 0)
    if version >= 403 and 51 <= build <= 56:
        _w_f32(b, node.angle_lock_offset_minuend)
        _w_f32(b, node.angle_lock_offset_subtrahend)
    if version >= 403 and build >= 57:
        _w_f32(b, node.angle_lock_offset)
    if version >= 403 and build >= 63:
        _w_f32(b, node.angle_lock_relative_start)
    if version >= 403 and build >= 67:
        _w_f32(b, node.angle_lock_stickfigure_start)
    if version >= 403 and build >= 63:
        _w_i8(b, node.angle_lock_relative_multiplier)
    if version >= 403 and build >= 39:
        if build <= 40:
            _w_i16(b, 1 if node.is_drag_locked else 0)
        else:
            _w_u8(b, 1 if node.is_drag_locked else 0)
    if version >= 403 and 41 <= build <= 45:
        b += b'\x00\x00'
    if version >= 403 and build >= 46:
        _w_f32(b, node.drag_lock_angle)
    if version >= 403 and build >= 41:
        _w_f32(b, node.smart_stretch_multiplier)
    if version >= 403 and 41 <= build <= 45:
        b += b'\x00'


def _write_polyfill(b, pf):
    _w_i32(b, pf.anchor_node_draw_index)
    _write_color(b, pf.color)
    _w_u8(b, 1 if pf.use_polyfill_color else 0)
    _w_i32(b, len(pf.attached_node_draw_indices))
    for idx in pf.attached_node_draw_indices:
        _w_i32(b, idx)


def _write_child_nodes(b, sf, draw_index):
    _write_node(b, sf, draw_index)
    children = sf.children.get(draw_index, [])
    _w_i32(b, len(children))
    if sf.version >= 403 and sf.build > 38:
        for c in children:
            present = 1 if (c in sf.nodes
                            and sf.nodes[c].connector_data is not None) else 0
            _w_i32(b, present)
    # children written in logical order so that read/write are symmetric and
    # connector flags line up with the correct child node.
    for c in children:
        _write_child_nodes(b, sf, c)


def write_stickfigure(sf: Stickfigure) -> bytes:
    b = bytearray()
    # header
    _w_i32(b, sf.version)
    if sf.version >= 403:
        _w_i32(b, sf.build)
    _w_f32(b, sf.scale)
    _write_color(b, sf.color)

    # nodes
    _write_child_nodes(b, sf, 0)

    # polyfills
    if sf.version >= 230:
        _w_i32(b, len(sf.polyfills))
        for pf in sf.polyfills:
            _write_polyfill(b, pf)

    # connectors
    if sf.version >= 403 and sf.build >= 38:
        conn_nodes = sf.get_nodes_with_connector()
        _w_i32(b, len(conn_nodes))
        for di in conn_nodes:
            _w_i32(b, di)
            _w_i32(b, sf.nodes[di].connector_data.end_node_draw_index)

    data = bytes(b)
    if _is_compressed(sf.version):
        data = zlib.compress(data)
    return data


# ---- convenience API -------------------------------------------------------

def load_nodes_file(path: str) -> Stickfigure:
    with open(path, "rb") as f:
        return read_stickfigure(f.read())


def save_nodes_file(sf: Stickfigure, path: str) -> None:
    with open(path, "wb") as f:
        f.write(write_stickfigure(sf))
