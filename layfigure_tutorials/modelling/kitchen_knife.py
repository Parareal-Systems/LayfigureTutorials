"""A kitchen knife: traced point by point over a side-view blueprint, cut into quads, given a thin blade with a
sharp edge, a separate handle and three rivets, then laid on the worktop.

Teaches: a reference image (Add > Image > Reference) drawn as a blueprint; a single vertex made from a plane
(Merge > At Center); extruding vertex by vertex (Ctrl + right-click) and filling the loop with F; Connect Vertex
Path (J) to cut an n-gon into quads; a loop cut slid to a line; extruding a flat face into a slab; scaling an edge
to zero thickness and Merge by Distance; Separate (P); Bevel and Subdivision on both parts; linked duplicates
(Alt + D) for the rivets; parenting; exact rotations in the sidebar.
"""
import math

import bmesh
import bpy
from mathutils import Vector

from . import kit, layout

KEY = "kitchen_knife"
TITLE = "A kitchen knife"
OBJECTS = ["Kitchen Knife", "Knife Handle", "Knife Rivet 1", "Knife Rivet 2", "Knife Rivet 3", "Knife Reference"]
COLL = "Kitchen"
SPOT = "Kitchen Knife"

# the side view, in metres: x along the knife from the heel of the edge (the origin), z up from the edge
HANDLE = [(-0.126, 0.0425, 0.017), (-0.099, 0.0445, 0.0125), (-0.064, 0.045, 0.0115), (-0.029, 0.0455, 0.013),
          (-0.004, 0.046, 0.015)]                         # (x, top, bottom), butt to front
BLADE = [(0.0, 0.046, 0.0), (0.041, 0.046, 0.0), (0.086, 0.0445, 0.0012), (0.126, 0.039, 0.0042),
         (0.156, 0.0315, 0.008), (0.178, 0.0235, 0.0118)]  # (x, spine, edge), heel to near the tip
TIP = (0.194, 0.0145)
GRIND = 0.35          # the loop cut along the knife: this far up from the edge to the spine
BLADE_T = 0.002       # the blade's thickness
HANDLE_T = 0.018      # the handle's (S, Y, 9)
TANG, TANG_SCALE = 0.012, 0.8                             # how far the blade's end goes into the handle
RIVET_X = (-0.099, -0.064, -0.029)
RIVET_Z = 0.0285
RIVET_R, RIVET_D = 0.0035, HANDLE_T + 0.0012
# the blueprint: a sheet 0.4 m wide; the sheet's centre is CX along the knife from the heel and CZ up from the edge
# (whole centimetres, so the heel sits on a grid line)
SHEET_W, SHEET_H = 0.40, 0.10
CX, CZ = 0.03, 0.02
LIE = (math.radians(90), math.radians(2.5), math.radians(layout.KITCHEN[SPOT][3]))   # lying on its side


# -- the reference --------------------------------------------------------------------------------------------
def _outline():
    """The closed outline: along the bottom from the butt to the tip, back along the top."""
    bottom = [(x, b) for x, _t, b in HANDLE] + [(x, b) for x, _t, b in BLADE] + [TIP]
    top = [(x, t) for x, t, _b in reversed(BLADE)] + [(x, t) for x, t, _b in reversed(HANDLE)]
    return bottom + top


