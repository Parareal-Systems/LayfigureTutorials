"""A teapot: a body and a lid each spun from an outline with the Screw modifier, a handle drawn as a curve with an
oval profile, and a spout drawn as a curve that tapers.

Teaches: tracing outlines over a reference image; Screw, Subdivision Surface and Solidify, and their order in the
stack; edge loops in an outline (each point is a ring round the body); a vertex bevel at the base; Bézier curves
(adding points, automatic handles), a curve bevelled with a profile object, a curve tapered by its points' radius;
Solidify on a curve; parenting the parts to the body.
"""
import math

import bpy

from . import kit, layout

KEY = "kitchen_teapot"
TITLE = "A teapot"
OBJECTS = ["Teapot", "Teapot Lid", "Teapot Handle", "Teapot Spout"]

# Outlines (radius, height) in metres, the teapot's base centre at (0, 0).
BODY = [(0.0, 0.0), (0.040, 0.0), (0.054, 0.0),                 # the bottom, to the base corner
        (0.055, 0.006), (0.066, 0.012), (0.075, 0.025), (0.080, 0.042), (0.080, 0.062), (0.075, 0.082),  # foot, belly
        (0.065, 0.099), (0.053, 0.110), (0.047, 0.114),         # the shoulder
        (0.046, 0.122)]                                         # the collar the lid sits on
BASE_CORNER = 2
BASE_BEVEL = 0.003
WALL = 0.004            # Solidify
LID = [(0.0, 0.176), (0.0075, 0.1742), (0.012, 0.168), (0.0115, 0.159), (0.006, 0.1535),   # the knob
       (0.007, 0.1485), (0.016, 0.1445), (0.030, 0.139), (0.042, 0.132),                  # the dome
       (0.050, 0.1265), (0.050, 0.1228),                                                   # its edge, on the collar
       (0.0405, 0.1228), (0.0405, 0.114), (0.0365, 0.114), (0.0365, 0.1228),              # the skirt inside
       (0.025, 0.130), (0.0, 0.133)]                                                       # the underside
HANDLE = [(-0.058, 0.102), (-0.098, 0.109), (-0.115, 0.080), (-0.104, 0.043), (-0.070, 0.030)]     # (x, z)
HANDLE_OVAL = (0.005, 0.007)     # the profile's half-sizes: in the handle's plane, and across it
SPOUT = [(0.060, 0.038), (0.092, 0.058), (0.112, 0.092), (0.124, 0.120)]
SPOUT_RADII = [1.0, 0.75, 0.52, 0.42]
SPOUT_DEPTH = 0.015              # Bevel Depth: the radius where a point's Radius is 1
SPOUT_WALL = 0.0015
REF_W, REF_H = 0.32, 0.22
REF_Z = 0.09                     # the sheet's middle above the base


def _spot():
    x, y, z, _turn = layout.KITCHEN["Teapot"]
    return x, y, z


def _turn(stage):
    return math.radians(layout.KITCHEN["Teapot"][3]) if stage >= 10 else 0.0


def _rounded(points, i, width, segments=2):
    """The outline with vertex i rounded like Ctrl + Shift + B: `segments` + 1 points on the arc that meets the
    two edges `width` from the corner."""
    from mathutils import Vector
    p = Vector(points[i])
    a, b = (Vector(points[i - 1]) - p).normalized(), (Vector(points[i + 1]) - p).normalized()
    u = (a + b).normalized()
    c = p + u * (width / math.cos(a.angle(b) / 2))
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


def _body_outline(stage):
    pts = list(BODY)
    if stage >= 4:          # two edge loops in the collar: Subdivide its edge with 2 cuts
        (r0, z0), (r1, z1) = pts[-2], pts[-1]
        pts[-1:-1] = [(r0 + (r1 - r0) * t, z0 + (z1 - z0) * t) for t in (1 / 3, 2 / 3)]
    if stage >= 5:
        pts = _rounded(pts, BASE_CORNER, BASE_BEVEL)
    return pts


def _screw(o, flip):
    kit.mod(o, "SCREW", angle=math.radians(360), steps=48, render_steps=48, use_merge_vertices=True,
            merge_threshold=0.001, use_normal_flip=flip, use_smooth_shade=True)


def _glaze():
    return kit.material("Teapot Glaze", colour=(0.05, 0.20, 0.42), roughness=0.12)


