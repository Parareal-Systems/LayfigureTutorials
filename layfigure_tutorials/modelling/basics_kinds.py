"""Three ways to model: polygons, subdivision surfaces and NURBS, one small piece each, side by side.

Teaches: vertices, edges and faces and the three select modes; Extrude (E), squeezing to a ridge and Merge by
Distance; Inset (I, Individual) and Extrude Faces Along Normals; material slots on faces; a cage under a
Subdivision Surface modifier, shaped by rings added with Ctrl + R; a NURBS sphere shaped by its control points;
converting a surface to a mesh.
"""
import bmesh
import bpy

from . import kit

KEY = "basics_kinds"
TITLE = "Three ways to model"
OBJECTS = ["Basics Little House", "Basics Pouf", "Basics NURBS Egg", "Basics Egg Mesh"]
COLL = "Modelling Basics"

ROW = -1.0              # this tutorial's row (y); the Bevels and Subdivision tutorials have rows of their own
HOUSE_X, POUF_X, EGG_X, EGG_MESH_X = -1.1, -0.3, 0.45, 0.95
HOUSE = 0.5             # the cube the house starts from
ROOF = 0.25             # how far the top face is extruded
WINDOW = 0.15           # inset thickness: a 20 cm window in a 50 cm wall
WINDOW_DEPTH = 0.03
POUF_W, POUF_H = 0.5, 0.4
POUF_RING = 0.16        # the rings near the top and bottom, from the middle (4 cm from the top)
EGG_R = 0.15
EGG_STRETCH = 0.08      # how far the top of the egg is pulled up