def _blueprint():
    """The side view as an image: the outline filled, a dot on each point to place, the pairs to join (J)
    as faint upright lines, the grind line dashed, the rivets."""
    c = kit.Canvas(SHEET_W, SHEET_H, px_per_m=2500)
    c.grid(0.01, colour=(0.87, 0.90, 0.94), width=0.0005)
    c.grid(0.05, colour=(0.72, 0.79, 0.88), width=0.0007)
    s = lambda x, z: (x - CX, z - CZ)                                   # noqa: E731
    c.fill([s(x, z) for x, z in [(x, b) for x, _t, b in BLADE] + [TIP] + [(x, t) for x, t, _b in reversed(BLADE)]
            + [(HANDLE[-1][0], HANDLE[-1][1]), (HANDLE[-1][0], HANDLE[-1][2])]], colour=(0.80, 0.84, 0.90))
    c.fill([s(x, b) for x, _t, b in HANDLE] + [s(x, t) for x, t, _b in reversed(HANDLE)], colour=(0.86, 0.76, 0.64))
    for x, t, b in HANDLE[1:] + BLADE:
        c.line([s(x, t), s(x, b)], width=0.0006, colour=(0.55, 0.65, 0.80))
    grind = [(x, b + GRIND * (t - b)) for x, t, b in HANDLE + BLADE]
    for (x0, z0), (x1, z1) in zip(grind, grind[1:]):
        for k in range(4):                                               # dashed
            a, b = k / 4, (k + 0.5) / 4
            c.line([s(x0 + (x1 - x0) * a, z0 + (z1 - z0) * a), s(x0 + (x1 - x0) * b, z0 + (z1 - z0) * b)],
                   width=0.0006, colour=(0.85, 0.35, 0.25))
    c.line([s(*p) for p in _outline()], width=0.0006, closed=True)
    for x in RIVET_X:
        c.circle(s(x, RIVET_Z), RIVET_R, width=0.0004, colour=(0.35, 0.35, 0.40))
    for p in _outline():
        c.circle(s(*p), 0.0009, width=0.0002, colour=(0.10, 0.25, 0.60), fill=(0.10, 0.25, 0.60))
    # a scale bar under it: 10 cm, in 1 cm steps
    y = -SHEET_H / 2 + 0.008
    c.line([(-0.05, y), (0.05, y)], width=0.0006, colour=(0.2, 0.2, 0.2))
    for k in range(11):
        c.line([(-0.05 + k * 0.01, y), (-0.05 + k * 0.01, y + (0.004 if k % 5 == 0 else 0.002))], width=0.0004,
               colour=(0.2, 0.2, 0.2))
    return c.image("Kitchen Knife Blueprint")


def _origin():
    x, y, z, _turn = layout.KITCHEN[SPOT]
    return Vector((x, y, z))


def _reference():
    o = _origin()
    return kit.reference("Knife Reference", _blueprint(), SHEET_W, location=(o.x + CX, o.y + 0.03, o.z + CZ),
                         opacity=0.75)


def _need_reference():
    import bpy
    ref = bpy.data.objects.get("Knife Reference")
    return ref if ref is not None else _reference()


def save_reference():
    kit.save_image(_blueprint(), "Kitchen Knife Blueprint.png")


# -- the knife --------------------------------------------------------------------------------------------------
def _columns():
    """(x, bottom, middle, top) of each upright pair of points, butt to near the tip (the middle: the loop cut)."""
    return [(x, b, b + GRIND * (t - b), t) for x, t, b in HANDLE + BLADE]


def _flat(stage):
    """The traced outline in the XZ plane: 3 one face (an n-gon), 4 cut into quads (J) with the loop cut."""
    bm = bmesh.new()
    if stage < 4:
        bm.faces.new([bm.verts.new((x, 0, z)) for x, z in _outline()])
        return bm
    rows = [[bm.verts.new((x, 0, z)) for z in (b, m, t)] for x, b, m, t in _columns()]
    for c0, c1 in zip(rows, rows[1:]):
        for r in range(2):
            bm.faces.new((c0[r], c1[r], c1[r + 1], c0[r + 1]))
    tip = bm.verts.new((TIP[0], 0, TIP[1]))
    last = rows[-1]
    bm.faces.new((last[0], tip, last[1]))
    bm.faces.new((last[1], tip, last[2]))
    return bm


