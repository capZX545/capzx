"""Builders for example / default stickfigures (clean-room, original poses)."""

from .model import (
    Stickfigure, Node, Color,
    NODE_ROUNDED_SEGMENT, NODE_CIRCLE, NODE_FILLED_CIRCLE, NODE_SEGMENT,
)


def default_stickman(version=423, build=72) -> Stickfigure:
    """A simple standing stickman resembling Stick Nodes' default figure."""
    sf = Stickfigure(version=version, build=build)
    sf.add_root()

    def seg(parent, length, angle, thickness=20, ntype=NODE_ROUNDED_SEGMENT,
            color=None):
        n = Node()
        n.node_type = ntype
        n.length = length
        n.local_angle = angle
        n.thickness = thickness
        if color is not None:
            n.use_segment_color = True
            n.color = color
        return sf.add_node(n, parent)

    # pelvis is the child of root (root sits at the pelvis)
    pelvis = seg(0, 0, 0, 20)

    torso = seg(pelvis, 110, -90, 22)          # up
    head = seg(torso, 45, -90, 45, NODE_CIRCLE)  # head on top
    seg(head, 0, 0, 0, NODE_FILLED_CIRCLE)     # small head fill node

    # arms from torso
    seg(torso, 80, 200, 16, NODE_SEGMENT)      # left-ish arm
    seg(torso, 80, 340, 16, NODE_SEGMENT)      # right-ish arm

    # legs from pelvis
    seg(pelvis, 100, 110, 18, NODE_SEGMENT)    # left leg
    seg(pelvis, 100, 70, 18, NODE_SEGMENT)     # right leg

    return sf
