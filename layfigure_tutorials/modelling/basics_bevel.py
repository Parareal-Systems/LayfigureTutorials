"""Bevels: one small demo piece per idea, in a row, from a sharp cube to a stretched bevel.

Teaches: why edges need bevels (they catch the light); the Bevel tool in Edit Mode (Ctrl + B: width, segments,
shape) and the vertex bevel (Ctrl + Shift + B); the Bevel modifier (Amount, Segments); Limit Method Angle, Weight
(Edge Bevel Weight) and Vertex Group; Superellipse and Custom profiles with their presets; Clamp Overlap; Harden
Normals with smooth shading; a bevel under a Subdivision Surface; the unapplied-scale trap.
"""
import math

import bmesh
import bpy

from . import kit

KEY = "basics_bevel"
TITLE = "Bevels"
COLL = "Modelling Basics"

ROW = 0.0               # this tutorial's row (y); Three ways to model and Subdivision surfaces have rows of their own
SIZE = 0.3              # every demo cube, metres
R, DEPTH = 0.15, 0.3    # the demo cylinders
SLAB = 0.045            # the thin slab for Clamp Overlap
X = {
    "Basics Sharp Cube": -3.6, "Basics Edge Bevel": -3.1, "Basics Vertex Bevel": -2.6,
    "Basics Bevel Modifier": -2.1, "Basics Angle Limit": -1.6, "Basics Weight Limit": -1.1,
    "Basics Group Limit": -0.6, "Basics Superellipse": -0.1, "Basics Custom Profile": 0.4,
    "Basics Clamp Overlap": 0.9, "Basics Harden Normals": 1.4, "Basics Bevel Subdivided": 1.9,
    "Basics Stretched Bevel": 2.6, "Basics Applied Scale": 3.4,
}
OBJECTS = list(X)

# The points of the Custom profile preset Cornice Molding, as Blender makes them (x, y, handle type). Choosing a
# preset in the panel rebuilds the points; setting `preset` from Python does not, so they are written here.
CORNICE = [(1.0, 0.0, "VECTOR"), (1.0, 0.125, "VECTOR"), (0.92, 0.16, "AUTO"), (0.875, 0.25, "VECTOR"),
           (0.8, 0.25, "VECTOR"), (0.733, 0.433, "AUTO"), (0.582, 0.522, "AUTO"), (0.4, 0.6, "AUTO"),
           (0.289, 0.727, "AUTO"), (0.25, 0.925, "VECTOR"), (0.175, 0.925, "VECTOR"), (0.175, 1.0, "VECTOR"),
           (0.0, 1.0, "VECTOR")]


