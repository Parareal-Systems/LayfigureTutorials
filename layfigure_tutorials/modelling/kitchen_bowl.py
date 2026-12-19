"""A ceramic bowl: an outline spun with the Screw modifier, cut down to one slice, fluted, and spun again with a
radial array.

Teaches: tracing an outline over a reference image; the Screw modifier (and its Flip for normals facing
inwards); a vertex bevel for a rounded rim; applying a modifier; scaling about the 3D cursor; a radial array
(Array with Object Offset set to a turned empty); doubled vertices and Merge by Distance; Subdivision Surface and
support loops (loop cuts) that keep the foot ring flat.
"""
import math

import bmesh
import bpy

from . import kit, layout

KEY = "kitchen_bowl"
TITLE = "A ceramic bowl"
OBJECTS = ["Ceramic Bowl"]

# The outline (radius, height) in metres, from the middle of the underside out under the foot ring, up the
# outside, over the rim, down the inside to the middle of the inside bottom.
OUTLINE = [
    (0.0, 0.006), (0.0404, 0.006),                      # the hollow under the bowl, inside the foot ring
    (0.0424, 0.0), (0.0518, 0.0), (0.0549, 0.009),      # the foot ring
    (0.0662, 0.018), (0.0807, 0.031), (0.0942, 0.046), (0.1045, 0.062), (0.1107, 0.076),    # the outside
    (0.1139, 0.088), (0.1085, 0.088),                   # the rim (5.5 mm thick)
    (0.1054, 0.077), (0.0995, 0.064), (0.0896, 0.049), (0.0766, 0.035), (0.0621, 0.022),    # the inside
    (0.0476, 0.015), (0.0, 0.013),                      # the inside bottom
]
RIM = (10, 11)              # the two rim corners, rounded on the rim page
RIM_BEVEL = 0.0018          # the vertex bevel's width
FLUTES = 18                 # slices round the bowl
SLICE = 360 / FLUTES        # 20 degrees: the empty's turn
FLUTE_SCALE = 0.93          # the middle of each slice, pulled in towards the middle of the bowl
REF_W, REF_H = 0.30, 0.13   # the reference sheet, metres
REF_Z = 0.055               # the sheet's middle above the bowl's base


def _spot():
    x, y, z, _turn = layout.KITCHEN["Ceramic Bowl"]
    return x, y, z


def _rounded(points, i, width, segments=2):
    """The outline with vertex i rounded like Ctrl + Shift + B: `segments` + 1 points on the arc that meets the
    two edges `width` from the corner."""
    from mathutils import Vector
    p = Vector(points[i])
    a, b = (Vector(points[i - 1]) - p).normalized(), (Vector(points[i + 1]) - p).normalized()
    u = (a + b).normalized()                       # the corner's bisector, into the corner
    half = a.angle(b) / 2
    c = p + u * (width / math.cos(half))           # the arc's centre
    s, e = p + a * width, p + b * width
    a0, a1 = math.atan2((s - c).y, (s - c).x), math.atan2((e - c).y, (e - c).x)
    if a1 - a0 > math.pi:
        a1 -= 2 * math.pi
    elif a0 - a1 > math.pi:
        a1 += 2 * math.pi
    r = (s - c).length
    arc = [(c.x + r * math.cos(a0 + (a1 - a0) * k / segments), c.y + r * math.sin(a0 + (a1 - a0) * k / segments))
           for k in range(segments + 1)]
    return points[:i] + arc + points[i + 1:]


def _outline(stage):
    pts = list(OUTLINE)
    if stage >= 4:          # the rim's two corners, rounded (the later one first, so the index still holds)
        pts = _rounded(pts, RIM[1], RIM_BEVEL)
        pts = _rounded(pts, RIM[0], RIM_BEVEL)
    return pts