def _bezier(name, points, coll, radii=None):
    """A Bézier curve through `points` (x, z), standing in the teapot's front plane (Shift + A > Curve > Bézier
    with Rotation X 90), automatic handles."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for k, (p, (x, z)) in enumerate(zip(sp.bezier_points, points)):
        p.co = (x, z, 0.0)
        p.handle_left_type = p.handle_right_type = "AUTO"
        p.radius = radii[k] if radii else 1.0
    sp.use_smooth = True
    cu.resolution_u = 12                  # (Blender's default)
    return kit.new_object(name, cu, coll, rotation=(math.radians(90), 0, 0))


def _converted(name, curve, coll, parent, helpers=()):
    """What Object > Convert > Mesh makes of `curve`: a mesh object in its place. The curve and its helpers
    (the profile) go, as they would by hand once the mesh is made."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(curve.evaluated_get(dg), depsgraph=dg)
    me.name = name
    rot = curve.rotation_euler.copy()
    for x in (curve, *helpers):
        data = x.data
        bpy.data.objects.remove(x, do_unlink=True)
        if data is not None and data.users == 0:
            bpy.data.curves.remove(data)
    return kit.new_object(name, me, coll, rotation=rot, parent=parent)


# -- the pieces, as they are at the end of page `stage` ---------------------------------------------------------
def _body(stage):
    """2 the outline, 3 Screw and Subdivision, 4 edge loops at the lip, 5 a bevelled base, 6 Solidify,
    10 turned to its place on the table."""
    def build():
        o = kit.profile("Teapot", _body_outline(stage), kit.collection("Kitchen"), location=_spot())
        o.rotation_euler = (0, 0, _turn(stage))
        if stage >= 3:
            _screw(o, flip=True)
            if stage >= 6:
                kit.mod(o, "SOLIDIFY", thickness=WALL, offset=-1.0, use_even_offset=True)
            kit.mod(o, "SUBSURF", "Subdivision", levels=2, render_levels=2)
            kit.paint(o, _glaze())
        return o
    return kit.put("Teapot", build)


def _lid(body):
    def build():
        o = kit.profile("Teapot Lid", LID, kit.collection("Kitchen"), parent=body)
        _screw(o, flip=False)
        kit.mod(o, "SUBSURF", "Subdivision", levels=2, render_levels=2)
        return kit.paint(o, _glaze())
    return build


def _handle(body):
    def build():
        coll = kit.collection("Kitchen")
        curve = _bezier("Teapot Handle (curve)", HANDLE, coll)
        prof = bpy.data.curves.new("Teapot Handle Profile", "CURVE")
        sp = prof.splines.new("BEZIER")
        sp.bezier_points.add(3)
        sp.use_cyclic_u = True
        for p, co in zip(sp.bezier_points, ((1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0))):
            p.co = co
            p.handle_left_type = p.handle_right_type = "AUTO"
        po = kit.new_object("Teapot Handle Profile", prof, coll)
        po.scale = (HANDLE_OVAL[0], HANDLE_OVAL[1], 1.0)
        cu = curve.data
        cu.bevel_mode = "OBJECT"
        cu.bevel_object = po
        cu.use_fill_caps = True
        o = _converted("Teapot Handle", curve, coll, body, helpers=(po,))
        return kit.paint(o, _glaze())
    return build


def _spout(body):
    def build():
        coll = kit.collection("Kitchen")
        curve = _bezier("Teapot Spout (curve)", SPOUT, coll, radii=SPOUT_RADII)
        cu = curve.data
        cu.bevel_mode = "ROUND"
        cu.bevel_depth = SPOUT_DEPTH
        cu.bevel_resolution = 4
        cu.use_fill_caps = False
        o = _converted("Teapot Spout", curve, coll, body)
        kit.mod(o, "SOLIDIFY", thickness=SPOUT_WALL, offset=-1.0, use_even_offset=True)
        return kit.paint(o, _glaze())
    return build


def _part(name, build, body, changed):
    """Our part `name` on `body`: built again when this page changes it, or when ours hangs on an older body."""
    o = bpy.data.objects.get(name)
    if changed or (o is not None and kit.mine(o) and o.parent is not body):
        return kit.put(name, build)
    return kit.need(name, build)


