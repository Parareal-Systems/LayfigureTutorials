"""Teacups and saucers: half an outline spun round with a Screw modifier, a rounded rim, a handle from a curve,
and a second set copied from the first.

Teaches: drawing an outline point by point (Merge at Center, Ctrl + right-click, typed positions); the Screw
modifier (Merge, Calculate Order); a vertex bevel on the outline; Subdivision Surface and why close points keep a
corner crisp; a Path curve with a round Bevel for the handle, parented to the cup; Solidify, Bevel then
Subdivision on the saucer; Shift + D copies and their shared material.
"""
import math

import bmesh
import bpy

from . import kit, layout

KEY = "kitchen_teacup"
TITLE = "Teacups and saucers"
OBJECTS = ["Teacup", "Teacup Handle", "Saucer", "Teacup 2", "Teacup 2 Handle", "Saucer 2"]

X, Y, TABLE, _TURN = layout.KITCHEN["Teacup"]
WELL = 0.004                    # the saucer's top in its middle: the cup's foot stands there
CUP_AT = (X, Y, TABLE + WELL)
SAUCER_AT = (X, Y, TABLE)
COPY_DX = 0.18                  # the second set, 18 cm to the right...
COPY_TURN = 40                  # ...turned so the handles point different ways

# Half the cup's outline (x out from the middle, z up), in the order it is drawn: the middle of the floor, up the
# inside, over the rim (two points 3 mm apart: the china's thickness), down the outside, round the foot, under.
CUP = [(0.0, 0.008), (0.013, 0.008), (0.026, 0.008), (0.04, 0.026), (0.0438, 0.05), (0.0442, 0.06),
       (0.0472, 0.06), (0.0468, 0.048), (0.042, 0.026), (0.03, 0.01), (0.023, 0.006), (0.023, 0.0), (0.018, 0.0),
       (0.0, 0.003)]
RIM = (5, 6)                    # the two rim points
RIM_BEVEL = 0.0012
# The handle path's five control points, from the cup's origin (x out, z up; y is 0)
HANDLE = [(0.0447, 0.05), (0.062, 0.05), (0.078, 0.036), (0.061, 0.0125), (0.0377, 0.024)]
HANDLE_RADIUS = 0.0035
# The saucer's top surface, from the middle out: the hollow the cup stands in, then up to the rim
SAUCER = [(0.0, WELL), (0.026, WELL), (0.03, 0.006), (0.05, 0.01), (0.07, 0.018), (0.075, 0.02)]
SAUCER_THICK = 0.004
STEPS = 32


def _coll():
    return kit.collection("Kitchen")


def _cup_mesh(stage, name):
    """The cup outline as a mesh object at the origin: from page 4 its rim points are bevelled."""
    o = kit.profile(name, CUP, _coll())
    if stage >= 4:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.verts.ensure_lookup_table()
        bmesh.ops.bevel(bm, geom=[bm.verts[i] for i in RIM], offset=RIM_BEVEL, offset_type="OFFSET", segments=2,
                        profile=0.5, affect="VERTICES", clamp_overlap=True)
        bm.to_mesh(o.data)
        bm.free()
    return o


def _cup(stage, name="Teacup", copy=False):
    """The cup as it is at the end of page `stage`: 2 the outline, 3 spun with Screw, 4 a rounded rim,
    5 Subdivision; from 6 its handle (see _handle). copy: the second set's cup (Teacup 2)."""
    def build():
        o = _cup_mesh(stage, name)
        o.location = CUP_AT
        if copy:
            o.location.x += COPY_DX
            o.rotation_euler.z = math.radians(COPY_TURN)
        if stage >= 3:
            kit.mod(o, "SCREW", angle=2 * math.pi, axis="Z", steps=STEPS, render_steps=STEPS,
                    use_merge_vertices=True, use_normal_calculate=True)
            kit.paint(o, _blue() if copy else "Ceramic")
        if stage >= 5:
            kit.mod(o, "SUBSURF", levels=2, render_levels=2)
        if stage >= 6:
            _handle(stage, o, f"{name} Handle", copy)
        return o
    return kit.put(name, build)