def _support(pts):
    """Loop cuts (Ctrl + R) that keep the foot ring's flat bottom and its edges under Subdivision: two cuts across
    the bottom of the foot, one near the bottom of each of its sides, and one each side of the rounded rim."""
    rim_first = RIM[0]                       # the rounded rim: 2 x 3 points from here on
    rim_last = RIM[0] + 5
    cuts = {1: (0.75,), 2: (1 / 3, 2 / 3), 3: (0.25,), rim_first - 1: (0.7,), rim_last: (0.3,)}
    out = []
    for i, p in enumerate(pts):
        out.append(p)
        for t in cuts.get(i, ()):
            q = pts[i + 1]
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def _revolve(pts, columns, angle, flute):
    """The outline turned round Z: `columns` steps over `angle` degrees (a whole turn when 360, with no seam).
    flute: the odd columns (the middle of each slice) pulled in by FLUTE_SCALE. Faces face outwards."""
    bm = bmesh.new()
    whole = abs(angle - 360) < 1e-6
    n = columns if whole else columns + 1
    rows = []
    for r, z in pts:
        if r < 1e-9:
            rows.append([bm.verts.new((0.0, 0.0, z))] * n)      # on the axis: one vertex (the Screw's Merge)
            continue
        row = []
        for j in range(n):
            a = math.radians(angle * j / columns)
            k = FLUTE_SCALE if flute and j % 2 else 1.0
            row.append(bm.verts.new((r * k * math.cos(a), r * k * math.sin(a), z)))
        rows.append(row)
    for i in range(len(rows) - 1):
        for j in range(columns):
            j1 = (j + 1) % n
            face = []
            for v in (rows[i][j], rows[i][j1], rows[i + 1][j1], rows[i + 1][j]):    # this way round: outwards
                if v not in face:
                    face.append(v)
            if len(face) >= 3:
                bm.faces.new(face)
    return bm


def _sheet():
    """The reference drawing: the bowl cut in half, on a 1 cm grid; the outline to trace in dark blue, its points
    as dots."""
    c = kit.Canvas(REF_W, REF_H, px_per_m=2000)
    c.grid(0.01)
    c.grid(0.05, colour=(0.68, 0.74, 0.84), width=0.0006)
    pts = [(r, z - REF_Z) for r, z in OUTLINE]
    section = pts + [(0.0, pts[-1][1])]
    c.fill(section, colour=(0.78, 0.86, 0.95))
    c.fill([(-x, y) for x, y in section], colour=(0.86, 0.90, 0.95))
    c.line([(-x, y) for x, y in pts], width=0.0008, colour=(0.45, 0.55, 0.72))
    c.line(pts, width=0.0010, colour=(0.10, 0.25, 0.60))
    for p in pts:
        c.circle(p, 0.0012, width=0.0006, colour=(0.80, 0.20, 0.10), fill=(0.80, 0.20, 0.10))
    for k in range(-6, 7, 2):           # the middle line (the Screw's axis), dashed
        c.line([(0.0, k * 0.005), (0.0, k * 0.005 + 0.005)], width=0.0006, colour=(0.30, 0.30, 0.30))
    c.line([(-0.14, -REF_Z), (0.14, -REF_Z)], width=0.0006, colour=(0.30, 0.30, 0.30))     # the table
    img = c.image("Ceramic Bowl Reference")
    return img


def _reference():
    x, y, z = _spot()
    return kit.reference("Ceramic Bowl Reference", _sheet(), REF_W, location=(x, y + 0.15, z + REF_Z))


def save_reference():
    kit.save_image(_sheet(), "ceramic_bowl_outline.png")


def _bowl(stage):
    """The bowl as it is at the end of page `stage`: 2 the outline, 3 spun with Screw, 4 a rounded rim, 5 one
    slice (Screw applied), 6 fluted, 7 a radial Array round a turned empty, 8 applied and merged, 9 Subdivision
    with support loops."""
    def build():
        coll = kit.collection("Kitchen")
        pts = _outline(stage)
        if stage <= 4:
            o = kit.profile("Ceramic Bowl", pts, coll, location=_spot())
            if stage >= 3:
                kit.mod(o, "SCREW", angle=math.radians(360), steps=64, render_steps=64, use_merge_vertices=True,
                        merge_threshold=0.001, use_normal_flip=True, use_smooth_shade=True)
        elif stage <= 7:
            o = kit.mesh_object("Ceramic Bowl", _revolve(pts, 2, SLICE, flute=stage >= 6), coll, location=_spot(),
                                smooth=True)
            if stage >= 7:
                turn = kit.new_object("Ceramic Bowl Turn", None, kit.utilities(),
                                      rotation=(0, 0, math.radians(SLICE)), parent=o)
                turn.empty_display_type = "PLAIN_AXES"
                turn.empty_display_size = 0.04
                kit.mod(o, "ARRAY", "Array", count=FLUTES, use_relative_offset=False, use_constant_offset=False,
                        use_object_offset=True, offset_object=turn)
        else:
            if stage >= 9:
                pts = _support(pts)
            o = kit.mesh_object("Ceramic Bowl", _revolve(pts, 2 * FLUTES, 360, flute=True), coll, location=_spot(),
                                smooth=True)
            if stage >= 9:
                kit.mod(o, "SUBSURF", "Subdivision", levels=2, render_levels=2)
        if stage >= 3:
            kit.paint(o, _glaze())
        return o
    return kit.put("Ceramic Bowl", build)