def _slab():
    """Page 5: the quads extruded 2 mm along Y (a closed slab), the cutting edge's points scaled to zero thickness
    and merged."""
    bm = _flat(4)
    ext = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    bmesh.ops.translate(bm, verts=[v for v in ext["geom"] if isinstance(v, bmesh.types.BMVert)],
                        vec=(0, BLADE_T, 0))
    points = [(x, b) for x, _t, b in BLADE] + [TIP]
    edge = [v for v in bm.verts if any(abs(v.co.x - x) < 1e-6 and abs(v.co.z - z) < 1e-6 for x, z in points)]
    for v in edge:
        v.co.y = BLADE_T / 2
    bmesh.ops.remove_doubles(bm, verts=edge, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


SPLIT = HANDLE[-1][0]      # the handle's front: P separates everything behind it


def _part(handle):
    """Page 6: the slab split at the handle's front. The blade's open end goes 12 mm into the handle and shrinks
    (a tang), and is filled; the handle's is filled and the handle made 18 mm thick."""
    bm = _slab()
    gone = [f for f in bm.faces if (f.calc_center_median().x < SPLIT) != handle]
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    rim = [e for e in bm.edges if e.is_boundary]
    verts = list({v for e in rim for v in e.verts})
    if not handle:
        bmesh.ops.translate(bm, verts=verts, vec=(-TANG, 0, 0))
        c = sum((v.co for v in verts), Vector()) / len(verts)
        for v in verts:
            v.co = c + (v.co - c) * TANG_SCALE
    bmesh.ops.holes_fill(bm, edges=rim, sides=0)
    if handle:
        for v in bm.verts:
            v.co.y = BLADE_T / 2 + (v.co.y - BLADE_T / 2) * (HANDLE_T / BLADE_T)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def _rivet_mesh():
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=RIVET_R, radius2=RIVET_R, depth=RIVET_D)
    me = bpy.data.meshes.new("Knife Rivet")
    bm.to_mesh(me)
    bm.free()
    return me


def _rivets(handle):
    """Three rivets through the handle: one cylinder and two linked duplicates (Alt + D), sharing one mesh."""
    out = []
    for i, x in enumerate(RIVET_X):
        def build(i=i, x=x):
            first = out[0].data if out else _rivet_mesh()
            o = kit.new_object(f"Knife Rivet {i + 1}", first, kit.collection(COLL), location=(x, BLADE_T / 2, RIVET_Z),
                               rotation=(math.radians(90), 0, 0), parent=handle)
            if not out:
                kit.shade(o, True)
                kit.paint(o, "Chrome")
            kit.mod(o, "BEVEL", width=0.001, segments=2, limit_method="ANGLE", harden_normals=True)
            return o
        out.append(kit.put(f"Knife Rivet {i + 1}", build))
    return out


def _knife(stage):
    """The knife at the end of page `stage`: 3 the outline face, 4 quads, 5 the slab with its edge, 6 blade and
    handle apart, 7 Bevel and Subdivision on both, 8 with rivets, 9 lying on the worktop."""
    def build():
        mesh = _flat(stage) if stage < 5 else (_slab() if stage < 6 else _part(False))
        o = kit.mesh_object("Kitchen Knife", mesh, kit.collection(COLL), location=_origin(),
                            smooth=stage >= 7)
        if stage >= 5:
            kit.paint(o, "Steel")
        if stage >= 7:
            kit.mod(o, "BEVEL", width=0.0004, segments=2, limit_method="ANGLE")
            kit.mod(o, "SUBSURF", levels=2, render_levels=2)
        if stage >= 6:
            h = _handle(stage, o)
            if stage >= 8:
                _rivets(h)
        if stage >= 9:
            o.rotation_euler = LIE
        return o
    return kit.put("Kitchen Knife", build)


def _handle(stage, blade):
    def build():
        o = kit.mesh_object("Knife Handle", _part(True), kit.collection(COLL), parent=blade,
                            smooth=stage >= 7)
        kit.paint(o, "Dark Wood")
        if stage >= 7:
            kit.mod(o, "BEVEL", width=0.003, segments=3, limit_method="ANGLE")
            kit.mod(o, "SUBSURF", levels=2, render_levels=2)
        return o
    return kit.put("Knife Handle", build)


def _settle(o):
    """Lower the laid-down knife until its lowest point touches the worktop."""
    bpy.context.view_layer.update()
    lo, _hi = kit.bounds([o] + [c for c in o.children_recursive if c.type == "MESH"])
    o.location.z += layout.WORKTOP_HEIGHT - lo.z


def page(stage):
    def do():
        if stage == 2:
            kit.show(_reference())
            kit.say("The blueprint stands behind the knife's spot on the worktop: Numpad 1 looks at it face on.")
            return
        if stage <= 4:
            _need_reference()
        if stage == 8:
            blade = kit.need("Kitchen Knife", lambda: _knife(7))
            handle = kit.need("Knife Handle", lambda: _handle(7, blade))
            kit.show(*_rivets(handle))
            return
        o = _knife(stage)
        if stage >= 9:
            _settle(o)
            ref = bpy.data.objects.get("Knife Reference")
            if kit.mine(ref):
                kit.hide(ref)
        kit.show(o)
    return do