def _sheet():
    """The reference drawing, from the front on a 1 cm grid: the body and the lid cut in half (their outlines to
    trace, with dots), the handle and the spout with the points of their curves."""
    from mathutils import Vector
    from mathutils.geometry import interpolate_bezier
    c = kit.Canvas(REF_W, REF_H, px_per_m=2000)
    c.grid(0.01)
    c.grid(0.05, colour=(0.68, 0.74, 0.84), width=0.0006)
    dz = -REF_Z
    body = [(r, z + dz) for r, z in BODY]
    lid = [(r, z + dz) for r, z in LID]

    def tube(points, radii, width):
        """Sample the curve as Blender draws it (automatic handles) and fill its outline."""
        cu = bpy.data.curves.new("tmp", "CURVE")
        sp = cu.splines.new("BEZIER")
        sp.bezier_points.add(len(points) - 1)
        for p, (x, z) in zip(sp.bezier_points, points):
            p.co = (x, z + dz, 0)
            p.handle_left_type = p.handle_right_type = "AUTO"
        bp = sp.bezier_points
        line, rad = [], []
        for k in range(len(bp) - 1):
            seg = interpolate_bezier(bp[k].co, bp[k].handle_right, bp[k + 1].handle_left, bp[k + 1].co, 12)
            for t, q in enumerate(seg[:-1] if k < len(bp) - 2 else seg):
                line.append(Vector((q.x, q.y)))
                rad.append(radii[k] + (radii[k + 1] - radii[k]) * t / 11)
        bpy.data.curves.remove(cu)
        left, right = [], []
        for k, q in enumerate(line):
            d = (line[min(k + 1, len(line) - 1)] - line[max(k - 1, 0)]).normalized()
            n = Vector((-d.y, d.x)) * rad[k] * width
            left.append(q + n)
            right.append(q - n)
        c.fill([tuple(v) for v in left + right[::-1]], colour=(0.86, 0.90, 0.95))
        c.line([tuple(v) for v in left], width=0.0007, colour=(0.45, 0.55, 0.72))
        c.line([tuple(v) for v in right], width=0.0007, colour=(0.45, 0.55, 0.72))
        c.line([tuple(v) for v in line], width=0.0005, colour=(0.30, 0.30, 0.30))

    tube(HANDLE, [1.0] * len(HANDLE), HANDLE_OVAL[0])
    tube(SPOUT, SPOUT_RADII, SPOUT_DEPTH)
    c.fill(body + [(-r, z) for r, z in body[::-1]], colour=(0.80, 0.87, 0.95))
    c.fill(lid + [(-r, z) for r, z in lid[::-1]], colour=(0.80, 0.90, 0.86))
    c.line([(-r, z) for r, z in body], width=0.0008, colour=(0.45, 0.55, 0.72))
    c.line([(-r, z) for r, z in lid], width=0.0008, colour=(0.40, 0.62, 0.50))
    c.line(body, width=0.0011, colour=(0.10, 0.25, 0.60))
    c.line(lid, width=0.0011, colour=(0.10, 0.45, 0.25))
    for p in body:
        c.circle(p, 0.0012, width=0.0006, colour=(0.80, 0.20, 0.10), fill=(0.80, 0.20, 0.10))
    for p in lid:
        c.circle(p, 0.0010, width=0.0005, colour=(0.10, 0.45, 0.25), fill=(0.10, 0.45, 0.25))
    for x, z in HANDLE + SPOUT:
        c.circle((x, z + dz), 0.0014, width=0.0006, colour=(0.85, 0.50, 0.05), fill=(0.85, 0.50, 0.05))
    for k in range(-10, 10, 2):         # the middle line (the Screw's axis), dashed
        c.line([(0.0, k * 0.005), (0.0, k * 0.005 + 0.005)], width=0.0006, colour=(0.30, 0.30, 0.30))
    c.line([(-0.15, dz), (0.15, dz)], width=0.0006, colour=(0.30, 0.30, 0.30))       # the table
    img = c.image("Teapot Reference")
    return img


def _reference():
    x, y, z = _spot()
    return kit.reference("Teapot Reference", _sheet(), REF_W, location=(x, y + 0.15, z + REF_Z))


def save_reference():
    kit.save_image(_sheet(), "teapot_outlines.png")


