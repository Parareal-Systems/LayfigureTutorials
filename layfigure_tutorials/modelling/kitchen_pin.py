"""A rolling pin: a Quad Sphere squashed, halved, stretched into a barrel, with handles extruded from its ends.

Teaches: the Quad Sphere (all quads, no poles); scaling along one axis in Edit Mode; half a model with a Mirror
modifier (axis X, Merge, Clipping); stretching by moving half and extruding the open edge loop back; extruding
faces step by step (extrude, flatten, To Sphere, scale) to turn out a handle; Subdivision Surface with support
loops and edge bevels at the joins; modelling at a comfortable size, then scaling by an exact factor and
applying the scale.
"""
import math

import bmesh
from mathutils import Matrix, Vector

from . import kit, layout

KEY = "kitchen_pin"
TITLE = "A rolling pin"
OBJECTS = ["Rolling Pin"]
COLL = "Kitchen"

# modelled 1 / SCALE times real size: the sphere's radius R is the barrel's
R = 0.1
SQUASH = 0.4           # S, X: the sphere's ends become the barrel's gently rounded ends
STRETCH = 0.38         # half the barrel's straight part
NECK, NECK_SCALE = 0.04, 0.75
SHOULDER, SHOULDER_SCALE = 0.015, 1.6
HANDLE = 0.25
END, END_SCALE = 0.03, 0.6
SUPPORT = 0.02         # the support loop this far inside the barrel's end
JOIN_BEVEL = 0.004     # edge bevels round the neck
SCALE = 0.3            # the last page: S, 0.3
SPOT = "Rolling Pin"


def _quadsphere():
    """Shift + A > Mesh > Quad Sphere, Segments 4, Radius R, moved up by R so its origin is at the bottom."""
    bm = bmesh.new()
    bmesh.ops.create_quadsphere(bm, segments=4, radius=R, matrix=Matrix.Translation((0, 0, R)))
    return bm


def _end_faces(bm):
    """The four faces round the very end of the right half (the faces using its outermost vertex)."""
    tip = max(bm.verts, key=lambda v: v.co.x)
    return list(tip.link_faces)


def _extrude(bm, faces, dx):
    """E, X, dx on these faces (the region moves; the faces it leaves behind are deleted)."""
    ext = bmesh.ops.extrude_face_region(bm, geom=faces)
    bmesh.ops.delete(bm, geom=faces, context="FACES")         # (and the edges inside the region)
    verts = [v for v in ext["geom"] if isinstance(v, bmesh.types.BMVert)]
    moved = set(verts)
    region = [f for f in ext["geom"] if isinstance(f, bmesh.types.BMFace) and all(v in moved for v in f.verts)]
    bmesh.ops.translate(bm, verts=verts, vec=(dx, 0, 0))
    return region, verts


def _centre(verts):
    return sum((v.co for v in verts), Vector()) / len(verts)


def _scale(verts, k, flat_x=False):
    """S, k about the selection's median point (S, X, 0 first when flat_x: the faces become flat)."""
    c = _centre(verts)
    for v in verts:
        if flat_x:
            v.co.x = c.x
        v.co = c + (v.co - c) * k


def _to_sphere(verts):
    """Shift + Alt + S, 1: every point the same distance from the middle (a flat ring becomes a circle)."""
    c = _centre(verts)
    radius = sum((v.co - c).length for v in verts) / len(verts)
    for v in verts:
        d = v.co - c
        if d.length > 1e-9:
            v.co = c + d.normalized() * radius


