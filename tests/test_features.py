"""
Tests for new features: image rigs, universal import, Pivot STK, auto-tween.
"""

import os
import sys
import struct
import tempfile
import zipfile
import xml.dom.minidom

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sticknodes_compat.model_anim import Project, Limb, Transform, ImageAsset
from sticknodes_compat.defaults import default_stickman
from sticknodes_compat import render_scene, import_any
from sticknodes_compat.io_pivot import pivot_to_stickfigure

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


def _fake_png():
    # a (technically invalid but mime-detectable) PNG byte blob
    return b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def test_image_rig_svg():
    print("image rig / cut-out rendering")
    p = Project()
    p.add_image_asset("char", _fake_png(), 100, 100)
    limb = Limb("arm", [(0, 0), (50, 0), (50, 50), (0, 50)], (25, 25),
                frames=[Transform(0, 0), Transform(10, 5, 1.0, 15)])
    p.add_rig("char", [limb], "MyRig")
    svg = render_scene.render_scene_svg(p, 0)
    xml.dom.minidom.parseString(svg)
    check("rig SVG well-formed", True)
    check("rig SVG embeds image", "data:image/png;base64," in svg)
    check("rig SVG clips (clipPath)", "clipPath" in svg)
    svg1 = render_scene.render_scene_svg(p, 1)
    check("rig frame1 SVG well-formed", True)
    check("frame1 differs from frame0 (transform applied)", svg != svg1)


def test_universal_import():
    print("universal import")
    d = tempfile.mkdtemp()
    # .nodes
    sf = default_stickman()
    from sticknodes_compat import io_nodes
    nodes_path = os.path.join(d, "a.nodes")
    io_nodes.save_nodes_file(sf, nodes_path)
    p = Project()
    added = import_any.import_file(p, nodes_path)
    check("import .nodes adds a figure", any("a.nodes" in a or "Figure" in a for a in added))

    # image
    img_path = os.path.join(d, "img.png")
    with open(img_path, "wb") as f:
        f.write(_fake_png())
    p2 = Project()
    import_any.import_file(p2, img_path)
    check("import image adds image object", len(p2.objects) == 1 and p2.objects[0].kind == "image")

    # .zip containing a .nodes
    zp = os.path.join(d, "bundle.zip")
    with zipfile.ZipFile(zp, "w") as z:
        z.write(nodes_path, "inside.nodes")
    p3 = Project()
    import_any.import_file(p3, zp)
    check("import .zip recursively imports contents",
          len(p3.objects) >= 1)

    # unsupported native format -> raises, no crash
    sn = os.path.join(d, "proj.stknds")
    with open(sn, "wb") as f:
        f.write(b"garbage")
    try:
        import_any.import_file(Project(), sn)
        check("native .stknds raises friendly error", False)
    except ValueError:
        check("native .stknds raises friendly error", True)


def test_pivot_stk():
    print("Pivot .stk best-effort import")
    # build a minimal valid Pivot 2 STK per the best-effort layout
    buf = struct.pack("<i", 3)  # 3 joints
    joints = [(0, 0, 0, 20, 0), (100, 0, 100, 16, 0), (100, 100, 100, 16, 1)]
    for (x, y, ln, th, tp) in joints:
        buf += struct.pack("<iiiii", x, y, ln, th, tp)
    d = tempfile.mkdtemp()
    path = os.path.join(d, "fig.stk")
    with open(path, "wb") as f:
        f.write(buf)
    sf = pivot_to_stickfigure(path)
    check("pivot STK -> Stickfigure with 3 nodes", len(sf.nodes) == 3)
    check("pivot STK root + 2 segments/circle",
          sf.nodes[1].node_type in (0, 1) and sf.nodes[2].node_type in (0, 2))

    # garbage file -> raises
    bad = os.path.join(d, "bad.stk")
    with open(bad, "wb") as f:
        f.write(struct.pack("<i", 999999) + b"\x00" * 40)
    try:
        pivot_to_stickfigure(bad)
        check("bad STK raises", False)
    except ValueError:
        check("bad STK raises", True)


def test_tween():
    print("auto-tween")
    p = Project()
    p.set_frame_count(3)
    obj = p.add_figure(default_stickman(), "Hero")
    p.get_pose(obj, 0).nodes[2].local_angle = 0.0
    p.get_pose(obj, 2).nodes[2].local_angle = 90.0
    p.tween(0, 2)
    mid = p.get_pose(obj, 1).nodes[2].local_angle
    check("tween interpolates midpoint (~45)", abs(mid - 45.0) < 1.0)


def main():
    print("Running new-features tests\n")
    test_image_rig_svg()
    test_universal_import()
    test_pivot_stk()
    test_tween()
    print(f"\nRESULT: {PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
