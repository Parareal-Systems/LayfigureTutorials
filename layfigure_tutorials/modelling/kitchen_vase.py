"""Flowers in a vase: a spun vase, a flower made from planes and a curve, and linked copies of it gathered under
an empty, so one change reaches every flower and the whole bouquet moves as one.

Teaches: a Screw profile with Solidify (and flipping its normals), Bevel then Subdivision; a petal from a plane
(scaling in Edit Mode, loop cuts, moving rows); Spin with Use Duplicates; adding a primitive inside a mesh and
material slots; a Path curve with a round Bevel, converted to a mesh and joined in; the pivot point and the
3D cursor; Alt + D linked duplicates; parenting to an Empty; Make Single User.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import kit, layout

KEY = "kitchen_vase"
TITLE = "Flowers in a vase (linked copies)"
COPIES = [f"Kitchen Flower.{i:03d}" for i in range(1, 5)]      # what Alt + D names them
OBJECTS = ["Kitchen Vase", "Kitchen Flower", *COPIES, "Kitchen Bouquet"]

X, Y, TABLE, _TURN = layout.KITCHEN["Kitchen Vase"]
# Half the vase's outline (x out from the middle, z up), its outside: the base, the belly, the neck, the lip
VASE = [(0.0, 0.0), (0.03, 0.0), (0.034, 0.003), (0.05, 0.03), (0.056, 0.07), (0.046, 0.115), (0.024, 0.15),
        (0.0225, 0.163), (0.028, 0.18)]
WALL = 0.004
HEAD = Vector((X, Y, TABLE + 0.36))          # the first flower's head, where it is modelled
PIVOT = Vector((X, Y, TABLE + 0.14))         # inside the vase's neck: the flowers lean about it
LEAN = 20                                    # degrees each copy leans out
# The petal: a plane 2.6 cm long, 60 % as wide, 3 mm out from the middle, cut into 4 rows and 2 columns
PETAL_HALF = 0.013
PETAL_NARROW = 0.6
PETAL_OUT = 0.016
BASE_SCALE, TIP_SCALE = 0.3, 0.5
LIFT = 0.003                                 # the last two rows up 3 mm, the tip 3 mm more
CENTRE_RADIUS = 0.008
STEM_LENGTH = 0.30
STEM_RADIUS = 0.0015
STEM_BOW = 0.01
BOUQUET_TURN = 45
BIG = 1.3                                    # the one-of-a-kind flower's head


def _coll():
    return kit.collection("Kitchen")


# -- the vase --------------------------------------------------------------------------------------------------
def _vase(stage):
    """The vase at the end of page `stage`: 2 the outline, 3 Screw (flipped) and Solidify, 4 Bevel and
    Subdivision."""
    def build():
        o = kit.profile("Kitchen Vase", VASE, _coll(), location=(X, Y, TABLE))
        if stage >= 3:
            kit.mod(o, "SCREW", angle=2 * math.pi, axis="Z", steps=32, render_steps=32, use_merge_vertices=True,
                    use_normal_flip=True)
            kit.mod(o, "SOLIDIFY", thickness=WALL, offset=-1.0)
            kit.paint(o, "Teal")
        if stage >= 4:
            kit.mod(o, "BEVEL", width=0.002, segments=2, limit_method="ANGLE", angle_limit=math.radians(30))
            kit.mod(o, "SUBSURF", levels=2, render_levels=2)
        return o
    return kit.put("Kitchen Vase", build)


# -- the flower ------------------------------------------------------------------------------------------------
def _petal(bm):
    """One petal, as the steps make it: rows of 3 points from the base (near the middle) to the tip, along +Y."""
    w = PETAL_HALF * PETAL_NARROW
    rows = 5
    verts = []
    for i in range(rows):
        y = PETAL_OUT - PETAL_HALF + 2 * PETAL_HALF * i / (rows - 1)
        s = BASE_SCALE if i == 0 else TIP_SCALE if i == rows - 1 else 1.0
        z = 2 * LIFT if i == rows - 1 else LIFT if i == rows - 2 else 0.0
        verts.append([bm.verts.new((j * w * s, y, z)) for j in (-1, 0, 1)])
    for i in range(rows - 1):
        for j in range(2):
            bm.faces.new((verts[i][j], verts[i][j + 1], verts[i + 1][j + 1], verts[i + 1][j]))


def _stem_mesh():
    """The stem as Object > Convert > Mesh makes it from the Path: a round tube 3 mm thick, hanging 30 cm down
    from the head with a slight bow. Its ends are open: one is inside the flower's centre, the other in the vase."""
    cu = bpy.data.curves.new("Kitchen Flower Stem", "CURVE")
    cu.dimensions, cu.fill_mode = "3D", "FULL"
    sp = cu.splines.new("NURBS")
    pts = [(0, 0, -STEM_LENGTH * k / 4) for k in range(5)]
    pts[2] = (STEM_BOW, 0, pts[2][2])
    sp.points.add(len(pts) - 1)
    for p, co in zip(sp.points, pts):
        p.co = (*co, 1.0)
    sp.order_u, sp.use_endpoint_u, sp.use_smooth = 5, True, True
    cu.bevel_mode, cu.bevel_depth, cu.bevel_resolution = "ROUND", STEM_RADIUS, 2
    tmp = bpy.data.objects.new("Kitchen Flower Stem", cu)
    bpy.context.scene.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    return me