def _blue():
    return kit.material("Teacup Blue", colour=(0.30, 0.50, 0.78), roughness=0.15)


def _handle(stage, cup, name="Teacup Handle", copy=False):
    """The handle: a five-point Path, parented to the cup; from page 7 a round tube (Bevel depth)."""
    def build():
        cu = bpy.data.curves.new(name, "CURVE")
        cu.dimensions = "3D"
        cu.fill_mode = "FULL"
        sp = cu.splines.new("NURBS")
        sp.points.add(len(HANDLE) - 1)
        for p, (x, z) in zip(sp.points, HANDLE):
            p.co = (x, 0.0, z, 1.0)
        sp.order_u = len(HANDLE)            # (what Add > Curve > Path makes: one smooth span)
        sp.use_endpoint_u = True            # it starts and ends on the first and last points
        sp.use_smooth = True
        o = kit.new_object(name, cu, _coll(), parent=cup)
        if stage >= 7:
            cu.bevel_mode = "ROUND"
            cu.bevel_depth = HANDLE_RADIUS
            cu.bevel_resolution = 4
            cu.use_fill_caps = True
            cu.materials.append(_blue() if copy else kit.material("Ceramic"))
        return o
    return kit.put(name, build)


def _saucer(stage, name="Saucer", copy=False):
    """The saucer at the end of page `stage`: 8 its top line spun (Screw) and thickened (Solidify);
    9 Bevel and Subdivision."""
    def build():
        o = kit.profile(name, SAUCER, _coll(), location=SAUCER_AT)
        if copy:
            o.location.x += COPY_DX
            o.rotation_euler.z = math.radians(COPY_TURN)
        kit.mod(o, "SCREW", angle=2 * math.pi, axis="Z", steps=STEPS, render_steps=STEPS, use_merge_vertices=True)
        kit.mod(o, "SOLIDIFY", thickness=SAUCER_THICK, offset=-1.0)
        if stage >= 9:
            kit.mod(o, "BEVEL", width=0.0015, segments=2, limit_method="ANGLE", angle_limit=math.radians(30))
            kit.mod(o, "SUBSURF", levels=2, render_levels=2)
        return kit.paint(o, _blue() if copy else "Ceramic")
    return kit.put(name, build)


def _first_cup():
    return kit.need("Teacup", lambda: _cup(7))


def page(stage):
    def do():
        if stage <= 5:
            o = _cup(stage)
        elif stage <= 7:
            cup = kit.need("Teacup", lambda: _cup(5))
            o = _handle(stage, cup)
        elif stage <= 9:
            cup = _first_cup()
            if bpy.data.objects.get("Teacup Handle") is None:
                _handle(7, cup)
            o = _saucer(stage)
        else:
            cup = _first_cup()
            if bpy.data.objects.get("Teacup Handle") is None:
                _handle(7, cup)
            kit.need("Saucer", lambda: _saucer(9))
            o = _cup(7, "Teacup 2", copy=True)
            kit.show(o, bpy.data.objects["Teacup 2 Handle"], _saucer(9, "Saucer 2", copy=True))
            return
        kit.show(o)
    return do


def final():
    cup = _first_cup()
    handle = bpy.data.objects.get("Teacup Handle") or _handle(7, cup)
    saucer = kit.need("Saucer", lambda: _saucer(9))
    cup2 = kit.need("Teacup 2", lambda: _cup(7, "Teacup 2", copy=True))
    handle2 = bpy.data.objects.get("Teacup 2 Handle") or _handle(7, cup2, "Teacup 2 Handle", copy=True)
    saucer2 = kit.need("Saucer 2", lambda: _saucer(9, "Saucer 2", copy=True))
    return [cup, handle, saucer, cup2, handle2, saucer2]