# -- the pieces ---------------------------------------------------------------------------------------------------
def _cube_bm(dims=(SIZE, SIZE, SIZE)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = (v.co.x * dims[0], v.co.y * dims[1], v.co.z * dims[2])
    return bm


def _cube(name, bm=None, z=SIZE / 2, smooth=False):
    """A demo cube of ours at its spot in the row, standing on the ground."""
    return kit.mesh_object(name, bm or _cube_bm(), kit.collection(COLL), location=(X[name], ROW, z), smooth=smooth)


def _cylinder(name):
    """A 32-sided cylinder, 30 cm across and tall, shaded smooth."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=R, radius2=R, depth=DEPTH)
    return kit.mesh_object(name, bm, kit.collection(COLL), location=(X[name], ROW, DEPTH / 2), smooth=True)


def _bevel(o, **props):
    return kit.mod(o, "BEVEL", **props)


def _sharp():
    return _cube("Basics Sharp Cube")


def _edge_bevel():
    bm = _cube_bm()
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.02, offset_type="OFFSET", segments=3, profile=0.5,
                    affect="EDGES")
    return _cube("Basics Edge Bevel", bm)


def _vertex_bevel():
    bm = _cube_bm()
    bmesh.ops.bevel(bm, geom=list(bm.verts), offset=0.06, offset_type="OFFSET", segments=1, profile=0.5,
                    affect="VERTICES")
    return _cube("Basics Vertex Bevel", bm)


def _modifier():
    o = _cube("Basics Bevel Modifier")
    _bevel(o, width=0.03, segments=3)
    return o


def _angle():
    o = _cylinder("Basics Angle Limit")
    _bevel(o, width=0.02, segments=3, limit_method="ANGLE", angle_limit=math.radians(30))
    return o


def _weight():
    bm = _cube_bm()
    w = bm.edges.layers.float.new("bevel_weight_edge")
    for e in bm.edges:
        if abs(e.verts[0].co.z - e.verts[1].co.z) > 1e-6:        # the four upright edges
            e[w] = 1.0
    o = _cube("Basics Weight Limit", bm)
    _bevel(o, width=0.06, segments=4, limit_method="WEIGHT")
    return o


def _group():
    o = _cube("Basics Group Limit")
    g = o.vertex_groups.new(name="Bevel Top")
    g.add([v.index for v in o.data.vertices if v.co.z > 0], 1.0, "REPLACE")
    _bevel(o, width=0.04, segments=3, limit_method="VGROUP", vertex_group="Bevel Top")
    return o


def _superellipse():
    o = _cylinder("Basics Superellipse")
    _bevel(o, width=0.06, segments=8, profile_type="SUPERELLIPSE", profile=0.2)
    return o


def _set_profile(profile, points):
    pts = profile.points
    while len(pts) > 2:
        pts.remove(pts[1])
    for x, y, _h in points[1:-1]:
        pts.add(x, y)
    for p, (x, y, h) in zip(pts, points):
        p.location = (x, y)
        p.handle_type_1 = p.handle_type_2 = h
    profile.update()


def _custom():
    o = _cylinder("Basics Custom Profile")
    m = _bevel(o, width=0.06, segments=16, profile_type="CUSTOM")
    m.custom_profile.preset = "CORNICE"
    _set_profile(m.custom_profile, CORNICE)
    return o


def _clamp():
    o = _cube("Basics Clamp Overlap", _cube_bm((SIZE, SIZE, SLAB)), z=SLAB / 2)
    _bevel(o, width=0.05, segments=4, use_clamp_overlap=True)
    return o


def _harden():
    o = _cube("Basics Harden Normals", smooth=True)
    _bevel(o, width=0.03, segments=3, harden_normals=True)
    return o


def _subdivided():
    o = _cube("Basics Bevel Subdivided", smooth=True)
    _bevel(o, width=0.03, segments=2)
    kit.mod(o, "SUBSURF", levels=2, render_levels=2)
    return o


def _stretched():
    o = _cube("Basics Stretched Bevel")
    o.scale = (2.0, 1.0, 1.0)                                   # S, X, 2 in Object Mode, not applied
    _bevel(o, width=0.03, segments=3)
    return o


def _applied():
    o = _cube("Basics Applied Scale", _cube_bm((2 * SIZE, SIZE, SIZE)))     # the same bar, Ctrl + A > Scale
    _bevel(o, width=0.03, segments=3)
    return o


# page number: the pieces that page makes
STAGES = {
    2: [("Basics Sharp Cube", _sharp), ("Basics Edge Bevel", _edge_bevel)],
    3: [("Basics Vertex Bevel", _vertex_bevel)],
    4: [("Basics Bevel Modifier", _modifier)],
    5: [("Basics Angle Limit", _angle)],
    6: [("Basics Weight Limit", _weight), ("Basics Group Limit", _group)],
    7: [("Basics Superellipse", _superellipse), ("Basics Custom Profile", _custom)],
    8: [("Basics Clamp Overlap", _clamp)],
    9: [("Basics Harden Normals", _harden)],
    10: [("Basics Bevel Subdivided", _subdivided)],
    11: [("Basics Stretched Bevel", _stretched), ("Basics Applied Scale", _applied)],
}


def page(stage):
    """Do It for Me: the pieces of earlier pages if they are missing, this page's pieces made again."""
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


# -- the check ----------------------------------------------------------------------------------------------------
def _evaluated(o):
    """World-space vertex positions and the face count of the evaluated object."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    out = [ev.matrix_world @ v.co for v in me.vertices], len(me.polygons)
    ev.to_mesh_clear()
    return out


def _extent(o):
    pts, _n = _evaluated(o)
    return [max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3)], min(p.z for p in pts)


def check():
    obj = bpy.data.objects
    for name in OBJECTS:
        o = obj[name]
        assert COLL in [c.name for c in o.users_collection], name
        size, bottom = _extent(o)
        assert abs(bottom) < 1e-3 and abs(o.location.y - ROW) < 1e-6, (name, bottom)    # in the row, on the ground
    # by hand: sharp, edge bevel, vertex bevel (no modifiers, real geometry)
    assert len(obj["Basics Sharp Cube"].data.vertices) == 8
    eb, vb = obj["Basics Edge Bevel"], obj["Basics Vertex Bevel"]
    assert not eb.modifiers and not vb.modifiers
    assert len(eb.data.vertices) > 50 and len(vb.data.vertices) == 24, (len(eb.data.vertices), len(vb.data.vertices))
    # the modifier keeps the mesh a plain cube
    m = obj["Basics Bevel Modifier"]
    assert len(m.data.vertices) == 8 and [x.type for x in m.modifiers] == ["BEVEL"]
    assert abs(m.modifiers[0].width - 0.03) < 1e-6 and m.modifiers[0].segments == 3
    # Angle bevels only the cylinder's rims: far fewer faces than bevelling every edge
    a = obj["Basics Angle Limit"]
    b = a.modifiers["Bevel"]
    assert b.limit_method == "ANGLE"
    _p, angle_faces = _evaluated(a)
    b.limit_method = "NONE"
    _p, all_faces = _evaluated(a)
    b.limit_method = "ANGLE"
    assert all_faces > 2 * angle_faces, (angle_faces, all_faces)
    # Weight: the four upright edges, weight 1; Vertex Group: the four top corners
    w = obj["Basics Weight Limit"]
    assert w.modifiers["Bevel"].limit_method == "WEIGHT"
    att = w.data.attributes["bevel_weight_edge"]
    marked = [e for e, d in zip(w.data.edges, att.data) if d.value > 0.99]
    assert len(marked) == 4 and all(abs(w.data.vertices[e.vertices[0]].co.z - w.data.vertices[e.vertices[1]].co.z)
                                    > 0.1 for e in marked)
    g = obj["Basics Group Limit"]
    gm = g.modifiers["Bevel"]
    assert gm.limit_method == "VGROUP" and gm.vertex_group == "Bevel Top"
    grp = g.vertex_groups["Bevel Top"].index
    top = [v for v in g.data.vertices if any(x.group == grp for x in v.groups)]
    assert len(top) == 4 and all(v.co.z > 0 for v in top)
    # profiles
    se = obj["Basics Superellipse"].modifiers["Bevel"]
    assert se.profile_type == "SUPERELLIPSE" and abs(se.profile - 0.2) < 1e-6
    cp = obj["Basics Custom Profile"].modifiers["Bevel"]
    assert cp.profile_type == "CUSTOM" and cp.custom_profile.preset == "CORNICE" and len(cp.custom_profile.points) == 13
    # Clamp Overlap: an Amount wider than half the slab, yet nothing pokes out
    c = obj["Basics Clamp Overlap"]
    cm = c.modifiers["Bevel"]
    assert cm.use_clamp_overlap and cm.width > SLAB / 2
    size, _b = _extent(c)
    assert abs(size[2] - SLAB) < 1e-4 and abs(size[0] - SIZE) < 1e-4, size
    # Harden Normals on a smooth-shaded object
    h = obj["Basics Harden Normals"]
    assert h.modifiers["Bevel"].harden_normals and all(p.use_smooth for p in h.data.polygons)
    # bevel first, then subdivide
    s = obj["Basics Bevel Subdivided"]
    assert [x.type for x in s.modifiers] == ["BEVEL", "SUBSURF"], [x.type for x in s.modifiers]
    size, _b = _extent(s)
    assert min(size) > SIZE - 0.01, size                 # the bevel holds the edges: no melting
    # the stretched bevel keeps its scale; the applied one has scale 1 and the same 60 cm length
    st, ap = obj["Basics Stretched Bevel"], obj["Basics Applied Scale"]
    assert tuple(st.scale) == (2.0, 1.0, 1.0) and tuple(ap.scale) == (1.0, 1.0, 1.0)
    for o in (st, ap):
        size, _b = _extent(o)
        assert abs(size[0] - 2 * SIZE) < 1e-4 and abs(size[1] - SIZE) < 1e-4, (o.name, size)


# -- the pages ----------------------------------------------------------------------------------------------------
ADD_CUBE = "Press Shift + A > Mesh > Cube. In the Add Cube panel (bottom left) set Size 0.3 m and "

PAGES = [
    dict(title="What you will make",
         goal="A row of small grey blocks, one per idea about bevels: why they matter, bevels by hand, and the Bevel "
              "modifier with its settings and traps. Grey shows best how the edges catch the light.",
         steps=["Start a new file (Ctrl + N > General), or keep your scene. The 14 blocks stand in a row along Y 0, "
                "from X -3.6 on the left to X 3.4 on the right.",
                "Delete the default cube: click it, press X and pick Delete.",
                "Each block is a 30 cm cube: press Shift + A (the Add menu) > Mesh > Cube.",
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
    dict(title="Why bevels matter: a bevel by hand",
         goal="No real edge is perfectly sharp: even a box's corner is slightly rounded, and that curve catches a "
              "line of light. Make a sharp cube and a bevelled copy, and compare them.",
         steps=[ADD_CUBE + "Location X -3.6, Y 0, Z 0.15. Press F2 (rename) and name it Basics Sharp Cube.",
                "Press Shift + D (duplicate), then X, type 0.5 and press Enter: a copy 50 cm to the right. Name it "
                "Basics Edge Bevel (F2).",
                "Press Tab (Edit Mode on and off), then 2 for edge select and A to select every edge.",
                "Press Ctrl + B (bevel) and move the mouse away from the cube: each edge splits into a band. Roll "
                "the mouse wheel up twice for 3 segments, then click.",
                "In the Bevel panel at the bottom left (click its title to unfold it), set Width 0.02 m, Segments 3 "
                "and Profile Shape 0.5 (a quarter-circle outline).",
                "Press Tab, then Z > Material Preview, and orbit round both. The bevelled cube has a thin bright line "
                "along every edge; the sharp one has none."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Shift + D", "duplicate"),
               ("X", "(while moving) along X only"), ("Enter", "confirm"), ("Tab", "Edit Mode on and off"),
               ("2", "edge select"), ("A", "select all"), ("Ctrl + B", "bevel edges"),
               ("Mouse wheel", "(while bevelling) segments"), ("Click", "confirm"), ("Z", "shading menu"),
               ("Middle mouse drag", "orbit the view")],
         note="This bevel is real geometry: the cube's 8 vertices are now dozens. Changing it later means doing it "
              "again; the Bevel modifier, a few pages on, keeps it adjustable.",
         do=page(2)),
    dict(title="Vertex bevel",
         goal="A vertex bevel cuts off the corners instead of the edges: each corner point becomes a small face, and "
              "the edges between them stay sharp.",
         steps=[ADD_CUBE + "Location X -2.6, Y 0, Z 0.15. Name it Basics Vertex Bevel (F2).",
                "Press Tab, then 1 for vertex select and A to select all eight corners.",
                "Press Ctrl + Shift + B (bevel vertices) and move the mouse: each corner is sliced off. Click to "
                "confirm.",
                "In the Bevel panel at the bottom left, set Width 0.06 m and Segments 1.",
                "Press Tab and compare with Basics Edge Bevel beside it. There the edges are rounded along their "
                "whole length; here only the corners are cut."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("1", "vertex select"),
               ("A", "select all"), ("Ctrl + Shift + B", "bevel vertices"), ("Click", "confirm"),
               ("V", "(while bevelling) vertices or edges")],
         note="Press V while bevelling to switch between vertices and edges: it is the Bevel panel's Affect "
              "setting.",
         do=page(3)),
    dict(title="The Bevel modifier: Amount and Segments",
         goal="The Bevel modifier rounds the edges without changing the mesh. The cube keeps its 8 vertices, and you "
              "can change the bevel or turn it off at any time.",
         steps=[ADD_CUBE + "Location X -2.1, Y 0, Z 0.15. Name it Basics Bevel Modifier (F2).",
                "Properties editor (bottom right) > Modifier tab (the blue wrench) > Add Modifier > Generate > "
                "Bevel. It starts as a wide, flat cut: Amount 0.1 m, Segments 1.",
                "Set Amount 0.03 m and Segments 3: a small, round edge.",
                "Press Tab: the cube still has its own 8 vertices, with the bevel drawn over them. Press Tab again.",
                "In the modifier's header, the monitor icon hides it in the viewport, and the camera icon hides it "
                "in renders."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode: the mesh is unchanged"),
               ("Ctrl + A", "(over a modifier) apply it")],
         note="To turn the bevel into real geometry, hover over the modifier and press Ctrl + A (its drop-down arrow "
              "> Apply). Until then, it stays adjustable.",
         do=page(4)),
    dict(title="Limit Method: Angle",
         goal="Limit Method decides which edges are bevelled. Angle, the default, only bevels real corners, where "
              "faces meet at more than the set angle, not the gentle folds of a curve.",
         steps=["Press Shift + A > Mesh > Cylinder. In the Add Cylinder panel: Vertices 32, Radius 0.15 m, Depth "
                "0.3 m, Location X -1.6, Y 0, Z 0.15.",
                "Name it Basics Angle Limit (F2). Open the Object menu (in the header, the bar along the top of the "
                "3D view) > Shade Smooth, so its 32 sides look round.",
                "Add Modifier > Generate > Bevel: Amount 0.02 m, Segments 3.",
                "Set Limit Method to None: every edge is bevelled, the 32 upright ones on the side too. That grooves "
                "the side and adds hundreds of faces for nothing.",
                "Set Limit Method back to Angle, with Angle 30°. Only the top and bottom rims are rounded, where "
                "faces meet at 90°; the side faces meet at about 11°."],
         keys=[("Shift + A", "add menu"), ("F2", "rename")],
         note="Angle suits most hard objects. Lower the Angle to catch shallower corners as well; raise it to leave "
              "them out.",
         do=page(5)),
    dict(title="Limit Method: Weight or Vertex Group",
         goal="To choose the edges yourself, mark them with a bevel weight (Limit Method Weight) or a vertex group, "
              "a named set of points (Limit Method Vertex Group). Round one box's upright corners and another's "
              "top rim.",
         steps=[ADD_CUBE + "Location X -1.1, Y 0, Z 0.15. Name it Basics Weight Limit (F2).",
                "Press Tab, then 2 (edge select). Click one upright edge and Shift + click the other three; orbit "
                "(middle mouse drag) to reach the back one.",
                "Press Ctrl + E (the Edge menu) > Edge Bevel Weight, type 1 and press Enter, then Tab. Add a Bevel "
                "modifier: Amount 0.06 m, Segments 4, Limit Method Weight. Only the four marked edges round.",
                "Make a second cube the same way at Location X -0.6, Y 0, Z 0.15, named Basics Group Limit. Press "
                "Tab, 1 (vertex select), Alt + A (deselect all) and Numpad 1 (front view).",
                "Press Alt + Z (X-ray, to see through), then B (box select) and drag a box round the top row: the "
                "four top corners. Press Alt + Z again.",
                "Object Data tab (the green triangle) > Vertex Groups: click +, double-click the group, name it Bevel "
                "Top and click Assign. Press Tab and add a Bevel modifier: Amount 0.04 m, Segments 3, Limit Method "
                "Vertex Group, group Bevel Top."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("2", "edge select"),
               ("Click", "select"), ("Shift + click", "add to the selection"), ("Middle mouse drag", "orbit the view"),
               ("Ctrl + E", "edge menu: Edge Bevel Weight"), ("Enter", "confirm"), ("1", "vertex select"),
               ("Alt + A", "deselect all"), ("Numpad 1", "front view"), ("Alt + Z", "X-ray on and off"),
               ("B", "box select"), ("Drag", "draw the box"), ("Double-click", "rename the group"),
               ("Shift + E", "edge crease")],
         note="Do not mix up Edge Bevel Weight with Edge Crease (Shift + E): crease is read by the Subdivision "
              "Surface modifier, not by Bevel.",
         do=page(6)),
    dict(title="Profile: Superellipse or Custom",
         goal="The profile is the bevel's outline seen end-on. Superellipse is a curve set by one number, Shape; "
              "Custom is any outline you draw, or a preset such as a moulding.",
         steps=["Press Shift + A > Mesh > Cylinder: Vertices 32, Radius 0.15 m, Depth 0.3 m, Location X -0.1, Y 0, "
                "Z 0.15. Object menu > Shade Smooth; name it Basics Superellipse (F2).",
                "Add a Bevel modifier: Amount 0.06 m, Segments 8.",
                "Open its Profile panel: Superellipse is on. Drag Shape and watch: 0.5 is a quarter circle, lower "
                "hollows it inwards, higher fills it out. Set 0.2.",
                "Add another cylinder the same way at X 0.4, shade it smooth and name it Basics Custom Profile. Add a "
                "Bevel modifier: Amount 0.06 m, Segments 16.",
                "In its Profile panel, click Custom. Click the Preset bar above the graph and pick Cornice Molding: "
                "each rim now has a moulding, like the foot of a column.",
                "The other presets are Default, Support Loops, Crown Molding and Steps. Drag the points in the graph "
                "to make your own outline."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Drag", "change a value or move a point")],
         note="A custom outline is followed as closely as the Segments allow: with too few, a moulding turns into a "
              "plain cut. Segments 16 or more suits the detailed presets.",
         do=page(7)),
    dict(title="Clamp Overlap",
         goal="A bevel wider than half a thin part would run into the bevel from the other side. Clamp Overlap, on by "
              "default, stops each bevel where it would cross another.",
         steps=[ADD_CUBE + "Location X 0.9, Y 0, Z 0.0225. Name it Basics Clamp Overlap (F2).",
                "Press Tab, then S, Z, type 0.15 and press Enter: a slab 4.5 cm thick, lying on the ground. Press "
                "Tab again.",
                "Add a Bevel modifier: Amount 0.05 m, Segments 4. That is more than half the thickness, yet the edge "
                "is a neat, round nose: Clamp Overlap limits the bevel.",
                "Open the modifier's Geometry panel and untick Clamp Overlap: the top and bottom bevels pass through "
                "each other. Tick it again."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("S", "scale"),
               ("Z", "(while scaling) up and down only"), ("Enter", "confirm")],
         note="If a bevel stops growing however high you set Amount, Clamp Overlap is why: the part is too thin, or "
              "its edges too short, for that width. Only turn it off when there is room.",
         do=page(8)),
    dict(title="Harden Normals",
         goal="Smooth shading makes a round bevel look smooth, but it also smudges the big flat faces. Harden Normals "
              "(it sets the way each face points for shading) keeps the flat faces flat and only the bevels smooth.",
         steps=[ADD_CUBE + "Location X 1.4, Y 0, Z 0.15. Name it Basics Harden Normals (F2).",
                "Add a Bevel modifier: Amount 0.03 m, Segments 3.",
                "Object menu > Shade Smooth. The bevels look round, but each big face now darkens towards its edges, "
                "as if it bulged.",
                "Open the modifier's Shading panel and tick Harden Normals: the faces are flat and even again, the "
                "bevels still smooth."],
         keys=[("Shift + A", "add menu"), ("F2", "rename")],
         note="Harden Normals only shows on an object shaded smooth: if nothing changes, check Object menu > Shade "
              "Smooth.",
         do=page(9)),
    dict(title="Bevel, then subdivide",
         goal="A Subdivision Surface modifier (it splits and smooths every face) melts a plain cube into a blob. Put "
              "a Bevel modifier above it, and the bevel's narrow faces hold every edge firm.",
         steps=[ADD_CUBE + "Location X 1.9, Y 0, Z 0.15. Name it Basics Bevel Subdivided (F2).",
                "Object menu > Shade Smooth. Add a Bevel modifier: Amount 0.03 m, Segments 2.",
                "Press Ctrl + 2 (Add Modifier > Generate > Subdivision Surface, level 2): it goes below the Bevel. "
                "The edges are firm and round, the faces flat.",
                "Drag the Subdivision Surface modifier above the Bevel by its grip (the dots at the right of its "
                "header). The cube melts first, and the bevel finds no sharp edge to hold.",
                "Drag it back below the Bevel."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Ctrl + 2", "Subdivision Surface, level 2"),
               ("Drag", "(grip) move a modifier up or down")],
         note="Amount sets how tight the rounding is: a smaller Amount gives crisper edges. Try 0.01 m.",
         do=page(10)),
    dict(title="The unapplied-scale trap",
         goal="Modifiers work in the object's own measurements, before its Scale. Scale an object unevenly in Object "
              "Mode and its bevels stretch; apply the scale and they are even again.",
         steps=[ADD_CUBE + "Location X 2.6, Y 0, Z 0.15. Name it Basics Stretched Bevel (F2).",
                "In Object Mode, press S, X, type 2 and press Enter: a 60 cm bar. Press N: the sidebar's Item tab "
                "shows Scale X 2.",
                "Add a Bevel modifier: Amount 0.03 m, Segments 3. Look at the ends: each bevel reaches 6 cm along the "
                "bar but only 3 cm across it.",
                "Press Shift + D, X, type 0.8 and press Enter: a copy to the right. Name it Basics Applied Scale.",
                "Press Ctrl + A > Scale (Object menu > Apply > Scale): Scale reads 1, 1, 1 and the mesh itself is "
                "60 cm long. The bevel is even all round."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("S", "scale"), ("X", "(while moving) along X only"),
               ("Enter", "confirm"), ("N", "sidebar on and off"), ("Shift + D", "duplicate"),
               ("Ctrl + A", "apply menu: Scale")],
         note="Even scales fool you too: a 2 m cube scaled down to 0.3 m (Scale 0.15) turns a 0.03 m bevel into "
              "4.5 mm. Check the Item tab: Scale should read 1, 1, 1 before you add modifiers.",
         do=page(11)),
    dict(title="What next",
         goal="Ctrl + B and Ctrl + Shift + B bevel edges and corners for good; the Bevel modifier keeps a bevel "
              "adjustable. Pick its edges with Limit Method, shape it with the profile, and apply the scale first.",
         steps=["Try two Bevel modifiers on one piece. Click Basics Weight Limit, press Shift + D, then Y, type 0.6 "
                "and press Enter: the copy moves out of the row.",
                "Add a second Bevel modifier below the first: Amount 0.005 m, Segments 2, Limit Method Angle.",
                "Now the big corners are round, and every other edge has a fine bevel that catches the light: a box "
                "that looks manufactured.",
                "Delete the copy when you are done: press X > Delete."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"),
               ("Ctrl + B", "bevel edges"), ("Ctrl + Shift + B", "bevel vertices"),
               ("Ctrl + E", "edge menu: Edge Bevel Weight"), ("Ctrl + 2", "Subdivision Surface, level 2"),
               ("Ctrl + A", "apply menu: Scale"), ("Shift + D", "duplicate"), ("X", "delete menu")],
         note="Small bevels are the cheapest realism there is: most hard objects look right with an Amount of a few "
              "millimetres and 2 or 3 segments."),
]