def _box(xs, ys, zs):
    """The surface of a box, its faces cut at the given x, y and z positions (a grid on each side)."""
    bm = bmesh.new()
    cache = {}

    def v(i, j, k):
        if (i, j, k) not in cache:
            cache[i, j, k] = bm.verts.new((xs[i], ys[j], zs[k]))
        return cache[i, j, k]
    nx, ny, nz = len(xs) - 1, len(ys) - 1, len(zs) - 1
    for i in (0, nx):
        for j in range(ny):
            for k in range(nz):
                bm.faces.new((v(i, j, k), v(i, j + 1, k), v(i, j + 1, k + 1), v(i, j, k + 1)))
    for j in (0, ny):
        for i in range(nx):
            for k in range(nz):
                bm.faces.new((v(i, j, k), v(i + 1, j, k), v(i + 1, j, k + 1), v(i, j, k + 1)))
    for k in (0, nz):
        for i in range(nx):
            for j in range(ny):
                bm.faces.new((v(i, j, k), v(i + 1, j, k), v(i + 1, j + 1, k), v(i, j + 1, k)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def _house(stage):
    """The house at the end of page `stage`: 2 the cube, 3 the roof, 4 the windows and colours."""
    def build():
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=HOUSE)
        if stage >= 3:
            top = [f for f in bm.faces if f.normal.z > 0.9]
            new = [g for g in bmesh.ops.extrude_face_region(bm, geom=top)["geom"] if isinstance(g, bmesh.types.BMVert)]
            bmesh.ops.delete(bm, geom=top, context="FACES")         # (the operator leaves no face behind)
            for v in new:
                v.co.z += ROOF                                       # E, 0.25
                v.co.x = 0.0                                         # S, X, 0
            bmesh.ops.remove_doubles(bm, verts=new, dist=1e-4)       # M > By Distance
            bm.normal_update()
            for f in bm.faces:
                n = f.normal
                if abs(n.x) > 0.5 and n.z > 0.5:
                    f.material_index = 1                             # the roof slopes
        if stage >= 4:
            walls = [f for f in bm.faces if len(f.verts) == 4 and abs(f.normal.z) < 0.1 and f.normal.y < 0.5
                     and f.calc_center_median().z < HOUSE / 2 - 1e-4]   # front, left and right walls
            bmesh.ops.inset_individual(bm, faces=walls, thickness=WINDOW, use_even_offset=True)
            for f in bmesh.ops.extrude_discrete_faces(bm, faces=walls)["faces"]:
                n = f.normal.copy()
                for v in f.verts:
                    v.co -= n * WINDOW_DEPTH                         # Alt + E > Extrude Faces Along Normals, -0.03
                f.material_index = 2
        o = kit.mesh_object("Basics Little House", bm, kit.collection(COLL), location=(HOUSE_X, ROW, HOUSE / 2))
        if stage >= 4:
            kit.paint(o, "Cream", "Terracotta", "Navy")
        return o
    return kit.put("Basics Little House", build)


def _pouf(stage):
    """5 a box cage with a Subdivision Surface modifier, 6 with two rings near the top and the bottom."""
    def build():
        w, h = POUF_W / 2, POUF_H / 2
        zs = [-h, -POUF_RING, POUF_RING, h] if stage >= 6 else [-h, h]
        o = kit.mesh_object("Basics Pouf", _box([-w, w], [-w, w], zs), kit.collection(COLL),
                            location=(POUF_X, ROW, h), smooth=True)
        kit.mod(o, "SUBSURF", levels=2, render_levels=2)
        return kit.paint(o, "Mustard")
    return kit.put("Basics Pouf", build)


def _egg_surface(name, x):
    """A NURBS sphere with its top two rows of control points pulled up: an egg."""
    bpy.ops.surface.primitive_nurbs_surface_sphere_add(radius=EGG_R, location=(x, ROW, EGG_R), rotation=(0, 0, 0),
                                                       align="WORLD", enter_editmode=False)   # (whatever the prefs say)
    o = bpy.context.view_layer.objects.active
    kit.link(o, kit.collection(COLL))
    o.name = o.data.name = name
    sp = o.data.splines[0]
    for i, p in enumerate(sp.points):           # 8 meridians of 5 points, bottom to top
        if i % sp.point_count_u >= 3:
            p.co.z += EGG_STRETCH
    kit.paint(o, "Egg")
    return o


def _egg():
    return kit.put("Basics NURBS Egg", lambda: _egg_surface("Basics NURBS Egg", EGG_X))


def _egg_mesh():
    def build():
        surf = _egg_surface("Basics Egg Mesh", EGG_MESH_X)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(surf.evaluated_get(dg))    # Object > Convert > Mesh
        curve = surf.data
        bpy.data.objects.remove(surf)
        bpy.data.curves.remove(curve)
        me.name = "Basics Egg Mesh"
        o = kit.new_object("Basics Egg Mesh", me, kit.collection(COLL), location=(EGG_MESH_X, ROW, EGG_R))
        kit.shade(o, True)
        return kit.paint(o, "Egg")
    return kit.put("Basics Egg Mesh", build)


def page(stage):
    def do():
        if stage <= 4:
            kit.show(_house(stage))
            return
        kit.need("Basics Little House", lambda: _house(4))
        if stage <= 6:
            kit.show(_pouf(stage))
            return
        kit.need("Basics Pouf", lambda: _pouf(6))
        if stage == 7:
            kit.show(_egg())
            return
        kit.need("Basics NURBS Egg", _egg)
        kit.show(_egg_mesh())
    return do


def final():
    return [kit.need("Basics Little House", lambda: _house(4)), kit.need("Basics Pouf", lambda: _pouf(6)),
            kit.need("Basics NURBS Egg", _egg), kit.need("Basics Egg Mesh", _egg_mesh)]


def _evaluated_z(o):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    zs = [(ev.matrix_world @ v.co).z for v in me.vertices]
    ev.to_mesh_clear()
    return min(zs), max(zs)


def check():
    house, pouf = bpy.data.objects["Basics Little House"], bpy.data.objects["Basics Pouf"]
    egg, egg_mesh = bpy.data.objects["Basics NURBS Egg"], bpy.data.objects["Basics Egg Mesh"]
    for o in (house, pouf, egg, egg_mesh):
        assert COLL in [c.name for c in o.users_collection], o.name
    # the house: walls, a ridge roof with no doubled points, three recessed windows, three colours
    me = house.data
    assert not house.modifiers and len(me.materials) == 3, (len(me.materials), house.modifiers[:])
    bm = bmesh.new()
    bm.from_mesh(me)
    assert all(e.is_manifold for e in bm.edges), "the house has holes"
    before = [f.normal.copy() for f in bm.faces]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    assert all((a - f.normal).length < 1e-4 for a, f in zip(before, bm.faces)), "faces of the house point inwards"
    n = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    assert len(bm.verts) == n == 34, (n, len(bm.verts))
    bm.free()
    assert len(me.polygons) == 33, len(me.polygons)
    assert sum(1 for p in me.polygons if p.material_index == 1) == 2           # the two roof slopes
    assert sum(1 for p in me.polygons if p.material_index == 2) == 3           # the window panes
    lo, hi = kit.bounds([house])
    size = hi - lo
    assert abs(size.x - HOUSE) < 1e-3 and abs(size.y - HOUSE) < 1e-3 and abs(size.z - HOUSE - ROOF) < 1e-3, size
    assert abs(lo.z) < 1e-4
    # the pouf: a 16-point cage, subdivided; the rings keep its seat and base flat and near full height
    assert [m.type for m in pouf.modifiers] == ["SUBSURF"] and pouf.modifiers[0].levels == 2
    assert len(pouf.data.vertices) == 16
    zlo, zhi = _evaluated_z(pouf)
    assert zlo > -1e-4 and zhi < POUF_H + 1e-4 and zhi - zlo > POUF_H - 0.02, (zlo, zhi)
    # the egg: a NURBS surface, taller than wide; its mesh copy has the same size
    assert egg.type == "SURFACE" and egg_mesh.type == "MESH" and not egg_mesh.modifiers
    for o in (egg, egg_mesh):
        lo, hi = kit.bounds([o])
        size = hi - lo
        assert abs(size.x - 2 * EGG_R) < 0.01 and 2 * EGG_R + 0.06 < size.z < 2 * EGG_R + EGG_STRETCH + 0.01, size
        assert abs(lo.z) < 0.01, lo.z
    assert len(egg_mesh.data.vertices) == 640, len(egg_mesh.data.vertices)        # what page 8 tells you to expect
    assert all(p.use_smooth for p in egg_mesh.data.polygons)


PAGES = [
    dict(title="What you will make",
         goal="Three small pieces, each made a different way: a little house from polygons, a soft pouf from a "
              "subdivision surface and an egg from a NURBS surface. Side by side they show what each way is good at.",
         steps=["Start a new file (Ctrl + N > General), or keep your scene. The pieces go in a row in front of the "
                "middle, 1 m towards you (Y -1).",
                "Delete the default cube: click it, press X (delete) and pick Delete.",
                "Hover over the 3D view and look around: middle mouse drag orbits, Shift + middle mouse drag pans, "
                "the mouse wheel zooms. Numpad . zooms in on the selection."],
         keys=[("Ctrl + N", "new file"), ("Click", "select"), ("X", "delete"), ("Middle mouse drag", "orbit the view"),
               ("Shift + middle mouse drag", "pan the view"), ("Mouse wheel", "zoom"),
               ("Numpad .", "zoom in on the selection"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="Polygons: vertices, edges and faces",
         goal="Polygon modelling builds a shape from flat faces, bordered by edges that meet at vertices (points). "
              "The house starts as a cube: 8 vertices, 12 edges and 6 faces.",
         steps=["Press Shift + A (add menu) > Mesh > Cube. Open the Add Cube panel at the bottom left (or press F9). "
                "Set Size 0.5 m and Location X -1.1, Y -1, Z 0.25, so it stands on the ground.",
                "Press F2, type Basics Little House and press Enter.",
                "Press Tab (Edit Mode). Press 1, 2 or 3 to pick vertices, edges or faces. Click one to select it, and "
                "Shift + click to add more.",
                "Press 1, click a top corner, press G and move the mouse: the three faces round that corner bend with "
                "it. Right-click (or Esc) to put it back.",
                "Open the Viewport Overlays menu (the arrow beside the two circles, top right of the 3D view). Tick "
                "Statistics: the top left corner now counts the vertices, edges and faces.",
                "Press Tab to go back to Object Mode."],
         keys=[("Shift + A", "add menu"), ("F9", "last action's settings"), ("F2", "rename"), ("Enter", "confirm"),
               ("Tab", "Edit Mode on and off"), ("1 / 2 / 3", "vertex / edge / face select"), ("Click", "select"),
               ("Shift + click", "add to the selection"), ("G", "move"), ("Right-click", "cancel"), ("Esc", "cancel")],
         note="Edit Mode changes the mesh itself; Object Mode moves, turns and scales the whole object.",
         do=page(2)),
    dict(title="Extrude: the roof",
         goal="Extruding pulls a face out and builds new faces round its sides to join it to the rest. Pull the top "
              "face up, then squeeze it into a ridge: a pitched roof.",
         steps=["Select the house, press Tab, then 3 (face select), and click the top face.",
                "Press E (extrude), type 0.25 and press Enter: the top moves up 25 cm, and four new faces join it to "
                "the walls.",
                "Press S (scale), X, 0, Enter: the top is squeezed to nothing across X, leaving a ridge.",
                "The new faces on the left and right are now the roof slopes; the front and back ones are the pointed "
                "gable ends.",
                "The ridge has two vertices lying on top of two others. Press M (merge) > By Distance: Blender "
                "reports that it removed 2 vertices. The flat top face, with no area left, is gone too.",
                "Press Tab to go back to Object Mode."],
         keys=[("Click", "select"), ("Tab", "Edit Mode on and off"), ("3", "face select"), ("E", "extrude"),
               ("Enter", "confirm"), ("S", "scale"), ("X", "(while scaling) only X"), ("M", "merge menu"),
               ("A", "select all")],
         note="Doubled vertices are a common hidden fault: two points in one place look like one, but shading shows a "
              "seam there. M > By Distance welds them; press A first to clean the whole mesh.",
         do=page(3)),
    dict(title="Inset: windows",
         goal="Inset makes a smaller face inside a face, with a border of new faces round it: pushed in, it is a "
              "window. Then the walls, roof and windows get their own colours.",
         steps=["Select the house, press Tab, then 3. Click the lower front wall, then Shift + click the left and "
                "right walls (orbit with middle mouse drag to reach them).",
                "Press I (inset), type 0.15 and press Enter. In the Inset Faces panel at the bottom left, tick "
                "Individual: each wall gets a window of its own (or press I twice while insetting).",
                "Press Alt + E (extrude menu) > Extrude Faces Along Normals, type -0.03 and press Enter: each window "
                "goes 3 cm into its own wall.",
                "Properties editor > Material tab (the red sphere, at the bottom of the tabs): click New and name the "
                "material Cream.",
                "Click + (right of the list) and New for a second slot, Terracotta, then a third, Navy. Give each its "
                "own Base Color.",
                "With the windows still selected, click the Navy slot and Assign. Select the two roof slopes, click "
                "Terracotta and Assign. Press Tab, then Z > Material Preview."],
         keys=[("Tab", "Edit Mode on and off"), ("3", "face select"), ("Click", "select"),
               ("Shift + click", "add to the selection"), ("Middle mouse drag", "orbit the view"),
               ("I", "inset (twice: each face on its own)"), ("Enter", "confirm"), ("Alt + E", "extrude menu"),
               ("Z", "shading menu")],
         note="A face remembers which material slot it uses. New faces made by extruding or insetting keep the slot "
              "of the face they came from.",
         do=page(4)),
    dict(title="Subdivision surface: a cage and a smooth result",
         goal="Subdivision surface modelling starts from a few faces, the cage, and a modifier smooths it by "
              "splitting every face again and again. You edit the simple cage; the smooth surface follows.",
         steps=["Press Shift + A > Mesh > Cube. In the Add Cube panel (F9): Size 0.5 m, Location X -0.3, Y -1, Z 0.2. "
                "Name it Basics Pouf (F2).",
                "Press Tab, then S, Z, 0.8, Enter: the box is 40 cm tall. Press Tab again.",
                "Press Ctrl + 2 (Add Modifier > Generate > Subdivision Surface, 2 levels). The box turns into a soft "
                "round lump inside its own outline.",
                "Object menu > Shade Smooth, so the small faces blend into one smooth surface.",
                "Press Tab: the cage is drawn as the box's 12 edges round the smooth shape; it still has only 8 "
                "vertices. Press Tab again.",
                "Material tab: New, name it Mustard and give it a yellow Base Color."],
         keys=[("Shift + A", "add menu"), ("F9", "last action's settings"), ("F2", "rename"),
               ("Tab", "Edit Mode on and off"), ("S", "scale"), ("Z", "(while scaling) only Z"), ("Enter", "confirm"),
               ("Ctrl + 2", "Subdivision Surface, level 2")],
         note="The smooth surface always stays inside the cage, pulled towards it but never out to its corners. Where "
              "the cage's edges are far apart the curve is soft, which is why a bare box becomes a lump.",
         do=page(5)),
    dict(title="The cage edges control the shape",
         goal="The smooth surface is pulled towards the cage edges near it: edges close together make a tight curve, "
              "edges far apart a soft one. Two rings near the top and bottom give the pouf a flat seat and base and a "
              "firm rim.",
         steps=["Select the pouf, press Tab, then 2 (edge select).",
                "Hover over one of the upright edges and press Ctrl + R (loop cut): a yellow ring appears round the "
                "sides.",
                "Roll the mouse wheel up once for two rings. Click, then right-click so they stay evenly spaced.",
                "Press S, Z, 2.4, Enter: the two rings move apart until they are 4 cm from the top and the bottom.",
                "Press Tab: the seat and base are flat, with a firm, rounded rim. From above it is still round: no "
                "edges hold its upright corners, so they stay soft."],
         keys=[("Tab", "Edit Mode on and off"), ("2", "edge select"), ("Ctrl + R", "loop cut"),
               ("Mouse wheel", "(during a loop cut) more or fewer rings"), ("Click", "place the rings"),
               ("Right-click", "leave them evenly spaced"), ("S", "scale"), ("Z", "(while scaling) only Z"),
               ("Enter", "confirm")],
         note="Wherever the surface must stay firm, put an edge close beside it (a support loop). Move the rings "
              "closer to the top for a crisper rim, further away for a softer one.",
         do=page(6)),
    dict(title="NURBS: a surface from control points",
         goal="A NURBS surface is not made of faces: it is a smooth surface worked out from a grid of control points, "
              "which pull it into shape like magnets. Shape an egg from a NURBS sphere.",
         steps=["Press Shift + A > Surface > Nurbs Sphere. In the Add Surface Sphere panel (F9): Radius 0.15 m, "
                "Location X 0.45, Y -1, Z 0.15. Name it Basics NURBS Egg (F2).",
                "Press Tab. Instead of vertices you see control points joined by lines, the control cage. It has 5 "
                "rings of 8 points, bottom to top; the top and bottom rings are each squeezed into one spot.",
                "Press Alt + A (select nothing), Numpad 1 (front view) and Alt + Z (X-ray, so a box also selects the "
                "points behind).",
                "Press B (box select) and drag a box round the points level with the top of the sphere: the top point "
                "and the ring of eight round it.",
                "Press G, Z, type 0.08 and press Enter: the top half stretches into the narrow end of an egg. Press "
                "Alt + Z again, then Tab.",
                "Material tab: New, name it Egg and give it a warm, pale brown Base Color."],
         keys=[("Shift + A", "add menu"), ("F9", "last action's settings"), ("F2", "rename"),
               ("Tab", "Edit Mode on and off"), ("Alt + A", "select nothing"), ("Numpad 1", "front view"),
               ("Alt + Z", "X-ray on and off"), ("B", "box select"), ("Drag", "draw the box"), ("G", "move"),
               ("Z", "(while moving) only up and down"), ("Enter", "confirm")],
         note="Object Data properties (the green tab just above the Material tab) > Shape: Resolution Preview U and V "
              "set how finely the surface is drawn. It is worked out again each time, so it never gets faceted.",
         do=page(7)),
    dict(title="From NURBS to mesh",
         goal="Most of Blender's tools work on meshes, so a NURBS surface is often converted into faces. There is no "
              "way back (the control points are gone), so convert a copy.",
         steps=["Click the egg in Object Mode. Press Shift + D (duplicate), then X, type 0.5 and press Enter: a copy "
                "50 cm to the right.",
                "Name it Basics Egg Mesh (F2).",
                "Object menu > Convert > Mesh.",
                "Press Tab: 640 vertices instead of 40 control points (the Statistics overlay counts them). Every "
                "mesh tool now works on it: extrude, inset, bevel and the rest.",
                "Press Tab again. The two eggs look the same; only the original can still be reshaped with a few "
                "points."],
         keys=[("Click", "select"), ("Shift + D", "duplicate"), ("X", "(while moving) only X"), ("Enter", "confirm"),
               ("F2", "rename"), ("Tab", "Edit Mode on and off")],
         note="The resolution sets how many faces the mesh gets: raise Resolution Preview U and V on the original "
              "before converting for a finer mesh.",
         do=page(8)),
    dict(title="Which way to choose",
         goal="Polygons suit exact, hard-edged things (furniture, buildings); subdivision surfaces suit soft shapes "
              "(cushions, characters, cars). NURBS suit precise curved surfaces; in Blender they are mostly a start "
              "you convert to a mesh.",
         steps=["Try mixing them: select the house, press Shift + D and move the copy aside, then press Ctrl + 2.",
                "With nothing to hold its edges, the copy melts into a blob. Hard shapes need support loops (Ctrl + "
                "R) or bevels before they are smoothed.",
                "Delete the melted copy: press X > Delete.",
                "Try another surface: Shift + A > Surface > Nurbs Torus. Press Tab and pull a few control points (G) "
                "to make a lumpy ring."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"),
               ("1 / 2 / 3", "vertex / edge / face select"), ("E", "extrude"), ("I", "inset"),
               ("Alt + E", "extrude menu"), ("M", "merge menu"), ("Ctrl + R", "loop cut"),
               ("Ctrl + 2", "Subdivision Surface, level 2"), ("Shift + D", "duplicate")],
         note="The Bevels and Subdivision surfaces tutorials take the first two ways further, one idea per piece."),
]
