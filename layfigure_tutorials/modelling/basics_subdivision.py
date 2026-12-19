"""Subdivision surfaces: a row of 30 cm blocks, one idea each, from a plain subdivided cube to an applied one.

Teaches: the Subdivision Surface modifier (Ctrl + 1/2/3, Levels Viewport and Render, Catmull-Clark and Simple);
how the cage shapes the surface; holding edges with support loops (Ctrl + R), a bevel with segments (Ctrl + B) and
edge crease (Shift + E, with Mark Sharp); poles that pinch; the knife (K) to route edges across an n-gon; triangles
and n-gons; applying the modifier or keeping it.
"""
import math

import bmesh
import bpy

from . import kit

KEY = "basics_subdivision"
TITLE = "Subdivision surfaces"
COLL = "Modelling Basics"

ROW = 1.0               # this tutorial's row (y); Three ways to model and Bevels have rows of their own
H = 0.15                # half a demo cube (the cubes are 30 cm)
X = {
    "Basics Subsurf Cube": -2.25, "Basics Simple Subdivision": -1.75, "Basics Cage Shape": -1.25,
    "Basics Support Loops": -0.75, "Basics Edge Crease": -0.25, "Basics Bevel Holding": 0.25,
    "Basics Pole Pinch": 0.75, "Basics Knife Cut": 1.25, "Basics Triangles": 1.75, "Basics Applied Subsurf": 2.25,
}
OBJECTS = list(X)
LOOP = 0.10             # the support loops: two cuts at a third (0.05), scaled by 2
THIRD = 0.05            # Subdivide with 2 cuts: a 3 x 3 grid on each side
POT_STEP, POT_FLARE = 0.1, 1.5      # the flowerpot: the top extruded 10 cm and scaled 1.5
CAP_RING = 0.03         # the knife cylinder's inset ring


# -- geometry -------------------------------------------------------------------------------------------------------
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


def _cube():
    return _box([-H, H], [-H, H], [-H, H])


def _cylinder(sides):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=H, radius2=H, depth=2 * H)
    return bm


def _piece(name, bm, smooth=True, levels=2, render_levels=2, kind="CATMULL_CLARK"):
    """A demo block of ours at its spot in the row, standing on the ground, with its Subdivision Surface."""
    o = kit.mesh_object(name, bm, kit.collection(COLL), location=(X[name], ROW, H), smooth=smooth)
    kit.mod(o, "SUBSURF", levels=levels, render_levels=render_levels, subdivision_type=kind)
    return o


# -- the pieces -----------------------------------------------------------------------------------------------------
def _subsurf_cube(name="Basics Subsurf Cube"):
    return _piece(name, _cube(), render_levels=3)


def _simple():
    o = _piece("Basics Simple Subdivision", _cube(), smooth=False, kind="SIMPLE")
    o.modifiers["Subdivision"].show_only_control_edges = False      # Optimal Display off: the new edges show
    o.show_wire = True                                       # Object properties > Viewport Display > Wireframe
    return o