def _flower_mesh(stage, name="Kitchen Flower"):
    """The flower's mesh at the end of page `stage`: 5 one petal, 6 five petals round a centre, 7 and its stem."""
    bm = bmesh.new()
    _petal(bm)
    if stage >= 6:
        bmesh.ops.spin(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), cent=(0, 0, 0), axis=(0, 0, 1),
                       dvec=(0, 0, 0), angle=math.radians(288), steps=4, use_duplicate=True)
        r = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=6, radius=CENTRE_RADIUS,
                                      matrix=Matrix.Diagonal((1, 1, 0.5, 1)))
        for f in {f for v in r["verts"] for f in v.link_faces}:
            f.material_index = 1
    if stage >= 7:
        stem = _stem_mesh()
        n = len(bm.faces)
        bm.from_mesh(stem)
        bm.faces.ensure_lookup_table()
        for f in bm.faces[n:]:
            f.material_index = 2
        bpy.data.meshes.remove(stem)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def _flower(stage):
    """The first flower, upright in the middle of the vase (its origin is the middle of its head)."""
    def build():
        o = kit.new_object("Kitchen Flower", _flower_mesh(stage), _coll(), location=HEAD)
        kit.shade(o, stage >= 6)
        if stage >= 6:
            kit.paint(o, *(("Pink", "Mustard", "Leaf") if stage >= 7 else ("Pink", "Mustard")))
            kit.mod(o, "SUBSURF", levels=2, render_levels=2)
        return o
    return kit.put("Kitchen Flower", build)


def _lean(k):
    """Where copy k (1..4) goes: the first flower leant LEAN degrees about the pivot, then turned k - 1 quarter
    turns round the vase (what R, Y, 20 and then R, Z, 90 do with the pivot point on the 3D cursor)."""
    about = Matrix.Translation(PIVOT)
    turn = Matrix.Rotation(math.radians(90 * (k - 1)), 4, "Z") @ Matrix.Rotation(math.radians(LEAN), 4, "Y")
    return about @ turn @ about.inverted() @ Matrix.Translation(HEAD)


def _big_mesh(me):
    """A copy of the flower's mesh with its head (everything but the stem) 1.3 times bigger about its median."""
    bm = bmesh.new()
    bm.from_mesh(me)
    head = [v for v in bm.verts if not any(f.material_index == 2 for f in v.link_faces)]
    mid = sum((v.co for v in head), Vector()) / len(head)
    for v in head:
        v.co = mid + (v.co - mid) * BIG
    out = bpy.data.meshes.new(COPIES[-1])
    bm.to_mesh(out)
    bm.free()
    for m in me.materials:
        out.materials.append(m)
    return out