def final():
    blade = kit.need("Kitchen Knife", lambda: _laid(_knife(9)))
    handle = kit.need("Knife Handle", lambda: _handle(7, blade))
    rivets = [bpy.data.objects.get(f"Knife Rivet {i + 1}") for i in range(3)]
    if not all(rivets):
        rivets = _rivets(handle)
    ref = kit.need("Knife Reference", _reference)
    if kit.mine(ref):
        kit.hide(ref)
    return [blade, handle] + rivets + [ref]


def _laid(o):
    _settle(o)
    return o


def check():
    blade, handle = bpy.data.objects["Kitchen Knife"], bpy.data.objects["Knife Handle"]
    rivets = [bpy.data.objects[f"Knife Rivet {i + 1}"] for i in range(3)]
    stack = lambda o: [m.type for m in o.modifiers]                       # noqa: E731
    assert stack(blade) == ["BEVEL", "SUBSURF"] and stack(handle) == ["BEVEL", "SUBSURF"], (stack(blade),
                                                                                           stack(handle))
    assert handle.parent == blade and all(r.parent == handle for r in rivets)
    assert rivets[0].data == rivets[1].data == rivets[2].data, "the rivets are linked duplicates"
    assert blade.data.materials[0].name == "Steel" and handle.data.materials[0].name == "Dark Wood"
    # the blade: 2 mm thick, its cutting edge one row of points (merged), no doubled points anywhere
    ys = [v.co.y for v in blade.data.vertices]
    assert abs(max(ys) - min(ys) - BLADE_T) < 1e-6
    edge = [v for v in blade.data.vertices if v.co.x > -1e-6 and abs(v.co.y - BLADE_T / 2) < 1e-6]
    assert len(edge) == len(BLADE) + 1, len(edge)
    for o in (blade, handle):                      # both closed (their open ends filled), nothing doubled
        bm = bmesh.new()
        bm.from_mesh(o.data)
        assert all(e.is_manifold for e in bm.edges), f"{o.name} has holes or loose edges"
        assert len(bmesh.ops.find_doubles(bm, verts=bm.verts[:], dist=1e-5)["targetmap"]) == 0, o.name
        bm.free()
    # real size: 32 cm long, the handle 18 mm thick; lying on its side on the worktop at its spot
    keep = blade.rotation_euler.copy()
    blade.rotation_euler = (0, 0, 0)
    bpy.context.view_layer.update()
    lo, hi = kit.bounds([blade, handle])
    hlo, hhi = kit.bounds([handle])
    blo, bhi = kit.bounds([blade])
    rivet_box = [kit.bounds([r]) for r in rivets]
    blade.rotation_euler = keep
    bpy.context.view_layer.update()
    assert abs((hi.x - lo.x) - 0.32) < 0.006, hi - lo
    assert abs((hhi.y - hlo.y) - HANDLE_T) < 0.002, hhi.y - hlo.y
    assert bhi.y - blo.y < 0.0025 and blo.x < hhi.x - 0.01, "the blade reaches into the handle"
    for rlo, rhi in rivet_box:                     # through the handle, the heads just proud of both sides
        assert hlo.y - 0.001 < rlo.y < hlo.y and hhi.y < rhi.y < hhi.y + 0.001, (rlo.y, rhi.y, hlo.y, hhi.y)
        assert hlo.x < rlo.x and rhi.x < hhi.x and hlo.z < rlo.z and rhi.z < hhi.z
    wlo, _whi = kit.bounds([blade, handle] + rivets)
    assert abs(wlo.z - layout.WORKTOP_HEIGHT) < 1e-3, wlo.z
    assert abs(math.degrees(keep.z) - layout.KITCHEN[SPOT][3]) < 1e-3