def _cage():
    bm = _cube()
    top = [f for f in bm.faces if f.normal.z > 0.9]
    new = [g for g in bmesh.ops.extrude_face_region(bm, geom=top)["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.delete(bm, geom=top, context="FACES")
    for v in new:
        v.co.z += POT_STEP                                   # E, 0.1
        v.co.x *= POT_FLARE                                  # S, 1.5 (about the face's middle, x = y = 0)
        v.co.y *= POT_FLARE
    o = _piece("Basics Cage Shape", bm)
    return o


def _loops():
    s = [-H, -LOOP, LOOP, H]
    return _piece("Basics Support Loops", _box(s, s, s))


def _crease():
    g = [-H, -THIRD, THIRD, H]
    bm = _box(g, g, g)
    cr = bm.edges.layers.float.new("crease_edge")
    for e in bm.edges:
        if all(abs(abs(v.co.z) - H) < 1e-6 for v in e.verts) and e.verts[0].co.z == e.verts[1].co.z:
            e[cr] = 1.0                                       # every edge of the top and the base: Shift + E, 1
    o = _piece("Basics Edge Crease", bm)
    me = o.data
    z = [v.co.z for v in me.vertices]
    sharp = [abs(abs(z[a]) - H) < 1e-6 and z[a] == z[b] for a, b in (e.vertices for e in me.edges)]
    att = me.attributes.get("sharp_edge") or me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
    att.data.foreach_set("value", sharp)                       # Ctrl + E > Mark Sharp
    me.update()
    return o


def _bevel_holding():
    bm = _cube()
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.03, offset_type="OFFSET", segments=2, profile=0.5,
                    affect="EDGES")
    return _piece("Basics Bevel Holding", bm)


def _pole():
    return _piece("Basics Pole Pinch", _cylinder(16))


def _knife():
    bm = _cylinder(8)
    caps = [f for f in bm.faces if len(f.verts) > 4]
    bmesh.ops.inset_region(bm, faces=caps, thickness=CAP_RING, use_even_offset=True)       # I, 0.03
    for f in [f for f in bm.faces if len(f.verts) > 4]:
        vs = sorted(f.verts, key=lambda v: math.atan2(v.co.y, v.co.x))
        bmesh.ops.connect_verts(bm, verts=[vs[0], vs[3]])     # K: corner to the corner three steps round
        bmesh.ops.connect_verts(bm, verts=[vs[4], vs[7]])
    return _piece("Basics Knife Cut", bm)


def _triangles():
    bm = _cube()
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
    return _piece("Basics Triangles", bm)


def _applied():
    o = _subsurf_cube("Basics Applied Subsurf")
    kit.apply(o, "Subdivision")
    return o


# page number: the pieces that page makes
STAGES = {
    2: [("Basics Subsurf Cube", _subsurf_cube)],
    3: [("Basics Simple Subdivision", _simple)],
    4: [("Basics Cage Shape", _cage)],
    5: [("Basics Support Loops", _loops)],
    6: [("Basics Edge Crease", _crease)],
    7: [("Basics Bevel Holding", _bevel_holding)],
    8: [("Basics Pole Pinch", _pole)],
    9: [("Basics Knife Cut", _knife)],
    10: [("Basics Triangles", _triangles)],
    11: [("Basics Applied Subsurf", _applied)],
}


def page(stage):
    """Do It for Me: the pieces of earlier pages if they are missing, this page's piece made again."""
    def do():
        for s, pieces in STAGES.items():
            if s < stage:
                for name, build in pieces:
                    kit.need(name, build)
        made = [kit.put(name, build) for name, build in STAGES[stage]]
        kit.show(*made)
    return do


def final():
    return [kit.need(name, build) for pieces in STAGES.values() for name, build in pieces]


# -- the check ------------------------------------------------------------------------------------------------------
def _evaluated(o):
    """Local vertex positions of the evaluated object (its modifiers applied)."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    pts = [v.co.copy() for v in me.vertices]
    ev.to_mesh_clear()
    return pts


def _half(o):
    """Half the evaluated width along X, and the evaluated top (local)."""
    pts = _evaluated(o)
    return max(abs(p.x) for p in pts), max(p.z for p in pts)


def check():
    obj = bpy.data.objects
    for name in OBJECTS:
        o = obj[name]
        assert COLL in [c.name for c in o.users_collection], name
        assert abs(o.location.y - ROW) < 1e-6 and abs(o.location.z - H) < 1e-6, name
        assert all(abs(c) < H * 1.6 for v in o.data.vertices for c in v.co[:2]), name      # stays in its spot
    cube = obj["Basics Subsurf Cube"]
    m = cube.modifiers["Subdivision"]
    assert (m.levels, m.render_levels, m.subdivision_type) == (2, 3, "CATMULL_CLARK")
    plain_half, _t = _half(cube)
    assert plain_half < H - 0.02, plain_half                          # a bare cage melts well inside itself
    simple = obj["Basics Simple Subdivision"]
    sm = simple.modifiers["Subdivision"]
    assert sm.subdivision_type == "SIMPLE" and simple.show_wire and not sm.show_only_control_edges
    pts = _evaluated(simple)
    assert len(pts) == 98 and abs(max(abs(p.x) for p in pts) - H) < 1e-6        # more faces, the same cube
    # the flowerpot: wider at the top than at the bottom
    pot = _evaluated(obj["Basics Cage Shape"])
    zs = sorted(p.z for p in pot)
    top = max(abs(p.x) for p in pot if p.z > zs[-1] - 0.03)
    bottom = max(abs(p.x) for p in pot if p.z < zs[0] + 0.03)
    assert top > bottom * 1.2, (top, bottom)
    # the three ways to hold edges keep the block close to its full 30 cm
    for name in ("Basics Support Loops", "Basics Edge Crease", "Basics Bevel Holding"):
        half, high = _half(obj[name])
        assert half > H - 0.01 and high > H - 0.005, (name, half, high)
    loops = obj["Basics Support Loops"]
    assert len(loops.data.vertices) == 56 and len(loops.data.polygons) == 54
    crease = obj["Basics Edge Crease"].data
    creased = sum(1 for d in crease.attributes["crease_edge"].data if d.value > 0.99)
    sharp = sum(1 for d in crease.attributes["sharp_edge"].data if d.value)
    assert creased == sharp == 48, (creased, sharp)                  # 24 edges on the top, 24 on the bottom
    _h, crease_top = _half(obj["Basics Edge Crease"])
    assert abs(crease_top - H) < 1e-4
    assert not [x for x in obj["Basics Bevel Holding"].modifiers if x.type != "SUBSURF"]
    # poles, the knife, triangles
    pole = obj["Basics Pole Pinch"].data
    assert sorted(len(p.vertices) for p in pole.polygons)[-2:] == [16, 16]
    knife = obj["Basics Knife Cut"].data
    assert all(len(p.vertices) == 4 for p in knife.polygons) and len(knife.polygons) == 30, len(knife.polygons)
    tris = obj["Basics Triangles"].data
    assert len(tris.polygons) == 12 and all(len(p.vertices) == 3 for p in tris.polygons)
    # applied: the smooth result is the mesh itself
    ap = obj["Basics Applied Subsurf"]
    assert not ap.modifiers and len(ap.data.vertices) == 98, len(ap.data.vertices)
    for o in obj:
        if kit.mine(o) and o.type == "MESH" and o.name in X:
            assert all(p.use_smooth for p in o.data.polygons) or o.name == "Basics Simple Subdivision", o.name


# -- the pages ------------------------------------------------------------------------------------------------------
ADD_CUBE = "Press Shift + A > Mesh > Cube. In the Add Cube panel (bottom left) set Size 0.3 m and "

PAGES = [
    dict(title="What you will make",
         goal="A row of grey 30 cm blocks, one per idea about the Subdivision Surface modifier, which smooths a model. "
              "See how the cage shapes it, how to keep edges firm, and which faults spoil it.",
         steps=["Start a new file (Ctrl + N > General), or keep your scene. The 10 blocks stand in a row 1 m behind "
                "the middle (Y 1), from X -2.25 on the left to X 2.25 on the right.",
                "Delete the default cube: click it, press X and pick Delete.",
                "Most blocks start as a 30 cm cube: press Shift + A (the Add menu) > Mesh > Cube.",
                "Unfold the Add Cube panel at the bottom left of the 3D view (click its title). Set Size 0.3 m and "
                "the Location the page gives; Z 0.15 stands it on the ground.",
                "Hover over the 3D view to look around: middle mouse drag orbits, Shift + middle mouse drag pans and "
                "the mouse wheel zooms. Numpad . zooms to the selected object."],
         keys=[("Ctrl + N", "new file menu"), ("Click", "select an object"), ("X", "delete menu"),
               ("Shift + A", "add menu"), ("Middle mouse drag", "orbit the view"),
               ("Shift + middle mouse drag", "pan the view"), ("Mouse wheel", "zoom in and out"),
               ("Numpad .", "zoom to the selection"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="The Subdivision Surface modifier",
         goal="Subdivision Surface splits every face into four and smooths the result, once per level. A cube turns "
              "into a soft, ball-like shape, because nothing holds its edges yet.",
         steps=[ADD_CUBE + "Location X -2.25, Y 1, Z 0.15. Press F2 (rename) and name it Basics Subsurf Cube.",
                "Press Ctrl + 1, then Ctrl + 2, then Ctrl + 3 (Subdivision Surface at that level). Each level splits "
                "every face again and rounds the shape more. Finish with Ctrl + 2.",
                "Open the Object menu (in the header, the bar along the top of the 3D view) > Shade Smooth. The "
                "many small faces now shade as one surface.",
                "Properties editor (bottom right) > Modifier tab (the blue wrench). Levels Viewport 2 is what you see "
                "while working; Render is used in renders. Set Render to 3.",
                "Open Viewport Overlays (the drop-down arrow beside the two overlapping circles, top right of the 3D "
                "view) and tick Statistics.",
                "Press Tab (Edit Mode on and off): the cage is still 8 vertices and 6 faces. Press Tab again."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"),
               ("Ctrl + 1 / 2 / 3", "Subdivision Surface at that level"), ("Tab", "Edit Mode: the cage")],
         note="Every level multiplies the faces by four: 6 faces become 96 at level 2 and 384 at level 3. Keep "
              "Levels Viewport low (1 or 2) and set Render higher.",
         do=page(2)),
    dict(title="Catmull-Clark or Simple",
         goal="The modifier comes in two kinds. Catmull-Clark, the default, splits and smooths; Simple only splits, "
              "so the shape stays as it was, with more faces for another modifier to bend.",
         steps=[ADD_CUBE + "Location X -1.75, Y 1, Z 0.15. Name it Basics Simple Subdivision (F2).",
                "Press Ctrl + 2: a smooth blob again.",
                "Modifier tab: at the top of the Subdivision modifier, click Simple. The cube is a cube again.",
                "Object tab (the orange square) > Viewport Display: tick Wireframe. Back in the Modifier tab, untick "
                "Optimal Display, which hides the new edges.",
                "Each side is now a grid of 4 x 4 faces. Click Catmull-Clark to compare, then Simple again."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Ctrl + 2", "Subdivision Surface, level 2")],
         note="Simple suits hard shapes that something else will bend later, such as a Simple Deform modifier "
              "further down the stack. For smooth models, use Catmull-Clark.",
         do=page(3)),
    dict(title="The cage shapes the result",
         goal="The smooth surface always lies inside the cage (the plain mesh you edit) and follows it softly. Pull "
              "the top out into a small flowerpot.",
         steps=[ADD_CUBE + "Location X -1.25, Y 1, Z 0.15. Name it Basics Cage Shape (F2).",
                "Press Ctrl + 2, then Object menu > Shade Smooth.",
                "Press Tab, then 3 for face select, and click the top face.",
                "Press E (extrude), type 0.1 and press Enter: the cage grows a step, and the surface swells upwards "
                "with it.",
                "Press S (scale), type 1.5 and press Enter: the top opens out wider than the base, like a rounded "
                "flowerpot.",
                "See how the smooth surface hangs inside the cage's lines. The triangle button in the modifier's "
                "header (On Cage) puts the vertices on the surface instead. Press Tab."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Ctrl + 2", "Subdivision Surface, level 2"),
               ("Tab", "Edit Mode on and off"), ("3", "face select"), ("Click", "select"), ("E", "extrude"),
               ("Enter", "confirm"), ("S", "scale")],
         note="Edit the cage, never the smooth result: a few cage points shape the whole surface. Keep the cage as "
              "simple as the shape allows.",
         do=page(4)),
    dict(title="Holding edges: support loops",
         goal="To keep an edge firm, put a second edge close beside it: a support loop. The surface only curves in "
              "the gap between them, so the closer the loop, the tighter the edge.",
         steps=[ADD_CUBE + "Location X -0.75, Y 1, Z 0.15. Name it Basics Support Loops (F2).",
                "Press Ctrl + 2, then Object menu > Shade Smooth: a blob, like the first block.",
                "Press Tab, then 2 (edge select). Hover over an edge that runs left to right and press Ctrl + R "
                "(loop cut).",
                "Roll the mouse wheel up once for two loops, click, then right-click so they stay evenly spaced.",
                "Press S, X, type 2 and press Enter: the loops move apart until each is 5 cm from a side.",
                "Do the same over an edge that runs front to back (then S, Y, 2, Enter) and over an upright edge "
                "(S, Z, 2, Enter). Press Tab: a rounded box with firm, even edges."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Ctrl + 2", "Subdivision Surface, level 2"),
               ("Tab", "Edit Mode on and off"), ("2", "edge select"), ("Ctrl + R", "loop cut"),
               ("Mouse wheel", "(while cutting) more or fewer loops"), ("Click", "place the loops"),
               ("Right-click", "(after the click) keep them evenly spaced"), ("S", "scale"),
               ("X / Y / Z", "(while scaling) only along that axis"), ("Enter", "confirm")],
         note="The gap is the look: 5 cm on a 30 cm block is soft. Scaling by 2.6 instead (S, X, 2.6) puts the loops "
              "2 cm from the sides: a much crisper edge.",
         do=page(5)),
    dict(title="Holding edges: edge crease",
         goal="Edge Crease tells the modifier to keep chosen edges sharp, without adding loops. It needs a few edges "
              "around it to shape the rest: make a tin with a crisp top and base and soft upright corners.",
         steps=[ADD_CUBE + "Location X -0.25, Y 1, Z 0.15. Name it Basics Edge Crease (F2).",
                "Press Ctrl + 2, then Object menu > Shade Smooth. Press Tab and A, then right-click > Subdivide.",
                "In the Subdivide panel at the bottom left, set Number of Cuts 2: each side is a grid of 3 x 3 faces. "
                "Press 1 (vertex select) and Alt + A (deselect all).",
                "Press Numpad 1 (front view) and Alt + Z (X-ray, to see through). Press B (box select) and drag a box "
                "round the top row of points.",
                "Press B again and drag round the bottom row. Press Shift + E (edge crease), type 1 and press Enter: "
                "the top and base are flat and crisp.",
                "Smooth shading still blends across a crease, so press Ctrl + E > Mark Sharp to break the shading "
                "there too. Press Alt + Z, then Tab."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Ctrl + 2", "Subdivision Surface, level 2"),
               ("Tab", "Edit Mode on and off"), ("A", "select all"), ("Right-click", "context menu"),
               ("1", "vertex select"), ("Alt + A", "deselect all"), ("Numpad 1", "front view"),
               ("Alt + Z", "X-ray on and off"), ("B", "box select (adds to the selection)"), ("Drag", "draw the box"),
               ("Shift + E", "edge crease (0 to 1)"), ("Enter", "confirm"), ("Ctrl + E", "edge menu: Mark Sharp")],
         note="A crease between 0 and 1 gives a firm curve instead of a sharp edge.",
         do=page(6)),
    dict(title="Holding edges: bevel",
         goal="A bevel with two segments puts holding edges along every selected edge in one go. Its narrow faces work "
              "as support loops, and the corners come out neat and even.",
         steps=[ADD_CUBE + "Location X 0.25, Y 1, Z 0.15. Name it Basics Bevel Holding (F2).",
                "Press Tab, then 2 (edge select) and A to select every edge.",
                "Press Ctrl + B (bevel), move the mouse a little and click. In the Bevel panel at the bottom left "
                "(click its title to unfold it), set Width 0.03 m and Segments 2.",
                "Press Tab, then Ctrl + 2 and Object menu > Shade Smooth: a firm, evenly rounded box."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("2", "edge select"),
               ("A", "select all"), ("Ctrl + B", "bevel"), ("Click", "confirm"),
               ("Ctrl + 2", "Subdivision Surface, level 2")],
         note="A Bevel modifier above the Subdivision Surface does the same without changing the mesh, as in the "
              "Bevels tutorial.",
         do=page(7)),
    dict(title="Pitfall: poles that pinch",
         goal="Poles (points where more or fewer than four edges meet) are fine in small numbers. But many edges "
              "meeting at one point make the smooth surface pinch into a star, as on a cylinder's cap.",
         steps=["Press Shift + A > Mesh > Cylinder. In the Add Cylinder panel: Vertices 16, Radius 0.15 m, Depth "
                "0.3 m, Cap Fill Type N-Gon (the default).",
                "Set Location X 0.75, Y 1, Z 0.15, and name it Basics Pole Pinch (F2).",
                "Press Ctrl + 2 and Object menu > Shade Smooth. Each cap is a single 16-sided face (an n-gon, a face "
                "with more than four sides).",
                "Subdividing it adds a point in the middle with an edge to every side. 16 edges meet there, and the "
                "shading gathers into a star round it.",
                "The whole shape goes soft and round as well, because nothing holds the rims.",
                "To find poles on any mesh: press Tab, then Select > Select All by Trait > Poles by Count."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Ctrl + 2", "Subdivision Surface, level 2"),
               ("Tab", "Edit Mode on and off")],
         note="Poles are harmless on flat parts, where nothing curves: keep them away from curves and highlights. The "
              "next page cuts caps like these into four-sided faces.",
         do=page(8)),
    dict(title="The knife: route the edges",
         goal="The knife (K) cuts new edges exactly where you click. Use it to split an n-gon into four-sided faces "
              "(quads), so no pole is left and the cylinder subdivides cleanly.",
         steps=["Press Shift + A > Mesh > Cylinder: Vertices 8, Radius 0.15 m, Depth 0.3 m, Location X 1.25, Y 1, "
                "Z 0.15. Name it Basics Knife Cut (F2).",
                "Press Ctrl + 2 and Object menu > Shade Smooth. Press Tab, then 3 (face select).",
                "Click the top cap and Shift + click the bottom one (Alt + Z, X-ray, lets you see through). Press I "
                "(inset), type 0.03 and press Enter: a ring of faces holds each rim.",
                "Press Alt + Z again, then Numpad 7 (top view). Press K (knife; Esc cancels), click one corner of the "
                "8-sided middle face, then the corner three steps round.",
                "Right-click to start a new cut. Click the next corner and the one three steps on from it, then press "
                "Enter: the face is now three quads.",
                "Press Ctrl + Numpad 7 (bottom view) and cut the bottom cap the same way. Press Tab: an even, rounded "
                "cylinder with flat caps and no star."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Ctrl + 2", "Subdivision Surface, level 2"),
               ("Tab", "Edit Mode on and off"), ("3", "face select"), ("Click", "select; (knife) add a point"),
               ("Shift + click", "add to the selection"), ("Alt + Z", "X-ray on and off"), ("I", "inset"),
               ("Enter", "confirm"), ("Numpad 7", "top view"), ("K", "knife"), ("Esc", "cancel"),
               ("Right-click", "(knife) start a new cut"), ("Ctrl + Numpad 7", "bottom view")],
         note="Start and end every cut on a vertex or an edge: a cut that stops in the middle of a face leaves "
              "triangles or n-gons.",
         do=page(9)),
    dict(title="Pitfall: triangles and n-gons",
         goal="Subdivision is made for quads. A triangle or an n-gon (five sides or more) splits unevenly, and the "
              "surface gets dents and bumps where it curves.",
         steps=[ADD_CUBE + "Location X 1.75, Y 1, Z 0.15. Name it Basics Triangles (F2).",
                "Press Tab, A, then Ctrl + T (Face menu > Triangulate Faces): each side is cut corner to corner into "
                "two triangles. Press Tab.",
                "Press Ctrl + 2 and Object menu > Shade Smooth: a lumpy, lopsided stone, though the cage is the same "
                "cube as Basics Subsurf Cube.",
                "The mend: press Tab, A, then Alt + J (Triangles to Quads) to join them back into quads. Look, then "
                "press Ctrl + Z to keep this block as the bad example."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("A", "select all"),
               ("Ctrl + T", "triangulate faces"), ("Ctrl + 2", "Subdivision Surface, level 2"),
               ("Alt + J", "triangles to quads"), ("Ctrl + Z", "undo")],
         note="To find every face that is not a quad, pick Select > Select All by Trait > Faces by Sides in Edit "
              "Mode. Then set Type to Not Equal To.",
         do=page(10)),
    dict(title="Apply or keep the modifier",
         goal="While the modifier is kept, the mesh stays a light cage you can reshape at any time. Applying it makes "
              "the smooth result the mesh itself, for sculpting fine detail or for some exports.",
         steps=["Click Basics Subsurf Cube, press Shift + D, then X, type 4.5 and press Enter: a copy at the end of "
                "the row. Name it Basics Applied Subsurf (F2).",
                "Modifier tab: hover over the Subdivision modifier and press Ctrl + A (the drop-down arrow in its "
                "header > Apply).",
                "Press Tab: 98 vertices where the cage had 8. It looks the same, but reshaping it now means moving "
                "all of them. Press Tab again."],
         keys=[("Click", "select"), ("Shift + D", "duplicate"), ("X", "(while moving) along X only"),
               ("Enter", "confirm"), ("F2", "rename"), ("Ctrl + A", "(over the modifier) apply it"),
               ("Tab", "Edit Mode on and off")],
         note="Applying uses Levels Viewport, not Render, so set Levels Viewport to the level you want first.",
         do=page(11)),
    dict(title="What next",
         goal="Subdivision in short: model a simple cage of quads, and hold the firm edges with support loops, a "
              "bevel or a crease. Keep poles, triangles and n-gons on flat parts, and keep the modifier as long as "
              "you can.",
         steps=["Mend the pinched cylinder: click Basics Pole Pinch, press Tab and 3, select both caps, then inset "
                "them (I, 0.03, Enter).",
                "Then cut the 16-sided faces into quads with the knife (K), corner to corner, as on the knife page.",
                "Try a soft cushion: a cube flattened in Edit Mode (S, Z, 0.3, Enter), then Ctrl + 2.",
                "Add two loops with Ctrl + R, near the top and the bottom, for a flat seat.",
                "Keep the Statistics overlay on while you work: it shows what each level costs."],
         keys=[("Ctrl + 2", "Subdivision Surface, level 2"), ("Tab", "Edit Mode on and off"),
               ("Ctrl + R", "loop cut"), ("Ctrl + B", "bevel"), ("Shift + E", "edge crease"), ("I", "inset"),
               ("K", "knife"), ("E", "extrude"), ("S", "scale"), ("Ctrl + A", "(over a modifier) apply it")],
         note="Quads are the rule because the modifier splits each quad into four more quads: anything else leaves a "
              "pole behind."),
]