def _glaze():
    return kit.material("Ceramic Bowl Celadon", colour=(0.42, 0.58, 0.48), roughness=0.12)


def page(stage):
    def do():
        if stage == 2:
            _reference()
        o = _bowl(stage)
        kit.show(o)
    return do


def final():
    return [kit.need("Ceramic Bowl", lambda: _bowl(9))]


def check():
    o = bpy.data.objects["Ceramic Bowl"]
    assert [m.type for m in o.modifiers] == ["SUBSURF"], [m.type for m in o.modifiers]
    assert "Ceramic Bowl Turn" not in bpy.data.objects, "the radial array's empty is gone once the array is applied"
    lo, hi = kit.bounds([o])
    size = hi - lo
    assert 0.21 < size.x < 0.23 and 0.21 < size.y < 0.23, size          # about 22 cm across
    assert 0.08 < size.z < 0.095, size
    assert abs(lo.z - layout.TABLE_HEIGHT) < 0.0015, lo.z                # the foot ring stands on the table
    # merged: one closed surface, with no doubled vertices left along the slices' seams
    bm = bmesh.new()
    bm.from_mesh(o.data)
    assert all(e.is_manifold for e in bm.edges), "open seams: the copies were not merged"
    bm.free()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    vol = sum(p.center.dot(p.normal) * p.area for p in me.polygons) / 3
    rim = [((v.co.x) ** 2 + (v.co.y) ** 2) ** 0.5 for v in me.vertices if v.co.z > 0.084]
    ev.to_mesh_clear()
    assert vol > 0, "the faces face inwards"
    assert 0.0002 < vol < 0.0006, vol                                     # ceramic, not a solid lump
    assert max(rim) - min(rim) > 0.003, (max(rim), min(rim))              # the flutes show at the rim
    assert [m.name for m in o.data.materials] == ["Ceramic Bowl Celadon"]


