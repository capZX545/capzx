#!/usr/bin/env python3
"""
Headless CLI for the Stick Nodes-compatible tool.

Lets you inspect and convert `.nodes` files without the GUI:

  python -m app.cli info  path/to/file.nodes
  python -m app.cli svg   path/to/file.nodes out.svg
  python -m app.cli make  out.svg            # render the default stickman

The `info` command is the key compatibility check: load a REAL Stick Nodes
file and confirm it parses without error.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sticknodes_compat import io_nodes, render_svg
from sticknodes_compat.defaults import default_stickman


def cmd_info(path):
    sf = io_nodes.load_nodes_file(path)
    print(f"File: {path}")
    print(f"  version : {sf.version}.{sf.build}")
    print(f"  scale   : {sf.scale}")
    print(f"  color   : {sf.color.to_hex()}")
    print(f"  nodes   : {len(sf.nodes)}")
    for di, n in sf.nodes.items():
        s = sf.get_global_start(di)
        e = sf.get_global_end(di)
        print(f"    [{di:>2}] type={n.node_type:>2} "
              f"angle={n.local_angle:>7.1f} len={n.length:>6.1f} "
              f"thick={n.thickness:>3}  "
              f"({s[0]:.0f},{s[1]:.0f})->({e[0]:.0f},{e[1]:.0f})")
    print(f"  polyfills: {len(sf.polyfills)}")
    print(f"  connectors: {len(sf.get_nodes_with_connector())}")


def cmd_svg(path, out):
    sf = io_nodes.load_nodes_file(path)
    svg = render_svg.render_svg(sf)
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"Wrote {out} ({len(svg)} bytes)")


def cmd_make(out):
    sf = default_stickman()
    svg = render_svg.render_svg(sf)
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"Wrote default stickman to {out}")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    cmd = sys.argv[1]
    if cmd == "info" and len(sys.argv) >= 3:
        cmd_info(sys.argv[2])
    elif cmd == "svg" and len(sys.argv) >= 4:
        cmd_svg(sys.argv[2], sys.argv[3])
    elif cmd == "make" and len(sys.argv) >= 3:
        cmd_make(sys.argv[2])
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