def page(stage):
    def do():
        if stage == 2:
            _reference()
        body = _body(stage) if stage <= 6 or stage == 10 else kit.need("Teapot", lambda: _body(stage))
        shown = [body]
        if stage >= 7:
            shown.insert(0, _part("Teapot Lid", _lid(body), body, stage == 7))
        if stage >= 8:
            shown.insert(0, _part("Teapot Handle", _handle(body), body, stage == 8))
        if stage >= 9:
            shown.insert(0, _part("Teapot Spout", _spout(body), body, stage == 9))
        if stage == 10:
            shown = [body] + shown[:-1]
        kit.show(*shown)
    return do


def final():
    body = kit.need("Teapot", lambda: _body(10))
    return [body] + [_part(n, b(body), body, False) for n, b in
                     (("Teapot Lid", _lid), ("Teapot Handle", _handle), ("Teapot Spout", _spout))]


def _local_bounds(body, objs):
    """(min, max) of the evaluated objects in the body's own frame (its turn on the table undone)."""
    from mathutils import Vector
    dg = bpy.context.evaluated_depsgraph_get()
    inv = body.matrix_world.inverted()
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in objs:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        m = inv @ o.matrix_world
        for v in me.vertices:
            p = m @ v.co
            lo, hi = Vector(map(min, lo, p)), Vector(map(max, hi, p))
        ev.to_mesh_clear()
    return lo, hi


def _volume(o):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    vol = sum(p.center.dot(p.normal) * p.area for p in me.polygons) / 3
    ev.to_mesh_clear()
    return vol


def _spout_ends(spout):
    """The radius of the spout's two open ends (root, tip), from its own mesh (before Solidify)."""
    from mathutils import Vector
    me = spout.data
    ends = {0: [], 1: []}
    counts = {}
    for p in me.polygons:
        for k in p.edge_keys:
            counts[k] = counts.get(k, 0) + 1
    rim = {v for k, n in counts.items() if n == 1 for v in k}
    a, b = Vector((*SPOUT[0], 0)), Vector((*SPOUT[-1], 0))
    for i in rim:
        co = me.vertices[i].co
        ends[0 if (co - a).length < (co - b).length else 1].append(co)
    out = []
    for k in (0, 1):
        c = sum(ends[k], Vector()) / max(len(ends[k]), 1)
        out.append(sum((v - c).length for v in ends[k]) / max(len(ends[k]), 1))
    return out


def _body_radius(z):
    """The body outline's radius at height z."""
    for (r0, z0), (r1, z1) in zip(BODY, BODY[1:]):
        if z0 <= z <= z1 and z1 > z0:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return 0.0


def check():
    body = bpy.data.objects["Teapot"]
    lid, handle, spout = (bpy.data.objects[n] for n in ("Teapot Lid", "Teapot Handle", "Teapot Spout"))
    assert [m.type for m in body.modifiers] == ["SCREW", "SOLIDIFY", "SUBSURF"], [m.type for m in body.modifiers]
    assert [m.type for m in lid.modifiers] == ["SCREW", "SUBSURF"], [m.type for m in lid.modifiers]
    assert all(o.parent is body for o in (lid, handle, spout)), "the lid, handle and spout hang on the body"
    assert handle.type == "MESH" and spout.type == "MESH", "the curves are converted to meshes"
    assert "Teapot Handle Profile" not in bpy.data.objects, "the profile goes once the handle is a mesh"
    assert [m.type for m in spout.modifiers] == ["SOLIDIFY"], [m.type for m in spout.modifiers]
    root, tip = _spout_ends(spout)
    assert 0.012 < root < 0.017 and tip < 0.5 * root, (root, tip)          # it tapers, and is open at both ends
    for x, z in (HANDLE[0], HANDLE[-1], SPOUT[0]):                           # the ends are buried in the body
        assert 0.002 < _body_radius(z) - abs(x) < 0.03, (x, z, _body_radius(z))
    assert abs(math.degrees(body.rotation_euler.z) - layout.KITCHEN["Teapot"][3]) < 1e-3
    lo, hi = _local_bounds(body, [body, lid, handle, spout])
    size = hi - lo
    assert 0.24 < size.x < 0.27, size                      # spout tip to handle
    assert 0.15 < size.y < 0.17, size                      # the belly
    assert 0.165 < size.z < 0.185, size                    # base to knob
    assert abs(lo.z) < 0.001, lo.z                         # it stands on the table
    blo, bhi = _local_bounds(body, [body])
    llo, _lhi = _local_bounds(body, [lid])
    assert 0.0 < (llo.z - 0.114) and llo.z < bhi.z, (llo.z, bhi.z)       # the skirt drops inside the collar
    _slo, shi = _local_bounds(body, [spout])
    assert shi.z > 0.115, shi.z                            # the spout's tip is as high as the tea can be
    assert _volume(body) > 0 and _volume(lid) > 0, "faces inside out"
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    assert not BVHTree.FromObject(lid, dg).overlap(BVHTree.FromObject(body, dg)), "the lid cuts into the body"
    assert body.data.materials[0].name == "Teapot Glaze"


