"""
Best-effort importer for Pivot 2 `.stk` stickfigure files.

Stick Nodes itself imports Pivot 2 STK figures. The exact byte layout was
reverse-engineered years ago by a third party and is not formally documented,
so this is a *best-effort* reconstruction (Pivot 2, little-endian):

    int32  jointCount N
    repeat N:
        int32 x, int32 y          # joint handle position
        int32 length, int32 thick # segment length / thickness
        uint8 type                # 0 = line, 1 = circle

Joints are chained (joint i connected to joint i-1). If the file does not
match this layout, a ValueError is raised and the caller shows a friendly
message (the reliable path is to export the figure from Stick Nodes as
`.nodes`, which we fully support).
"""

import struct

from .model import (
    Stickfigure, Node, Color,
    NODE_ROOT, NODE_ROUNDED_SEGMENT, NODE_CIRCLE, NODE_SEGMENT,
)
from .model_anim import Transform


def _i32(r):
    return struct.unpack("<i", r.read(4))[0]


def _u8(r):
    return r.read(1)[0]


def pivot_to_stickfigure(path):
    with open(path, "rb") as f:
        data = f.read()
    r = __import__("io").BytesIO(data)
    n = _i32(r)
    if n < 1 or n > 5000:
        raise ValueError("Not a recognized Pivot STK file (bad joint count).")

    joints = []
    for _ in range(n):
        x = _i32(r)
        y = _i32(r)
        length = _i32(r)
        thick = _i32(r)
        typ = _u8(r)
        joints.append((x, y, length, thick, typ))

    sf = Stickfigure(version=423, build=72)
    sf.add_root()
    # root placed at first joint position
    prev = None
    for i, (x, y, length, thick, typ) in enumerate(joints):
        node = Node()
        if typ == 1:
            node.node_type = NODE_CIRCLE
        else:
            node.node_type = NODE_ROUNDED_SEGMENT
        node.thickness = max(1, min(400, thick))
        if i == 0:
            # root sits at this position; first real segment goes to joint 1
            prev = (x, y)
            continue
        dx = x - prev[0]
        dy = y - prev[1]
        import math
        length = math.hypot(dx, dy) or 1.0
        angle = math.degrees(math.atan2(dy, dx))
        node.length = length
        node.local_angle = angle
        sf.add_node(node, 0)
        prev = (x, y)
    return sf