def _flowers(stage):
    """The five flowers at the end of page `stage` (8 or later): the first and four linked copies leaning out;
    from 9 under the Kitchen Bouquet empty, which is turned 45 degrees; at 10 the last copy has its own mesh."""
    first = _flower(7)
    empty = None
    if stage >= 9:
        def build_empty():
            e = kit.new_object("Kitchen Bouquet", None, _coll(), location=PIVOT)
            e.empty_display_type, e.empty_display_size = "PLAIN_AXES", 0.1
            return e
        empty = kit.put("Kitchen Bouquet", build_empty)
    flowers = [first]
    for k, name in enumerate(COPIES, 1):
        def build(k=k, name=name):
            data = _big_mesh(first.data) if stage >= 10 and k == len(COPIES) else first.data
            o = kit.new_object(name, data, _coll())
            o.matrix_world = _lean(k)
            for m in first.modifiers:
                kit.mod(o, m.type, m.name, levels=m.levels, render_levels=m.render_levels)
            return o
        flowers.append(kit.put(name, build))
    if empty is not None:
        bpy.context.view_layer.update()
        inv = Matrix.Translation(PIVOT).inverted()            # (what Ctrl + P > Object keeps)
        for o in flowers:
            mw = o.matrix_world.copy()
            o.parent = empty
            o.matrix_parent_inverse = inv
            o.matrix_basis = mw
        empty.rotation_euler.z = math.radians(BOUQUET_TURN)
    bpy.context.view_layer.update()
    return flowers, empty


# -- pages -----------------------------------------------------------------------------------------------------
def _cursor(where, pivot):
    """The 3D cursor and the pivot point as the page's steps leave them."""
    scene = bpy.context.scene
    scene.cursor.location = where
    scene.tool_settings.transform_pivot_point = pivot


def page(stage):
    def do():
        if stage <= 4:
            kit.show(_vase(stage))
            return
        kit.need("Kitchen Vase", lambda: _vase(4))
        if stage <= 7:
            _cursor(HEAD, "MEDIAN_POINT")
            kit.show(_flower(stage))
            return
        _cursor(PIVOT, "CURSOR" if stage < 10 else "MEDIAN_POINT")
        flowers, empty = _flowers(stage)
        if stage == 9:
            kit.show(empty, *flowers)
        elif stage >= 10:
            kit.show(flowers[-1])
        else:
            kit.show(*flowers[1:])
    return do


def final():
    vase = kit.need("Kitchen Vase", lambda: _vase(4))
    if all(bpy.data.objects.get(n) is not None for n in OBJECTS[1:]):
        return [vase] + [bpy.data.objects[n] for n in OBJECTS[1:]]
    flowers, empty = _flowers(10)
    return [vase, *flowers, empty]


