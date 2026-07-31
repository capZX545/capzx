"""
Render a Stickfigure to an SVG string (vector output) for verification.

This is an independent, clean-room renderer. It uses the same geometry math as
the model (get_global_start / get_global_end) so it doubles as a sanity check
that the binary model produces sensible coordinates.
"""

from .model import (
    NODE_ROOT, NODE_SEGMENT, NODE_ROUNDED_SEGMENT, NODE_CIRCLE,
    NODE_FILLED_CIRCLE, NODE_ELLIPSE, NODE_TRIANGLE, NODE_TRAPEZOID,
    NODE_POLYGON,
)


def _node_color(sf, node):
    if node.use_segment_color:
        c = node.color
    else:
        c = sf.color
    return "#%02X%02X%02X" % (c.red, c.green, c.blue)


def _endpoints(sf, di):
    s = sf.get_global_start(di)
    e = sf.get_global_end(di)
    return s, e


def render_svg(sf, width=600, height=600, background="#ffffff"):
    # compute bounds
    xs, ys = [], []
    for di, node in sf.nodes.items():
        if node.node_type == NODE_ROOT:
            continue
        s, e = _endpoints(sf, di)
        xs += [s[0], e[0]]
        ys += [s[1], e[1]]
        if node.node_type in (NODE_CIRCLE, NODE_FILLED_CIRCLE, NODE_ELLIPSE):
            r = max(node.thickness, 1) / 2.0
            xs += [s[0] - r, s[0] + r, e[0] - r, e[0] + r]
            ys += [s[1] - r, s[1] + r, e[1] - r, e[1] + r]
    if not xs:
        xs, ys = [-100, 100], [-100, 100]
    minx, maxx = min(xs), max(xs)
    miny, maxy = min(ys), max(ys)
    pad = 40
    minx -= pad; maxx += pad; miny -= pad; maxy += pad
    vbw = maxx - minx
    vbh = maxy - miny

    parts = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="{minx:.1f} {miny:.1f} {vbw:.1f} {vbh:.1f}" '
        f'width="{width}" height="{height}">'
    )
    parts.append(f'<rect x="{minx:.1f}" y="{miny:.1f}" width="{vbw:.1f}" '
                 f'height="{vbh:.1f}" fill="{background}"/>')

    for di, node in sf.nodes.items():
        if node.node_type == NODE_ROOT:
            continue
        s, e = _endpoints(sf, di)
        col = _node_color(sf, node)
        t = max(node.thickness, 1)
        if node.node_type in (NODE_SEGMENT, NODE_ROUNDED_SEGMENT):
            cap = "round" if node.node_type == NODE_ROUNDED_SEGMENT else "butt"
            parts.append(
                f'<line x1="{s[0]:.2f}" y1="{s[1]:.2f}" x2="{e[0]:.2f}" '
                f'y2="{e[1]:.2f}" stroke="{col}" stroke-width="{t}" '
                f'stroke-linecap="{cap}"/>'
            )
        elif node.node_type in (NODE_CIRCLE, NODE_FILLED_CIRCLE, NODE_ELLIPSE):
            r = t / 2.0
            fill = col if node.node_type == NODE_FILLED_CIRCLE else "none"
            parts.append(
                f'<circle cx="{e[0]:.2f}" cy="{e[1]:.2f}" r="{r:.2f}" '
                f'fill="{fill}" stroke="{col}" stroke-width="2"/>'
            )
        elif node.node_type == NODE_TRIANGLE:
            h = t / 2.0
            parts.append(
                f'<polygon points="{s[0]:.2f},{s[1]-h:.2f} '
                f'{s[0]:.2f},{s[1]+h:.2f} {e[0]:.2f},{e[1]:.2f}" '
                f'fill="{col}" stroke="{col}"/>'
            )
        elif node.node_type in (NODE_TRAPEZOID, NODE_POLYGON):
            h = t / 2.0
            parts.append(
                f'<polygon points="{s[0]-h:.2f},{s[1]:.2f} '
                f'{s[0]+h:.2f},{s[1]:.2f} {e[0]+h:.2f},{e[1]:.2f} '
                f'{e[0]-h:.2f},{e[1]:.2f}" fill="{col}" stroke="{col}"/>'
            )
        else:
            parts.append(
                f'<line x1="{s[0]:.2f}" y1="{s[1]:.2f}" x2="{e[0]:.2f}" '
                f'y2="{e[1]:.2f}" stroke="{col}" stroke-width="{t}" '
                f'stroke-linecap="round"/>'
            )

    # polyfills
    for pf in sf.polyfills:
        pts = []
        anchor = pf.anchor_node_draw_index
        if anchor in sf.nodes:
            s, e = _endpoints(sf, anchor)
            pts.append(f"{e[0]:.2f},{e[1]:.2f}")
        for idx in pf.attached_node_draw_indices:
            if idx in sf.nodes:
                s, e = _endpoints(sf, idx)
                pts.append(f"{e[0]:.2f},{e[1]:.2f}")
        if len(pts) >= 3:
            col = "#%02X%02X%02X" % (pf.color.red, pf.color.green, pf.color.blue)
            parts.append(f'<polygon points="{" ".join(pts)}" fill="{col}" '
                         f'fill-opacity="0.85" stroke="{col}"/>')

    parts.append('</svg>')
    return "\n".join(parts)