def _pin_mesh(stage):
    """The right half of the pin at the end of page `stage`: 2 a quad sphere, 3 squashed and halved, 4 stretched
    into the barrel, 5 the neck, 6 the handle, 7 support loops and bevels at the joins, 8 at real size."""
    bm = _quadsphere()
    if stage >= 3:
        for v in bm.verts:
            v.co.x *= SQUASH
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x < -1e-6], context="VERTS")
    if stage >= 4:
        bmesh.ops.translate(bm, verts=bm.verts[:], vec=(STRETCH, 0, 0))
        open_edges = [e for e in bm.edges if e.is_boundary]
        ext = bmesh.ops.extrude_edge_only(bm, edges=open_edges)
        bmesh.ops.translate(bm, verts=[v for v in ext["geom"] if isinstance(v, bmesh.types.BMVert)],
                            vec=(-STRETCH, 0, 0))
    joins = []
    if stage >= 5:
        faces = _end_faces(bm)
        joins.append({e for f in faces for e in f.edges if not all(g in faces for g in e.link_faces)})
        faces, verts = _extrude(bm, faces, NECK)
        _scale(verts, 1.0, flat_x=True)
        _to_sphere(verts)
        _scale(verts, NECK_SCALE)
    if stage >= 6:
        faces, verts = _extrude(bm, faces, SHOULDER)
        joins.append({e for f in faces for e in f.edges if len(e.link_faces) == 2
                      and not all(g in faces for g in e.link_faces)})
        _scale(verts, SHOULDER_SCALE)
        faces, verts = _extrude(bm, faces, HANDLE)
        faces, verts = _extrude(bm, faces, END)
        _scale(verts, END_SCALE)
    if stage >= 7:
        # a support loop just inside the barrel's end, and the two rings where the neck meets the barrel and the
        # handle bevelled into narrow bands
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                               plane_co=(STRETCH - SUPPORT, 0, 0), plane_no=(1, 0, 0))
        ring_edges = [e for e in set().union(*joins) if e.is_valid]
        bmesh.ops.bevel(bm, geom=ring_edges + list({v for e in ring_edges for v in e.verts}), offset=JOIN_BEVEL,
                        segments=2, affect="EDGES", profile=0.5, clamp_overlap=True)
    if stage >= 8:
        for v in bm.verts:
            v.co *= SCALE
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def _pin(stage):
    def build():
        o = kit.mesh_object("Rolling Pin", _pin_mesh(stage), kit.collection(COLL), smooth=True)
        layout.place(o, layout.KITCHEN, SPOT)
        if stage < 8:
            o.rotation_euler = (0, 0, 0)        # turned to its spot only at the end, so G X runs along it
        kit.paint(o, "Light Wood")
        if stage >= 3:
            kit.mod(o, "MIRROR", use_axis=(True, False, False), use_mirror_merge=True, use_clip=stage >= 4)
        if stage >= 7:
            kit.mod(o, "SUBSURF", levels=2, render_levels=2)
        return o
    return kit.put("Rolling Pin", build)


def page(stage):
    def do():
        o = _pin(stage)
        if stage == 5:
            # the next page carries on from the four end faces, selected in Edit Mode
            end = max(v.co.x for v in o.data.vertices)
            faces = [p.index for p in o.data.polygons
                     if all(o.data.vertices[i].co.x > end - 1e-6 for i in p.vertices)]
            kit.show(o)
            kit.edit_select(o, faces=faces)
        else:
            kit.show(o)
    return do


def final():
    return [kit.need("Rolling Pin", lambda: _pin(8))]


def check():
    import bpy
    o = bpy.data.objects["Rolling Pin"]
    assert [m.type for m in o.modifiers] == ["MIRROR", "SUBSURF"], [m.type for m in o.modifiers]
    m = o.modifiers["Mirror"]
    assert tuple(m.use_axis) == (True, False, False) and m.use_clip and m.use_mirror_merge
    assert all(len(p.vertices) == 4 for p in o.data.polygons), "the pin should be all quads"
    assert min(v.co.x for v in o.data.vertices) > -1e-6, "only the right half is modelled"
    assert tuple(round(s, 6) for s in o.scale) == (1, 1, 1), "apply the scale"
    # one closed surface once mirrored: no slit down the middle, no holes
    dg = bpy.context.evaluated_depsgraph_get()
    me = o.evaluated_get(dg).to_mesh()
    bm = bmesh.new()
    bm.from_mesh(me)
    assert all(e.is_manifold for e in bm.edges), "the mirrored pin has an open seam or a hole"
    bm.free()
    o.evaluated_get(dg).to_mesh_clear()
    # real size, lying on the worktop, turned to its spot
    o.rotation_euler.z, keep = 0.0, o.rotation_euler.z
    bpy.context.view_layer.update()
    lo, hi = kit.bounds([o])
    o.rotation_euler.z = keep
    size = hi - lo
    assert abs(size.x - 0.45) < 0.006, size
    assert abs(size.y - 0.06) < 0.003 and abs(size.z - 0.06) < 0.003, size
    assert abs(lo.z - layout.WORKTOP_HEIGHT) < 0.0015, lo.z
    assert abs(math.degrees(keep) - layout.KITCHEN[SPOT][3]) < 1e-3


