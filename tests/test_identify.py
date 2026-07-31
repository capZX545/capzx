"""
Tests for file identification and MovieClip Break Apart.
"""

import os
import sys
import tempfile
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sticknodes_compat import io_nodes, identify
from sticknodes_compat.model_anim import Project
from sticknodes_compat.defaults import default_stickman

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


def test_identify():
    print("identify_file")
    d = tempfile.mkdtemp()

    # .nodes figure
    sf = default_stickman()
    nodes_p = os.path.join(d, "fig.nodes")
    io_nodes.save_nodes_file(sf, nodes_p)
    info = identify.identify_file(nodes_p)
    check("nodes -> figure", info["type"].startswith("figure"))
    check("nodes loadable", info["loadable"] is True)
    check("nodes details has nodes count", info["details"].get("nodes", 0) > 0)

    # .snproj project
    p = Project()
    p.add_figure(default_stickman(), "Hero")
    a = default_stickman(); b = default_stickman(); b.nodes[2].local_angle = -45
    p.add_movieclip("wave", [a.clone(), b.clone()])
    p.add_movieclip_instance("wave", "Waver")
    proj_p = os.path.join(d, "proj.snproj")
    p.save(proj_p)
    info2 = identify.identify_file(proj_p)
    check("snproj -> project", info2["type"].startswith("project"))
    check("snproj loadable", info2["loadable"] is True)
    det = info2["details"]
    check("snproj inventory frame_count", det["frame_count"] >= 1)
    check("snproj inventory has movieclips", "wave" in det["movieclips"])
    check("snproj inventory lists figures", len(det["figures"]) >= 1)

    # native .stknds (garbage) -> recognized, not loadable
    stknds_p = os.path.join(d, "x.stknds")
    with open(stknds_p, "wb") as f:
        f.write(b"garbage-native-project")
    info3 = identify.identify_file(stknds_p)
    check("stknds recognized as native project",
          "project" in info3["type"] and "native" in info3["type"])
    check("stknds not loadable", info3["loadable"] is False)

    # native .nodemc (garbage) -> recognized as movieclip, not loadable
    nodemc_p = os.path.join(d, "x.nodemc")
    with open(nodemc_p, "wb") as f:
        f.write(b"garbage-native-movieclip")
    info4 = identify.identify_file(nodemc_p)
    check("nodemc recognized as movieclip",
          "movieclip" in info4["type"])
    check("nodemc not loadable", info4["loadable"] is False)


def test_break_apart():
    print("Break Apart movieclip")
    p = Project()
    p.add_figure(default_stickman(), "Hero")
    a = default_stickman()
    b = default_stickman(); b.nodes[2].local_angle = -45.0
    p.add_movieclip("wave", [a.clone(), b.clone(), a.clone()])
    p.add_movieclip_instance("wave", "Waver")
    before = len(p.objects)

    obj = p.break_apart_movieclip("wave")
    check("break_apart returns a figure", obj is not None and obj.kind == "figure")
    check("broken figure has 3 frames", len(obj.frames) == 3)
    check("object count increased", len(p.objects) == before + 1)

    # editing the broken figure must NOT change the movieclip source
    p.get_pose(obj, 0).nodes[2].local_angle = 123.0
    check("break_apart is a deep copy (mc frame 0 untouched)",
          abs(p.movieclips["wave"].frames[0].nodes[2].local_angle - (-90.0)) < 1e-6)
    check("broken figure frame 0 edited",
          abs(p.get_pose(obj, 0).nodes[2].local_angle - 123.0) < 1e-6)


def main():
    print("Running identify / break-apart tests\n")
    test_identify()
    test_break_apart()
    print(f"\nRESULT: {PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
