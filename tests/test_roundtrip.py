"""
Round-trip tests for the `.nodes` reader/writer.

Strategy: build a stickfigure -> write to bytes -> read back -> write again.
The two byte blobs must be bit-identical (deterministic format) and the
decoded model must preserve the logical fields.
"""

import os
import sys
import struct
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sticknodes_compat.model import (
    Stickfigure, Node, Polyfill, ConnectorData, Color,
    NODE_SEGMENT, NODE_ROUNDED_SEGMENT, NODE_CIRCLE, NODE_FILLED_CIRCLE,
    NODE_TRIANGLE, NODE_ELLIPSE, NODE_TRAPEZOID, NODE_POLYGON,
    ANGLE_LOCK_ABSOLUTE, ANGLE_LOCK_RELATIVE, TRI_RIGHT,
)
from sticknodes_compat import io_nodes

PASS = 0
FAIL = 0


def check(name, cond):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [PASS] {name}")
    else:
        FAIL += 1
        print(f"  [FAIL] {name}")


def make_figure(version, build):
    sf = Stickfigure(version=version, build=build)
    sf.add_root()
    sf.scale = 1.0
    sf.color = Color(20, 30, 40, 255)

    # a chain: root -> torso -> head, plus an arm
    torso = Node(); torso.node_type = NODE_ROUNDED_SEGMENT
    torso.length = 120.0; torso.local_angle = 90.0; torso.thickness = 24
    torso.use_segment_color = True; torso.color = Color(200, 50, 50, 255)
    di_torso = sf.add_node(torso, 0)

    head = Node(); head.node_type = NODE_CIRCLE
    head.length = 40.0; head.local_angle = 90.0; head.thickness = 50
    di_head = sf.add_node(head, di_torso)

    arm = Node(); arm.node_type = NODE_SEGMENT
    arm.length = 80.0; arm.local_angle = 20.0; arm.thickness = 16
    di_arm = sf.add_node(arm, di_torso)

    foot = Node(); foot.node_type = NODE_FILLED_CIRCLE
    foot.length = 30.0; foot.local_angle = 90.0; foot.thickness = 20
    sf.add_node(foot, di_torso)

    # a triangle + polygon to exercise more node types
    tri = Node(); tri.node_type = NODE_TRIANGLE
    tri.length = 60.0; tri.local_angle = 0.0; tri.thickness = 30
    sf.add_node(tri, di_head)

    poly = Node(); poly.node_type = NODE_POLYGON
    poly.length = 50.0; poly.local_angle = 180.0; poly.thickness = 20
    poly.num_polygon_vertices = 6
    sf.add_node(poly, di_head)

    # polyfill linking head + arm (only stored for version >= 230)
    if version >= 230:
        pf = Polyfill()
        pf.anchor_node_draw_index = di_head
        pf.use_polyfill_color = True
        pf.color = Color(10, 200, 10, 255)
        pf.attached_node_draw_indices = [di_arm]
        sf.polyfills.append(pf)

    return sf


def roundtrip(name, version, build, with_connector=False):
    sf = make_figure(version, build)
    if with_connector:
        # attach a connector to the arm node pointing at the head
        arm_di = [d for d, n in sf.nodes.items()
                  if n.node_type == NODE_SEGMENT][0]
        head_di = [d for d, n in sf.nodes.items()
                   if n.node_type == NODE_CIRCLE][0]
        cd = ConnectorData()
        cd.local_x = 0.0; cd.local_y = 0.0; cd.percent = 50.0
        cd.value = 0.0; cd.method = 0; cd.reversed = False
        cd.end_node_draw_index = head_di
        sf.nodes[arm_di].connector_data = cd

    b1 = io_nodes.write_stickfigure(sf)
    sf2 = io_nodes.read_stickfigure(b1)
    b2 = io_nodes.write_stickfigure(sf2)

    # build is only stored for version >= 403, so byte-identical / build
    # checks only apply there.
    if version >= 403:
        check(f"{name}: byte-identical roundtrip", b1 == b2)
        check(f"{name}: version/build preserved",
              sf2.version == version and sf2.build == build)

    check(f"{name}: node count preserved ({len(sf.nodes)})",
          len(sf2.nodes) == len(sf.nodes))
    check(f"{name}: polyfill count preserved",
          len(sf2.polyfills) == len(sf.polyfills))

    # spot-check a couple of logical fields survive
    check(f"{name}: version preserved", sf2.version == version)
    check(f"{name}: scale preserved", abs(sf2.scale - 1.0) < 1e-6)

    if with_connector:
        conns = sf2.get_nodes_with_connector()
        check(f"{name}: connector preserved", len(conns) == 1)
        if conns:
            check(f"{name}: connector end index preserved",
                  sf2.nodes[conns[0]].connector_data.end_node_draw_index
                  == head_di)

    return sf2


def test_compressed():
    """Old (<160) and >423 versions must be zlib-compressed on disk."""
    sf = make_figure(150, 0)
    b = io_nodes.write_stickfigure(sf)
    # first bytes should NOT be a plain header (version i32 = 150 => 0x96000000)
    # but a zlib stream starting with 0x78
    check("compressed: starts with zlib magic", b[:1] == b'\x78')
    sf2 = io_nodes.read_stickfigure(b)
    b2 = io_nodes.write_stickfigure(sf2)
    check("compressed: roundtrip byte-identical", b == b2)
    check("compressed: nodes preserved", len(sf2.nodes) == len(sf.nodes))


def test_uncompressed_header():
    """Modern files are stored uncompressed; version i32 is readable."""
    sf = make_figure(423, 72)
    b = io_nodes.write_stickfigure(sf)
    check("uncompressed: header version == 423",
          struct.unpack('<i', b[:4])[0] == 423)


def main():
    print("Running .nodes round-trip tests\n")
    roundtrip("v403.b72 full", 403, 72)
    roundtrip("v423.b72 full", 423, 72)
    roundtrip("v248.b40", 248, 40)
    roundtrip("v300.b55", 300, 55)
    roundtrip("v176.b10", 176, 10)
    roundtrip("v403.b72 connector", 403, 72, with_connector=True)
    test_compressed()
    test_uncompressed_header()

    print(f"\nRESULT: {PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