PAGES = [
    dict(title="What you will make",
         goal="A wooden rolling pin, 45 cm long, its barrel 6 cm across, with a handle at each end. You model one "
              "half from a Quad Sphere, and a Mirror makes the other, so the two handles always match.",
         steps=["Press Ctrl + N > General (File > New > General) for a new file, or keep your kitchen. The pin lies "
                "on the worktop in front of the chopping boards, at X 0.95, Y 1.58.",
                "Click the default cube, if there is one, press X (delete) and click Delete.",
                "You model it at a comfortable size, more than three times too big, and shrink it to real size on "
                "the last page.",
                "Look around: middle mouse drag to orbit, Shift + middle mouse drag to pan, mouse wheel to zoom. "
                "Numpad 1 is the front view; Numpad . zooms in on what is selected."],
         keys=[("Ctrl + N", "new file"), ("Click", "select"), ("X", "delete"), ("Middle mouse drag", "orbit the view"),
               ("Shift + middle mouse drag", "pan the view"), ("Mouse wheel", "zoom"), ("Numpad 1", "front view"),
               ("Numpad .", "zoom to the selection"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="A quad sphere",
         goal="Add a Quad Sphere: a cube puffed out into a ball. Every face has four sides and no point gathers "
              "many edges, which suits Subdivision and extruding.",
         steps=["Press Shift + A (add menu) > Mesh > Quad Sphere. In the Adjust Last Operation panel (bottom left), "
                "set Segments 4, Radius 0.1 m.",
                "Press Tab (Edit Mode on and off) and A (select all). Press G (move), Z (only up and down), type 0.1 "
                "and press Enter.",
                "The ball rises so the origin (the orange dot) is at its bottom. Press Tab.",
                "Press N (the sidebar). In its Item tab, set Location X 0.95, Y 1.58, Z 0.9 (the worktop). Press F2 "
                "(rename) and name it Rolling Pin.",
                "Pick Object > Shade Smooth.",
                "In the Properties editor, open the Material tab (the red sphere, at the bottom of the tabs). Click "
                "New, name it Light Wood and make it a pale honey brown."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("A", "select all"), ("G", "move"),
               ("Z", "(while moving) only up and down"), ("Enter", "confirm"), ("N", "sidebar on and off"),
               ("F2", "rename")],
         note="Compare a UV Sphere (Shift + A > Mesh > UV Sphere): its side edges all meet in one point at the top "
              "and bottom. Extruding or smoothing near such a point gives pinches.",
         do=page(2)),
    dict(title="Half of it, and a Mirror",
         goal="Squash the ball along X into a lens, the shape of the barrel's ends, then delete the left half and "
              "let a Mirror modifier draw it back.",
         steps=["Click the pin and press Tab, then A. Press S (scale), X (only along X), 0.4, Enter: the ball is "
                "squashed to a lens, 8 cm thick.",
                "Press Numpad 1 (front view) and Alt + Z (X-ray, so you can select through it). Press 1 (vertex "
                "select).",
                "Drag a box round every point left of the middle line, but not the points on it. Press X > "
                "Vertices.",
                "Press Alt + Z again to turn X-ray off, then Tab.",
                "In the Modifier tab (the blue wrench), click Add Modifier > Generate > Mirror: Axis X, Merge on. "
                "Leave Clipping off for now. The lens looks whole again."],
         keys=[("Click", "select"), ("Tab", "Edit Mode on and off"), ("A", "select all"), ("S", "scale"),
               ("X", "(while scaling) only along X; delete menu"), ("Enter", "confirm"), ("Numpad 1", "front view"),
               ("Alt + Z", "X-ray on and off"), ("1", "vertex select"), ("Drag", "box select")],
         note="The Mirror reflects across the object's origin (the orange dot). If a mirrored half lands in the "
              "wrong place or overlaps, the origin has moved off the middle line: Object > Set Origin puts it back.",
         do=page(3)),
    dict(title="Stretch it into the barrel",
         goal="Move the half to the right and fill the gap with a tube: the straight barrel, with the lens's "
              "rounded ends. It is 25 cm long at real size.",
         steps=["Press Tab, A, then G, X, 0.38, Enter. The half moves right, its mirror left, and a gap opens in the "
                "middle.",
                "Alt + click one of the edges round the open hole facing the middle: the whole open loop is selected.",
                "Press E (extrude), X, type -0.38 and press Enter: the loop goes back to the middle line, making a "
                "tube. The Mirror's Merge joins the two halves there.",
                "Press Tab and tick Clipping in the Mirror modifier: from now on, the points on the middle line stay "
                "on it."],
         keys=[("Tab", "Edit Mode on and off"), ("A", "select all"), ("G", "move"),
               ("X", "(while moving) only along X"), ("Enter", "confirm"), ("Alt + click", "select an edge loop"),
               ("E", "extrude")],
         note="Clipping was off for the first step on purpose. With it on, the middle points would have stayed "
              "behind, and the faces would have stretched into a cone.",
         do=page(4)),
    dict(title="The neck",
         goal="Each handle grows from the four faces at the very end of the barrel. First a short, narrow neck.",
         steps=["Press Tab, then 3 (face select). Press Numpad 3 (side view) to see the right-hand end face on.",
                "Click one of the four faces round the end point, then Shift + click the other three.",
                "Press E, X, 0.04, Enter: the four faces come out 4 cm (1.2 cm at real size).",
                "Press S, X, 0, Enter: the end is flattened.",
                "Press Shift + Alt + S (To Sphere), type 1 and press Enter: the eight points round it now make a "
                "circle.",
                "Press S, 0.75, Enter: a neck narrower than the barrel."],
         keys=[("Tab", "Edit Mode on and off"), ("3", "face select"), ("Numpad 3", "side view"), ("Click", "select"),
               ("Shift + click", "add to the selection"), ("E", "extrude"), ("X", "(while moving) only along X"),
               ("Enter", "confirm"), ("S", "scale"), ("Shift + Alt + S", "To Sphere: round the points")],
         note="The end patch starts as a rounded square: without To Sphere, the handle would come out with four "
              "soft corners. Only the right end needs this, as the Mirror copies it.",
         do=page(5), mode="EDIT"),
    dict(title="The handle",
         goal="Three more extrusions turn the neck into a handle: a shoulder, the grip, and a rounded end.",
         steps=["With the end faces still selected, press E, X, 0.015, Enter, then S, 1.6, Enter: the shoulder.",
                "Press E, X, 0.25, Enter: the grip, 7.5 cm at real size.",
                "Press E, X, 0.03, Enter, then S, 0.6, Enter: the end tapers, ready to be rounded off.",
                "Press Tab and look along it (Numpad 1): both handles are there, the same."],
         keys=[("E", "extrude"), ("X", "(while moving) only along X"), ("Enter", "confirm"), ("S", "scale"),
               ("Tab", "Edit Mode on and off"), ("Numpad 1", "front view"), ("Alt + click", "select a loop"),
               ("Ctrl + Numpad +", "grow the selection")],
         note="Lost the selected faces? Alt + click the end's edge loop, then press Ctrl + Numpad + to grow the "
              "selection.",
         do=page(6)),
    dict(title="Smooth it, with crisp joins",
         goal="Subdivision smooths the pin, but rounds off its joins too. A support loop (an extra ring close to an "
              "edge) and two small bevels keep crisp, turned-wood edges where the parts meet.",
         steps=["In Object Mode, hover over the 3D view and press Ctrl + 2 (Subdivision Surface, level 2). The "
                "barrel's ends sag and the neck melts into the barrel.",
                "Press Tab. Press Ctrl + R (loop cut) over the barrel's long faces and click. Slide the ring right "
                "up near the barrel's end, 2 cm from it (6 mm at real size), and click.",
                "Press 2 (edge select). Alt + click the ring where the neck leaves the barrel, then Shift + Alt + "
                "click the ring at the shoulder's outer edge.",
                "Press Ctrl + B (bevel edges), type 0.004, scroll the mouse wheel to 2 segments and click. Press Tab."],
         keys=[("Ctrl + 2", "(Object Mode) add Subdivision Surface"), ("Tab", "Edit Mode on and off"),
               ("Ctrl + R", "loop cut"), ("Click", "confirm"), ("2", "edge select"), ("Alt + click", "select a loop"),
               ("Shift + Alt + click", "add a loop to the selection"), ("Ctrl + B", "bevel edges"),
               ("Mouse wheel", "(bevel) more or fewer segments")],
         note="A bevel is two support loops in one go: Subdivision can only round the edge within its narrow band. "
              "Wider bevel, softer edge.",
         do=page(7)),
    dict(title="Real size",
         goal="Shrink the pin to its real size by an exact factor, make that size the mesh's own, and turn it to "
              "its spot on the worktop.",
         steps=["Click the pin in Object Mode, press S, type 0.3 and press Enter. The origin is at its bottom, so it "
                "shrinks down onto the worktop.",
                "Look at the sidebar's Dimensions: about 0.45 m long, 0.06 m across. Scale reads 0.3.",
                "Press Ctrl + A > Scale (Object > Apply > Scale): Scale reads 1, 1, 1 again, and the mesh itself is "
                "now real size.",
                "Press R (rotate), Z, 10, Enter: it lies at a slight angle, ready for the pastry.",
                "To try next: a French pin, with no handles. Start again from page 4 and, instead of the neck, scale "
                "the barrel's end rings smaller, so the barrel tapers."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("Alt + Z", "X-ray on and off"),
               ("Alt + click", "select a loop"), ("E", "extrude"), ("S", "scale"),
               ("Shift + Alt + S", "To Sphere"), ("Ctrl + 2", "add Subdivision Surface, level 2"),
               ("Ctrl + A", "apply menu"), ("R", "rotate")],
         note="Model at any size that is easy to work with, but apply the scale before bevels, Solidify, physics or "
              "textures. They all measure in the object's own scale.",
         do=page(8)),
]