def _extent(o):
    """World-space (min, max) of what `o` shows, from its evaluated geometry. (kit.bounds reads the evaluated
    bounding box, which for a curve object in Blender 5.3 also takes in a 2 m cube.)"""
    from mathutils import Vector
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    pts = [ev.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    return Vector(map(min, *pts)), Vector(map(max, *pts))


def check():
    from mathutils import Vector
    cup, handle, saucer = (bpy.data.objects[n] for n in ("Teacup", "Teacup Handle", "Saucer"))
    cup2, handle2, saucer2 = (bpy.data.objects[n] for n in ("Teacup 2", "Teacup 2 Handle", "Saucer 2"))
    assert [m.type for m in cup.modifiers] == ["SCREW", "SUBSURF"], [m.type for m in cup.modifiers]
    screw = cup.modifiers[0]
    assert screw.use_merge_vertices and screw.steps == STEPS and abs(screw.angle - 2 * math.pi) < 1e-4
    assert len(cup.data.vertices) == len(CUP) + 2 * 2, "the rim's two points are bevelled into arcs"
    assert [m.type for m in saucer.modifiers] == ["SCREW", "SOLIDIFY", "BEVEL", "SUBSURF"], \
        [m.type for m in saucer.modifiers]
    # real-world sizes: a 9-10 cm cup about 6 cm tall, a 15 cm saucer 2 cm tall on the table
    lo, hi = kit.bounds([cup])
    size = hi - lo
    assert 0.088 < size.x < 0.096 and 0.088 < size.y < 0.096 and 0.055 < size.z < 0.062, size
    slo, shi = kit.bounds([saucer])
    ssize = shi - slo
    assert 0.145 < ssize.x < 0.152 and 0.017 < ssize.z < 0.022 and abs(slo.z - TABLE) < 0.0015, (ssize, slo.z)
    # the cup stands in the saucer's hollow: its foot within a millimetre of the saucer's top there
    assert -1e-5 < lo.z - (TABLE + WELL) < 0.001, (lo.z, TABLE + WELL)
    # the handle: a round tube along a path, on the cup, reaching 2-3 cm out from the wall
    assert handle.type == "CURVE" and handle.parent == cup and handle.data.bevel_depth > 0.002
    hlo, hhi = _extent(handle)
    assert 0.064 < hhi.x - X < 0.075 and hlo.z > lo.z + 0.01 and hhi.z < hi.z, (hhi.x - X, hlo.z, hhi.z)
    # its ends sink into the wall but stay inside it: the rim of each end's cap is between the china's
    # outside and inside (rays across the wall at that height)
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromObject(cup, bpy.context.evaluated_depsgraph_get())
    for end, nxt in ((HANDLE[0], HANDLE[1]), (HANDLE[-1], HANDLE[-2])):
        t = (Vector(end) - Vector(nxt)).normalized()
        for side in (1, -1):
            x, z = Vector(end) + side * HANDLE_RADIUS * Vector((-t.y, t.x))
            inside = tree.ray_cast(Vector((0, 0, z)), Vector((1, 0, 0)))[0]
            outside = tree.ray_cast(Vector((0.2, 0, z)), Vector((-1, 0, 0)))[0]
            assert inside and outside and inside.x + 2e-4 < x < outside.x - 2e-4, (end, x, z, inside, outside)
    # the second set: real copies (their own meshes), turned, in their own colour
    assert cup2.data is not cup.data and saucer2.data is not saucer.data and handle2.parent == cup2
    assert cup2.data.materials[0] is not cup.data.materials[0]
    assert [m.type for m in cup2.modifiers] == ["SCREW", "SUBSURF"]
    assert abs(cup2.location.x - cup.location.x - COPY_DX) < 1e-4
    assert abs(math.degrees(cup2.rotation_euler.z) - COPY_TURN) < 0.01
    assert all(o.users_collection[0].name == "Kitchen" for o in (cup, handle, saucer, cup2, handle2, saucer2))


PAGES = [
    dict(title="What you will make",
         goal="Two china teacups on their saucers, 9 cm across, with round handles. You spin a cup from half its "
              "outline, bend a curve into a handle, and copy the whole set.",
         steps=["Press Ctrl + N > General for a new file (File > New > General). Or keep your kitchen: the cups go "
                "near the front left edge of the dining table.",
                "Delete the default cube if it is there: click it, press X (delete) and pick Delete.",
                "Hover over the 3D view and look around: middle mouse drag orbits, Shift + middle mouse drag pans "
                "and the mouse wheel zooms.",
                "Press Numpad 1 (front view): much of the drawing happens there. Numpad . (full stop) zooms to the "
                "selection."],
         keys=[("Ctrl + N", "new file menu"), ("Click", "select"), ("X", "delete"),
               ("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom"), ("Numpad 1", "front view"), ("Numpad .", "zoom to the selection"),
               ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="The cup's outline",
         goal="Anything round is quickest as half its outline, spun round. Draw a line of points from the middle of "
              "the floor, up the inside, over the rim, down the outside and under the foot.",
         steps=["Press Shift + S (snap menu) > Cursor to World Origin, then Shift + A (add menu) > Mesh > Plane. "
                "Press Tab (Edit Mode on and off), A (select all), then M (merge) > At Center: one point.",
                "Press Numpad 1 (front view) and N (sidebar). In its Item tab under Vertex, type X 0, Y 0, Z 0.008: "
                "the middle of the cup's floor.",
                "Ctrl + right-click a little to the right: a new point, joined to the last. Type its X and its Z in "
                "the sidebar; Y stays 0.",
                "Do the same for each point, in order (X, Z in metres). Up the inside: 0.013, 0.008; 0.026, 0.008; "
                "0.04, 0.026; 0.0438, 0.05. The rim: 0.0442, 0.06; 0.0472, 0.06.",
                "Down the outside: 0.0468, 0.048; 0.042, 0.026; 0.03, 0.01. The foot: 0.023, 0.006; 0.023, 0; "
                "0.018, 0. Under the middle: 0, 0.003.",
                "Press Tab. Press F2 (rename) and name it Teacup. In the sidebar, set Location X 0.25, Y -0.62, "
                "Z 0.764: on the table, where its saucer will be."],
         keys=[("Shift + S", "snap menu"), ("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"),
               ("A", "select all"), ("M", "merge menu"), ("Numpad 1", "front view"), ("N", "sidebar"),
               ("Ctrl + right-click", "add a joined point"), ("F2", "rename")],
         note="The first and last points sit on the middle line (X 0), so the spun cup closes there without a "
              "hole.",
         do=page(2)),
    dict(title="Spin it round: Screw",
         goal="The Screw modifier turns the outline round the object's Z axis, like clay on a potter's wheel, "
              "and the whole cup appears.",
         steps=["Click Teacup. Properties editor > Modifier tab (the blue wrench) > Add Modifier > Generate > Screw.",
                "Angle 360 and Axis Z are already set. Set Steps Viewport 32 and Render 32: the number of slices "
                "round the cup.",
                "Tick Merge: the points on the middle line join up, so the floor and the underside close without a "
                "pinhole.",
                "Open the modifier's Normals panel (normals: the way faces point) and tick Calculate Order, so every "
                "face points outwards.",
                "Material tab (the red sphere): click New, name it Ceramic, and set Base Color to an off-white and "
                "Roughness to 0.15. Glazed china is shiny."],
         keys=[("Click", "select")],
         note="If the cup comes out as a ring with a hole down the middle, the outline is not on the object's "
              "origin. Keep its first and last points at X 0.",
         do=page(3)),
    dict(title="A rounded rim",
         goal="The rim is a flat 3 mm top with two sharp corners, which looks like cut card, not china. A vertex "
              "bevel on the outline rounds both corners, and the Screw carries it all the way round.",
         steps=["Click the cup and press Tab: you are back on the outline, with the spun cup still showing round "
                "it.",
                "Press 1 (vertex select). Click the inside rim point (X 0.0442, Z 0.06) and Shift + click the "
                "outside one (X 0.0472).",
                "Press Ctrl + Shift + B (vertex bevel), move the mouse a little and roll the wheel once for 2 "
                "segments. Click.",
                "In the Bevel panel at the bottom left, set Width 0.0012 m and Segments 2. Each corner is now a "
                "small arc. Press Tab."],
         keys=[("Click", "select"), ("Tab", "Edit Mode on and off"), ("1", "vertex select"),
               ("Shift + click", "add to the selection"), ("Ctrl + Shift + B", "bevel points"),
               ("Mouse wheel", "(while bevelling) segments")],
         note="Round things off in the outline, where the rim is two points, not on the spun cup, where it is 64.",
         do=page(4)),
    dict(title="Smooth it: Subdivision Surface",
         goal="Thirty-two slices still show as flat facets. A Subdivision Surface modifier splits every face into "
              "four, twice over, and rounds the whole cup.",
         steps=["In Object Mode, with the cup selected, press Ctrl + 2: a Subdivision Surface modifier at level 2 "
                "goes below the Screw.",
                "The cup is already smooth-shaded: the Screw's Smooth Shading (in its Normals panel) does that.",
                "Press Numpad . and roll the mouse wheel to zoom in on the rim and the foot: see how far they were "
                "rounded."],
         keys=[("Ctrl + 2", "add Subdivision Surface, level 2"), ("Numpad .", "zoom to the selection"),
               ("Mouse wheel", "zoom")],
         note="Subdivision pulls every corner in: points far apart give a soft curve, points close together a "
              "tight one. To keep a corner crisp, put a second point close to it.",
         do=page(5)),
    dict(title="The handle: a path",
         goal="The handle starts as a curve: a smooth line pulled by five control points, from the side near the "
              "rim, out, and back in above the foot. The next page gives it thickness.",
         steps=["Click the cup and press Shift + S > Cursor to Selected: the 3D cursor goes to the cup's origin, "
                "under its foot.",
                "Press Shift + A > Curve > Path. Press F2 and name it Teacup Handle.",
                "Press Tab and Numpad 1 (front view). The path has five points in a row.",
                "In the sidebar (N), Item tab > Control Point, click Local (beside Global), so places count from "
                "the cup's origin.",
                "Click each point from left to right and type its X and its Z (Y is 0): 0.0447, 0.05; 0.062, 0.05; "
                "0.078, 0.036; 0.061, 0.0125; 0.0377, 0.024.",
                "Press Tab. So the handle moves with the cup, click the handle, Shift + click the cup and press "
                "Ctrl + P (parent) > Object."],
         keys=[("Click", "select"), ("Shift + S", "snap menu"), ("Shift + A", "add menu"), ("F2", "rename"),
               ("Tab", "Edit Mode on and off"), ("Numpad 1", "front view"), ("N", "sidebar"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent")],
         note="A path does not pass through its middle points: they pull it, like magnets. It only touches the "
              "first and the last.",
         do=page(6)),
    dict(title="A round handle: Bevel",
         goal="A curve can grow a round tube along its length. Its Bevel Depth is the tube's radius.",
         steps=["Click the handle. Properties editor > Object Data tab (the green curve) > Geometry > Bevel: Round.",
                "Set Depth 0.0035 m (a 7 mm thick handle) and Resolution 4. Tick Fill Caps to close its ends.",
                "Material tab: click the browse button (the sphere left of New) and pick Ceramic.",
                "Orbit round it (middle mouse drag): the ends sink into the cup's wall, but not through to the "
                "inside."],
         keys=[("Click", "select"), ("Middle mouse drag", "orbit the view"), ("Tab", "Edit Mode on and off")],
         note="To reshape the handle later, press Tab and move its points: the tube follows.",
         do=page(7)),
    dict(title="The saucer",
         goal="The saucer is spun from an outline too. This time draw a single line, its top surface, and let a "
              "Solidify modifier give it thickness.",
         steps=["Press Shift + S > Cursor to World Origin, then Shift + A > Mesh > Plane. Press Tab, A, then M > At "
                "Center, as for the cup.",
                "Press Numpad 1 (front view). In the sidebar, set the point to X 0, Z 0.004.",
                "Ctrl + right-click for each next point and type its X and its Z. First 0.026, 0.004: the hollow for "
                "the cup's foot. Then 0.03, 0.006; 0.05, 0.01; 0.07, 0.018; 0.075, 0.02 (the rim).",
                "Press Tab, then F2, and name it Saucer. Set Location X 0.25, Y -0.62, Z 0.76: on the table, under "
                "the cup.",
                "Add Modifier > Generate > Screw: Steps Viewport 32, Render 32, tick Merge.",
                "Add Modifier > Generate > Solidify: Thickness 0.004 m, Offset -1. Material tab: pick Ceramic."],
         keys=[("Shift + S", "snap menu"), ("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"),
               ("A", "select all"), ("M", "merge menu"), ("Numpad 1", "front view"),
               ("Ctrl + right-click", "add a joined point"), ("F2", "rename")],
         note="Offset -1 grows the thickness downwards, so the top stays where you drew it. If your saucer grows "
              "upwards instead, tick Flip in the Screw's Normals panel.",
         do=page(8)),
    dict(title="Soft edges: Bevel, then Subdivision",
         goal="Round the saucer's rim with a Bevel, then smooth it all with Subdivision. The bevel's extra edges "
              "hold the rim's shape while the rest softens.",
         steps=["Add Modifier > Generate > Bevel: it goes below Solidify. Set Amount 0.0015 m, Segments 2 and Limit "
                "Method Angle (30 degrees): only the rim's corners are bevelled.",
                "Press Ctrl + 2 to add Subdivision Surface at level 2, at the bottom.",
                "The stack now reads, from the top: Screw, Solidify, Bevel, Subdivision. The cup stands in the "
                "saucer's hollow."],
         keys=[("Ctrl + 2", "Subdivision Surface, level 2"), ("Drag", "reorder the modifiers")],
         note="Order matters: drag Subdivision above Bevel (by the grip at the right of its header) and the rim "
              "turns soft and fat. Drag it back.",
         do=page(9)),
    dict(title="A second set: Shift + D",
         goal="Copy the cup, its handle and the saucer for a second place at the table, and give the copy a "
              "colour of its own.",
         steps=["Click the saucer, Shift + click the handle, then Shift + click the cup.",
                "Press Shift + D (duplicate), X, 0.18, Enter: copies 18 cm to the right. Then press R (rotate), Z, "
                "40, Enter, so the handles point different ways.",
                "Rename the copies Teacup 2, Teacup 2 Handle and Saucer 2: press F2, or double-click each in the "
                "Outliner (top right).",
                "The copies still share the Ceramic material: recolour it and both sets change.",
                "Click Teacup 2. Material tab: click the number beside Ceramic's name to give it a copy of its own. "
                "Name it Teacup Blue, with a soft blue Base Color.",
                "For Saucer 2 and Teacup 2 Handle, pick Teacup Blue with the browse button (the sphere left of the "
                "name)."],
         keys=[("Shift + S", "snap menu"), ("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"),
               ("M", "merge menu"), ("Ctrl + right-click", "add a joined point"), ("N", "sidebar"),
               ("Ctrl + Shift + B", "bevel points"), ("Ctrl + 2", "Subdivision Surface"), ("Ctrl + P", "parent"),
               ("Shift + D", "duplicate")],
         note="Shift + D copies the mesh too, so Teacup 2 can be reshaped on its own. Try it: drag its two rim "
              "points out and down for a wider, shallower cup.",
         do=page(10)),
]
