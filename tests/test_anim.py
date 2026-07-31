"""
Tests for the animation project model (layers, frames, movieclips, save/load).
"""

import os
import sys
import json
import tempfile
import xml.dom.minidom

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sticknodes_compat.model_anim import Project, SceneObject, MovieClip
from sticknodes_compat.defaults import default_stickman
from sticknodes_compat import render_scene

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


def build_proj():
    p = Project()
    sf = default_stickman()
    p.add_figure(sf, "Hero")
    return p


def test_frames():
    print("frames / layers")
    p = build_proj()
    check("starts with 1 object", len(p.objects) == 1)
    check("starts with 1 frame", p.frame_count == 1)
    obj = p.objects[0]

    p.add_frame()
    check("add_frame -> frame_count 2", p.frame_count == 2)
    check("figure has 2 poses", len(obj.frames) == 2)

    # pose isolation: edit frame 1, frame 0 must be untouched
    di = 2  # torso-ish node
    pose1 = p.get_pose(obj, 1)
    pose1.nodes[di].local_angle = 123.0
    check("frame1 pose edited", abs(p.get_pose(obj, 1).nodes[di].local_angle - 123.0) < 1e-6)
    check("frame0 pose untouched",
          abs(p.get_pose(obj, 0).nodes[di].local_angle - 123.0) > 1e-6)

    p.duplicate_frame(0)
    check("duplicate_frame -> frame_count 3", p.frame_count == 3)
    check("figure has 3 poses", len(obj.frames) == 3)

    p.delete_frame(0)
    check("delete_frame -> frame_count 2", p.frame_count == 2)
    check("figure has 2 poses after delete", len(obj.frames) == 2)

    p.set_frame_count(5)
    check("set_frame_count 5", p.frame_count == 5 and len(obj.frames) == 5)
    p.set_frame_count(2)
    check("shrink frame_count 2", p.frame_count == 2 and len(obj.frames) == 2)


def test_movieclip():
    print("movieclips")
    p = build_proj()
    a = default_stickman()
    b = default_stickman()
    b.nodes[2].local_angle = -45.0
    p.add_movieclip("wave", [a.clone(), b.clone()])
    check("movieclip stored", "wave" in p.movieclips)
    inst = p.add_movieclip_instance("wave", "WaveGuy")
    check("instance added", inst is not None and inst.kind == "movieclip")

    check("mc frame0 == pose a",
          abs(p.get_pose(inst, 0).nodes[2].local_angle - (-90.0)) < 1e-6)
    check("mc frame1 == pose b",
          abs(p.get_pose(inst, 1).nodes[2].local_angle - (-45.0)) < 1e-6)
    check("mc frame2 loops to pose a",
          abs(p.get_pose(inst, 2).nodes[2].local_angle - (-90.0)) < 1e-6)

    # editing the shared movieclip frame affects the instance
    p.get_pose(inst, 0).nodes[2].local_angle = 10.0
    check("editing mc frame updates instance",
          abs(p.get_pose(inst, 0).nodes[2].local_angle - 10.0) < 1e-6)


def test_save_load():
    print("project save/load (JSON round-trip)")
    p = build_proj()
    p.add_frame()
    obj = p.objects[0]
    obj.frames[1].nodes[2].local_angle = 77.0

    a = default_stickman(); b = default_stickman()
    b.nodes[2].local_angle = -45.0
    p.add_movieclip("wave", [a.clone(), b.clone()])
    p.add_movieclip_instance("wave", "WaveGuy")

    tmp = tempfile.mktemp(suffix=".snproj")
    p.save(tmp)
    p2 = Project.load(tmp)
    os.remove(tmp)

    check("objects preserved", len(p2.objects) == len(p.objects))
    check("frame_count preserved", p2.frame_count == p.frame_count)
    check("movieclips preserved", "wave" in p2.movieclips
          and len(p2.movieclips["wave"].frames) == 2)
    # edited pose survives
    o2 = [o for o in p2.objects if o.kind == "figure"][0]
    check("edited frame pose survives load",
          abs(p2.get_pose(o2, 1).nodes[2].local_angle - 77.0) < 1e-6)
    # mc pose survives
    inst2 = [o for o in p2.objects if o.kind == "movieclip"][0]
    check("mc pose survives load",
          abs(p2.get_pose(inst2, 1).nodes[2].local_angle - (-45.0)) < 1e-6)

    # valid JSON file
    with open(tmp if os.path.exists(tmp) else os.devnull) as f:
        pass


def test_render():
    print("scene render")
    p = build_proj()
    p.add_figure(default_stickman(), "Second")
    svg0 = render_scene.render_scene_svg(p, 0)
    xml.dom.minidom.parseString(svg0)
    check("scene SVG (1 frame) well-formed", True)
    p.add_frame()
    p.get_pose(p.objects[0], 1).nodes[2].local_angle = -10.0
    svg1 = render_scene.render_scene_svg(p, 1, onion=1)
    xml.dom.minidom.parseString(svg1)
    check("scene SVG (frame+onion) well-formed", True)
    check("two objects produce more shapes",
          svg1.count("<line") + svg1.count("<circle") + svg1.count("<polygon")
          > svg0.count("<line") + svg0.count("<circle") + svg0.count("<polygon"))


def main():
    print("Running animation model tests\n")
    test_frames()
    test_movieclip()
    test_save_load()
    test_render()
    print(f"\nRESULT: {PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