PAGES = [
    dict(title="What you will make",
         goal="A round-bellied teapot, 25 cm from spout to handle and about 18 cm high. The body and the lid are spun "
              "from outlines; the handle and the spout are drawn as thick curves.",
         steps=["Press Ctrl + N > General for a new file (File > New > General). Or keep your kitchen: the teapot "
                "stands on the dining table, 0.76 m up.",
                "Delete the default cube: click it, press X (delete) and pick Delete.",
                "Hover over the 3D view and look around: middle mouse drag orbits, Shift + middle mouse drag pans "
                "and the mouse wheel zooms. Numpad . (full stop) zooms to the selection.",
                "Press Numpad 1 (front view). You model the teapot facing it and turn it into place on the last "
                "page."],
         keys=[("Ctrl + N", "new file menu"), ("Click", "select"), ("X", "delete"),
               ("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom"), ("Numpad .", "zoom to the selection"), ("Numpad 1", "front view"),
               ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="Trace the body's outline",
         goal="The body is round, so half its outline is enough. Trace one line from the middle of the base, round "
              "the belly and the shoulder, up to the collar the lid sits on.",
         steps=["Click Save the Reference Image below: it saves the drawing and copies its path.",
                "Hover over the 3D view and press Shift + A > Image > Reference. In the file browser, click the path "
                "field, press Ctrl + V (paste) and Enter, then click the blue button.",
                "In the sidebar (N), Item tab, set Location X 0.38, Y -0.15, Z 0.85 and Rotation X 90. In the "
                "Object Data tab (the picture icon), set Size 0.32.",
                "Press Shift + A > Mesh > Plane and set Location X 0.38, Y -0.3, Z 0.76. Press F2 and name it "
                "Teapot. Press Shift + S > Cursor to Selected, then Numpad 1 (front view).",
                "Press Tab (Edit Mode), A (select all), then M (merge) > At Center: one point, at the middle of the "
                "base (the first red dot).",
                "Hold Ctrl and right-click on each red dot in turn, up to the top of the collar. Leave the green and "
                "orange dots: they are for the lid, handle and spout. Press Tab."],
         keys=[("Shift + A", "add menu"), ("Ctrl + V", "paste"), ("Enter", "confirm"), ("N", "sidebar"),
               ("F2", "rename"), ("Shift + S", "snap menu"), ("Numpad 1", "front view"),
               ("Tab", "Edit Mode on and off"), ("A", "select all"), ("M", "merge menu"),
               ("Ctrl + right-click", "add a joined point")],
         note="Keep the first point exactly on the middle line: X 0 in the sidebar's Vertex fields. If it is off, "
              "the spun base gets a hole or a pinch.",
         actions=[("Save the Reference Image", "IMAGE_DATA", save_reference)],
         do=page(2)),
    dict(title="Spin it, and smooth it",
         goal="The Screw modifier spins the outline into the body; Subdivision Surface smooths its 48 sides into a "
              "round belly. The outline stays editable under both.",
         steps=["Click Teapot. Properties editor > Modifier tab (the blue wrench) > Add Modifier > Generate > Screw.",
                "Set Angle 360, Steps Viewport 48 and Render 48, and tick Merge.",
                "Open Normals (the way faces point) in the Screw panel and tick Flip: drawn this way round, the faces "
                "would point inwards.",
                "Press Ctrl + 2 for a Subdivision Surface modifier at level 2, below the Screw.",
                "Material tab (the red sphere): New, named Teapot Glaze, with a deep blue Base Color and Roughness "
                "0.12.",
                "Look at the base and the top: Subdivision has rounded them off like soap. The next two pages firm "
                "them up."],
         keys=[("Click", "select"), ("Ctrl + 2", "Subdivision Surface, level 2")],
         note="Subdivision pulls every point towards its neighbours, so an outline with its points far apart comes "
              "out soft and shrunk. That is what you want for the belly, and not for the base and the lip.",
         do=page(3)),
    dict(title="Edge loops for a crisp lip",
         goal="Each point of the outline is a ring of edges round the teapot: an edge loop. Two more points in the "
              "collar hold the lip in shape under Subdivision.",
         steps=["Click Teapot and press Tab (Edit Mode): the outline shows, with the body round it.",
                "Click the top point and Shift + click the one below it: the collar's edge.",
                "Right-click > Subdivide. In the Subdivide panel at the bottom left, set Number of Cuts 2.",
                "Press Tab: the collar is straight again and the lip has an edge."],
         keys=[("Click", "select a point"), ("Tab", "Edit Mode on and off"),
               ("Shift + click", "add to the selection"), ("Right-click", "context menu: Subdivide"),
               ("Ctrl + R", "loop cut")],
         note="On a mesh with faces, Ctrl + R adds an edge loop. On an outline under a Screw, a new point does the "
              "same job, and you can still reshape the whole teapot by moving one point.",
         do=page(4)),
    dict(title="A bevelled base",
         goal="Round the base corner just a little, so the teapot stands on a crisp foot instead of a soap-bar "
              "edge.",
         steps=["Click Teapot, press Tab and click the base corner point, where the flat bottom meets the side.",
                "Press Ctrl + Shift + B (vertex bevel) and move the mouse a little. Type 0.003, roll the mouse "
                "wheel to 2 segments, and click.",
                "Check the Bevel panel at the bottom left reads Width 0.003 and Segments 2.",
                "Press Tab and Numpad 3 (side view): the base edge is rounded, but tight."],
         keys=[("Click", "select"), ("Tab", "Edit Mode on and off"), ("Ctrl + Shift + B", "bevel points"),
               ("Mouse wheel", "(while bevelling) segments"), ("Numpad 3", "side view")],
         note="A bevel turns one point into three close ones. Under Subdivision they keep the edge tight, as "
              "support loops do.",
         do=page(5)),
    dict(title="Thickness: Solidify",
         goal="Give the body a 4 mm wall, so the opening at the top shows a real rim and the inside is hollow.",
         steps=["Add Modifier > Generate > Solidify (it gives a surface thickness). It goes to the bottom of the "
                "stack.",
                "Set Thickness 0.004 m and Offset -1 (inwards), and tick Even Thickness.",
                "Drag it above Subdivision Surface by the grip at the right of its header. The stack should read "
                "Screw, Solidify, Subdivision.",
                "Orbit (middle mouse drag) to look into the opening: a rounded rim, 4 mm thick."],
         keys=[("Drag", "reorder the modifiers"), ("Middle mouse drag", "orbit the view")],
         note="If the wall grows outwards, the faces point in: tick Flip in the Screw's Normals panel.",
         do=page(6)),
    dict(title="The lid and its knob",
         goal="Spin the lid the same way, from its own closed outline. It runs round the knob, the dome and the "
              "edge, then back underneath and round the skirt that drops inside the collar.",
         steps=["In Object Mode, with the 3D cursor still on the teapot's base, press Shift + A > Mesh > Plane. Press "
                "F2 and name it Teapot Lid.",
                "Press Tab, A, then M > At Center. Press G (move), Z, 0.176, Enter: the top of the knob, the first "
                "green dot.",
                "Ctrl + right-click on each green dot in turn, down the outside and back in underneath, ending on "
                "the middle line. Press Tab.",
                "Add Modifier > Generate > Screw: Angle 360, Steps Viewport 48 and Render 48, tick Merge. This "
                "outline runs the other way round, so leave Flip off.",
                "Press Ctrl + 2 for Subdivision. Material tab: click the sphere button beside New and pick Teapot "
                "Glaze.",
                "Click the lid, then Shift + click the body (last, so it is the active one). Press Ctrl + P (parent) "
                "> Object: the lid now moves with the teapot."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("A", "select all"),
               ("M", "merge menu"), ("G", "move"), ("Z", "(while moving) only up and down"), ("Enter", "confirm"),
               ("Ctrl + right-click", "add a joined point"), ("Ctrl + 2", "Subdivision Surface, level 2"),
               ("Click", "select"), ("Shift + click", "add to the selection"), ("Ctrl + P", "parent")],
         note="The outline is closed, so the Screw makes a solid lid straight away: no Solidify needed. The skirt "
              "underneath stops it sliding off.",
         do=page(7)),
    dict(title="The handle: a curve with a profile",
         goal="Draw the handle as a curve and give it thickness with a second curve, a small oval, as its profile. "
              "Once it is right, turn it into a mesh like the rest of the teapot.",
         steps=["Press Shift + A > Curve > Bézier. In the panel at the bottom left, set Rotation X 90 so it stands in "
                "the front view. Press F2 and name it Teapot Handle.",
                "Press Tab. Click a point and press G to move it onto the handle's first orange dot; move the other "
                "point onto the second dot.",
                "Ctrl + right-click on the other three dots in turn. Press A, then V (handle type) > Automatic for "
                "smooth handles. Press Tab.",
                "Press Shift + A > Curve > Circle. Press S, 0.007, Enter, then S, X, 0.71, Enter: an oval 10 by 14 "
                "mm. Press F2 and name it Teapot Handle Profile.",
                "Click the handle. Object Data tab (the green curve icon) > Geometry > Bevel: pick Object, and "
                "Teapot Handle Profile as its Object. Tick Fill Caps. Material tab: the sphere button beside New > "
                "Teapot Glaze.",
                "When it looks right, use Object > Convert > Mesh. Click the profile and press X > Delete: the "
                "handle is a mesh now and needs it no more."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("Click", "select"),
               ("G", "move"), ("Ctrl + right-click", "add a point"), ("A", "select all"), ("V", "handle type menu"),
               ("S", "scale"), ("Enter", "confirm"), ("X", "only along X; delete")],
         note="Convert only when you are happy. While it is a curve, scaling the profile makes the whole handle "
              "thicker or thinner, and moving a point reshapes it.",
         do=page(8)),
    dict(title="The spout: a tapering curve",
         goal="The spout is a curve too, wide where it leaves the body and narrow at the tip. Each point of a curve "
              "has its own Radius, which scales the thickness there.",
         steps=["Press Shift + A > Curve > Bézier and set Rotation X 90 in the panel. Press F2 and name it Teapot "
                "Spout.",
                "Press Tab. Move its two points onto the spout's first two orange dots (click, G), then Ctrl + "
                "right-click the other two. Press A, then V > Automatic.",
                "Object Data tab > Geometry > Bevel: Round, Depth 0.015. Leave Fill Caps unticked: the spout is a "
                "tube, open at both ends.",
                "Still in Edit Mode, click each point and set its Radius in the sidebar (N), Item tab: 1, 0.75, 0.52 "
                "and 0.42 from the body to the tip. Alt + S changes it with the mouse. Press Tab.",
                "Use Object > Convert > Mesh. Then Add Modifier > Generate > Solidify: Thickness 0.0015, Offset -1, "
                "tick Even Thickness. The tube gets a wall.",
                "Material tab: the sphere button beside New > Teapot Glaze."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("Click", "select"),
               ("G", "move"), ("Ctrl + right-click", "add a point"), ("A", "select all"), ("V", "handle type menu"),
               ("N", "sidebar"), ("Alt + S", "(curve Edit Mode) point radius")],
         note="The spout's root is wide and buried inside the belly, so the join is one clean line all round where "
              "the tube comes out.",
         do=page(9)),
    dict(title="Put it together",
         goal="Hang the handle and the spout on the body too, and turn the teapot to its place on the table.",
         steps=["Click the handle, Shift + click the spout, then Shift + click the body last. Press Ctrl + P > "
                "Object.",
                "Click the body only. Press R (rotate), Z, 30, Enter: the whole teapot turns, lid, handle and spout.",
                "Hide the reference image: click its eye in the Outliner (top right).",
                "Press Z (shading menu) > Material Preview to see the glaze."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("Ctrl + right-click", "add a joined point"),
               ("M", "merge menu"), ("Ctrl + Shift + B", "bevel points"), ("Ctrl + 2", "Subdivision Surface"),
               ("V", "handle type menu"), ("Ctrl + P", "parent"), ("R", "rotate"), ("Z", "shading menu")],
         note="To try next: pull the belly point out for a fatter pot. The handle's and spout's ends then need a "
              "nudge back into the body.",
         do=page(10)),
]
