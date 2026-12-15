"""Drawing helpers for the chip level: wires, vias and via staircases on ASAP7.

What the KLayout DRC deck of the PDK asks for, and how it is met here:
  * V1 ... V6: a via must be exactly as wide as the metal above it and enclosed by
    the metal below on two opposite sides. A via that is the full intersection
    of two crossing wires does both (via()).
  * V7: the deck checks the left and right edges of the via against M8. A via as
    wide as M7, under an M8 stub of the same width, passes (up78()).
  * V8: a cut is exactly 40 x 40 nm. Crossings of M8 and M9 get an array of cuts (via8()).
  * M8/M9: an edge of 1 um or more needs 1 um to the next shape of the layer.
"""
import math
import os
import sys

PDK = os.path.join(os.environ.get("PDK_ROOT", "/foss/pdks"), "asap7")
sys.path.insert(0, os.path.join(PDK, "libs.tech", "klayout", "python"))
import asap7_layout as gen

db = gen.db
# metal level -> (GDS layer, direction, minimum width in um)
METAL = {1: (19, "V", 0.018), 2: (20, "H", 0.018), 3: (30, "V", 0.018), 4: (40, "H", 0.024), 5: (50, "V", 0.024),
         6: (60, "H", 0.032), 7: (70, "V", 0.032), 8: (80, "H", 0.040), 9: (90, "V", 0.040)}
VIA = {1: 21, 2: 25, 3: 35, 4: 45, 5: 55, 6: 65, 7: 75, 8: 85}     # via above metal n
L_PAD, L_BOUNDARY, L_TEXT = 96, 235, 251
SEG, OVER = 0.40, 0.12            # staircase step and wire length past a via
W7 = 0.16                         # M7 width wherever M7 goes up to M8


def r(x):
    return round(x, 4)


def hwire(c, n, x1, x2, y, w=None):
    """Horizontal wire on metal n, centred on y. Returns its box (x1, y1, x2, y2)."""
    w = w or METAL[n][2]
    b = (r(min(x1, x2)), r(y - w / 2), r(max(x1, x2)), r(y + w / 2))
    c.box(METAL[n][0], *b)
    return b


def vwire(c, n, x, y1, y2, w=None):
    """Vertical wire on metal n, centred on x. Returns its box."""
    w = w or METAL[n][2]
    b = (r(x - w / 2), r(min(y1, y2)), r(x + w / 2), r(max(y1, y2)))
    c.box(METAL[n][0], *b)
    return b


def cross(a, b):
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    if x2 <= x1 or y2 <= y1:
        raise ValueError(f"the wires {a} and {b} do not cross")
    return x1, y1, x2, y2


def via(c, n, a, b):
    """Via above metal n (1 ... 6): the intersection of the boxes a (metal n) and b (metal n + 1)."""
    c.box(VIA[n], *[r(v) for v in cross(a, b)])


def via8(c, a, b, cut=0.04, pitch=0.14, most=4):
    """V8 cuts of 40 x 40 nm where the M8 box a and the M9 box b overlap, at least 30 nm inside."""
    x1, y1, x2, y2 = cross(a, b)
    nx = min(most, int(math.floor((x2 - x1 - 0.06 - cut) / pitch + 1e-6)) + 1)
    ny = min(most, int(math.floor((y2 - y1 - 0.06 - cut) / pitch + 1e-6)) + 1)
    if nx < 1 or ny < 1:
        raise ValueError(f"V8: the overlap of {a} and {b} is too small")
    xs = (x1 + x2) / 2 - ((nx - 1) * pitch + cut) / 2
    ys = (y1 + y2) / 2 - ((ny - 1) * pitch + cut) / 2
    for i in range(nx):
        for j in range(ny):
            x, y = math.floor((xs + i * pitch) * 1000 + 0.5) / 1000, math.floor((ys + j * pitch) * 1000 + 0.5) / 1000
            c.box(VIA[8], r(x), r(y), r(x + cut), r(y + cut))


def up78(c, x, y, y_to, w=W7):
    """V7 of w x w at (x, y) under a vertical M8 stub of the same width that runs on to y_to.
    The M7 wire below must be w wide and reach at least 30 nm past the via on both sides.
    Returns the box of the stub; the caller lets it end inside the M8 wire it feeds."""
    s = 1 if y_to > y else -1
    c.box(VIA[7], r(x - w / 2), r(y - w / 2), r(x + w / 2), r(y + w / 2))
    b = (r(x - w / 2), r(min(y - s * (w / 2 + 0.03), y_to)), r(x + w / 2), r(max(y - s * (w / 2 + 0.03), y_to)))
    c.box(METAL[8][0], *b)
    return b


def stair(c, x, y, n_from, n_to, sx=1, sy=1, w_top=None):
    """Via staircase from metal n_from up to n_to (at most M7).

    (x, y) is a point on the centre line of an existing wire on n_from that
    extends at least OVER to both sides of it. Every level adds one wire in
    its own direction, running SEG towards sx (horizontal levels) or sy
    (vertical levels); the last one is w_top wide if given. Returns (x, y, box)
    of the last wire: the point is where a via may sit, the box is that wire.
    """
    w0 = METAL[n_from][2]
    prev = (r(x - w0 / 2), r(y - OVER), r(x + w0 / 2), r(y + OVER)) if METAL[n_from][1] == "V" else \
           (r(x - OVER), r(y - w0 / 2), r(x + OVER), r(y + w0 / 2))
    box = prev
    for n in range(n_from + 1, n_to + 1):
        w = w_top if (n == n_to and w_top) else None
        if METAL[n][1] == "H":
            box = hwire(c, n, x - sx * OVER, x + sx * SEG, y, w)
            via(c, n - 1, prev, box)
            x = r(x + sx * (SEG - 2 * OVER))
        else:
            box = vwire(c, n, x, y - sy * OVER, y + sy * SEG, w)
            via(c, n - 1, prev, box)
            y = r(y + sy * (SEG - 2 * OVER))
        prev = box
    return x, y, box


def labels_of(cell):
    """Pin name -> (metal level, box) from the labels a PDK generator wrote on M1/M2."""
    ly, u = cell.layout, cell.layout.dbu
    pins = {}
    for n in (1, 2):
        boxes = [s.box.to_dtype(u) for s in cell.cell.shapes(ly.layer(METAL[n][0], 0)).each() if s.is_box()]
        for s in cell.cell.shapes(ly.layer(METAL[n][0], L_TEXT)).each():
            if s.is_text():
                p = db.DPoint(s.text.x * u, s.text.y * u)
                hit = [b for b in boxes if b.contains(p)]
                if hit:
                    pins[s.text.string] = (n, (hit[0].left, hit[0].bottom, hit[0].right, hit[0].top))
    return pins