PAGES = [
    dict(title="What you will make",
         goal="A chef's knife, 32 cm long, traced from a side-view blueprint: a steel blade 2 mm thick with a sharp "
              "edge, a wooden handle and three rivets. Tracing over a reference image is how most real objects "
              "are modelled.",
         steps=["Press Ctrl + N > General for a new file (File > New > General). Or keep your kitchen: the knife "
                "ends up on the worktop, right of the rolling pin.",
                "Delete the default cube if it is there: click it, press X (delete) and pick Delete.",
                "Look around: middle mouse drag orbits the view, Shift + middle mouse drag pans it, and the mouse "
                "wheel zooms.",
                "Press Numpad 1 (front view). You model the knife standing on its edge, seen from the front, and "
                "lay it down at the end."],
         keys=[("Ctrl + N", "new file menu"), ("Click", "select"), ("X", "delete"),
               ("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom"), ("Numpad 1", "front view"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="A side-view reference",
         goal="Stand a real-size blueprint of the knife's side where you will model it. Its dots are the points to "
              "place, its faint upright lines the pairs to join, and its dashed line where the blade starts to "
              "narrow.",
         steps=["Click Save the Reference Image below. It saves the blueprint as a PNG in the tutorials' folder and "
                "copies its path.",
                "Hover over the 3D view and press Numpad 1 (front view). Press Shift + A (add menu) > Image > "
                "Reference.",
                "In the file browser, click the path field at the top and press Ctrl + V (paste), then Enter. Click "
                "the blue button at the bottom right.",
                "Press N (sidebar), Item tab: set Location X 1.33, Y 1.58, Z 0.92 and Rotation X 90, Y 0, Z 0.",
                "In the Properties editor (bottom right), Object Data tab (the last one) > Empty: set Size 0.4 m. "
                "The sheet is now 40 cm wide.",
                "Press F2 (rename) and name it Knife Reference. Object tab (the orange square) > Visibility: untick "
                "Selectable, so you cannot click it by mistake."],
         keys=[("Numpad 1", "front view"), ("Shift + A", "add menu"), ("Ctrl + V", "paste"), ("Enter", "confirm"),
               ("N", "sidebar"), ("F2", "rename")],
         note="A reference only helps at the right size. This sheet is drawn to scale, so at 0.4 m wide every "
              "centimetre on it is a real centimetre. Scale a photo until something you know measures right.",
         actions=[("Save the Reference Image", "IMAGE_DATA", save_reference)],
         do=page(2)),
    dict(title="Trace the outline, point by point",
         goal="Place a point on every dot round the outline, each joined to the last, then fill the closed loop "
              "with one face.",
         steps=["Press Shift + A > Mesh > Plane. In the sidebar (N), Item tab, set Location X 1.30, Y 1.55, Z 0.9. "
                "That is the heel, the blade's lowest dot on the left.",
                "Press F2 and name it Kitchen Knife.",
                "Press Tab (Edit Mode on and off), then M (merge) > At Center: the plane's four points become one.",
                "Press Numpad 1 (front view). Hold Ctrl and right-click on the next dot along the bottom: a new point "
                "appears, joined to the last.",
                "Carry on along the edge to the tip, back along the spine, round the handle and along its bottom, "
                "to the dot beside the first.",
                "Click the last point, Shift + click the first and press F: the gap closes. Press A (select all), "
                "then F again: one face fills the outline."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar"), ("F2", "rename"), ("Tab", "Edit Mode on and off"),
               ("M", "merge menu"), ("Numpad 1", "front view"), ("Ctrl + right-click", "add a joined point"),
               ("Click", "select a point"), ("Shift + click", "add to the selection"),
               ("F", "fill: an edge or a face"), ("A", "select all"), ("Ctrl + Z", "undo")],
         note="Missed a dot? Ctrl + Z removes the last point. Stay in the front view while you trace: from any "
              "other angle, new points land off the blueprint.",
         do=page(3)),
    dict(title="From one face to quads",
         goal="The outline is one face with many corners (an n-gon), which smooths badly and stops loop cuts. Cut "
              "it into four-sided faces (quads) by joining points in pairs, then add a loop along its length.",
         steps=["Press Tab (Edit Mode), then 1 (vertex select: work on points).",
                "Click a point on the spine and Shift + click the one straight below it: a faint line on the "
                "blueprint joins them. Press J (connect): the face is cut in two.",
                "Do the same for every pair the blueprint joins, on the blade and the handle: ten in all. The bit "
                "at the tip stays a triangle.",
                "Hover over one of the new upright edges and press Ctrl + R (loop cut). A yellow line runs along "
                "the knife: click.",
                "Slide the new loop down to the dashed line on the blueprint and click again. Press Tab."],
         keys=[("Tab", "Edit Mode on and off"), ("1", "vertex select"), ("Click", "select a point"),
               ("Shift + click", "add to the selection"), ("J", "connect two points"),
               ("Ctrl + R", "loop cut and slide")],
         note="Even quads make later steps easy: loop cuts run all the way along, and smoothing gives no ripples.",
         do=page(4)),
    dict(title="Thickness, and a sharp edge",
         goal="Extrude the flat knife into a slab 2 mm thick, then squeeze its cutting edge to nothing so it tapers "
              "to a sharp line.",
         steps=["Properties editor > Material tab (the red sphere at the bottom of the tab column): click New. Name "
                "it Steel and set Metallic 1, Roughness 0.25 and a light grey Base Color.",
                "Press Tab, A, then E (extrude), Y, type 0.002 and press Enter: a slab 2 mm thick.",
                "Press 1. Click the heel's lowest point and Ctrl + click the tip: every point along the edge "
                "between them is selected.",
                "Press Ctrl + Numpad 1 (back view). Shift + click the heel point there, then Ctrl + click the tip.",
                "Press S (scale), Y, 0, Enter: the front and back points meet in the middle.",
                "Press M > By Distance: each pair in the same place merges into one point. Press Tab."],
         keys=[("Tab", "Edit Mode on and off"), ("A", "select all"), ("E", "extrude"),
               ("Y", "(while moving) only along Y"), ("Enter", "confirm"), ("1", "vertex select"),
               ("Click", "select a point"), ("Ctrl + click", "select the path to here"),
               ("Ctrl + Numpad 1", "back view"), ("Shift + click", "add to the selection"), ("S", "scale"),
               ("M", "merge menu: By Distance")],
         note="Doubled points (two in the same place) give dark seams and bad shading. M > By Distance merges "
              "them; the panel at the bottom left says how many it removed.",
         do=page(5)),
    dict(title="Separate the handle",
         goal="The handle is wood and thicker than the blade. Make it its own object with P, give it its own "
              "thickness, and tuck the blade's end into it.",
         steps=["Press Tab, 3 (face select), Numpad 1 and Alt + Z (X-ray: select through). Drag a box round every "
                "face of the handle, left of the line where the blade starts.",
                "Press P (separate) > Selection, then Alt + Z and Tab. The new object, Kitchen Knife.001, is the "
                "handle: click it, press F2 and name it Knife Handle.",
                "Press Tab, A, then S, Y, 9, Enter: 18 mm thick. Press 2 (edge select), Alt + click the open edge "
                "at its front (a whole loop) and press F to close it. Press Tab.",
                "Material tab: click the X beside Steel, then New, and name it Dark Wood (a deep brown).",
                "Click the blade, Tab, Alt + click the open edge at its end, then G (move), X, -0.012, Enter and S, "
                "0.8, Enter. The blade's end now reaches inside the handle. Press F to close it, then Tab.",
                "Click the handle, Shift + click the blade, then press Ctrl + P (parent) > Object: the handle now "
                "follows the blade."],
         keys=[("Tab", "Edit Mode on and off"), ("3", "face select"), ("Numpad 1", "front view"),
               ("Alt + Z", "X-ray on and off"), ("Drag", "box select"), ("P", "separate"), ("Click", "select"),
               ("F2", "rename"), ("A", "select all"), ("S", "scale"), ("Y", "only along Y"), ("Enter", "confirm"),
               ("2", "edge select"), ("Alt + click", "select a whole loop"), ("F", "fill the open end"),
               ("G", "move"), ("X", "(while moving) only along X"), ("Shift + click", "add to the selection"),
               ("Ctrl + P", "parent")],
         note="Two faces in the same place flicker. That is why the blade's end goes inside the handle, like a real "
              "blade's tang, instead of ending on its front face.",
         do=page(6)),
    dict(title="Bevel, then Subdivision",
         goal="Round off both parts with two modifiers (changes stacked on an object, which you can switch off). "
              "Bevel adds narrow bands along sharp edges, so they stay crisp when Subdivision Surface smooths the "
              "rest.",
         steps=["Click the handle. Properties editor > Modifier tab (the blue wrench) > Add Modifier > Generate > "
                "Bevel: Amount 0.003 m, Segments 3.",
                "Press Ctrl + 2 (adds Subdivision Surface, level 2). Then Object > Shade Smooth: a rounded grip.",
                "Click the blade. Add Modifier > Generate > Bevel: Amount 0.0004 m, Segments 2. Press Ctrl + 2, then "
                "Object > Shade Smooth.",
                "The spine stays square but not sharp, and the outline curves. Click the Bevel's monitor icon (in "
                "its header) to switch it off: the spine goes soft and round. Switch it back on."],
         keys=[("Click", "select"), ("Ctrl + 2", "add Subdivision Surface, level 2")],
         note="A small Bevel before Subdivision keeps every hard edge crisp at once. Loop cuts close to an edge do "
              "the same by hand, for just the edges you choose.",
         do=page(7)),
    dict(title="Rivets",
         goal="Three steel rivets go through the handle. Make one, then two linked duplicates: they share one mesh, "
              "so changing one changes all three.",
         steps=["Press Shift + A > Mesh > Cylinder. Open the Add Cylinder panel at the bottom left (F9 shows it "
                "too): Vertices 16, Radius 0.0035 m, Depth 0.0192 m.",
                "In the same panel set Location X 1.201, Y 1.551, Z 0.9285 and Rotation X 90: the rivet sits on "
                "the blueprint's first circle.",
                "Press F2 and name it Knife Rivet 1. Material tab: New, named Chrome (Metallic 1, Roughness 0.06). "
                "Then Object > Shade Smooth.",
                "Add Modifier > Generate > Bevel: Amount 0.001 m, Segments 2. In its Shading panel tick Harden "
                "Normals: the round sides stay smooth and the heads flat.",
                "Press Alt + D (linked duplicate), X, 0.035, Enter: Knife Rivet 2 lands on the next circle. Do it "
                "again for the third.",
                "Click one rivet and Shift + click the other two, then Shift + click the handle last. Press Ctrl + P "
                "> Object."],
         keys=[("Shift + A", "add menu"), ("F9", "adjust the last operation"), ("F2", "rename"),
               ("Alt + D", "linked duplicate"), ("X", "(while moving) only along X"), ("Enter", "confirm"),
               ("Click", "select"), ("Shift + click", "add to the selection"), ("Ctrl + P", "parent"),
               ("Shift + D", "duplicate with its own mesh")],
         note="Alt + D copies share one mesh: edit one in Edit Mode and all three change. Shift + D makes a copy "
              "with a mesh of its own.",
         do=page(8)),
    dict(title="Lay it on the worktop",
         goal="Lay the knife on its side on the worktop, turned to its spot, and put the blueprint away.",
         steps=["Click the blade: its handle and rivets follow it. In the sidebar (N), Item tab, set Rotation X 90, "
                "Y 2.5, Z 75.",
                "It now lies on its side, tipped a little so the handle and the blade's tip both touch the worktop. "
                "Set Location Z to 0.908.",
                "In the Outliner (top right), click the eye beside Knife Reference to hide it.",
                "To try next: a paring knife. Select the blade and handle, press Shift + D (duplicate), then S, 0.6, "
                "Enter.",
                "Press Ctrl + A > Scale (Object menu > Apply > Scale) and lower the copy's spine in Edit Mode."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("Ctrl + right-click", "add a joined point"),
               ("J", "connect two points"), ("Ctrl + R", "loop cut"), ("E", "extrude"), ("M", "merge menu"),
               ("P", "separate"), ("Alt + D", "linked duplicate"), ("Ctrl + P", "parent")],
         note="Typed rotations are exact. They apply X first, then Y, then Z, so X 90 lays the knife on its side "
              "before Z 75 turns it to its spot.",
         do=page(9)),
]