def check():
    from mathutils.bvhtree import BVHTree
    vase = bpy.data.objects["Kitchen Vase"]
    assert [m.type for m in vase.modifiers] == ["SCREW", "SOLIDIFY", "BEVEL", "SUBSURF"], \
        [m.type for m in vase.modifiers]
    assert vase.modifiers[0].use_normal_flip and vase.modifiers[0].use_merge_vertices
    lo, hi = kit.bounds([vase])
    size = hi - lo
    assert 0.105 < size.x < 0.115 and 0.175 < size.z < 0.182 and abs(lo.z - TABLE) < 1e-3, (size, lo.z)
    # the flowers: one mesh shared by the first and three copies; the last has its own, with a bigger head
    flowers = [bpy.data.objects[n] for n in OBJECTS[1:-1]]
    empty = bpy.data.objects["Kitchen Bouquet"]
    shared = flowers[0].data
    assert all(f.data is shared for f in flowers[:-1]) and flowers[-1].data is not shared
    assert shared.users >= 4 and [m.name for m in shared.materials] == ["Pink", "Mustard", "Leaf"]
    assert len(flowers[-1].data.vertices) == len(shared.vertices)
    assert empty.type == "EMPTY" and all(f.parent == empty for f in flowers)
    assert all([m.type for m in f.modifiers] == ["SUBSURF"] for f in flowers)
    # five petals, a centre and a stem in each flower (7 loose parts)
    bm = bmesh.new()
    bm.from_mesh(shared)
    parts, seen = 0, set()
    for v in bm.verts:
        if v.index in seen:
            continue
        parts += 1
        stack = [v]
        while stack:
            x = stack.pop()
            if x.index in seen:
                continue
            seen.add(x.index)
            stack += [e.other_vert(x) for e in x.link_edges]
    bm.free()
    assert parts == 7, parts
    # every head stands clear above the vase; every stem stays inside it (rays from the middle to the wall)
    dg = bpy.context.evaluated_depsgraph_get()
    tree = BVHTree.FromObject(vase, dg)
    to_vase = vase.matrix_world.inverted()
    lip = hi.z
    for f in flowers:
        assert f.matrix_world.translation.z > lip + 0.12, (f.name, f.matrix_world.translation.z)
        ev = f.evaluated_get(dg)
        me = ev.to_mesh()
        for v in me.vertices:
            p = to_vase @ (ev.matrix_world @ v.co)
            if not 0.01 < p.z < lip - TABLE - 0.002:
                continue
            out = Vector((p.x, p.y, 0))
            if out.length < 1e-6:
                continue
            hit = tree.ray_cast(Vector((0, 0, p.z)), out.normalized())[0]
            assert hit is not None and out.length < Vector((hit.x, hit.y)).length, (f.name, tuple(p))
        ev.to_mesh_clear()
    # turning the empty turns the bouquet: the copies sit round the vase's axis
    for f in flowers[1:]:
        d = f.matrix_world.translation - vase.matrix_world.translation
        assert 0.07 < Vector((d.x, d.y)).length < 0.1, (f.name, d)


