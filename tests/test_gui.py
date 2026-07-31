"""
Headless GUI smoke test: builds the whole MainWindow against a faithful PyQt6
stub so we catch AttributeErrors (e.g. wrong signal on a widget) BEFORE the
real .exe is built and shipped.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tests._qt_stub  # inject fake PyQt6 BEFORE importing app.main_window
import app.main_window as mw

PASS = 0
FAIL = 0


def step(name, fn):
    global PASS, FAIL
    try:
        fn()
        print(f"  [PASS] {name}")
        PASS += 1
    except Exception as e:  # noqa
        import traceback
        print(f"  [FAIL] {name} -> {type(e).__name__}: {e}")
        traceback.print_exc()
        FAIL += 1


if __name__ == "__main__":
    print("GUI smoke test (headless, stubbed PyQt6)\n")
    app = mw.QApplication([])
    win = mw.MainWindow()   # full construction exercises all panels + signals
    print("  [PASS] MainWindow constructed")

    step("add_frame", lambda: win.add_frame())
    step("set_frame", lambda: win.set_frame(0))
    step("toggle_grid", lambda: win.toggle_grid())
    step("toggle_snap", lambda: win.toggle_snap())
    step("tween", lambda: win._tween())
    step("load_obj", lambda: win.props.load_obj(win.project.objects[0]))
    step("load_node", lambda: win.props.load_node(win.project.objects[0], 2))
    step("layers rebuild", lambda: win.layers.rebuild())
    step("timeline rebuild", lambda: win.timeline.rebuild())
    step("cutout (no selection)", lambda: win.layers._cutout())

    # paint with a fake canvas size so render code runs
    win.canvas.width = lambda: 800
    win.canvas.height = lambda: 600

    class Ev:
        pass

    step("paintEvent", lambda: win.canvas.paintEvent(Ev()))

    # exercise a node edit path (signal callback) directly
    step("apply_node", lambda: win.props._apply_node())

    print(f"\nRESULT: {PASS} passed, {FAIL} failed")
    sys.exit(1 if FAIL else 0)