PAGES = [
    dict(title="What you will make",
         goal="A fluted ceramic bowl, 22 cm across, with a rounded rim and a foot ring. You spin half its outline "
              "into a bowl, shape one slice, and repeat that slice 18 times.",
         steps=["Press Ctrl + N > General for a new file (File > New > General). Or keep your kitchen: the bowl "
                "stands on the dining table, 0.76 m up.",
                "Delete the default cube: click it, press X (delete) and pick Delete.",
                "Hover over the 3D view and look around: middle mouse drag orbits, Shift + middle mouse drag pans "
                "and the mouse wheel zooms.",
                "Press Numpad 1 for the front view, where you will trace. Numpad . (full stop) zooms to whatever is "
                "selected."],
         keys=[("Ctrl + N", "new file menu"), ("Click", "select"), ("X", "delete"),
               ("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom"), ("Numpad 1", "front view"), ("Numpad .", "zoom to the selection"),
               ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="Trace the outline",
         goal="A round object is easiest made from half its cross-section, spun round. Trace that outline over a "
              "drawing: from the middle of the underside, round the foot, over the rim and down the inside.",
         steps=["Click Save the Reference Image below: it saves the drawing and copies its path.",
                "Hover over the 3D view and press Shift + A > Image > Reference. In the file browser, click the path "
                "field, press Ctrl + V (paste) and Enter, then click the blue button.",
                "In the sidebar (N), Item tab, set Location X 0.85, Y -0.13, Z 0.815 and Rotation X 90. In the "
                "Object Data tab (the picture icon), set Size 0.3.",
                "Press Shift + A > Mesh > Plane and set Location X 0.85, Y -0.28, Z 0.76. Press F2 and name it "
                "Ceramic Bowl. Press Shift + S > Cursor to Selected, then Numpad 1 (front view).",
                "Press Tab (Edit Mode), A (select all), then M (merge) > At Center: the plane is now one point. "
                "Press G, Z, 0.006, Enter to put it on the first dot.",
                "Hold Ctrl and right-click on each red dot in turn, round the outline: each adds a point joined to "
                "the last. End on the middle of the inside bottom, then press Tab."],
         keys=[("Shift + A", "add menu"), ("Ctrl + V", "paste"), ("Enter", "confirm"), ("N", "sidebar"),
               ("F2", "rename"), ("Shift + S", "snap menu"), ("Numpad 1", "front view"),
               ("Tab", "Edit Mode on and off"), ("A", "select all"), ("M", "merge menu"), ("G", "move"),
               ("Z", "(while moving) only up and down"), ("Ctrl + right-click", "add a joined point")],
         note="Every point of the outline becomes a ring of points round the bowl, so a few well-placed points are "
              "better than many.",
         actions=[("Save the Reference Image", "IMAGE_DATA", save_reference)],
         do=page(2)),
    dict(title="Spin it: Screw",
         goal="The Screw modifier turns the outline all the way round the bowl's middle line (its Z axis), like a "
              "potter's wheel. The outline stays editable: change a point and the whole bowl follows.",
         steps=["Click Ceramic Bowl. Properties editor > Modifier tab (the blue wrench) > Add Modifier > Generate > "
                "Screw.",
                "Set Angle 360 degrees, Steps Viewport 64 and Render 64 (64 points round the rim).",
                "Tick Merge: the two points on the middle line become one, so there is no hole and no pinch there.",
                "Open Normals (the way faces point) in the Screw panel and tick Flip. Drawn this way round, the faces "
                "would point inwards and the bowl would look dark.",
                "Material tab (the red sphere): New, named Ceramic Bowl Celadon, with a soft grey-green Base Color "
                "and Roughness 0.12 for a glaze."],
         keys=[("Click", "select")],
         note="To see which way faces point, open the Overlays menu (top right of the 3D view) and tick Face "
              "Orientation: blue is the outside, red the inside.",
         do=page(3)),
    dict(title="A rounded rim",
         goal="A sharp rim looks like cardboard; real ceramic is rounded. Round the outline's two rim corners and "
              "the Screw rounds the whole rim at once.",
         steps=["Press Tab (Edit Mode) on the outline: you see its points, and the bowl stays as it is.",
                "Click the outer rim point and Shift + click the inner one.",
                "Press Ctrl + Shift + B (vertex bevel) and move the mouse a little. Type 0.0018, roll the mouse "
                "wheel to 2 segments, then click.",
                "Check the Bevel panel at the bottom left reads Width 0.0018 and Segments 2.",
                "Press Tab: the rim is round all the way along."],
         keys=[("Tab", "Edit Mode on and off"), ("Click", "select a point"), ("Shift + click", "add to the selection"),
               ("Ctrl + Shift + B", "bevel points"), ("Mouse wheel", "(while bevelling) segments"),
               ("Ctrl + B", "bevel edges")],
         note="Ctrl + B bevels edges; Ctrl + Shift + B bevels single points, like the corners of an outline. Either "
              "way, the panel at the bottom left takes exact numbers until you do something else.",
         do=page(4)),
    dict(title="Down to one slice",
         goal="For the flutes you need one slice of the bowl, not the whole of it. The Screw can turn part of the "
              "way: 20 degrees, in two steps, so the slice has a middle line to shape.",
         steps=["In the Screw modifier, set Angle 20 degrees, Steps Viewport 2 and Render 2.",
                "Hover over the modifier and press Ctrl + A (its header's arrow menu > Apply). The slice is now a "
                "real mesh you can edit.",
                "Press Tab and look at it: three columns of points, the left edge, the middle and the right edge."],
         keys=[("Ctrl + A", "(over a modifier) apply it"), ("Tab", "Edit Mode on and off")],
         note="Applying turns the modifier's result into the mesh, and the modifier goes. The outline is gone "
              "afterwards, so get the rim right first.",
         do=page(5)),
    dict(title="Shape a flute",
         goal="Pull the middle of the slice in towards the bowl's centre. Once the slices are side by side, each "
              "one is a hollow between two ridges: a flute.",
         steps=["In Edit Mode, press 1 (vertex select). Alt + click an edge of the middle column, one that runs up "
                "the bowl: the whole middle line is selected.",
                "The 3D cursor should still be in the middle of the bowl, from the outline page. If not, press Tab, "
                "Shift + S > Cursor to Selected, then Tab again.",
                "Press . (full stop: the pivot point menu) and pick 3D Cursor: scaling now works towards it.",
                "Press S, then Shift + Z (scale across, not up and down), type 0.93 and press Enter.",
                "Press . again and pick Median Point, the usual pivot. Press Tab."],
         keys=[("1", "vertex select"), ("Alt + click", "select a whole loop"), ("Tab", "Edit Mode on and off"),
               ("Shift + S", "snap menu"), (".", "pivot point menu"), ("S", "scale"),
               ("Shift + Z", "(while scaling) not up and down"), ("Enter", "confirm")],
         note="Shift with an axis key means everything but that axis. The middle line keeps its height and only "
              "moves in, so the slice keeps its profile and the rim stays level.",
         do=page(6)),
    dict(title="A radial array",
         goal="Repeat the slice all round the bowl with an Array. It can turn each copy instead of moving it, by "
              "as much as an empty (an object with no mesh) is turned: 20 degrees, one slice.",
         steps=["In Object Mode, with the 3D cursor in the bowl's middle, press Shift + A > Empty > Plain Axes.",
                "Press R (rotate), Z, 20, Enter. Press F2 and name it Ceramic Bowl Turn.",
                "Click the bowl. Add Modifier > Generate > Array (Legacy) and set Count 18.",
                "Untick Relative Offset, or the copies are pushed sideways. Tick Object Offset and pick Ceramic Bowl "
                "Turn as its Object.",
                "Click the empty, press R, Z and move the mouse: the copies fan out. Right-click to cancel, so it "
                "stays at exactly 20 degrees."],
         keys=[("Shift + A", "add menu"), ("R", "rotate"), ("Z", "(while rotating) about Z only"),
               ("Enter", "confirm"), ("F2", "rename"), ("Click", "select"), ("Right-click", "cancel the turn"),
               ("Shift + S", "snap menu")],
         note="If the copies spiral away, the empty is not on the bowl's origin. Click it and press Shift + S > "
              "Selection to Cursor, with the cursor still in the bowl's middle.",
         do=page(7)),
    dict(title="Apply it and merge",
         goal="Make the 18 slices one piece. Applied, they are 18 separate slices whose edges lie on top of each "
              "other: doubled points, which show as dark seams once the bowl is smooth.",
         steps=["Click the bowl, hover over the Array and press Ctrl + A to apply it.",
                "Click Ceramic Bowl Turn and press X > Delete: the empty is not needed any more.",
                "Click the bowl and press Tab, then A, then M > By Distance.",
                "The status bar (along the bottom) says how many vertices (points) were removed: 412, from the "
                "copies' shared edges and middles. Press Tab."],
         keys=[("Click", "select"), ("Ctrl + A", "(over a modifier) apply it"), ("X", "delete"),
               ("Tab", "Edit Mode on and off"), ("A", "select all"), ("M", "merge menu: By Distance")],
         note="Doubled points cause strange shading and faces that will not bevel. M > By Distance is the cure; the "
              "Array's own Merge option does the same while it is live.",
         do=page(8)),
    dict(title="Smooth it: Subdivision and support loops",
         goal="Subdivision Surface smooths the bowl into soft, glazed curves, and loop cuts close to the foot ring "
              "keep its bottom flat so the bowl stands on the table.",
         steps=["Click the bowl and press Ctrl + 2: a Subdivision Surface modifier at level 2.",
                "Orbit (middle mouse drag) to look at the foot ring from below: it has gone soft and lifts off the "
                "table.",
                "Press Tab. Hover over the flat bottom of the foot ring, near one of the short edges across it, and "
                "press Ctrl + R: a yellow loop shows all round.",
                "Roll the mouse wheel to 2 cuts, click, then right-click to leave them in place.",
                "Add a cut near the bottom of the foot's outer and inner sides, and one on each side of the rim. "
                "For each: Ctrl + R, click, slide it close to the edge, click.",
                "Press Tab: crisp where it should be, smooth everywhere else."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("Ctrl + right-click", "add a joined point"),
               ("Shift + S", "snap menu"), ("M", "merge menu"), ("Ctrl + Shift + B", "bevel points"),
               ("Ctrl + A", "(over a modifier) apply it"), ("Alt + click", "select a whole loop"),
               ("Ctrl + 2", "Subdivision Surface, level 2"), ("Ctrl + R", "loop cut")],
         note="Subdivision rounds every corner, and the closer two loops are, the tighter the curve between them. "
              "That is all a support loop is.",
         do=page(9)),
]