PAGES = [
    dict(title="What you will make",
         goal="A teal vase with a bouquet of five pink flowers, for the middle of the dining table. You build one "
              "flower, then make linked copies: change one and they all change.",
         steps=["Press Ctrl + N > General for a new file (File > New > General). Or keep your kitchen: the vase goes "
                "in the middle of the dining table.",
                "Delete the default cube if it is there: click it, press X (delete) and pick Delete.",
                "Hover over the 3D view and look around: middle mouse drag orbits, Shift + middle mouse drag pans "
                "and the mouse wheel zooms.",
                "You draw in two views: Numpad 1 (front) and Numpad 7 (top). Numpad . (full stop) zooms to the "
                "selection."],
         keys=[("Ctrl + N", "new file menu"), ("Click", "select"), ("X", "delete"),
               ("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom"), ("Numpad 1", "front view"), ("Numpad 7", "top view"),
               ("Numpad .", "zoom to the selection"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="The vase's outline",
         goal="A vase is round, so draw half its outside as a line of points, for a modifier to spin. It runs "
              "from the middle of the base, over the belly, in to the neck and out to the lip.",
         steps=["Press Shift + S (snap menu) > Cursor to World Origin, then Shift + A (add menu) > Mesh > Plane.",
                "Press Tab (Edit Mode on and off), A (select all), then M (merge) > At Center: the plane becomes a "
                "single point.",
                "Press Numpad 1 (front view) and N (sidebar). In its Item tab under Vertex, type X 0, Y 0, Z 0.",
                "Ctrl + right-click to add the next point, then type its X and its Z in the sidebar.",
                "The points, in order (X, Z in metres). The base and belly: 0.03, 0; 0.034, 0.003; 0.05, 0.03; "
                "0.056, 0.07. The neck: 0.046, 0.115; 0.024, 0.15. The lip: 0.0225, 0.163; 0.028, 0.18.",
                "Press Tab, then F2 (rename), and name it Kitchen Vase. In the sidebar, set Location X 0.58, "
                "Y -0.47, Z 0.76: the middle of the table."],
         keys=[("Shift + S", "snap menu"), ("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"),
               ("A", "select all"), ("M", "merge menu"), ("Numpad 1", "front view"), ("N", "sidebar"),
               ("Ctrl + right-click", "add a joined point"), ("F2", "rename")],
         note="Points close together, like the two at the base's edge, keep a corner fairly crisp once the vase is "
              "smoothed. Points far apart give long, soft curves.",
         do=page(2)),
    dict(title="Spin and thicken: Screw and Solidify",
         goal="Screw spins the outline into the vase's outside. Solidify then gives the wall a thickness of its "
              "own, so the vase is hollow and its lip has an edge.",
         steps=["Click Kitchen Vase. Properties editor > Modifier tab (the blue wrench) > Add Modifier > Generate > "
                "Screw.",
                "Set Steps Viewport 32 and Render 32, and tick Merge so the base closes in the middle.",
                "Open the Screw's Normals panel (normals: the way faces point) and tick Flip: the faces now point "
                "outwards, away from the middle.",
                "Add Modifier > Generate > Solidify: Thickness 0.004 m, Offset -1. The 4 mm wall grows inwards, so "
                "the outside stays as you drew it.",
                "Material tab (the red sphere): New, name it Teal, and set Base Color to a deep blue-green."],
         keys=[("Click", "select")],
         note="Without Flip, the wall grows outwards and the vase looks inside out, dark in places. Overlays menu "
              "(top right of the 3D view) > Face Orientation shows fronts blue and backs red.",
         do=page(3)),
    dict(title="Smooth it: Bevel, then Subdivision",
         goal="Round the lip and the edge of the base with a narrow Bevel, then smooth everything with "
              "Subdivision Surface.",
         steps=["Add Modifier > Generate > Bevel, below Solidify: Amount 0.002 m, Segments 2, Limit Method Angle "
                "(30 degrees). Only the lip and the base's edge are sharp enough to be bevelled.",
                "With the vase selected in Object Mode, press Ctrl + 2: Subdivision Surface at level 2, at the "
                "bottom of the stack.",
                "The stack, from the top: Screw, Solidify, Bevel, Subdivision. Orbit round (middle mouse drag) and "
                "look into the vase."],
         keys=[("Ctrl + 2", "add Subdivision Surface, level 2"), ("Middle mouse drag", "orbit the view"),
               ("Tab", "Edit Mode on and off"), ("Click", "select a point")],
         note="Vase looks lumpy? A point is out of line: press Tab, click it and check its numbers in the sidebar.",
         do=page(4)),
    dict(title="A petal",
         goal="A petal is a plane, cut into rows, narrowed at the base and at the tip and bent upwards. Five of "
              "them make the flower on the next page.",
         steps=["Put the 3D cursor where the first flower's head goes: sidebar (N), View tab > 3D Cursor, Location "
                "X 0.58, Y -0.47, Z 1.12. Press Shift + A > Mesh > Plane, then F2, and name it Kitchen Flower.",
                "Press Tab, A, then S, 0.013, Enter (a 2.6 cm square) and S, X, 0.6, Enter (narrower).",
                "Press G, Y, 0.016, Enter: the petal now starts 3 mm out from the cursor.",
                "Hover over a long side and press Ctrl + R. Roll the mouse wheel to 3 cuts, click, then right-click "
                "so they stay evenly spaced. Ctrl + R over a short side: 1 cut down the middle.",
                "Press Numpad 7 (top view) and 1 (vertex select). Drag a box round the row of points at the base "
                "and press S, X, 0.3, Enter. Do the same for the tip row with 0.5.",
                "Press Numpad 1 (front view). Drag a box round the last two rows (the tip and the one before it): G, "
                "Z, 0.003, Enter. Then the tip row alone: G, Z, 0.003, Enter. Press Tab."],
         keys=[("N", "sidebar"), ("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"),
               ("A", "select all"), ("S", "scale"), ("Enter", "confirm"), ("X", "only along X"), ("G", "move"),
               ("Y", "only along Y"), ("Ctrl + R", "loop cut"), ("Mouse wheel", "(while loop cutting) more cuts"),
               ("Click", "confirm the cut"), ("Right-click", "(while sliding) leave it centred"),
               ("Numpad 7", "top view"), ("1", "vertex select"), ("Drag", "box select"), ("Numpad 1", "front view"),
               ("Z", "only up and down"), ("Ctrl + A", "apply menu")],
         note="Scale in Edit Mode while you shape a part, so the object's own scale stays 1. If you scaled in "
              "Object Mode, press Ctrl + A > Scale (Object menu > Apply > Scale).",
         do=page(5)),
    dict(title="A flower: Spin the petal round",
         goal="Spin copies the petal round the 3D cursor: five petals. A flattened ball makes the centre, and "
              "Subdivision rounds it all off.",
         steps=["Click the flower, press Tab, then A to select the petal. Press Numpad 7 (top view).",
                "Press Alt + E (extrude menu) > Spin. In the Spin panel at the bottom left: tick Use Duplicates, "
                "Steps 4, Angle 288. That makes four copies 72 degrees apart, five petals in all.",
                "Press Shift + A > UV Sphere: in Edit Mode it joins the same mesh. In its panel: Segments 12, Rings "
                "6, Radius 0.008. Then S, Z, 0.5, Enter flattens it into a dome.",
                "Material tab: New, named Pink, a soft pink. Click + for a second slot, then New, named Mustard, a "
                "deep yellow.",
                "With the dome still selected, click Mustard in the list, then Assign. Press Tab.",
                "Press Ctrl + 2 for Subdivision Surface, then Object > Shade Smooth."],
         keys=[("Click", "select"), ("Tab", "Edit Mode on and off"), ("A", "select all"), ("Numpad 7", "top view"),
               ("Alt + E", "extrude menu: Spin"), ("Shift + A", "(Edit Mode) add to this mesh"), ("S", "scale"),
               ("Z", "only up and down"), ("Enter", "confirm"), ("Ctrl + 2", "Subdivision Surface, level 2"),
               ("M", "merge menu")],
         note="Why 288, not 360? A full turn would put the last copy on top of the first petal, and two faces in "
              "one place flicker. If that happened, press Tab, A, then M > By Distance.",
         do=page(6)),
    dict(title="The stem: a curve, then part of the flower",
         goal="The stem is a curve with a round Bevel: an easy smooth tube. Converted to a mesh and joined into "
              "the flower, it makes the whole flower one object, ready to copy.",
         steps=["Press Shift + A > Curve > Path: it lands at the cursor, the middle of the head. Press Tab, A, then "
                "R (rotate), Y, 90, Enter: it stands up.",
                "Press S, 0.075, Enter (30 cm long), then G, Z, -0.15, Enter: it hangs below the head.",
                "Click the middle point alone and press G, X, 0.01, Enter: a slight bow. Press Tab.",
                "Object Data tab (the green curve) > Geometry > Bevel: Round, Depth 0.0015 m, Resolution 2. "
                "Material tab: New, named Leaf, a leaf green.",
                "Use Object > Convert > Mesh: the curve becomes an ordinary mesh tube.",
                "With the stem selected, Shift + click the flower (so the flower is active) and press Ctrl + J "
                "(join). One object, still called Kitchen Flower, with three materials."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("A", "select all"), ("R", "rotate"),
               ("Y", "(while rotating) about Y"), ("Enter", "confirm"), ("S", "scale"), ("G", "move"),
               ("Z", "only up and down"), ("Click", "select"), ("X", "only along X"),
               ("Shift + click", "add to the selection"), ("Ctrl + J", "join into the active object")],
         note="Joining keeps the active object's name, origin and modifiers. So the origin stays in the middle of "
              "the head, and the flower's Subdivision now smooths the stem too.",
         do=page(7)),
    dict(title="Linked copies: Alt + D",
         goal="Make four more flowers leaning out of the vase. Alt + D makes linked duplicates: each is its own "
              "object, to move and turn, but they all share the first flower's mesh.",
         steps=["Put the 3D cursor inside the vase's neck: sidebar (N), View tab > 3D Cursor, X 0.58, Y -0.47, "
                "Z 0.9.",
                "Press . (full stop: the pivot point menu) > 3D Cursor, so things turn round the cursor.",
                "Click the flower. Press Alt + D (linked duplicate), then right-click: the copy stays in place. "
                "Press R, Y, 20, Enter: it leans over, turning about the point in the vase.",
                "Press Alt + D, right-click, then R, Z, 90, Enter: the next copy, a quarter of the way round. Do this "
                "twice more, for four leaning flowers round the upright one.",
                "Try it: Tab into any one of them, press A, then S, 1.2, Enter. All five flowers change. Press "
                "Ctrl + Z, then Tab."],
         keys=[("N", "sidebar"), (".", "pivot point menu"), ("Click", "select"), ("Alt + D", "linked duplicate"),
               ("Right-click", "(while moving) cancel, keep the copy"), ("R", "rotate"), ("Y", "about Y only"),
               ("Enter", "confirm"), ("Z", "about Z only"), ("Tab", "Edit Mode on and off"), ("A", "select all"),
               ("S", "scale"), ("Ctrl + Z", "undo"), ("Shift + D", "duplicate with its own mesh")],
         note="Shift + D would copy the mesh as well: five separate flowers, to change one by one.",
         do=page(8)),
    dict(title="A bouquet: parent them to an Empty",
         goal="An empty is an object with no shape: a handle. Parent the five flowers to one and you can move, "
              "turn or scale the whole bouquet at once.",
         steps=["With the 3D cursor still in the vase, press Shift + A > Empty > Plain Axes. In its panel at the "
                "bottom left, set Radius 0.1 so it fits the vase.",
                "Press F2 and name it Kitchen Bouquet.",
                "Click one flower and Shift + click the other four, then Shift + click the empty last, so it is the "
                "active one.",
                "Press Ctrl + P (parent) > Object. The flowers are now children of the empty: the Outliner (top "
                "right) shows them under it.",
                "Click the empty alone and press R, Z, 45, Enter: the whole bouquet turns in the vase. Try G (move) "
                "and S (scale) too, then Ctrl + Z."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Click", "select"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent"), ("R", "rotate"),
               ("Z", "about Z only"), ("Enter", "confirm"), ("G", "move"), ("S", "scale"), ("Ctrl + Z", "undo")],
         note="A child keeps its place relative to its parent, so you can still move one flower on its own.",
         do=page(9)),
    dict(title="One of a kind: Make Single User",
         goal="Make the last copy a little different. First break its link to the others, then change it: the "
              "rest stay as they are.",
         steps=["Click Kitchen Flower.004, the last copy. Object > Relations > Make Single User > Object & Data: it "
                "gets its own copy of the mesh.",
                "Press . (full stop) > Median Point, so it scales about its own middle.",
                "Press Tab and A, then hover over its stem and press Shift + L: the stem is deselected and the rest "
                "stays selected.",
                "Press S, 1.3, Enter: only this flower's head grows. Press Tab."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("Ctrl + right-click", "add a joined point"),
               ("Ctrl + R", "loop cut"), ("Alt + E", "extrude menu: Spin"), ("Ctrl + J", "join"),
               (".", "pivot point menu"), ("Alt + D", "linked duplicate"), ("Ctrl + P", "parent"),
               ("Shift + L", "deselect the part under the mouse")],
         note="The Object Data tab shows how many objects share a mesh: the number beside its name, 4 now. Clicking "
              "that number also gives the object a copy of its own.",
         do=page(10)),
]
