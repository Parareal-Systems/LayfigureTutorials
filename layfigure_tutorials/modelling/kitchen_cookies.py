"""Cookie tins: a round tin with a lid that fits over it, a square box with its own lid, and a smaller round tin,
stacked on the worktop.

Teaches: a cylinder placed with its base on the origin; loop cuts and a face loop given a second material slot
(the label band); Subdivision Surface and the support loops that keep its edges crisp (loop cuts near the rims,
an inset on the caps); a lid that overlaps the body, opened by deleting a face; inset and extrude for a pressed
rim; face normals (Face Orientation, Recalculate Outside) and Solidify; Bevel feeding Subdivision; a hollow lid
made by inset and extrude; a scaled copy with its scale applied.
"""
import math

import bmesh
from mathutils import Matrix

from . import kit, layout

KEY = "kitchen_cookies"
TITLE = "Cookie tins"
OBJECTS = ["Cookie Tins", "Cookie Tin Lid", "Cookie Box", "Cookie Box Lid", "Cookie Tin 2", "Cookie Tin 2 Lid"]
COLL = "Kitchen"

SIDES = 32
TIN_R, TIN_H = 0.11, 0.10          # the round tin's body
SUPPORT = 0.004                    # support loops this far from the rims
LID_R, LID_H = 0.113, 0.03         # 3 mm wider than the body; it covers the top 2.5 cm
LID_Z = TIN_H + 0.005 - LID_H / 2  # the lid's middle (its top is 5 mm above the body's)
LID_TOP = LID_Z + LID_H / 2
RIM, DIP = 0.012, 0.003            # the pressed rim: inset width, how far the middle sinks
METAL = 0.0015                     # Solidify thickness
LID_BEVEL = 0.0005
BOX_W, BOX_H = 0.15, 0.07          # the square box
BOX_BEVEL = 0.004
BLID_W, BLID_H = 0.154, 0.022      # its lid
BLID_Z = BOX_H - 0.018             # the lid's base: it covers the top 1.8 cm of the box
BESIDE = (0.21, -0.02, 0.0)        # where the box waits, beside the tin, until the stack page
SMALL = 0.65                       # the small tin is the round tin scaled by this
BOX_TOP = LID_TOP + BLID_Z + BLID_H          # the top of the box's lid, from the worktop
STACK_TOP = BOX_TOP + LID_TOP * SMALL        # the top of the small tin's lid


def _cylinder(bm, radius, height, z0=0.0):
    """What Shift + A > Mesh > Cylinder makes: SIDES sides, both ends capped, its base at z0."""
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=SIDES, radius1=radius, radius2=radius,
                          depth=height, matrix=Matrix.Translation((0, 0, z0 + height / 2)))


def _cut(bm, z):
    """A loop cut round the sides at height z."""
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, z),
                           plane_no=(0, 0, 1))


def _cap(bm, top=True):
    return max(bm.faces, key=lambda f: f.normal.z if top else -f.normal.z)


def _band(bm, lo, hi):
    """Faces between heights lo and hi use the second slot (the label)."""
    for f in bm.faces:
        z = f.calc_center_median().z
        if lo < z < hi and abs(f.normal.z) < 0.5:
            f.material_index = 1


def _body_mesh(stage, k=1.0):
    """The round tin's body (scaled by k) as it is at the end of page `stage`: 2 a cylinder, 3 two loop cuts
    for the label band, 4 support loops near the rims and an inset on each cap."""
    bm = bmesh.new()
    r, h = TIN_R * k, TIN_H * k
    _cylinder(bm, r, h)
    if stage >= 3:
        _cut(bm, h / 3)
        _cut(bm, 2 * h / 3)
        _band(bm, h / 3, 2 * h / 3)
    if stage >= 4:
        _cut(bm, SUPPORT * k)
        _cut(bm, h - SUPPORT * k)
        bmesh.ops.inset_individual(bm, faces=[_cap(bm, True), _cap(bm, False)], thickness=SUPPORT * k,
                                   use_even_offset=True)
    return bm


def _body_mods(o, stage):
    if stage >= 4:
        kit.mod(o, "SUBSURF", levels=2, render_levels=2)


def _lid_mesh(stage, k=1.0):
    """The lid as it is at the end of page `stage`: 5 an open cylinder, 6 an inset rim and a sunken middle."""
    bm = bmesh.new()
    r, h = LID_R * k, LID_H * k
    _cylinder(bm, r, h, -h / 2)
    bmesh.ops.delete(bm, geom=[_cap(bm, False)], context="FACES_ONLY")
    if stage >= 6:
        top = _cap(bm, True)
        bmesh.ops.inset_individual(bm, faces=[top], thickness=RIM * k, use_even_offset=True)
        ext = bmesh.ops.extrude_face_region(bm, geom=[top])
        verts = [v for v in ext["geom"] if isinstance(v, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=verts, vec=(0, 0, -DIP * k))
        bmesh.ops.delete(bm, geom=[top], context="FACES_ONLY")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def _lid_mods(o, stage):
    if stage >= 7:
        kit.mod(o, "SOLIDIFY", thickness=METAL, offset=-1.0, use_even_offset=True)
        kit.mod(o, "BEVEL", width=LID_BEVEL, segments=2, limit_method="ANGLE")
        kit.mod(o, "SUBSURF", levels=2, render_levels=2)


def _body(stage):
    def build():
        o = kit.mesh_object("Cookie Tins", _body_mesh(stage), kit.collection(COLL), smooth=stage >= 4)
        layout.place(o, layout.KITCHEN, "Cookie Tins")
        if stage >= 3:
            kit.paint(o, "Teal", "Cream")
        _body_mods(o, stage)
        return o
    return kit.put("Cookie Tins", build)


def _lid(stage, body):
    def build():
        o = kit.mesh_object("Cookie Tin Lid", _lid_mesh(stage), kit.collection(COLL), location=(0, 0, LID_Z),
                            parent=body, smooth=stage >= 7)
        kit.paint(o, "Teal")
        _lid_mods(o, stage)
        return o
    return kit.put("Cookie Tin Lid", build)


def _box_mesh():
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.LocRotScale((0, 0, BOX_H / 2), None, (BOX_W, BOX_W, BOX_H)))
    return bm


def _box_lid_mesh():
    """A flat box whose bottom face is inset and extruded up into it: a hollow lid with 1.5 mm walls."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.LocRotScale((0, 0, BLID_H / 2), None,
                                                                  (BLID_W, BLID_W, BLID_H)))
    bottom = _cap(bm, False)
    bmesh.ops.inset_individual(bm, faces=[bottom], thickness=METAL, use_even_offset=True)
    ext = bmesh.ops.extrude_face_region(bm, geom=[bottom])
    verts = [v for v in ext["geom"] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=verts, vec=(0, 0, BLID_H - METAL))
    bmesh.ops.delete(bm, geom=[bottom], context="FACES_ONLY")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def _box(stage, body):
    """The square box (and, from page 9, its lid): beside the tin, or from page 10 on top of it."""
    def build():
        where = (0, 0, LID_TOP) if stage >= 10 else BESIDE
        turn = 20 if stage >= 10 else 0
        o = kit.mesh_object("Cookie Box", _box_mesh(), kit.collection(COLL), location=where,
                            rotation=(0, 0, math.radians(turn)), parent=body, smooth=True)
        kit.paint(o, "Coral")
        kit.mod(o, "BEVEL", width=BOX_BEVEL, segments=2, limit_method="ANGLE")
        kit.mod(o, "SUBSURF", levels=2, render_levels=2)
        if stage >= 9:
            _box_lid(o)
        return o
    return kit.put("Cookie Box", build)


def _box_lid(box):
    def build():
        o = kit.mesh_object("Cookie Box Lid", _box_lid_mesh(), kit.collection(COLL), location=(0, 0, BLID_Z),
                            parent=box, smooth=True)
        kit.paint(o, "Cream")
        kit.mod(o, "BEVEL", width=LID_BEVEL, segments=2, limit_method="ANGLE")
        kit.mod(o, "SUBSURF", levels=2, render_levels=2)
        return o
    return kit.put("Cookie Box Lid", build)


def _small(body):
    """The small tin: a copy of the round tin and its lid, scaled by SMALL with the scale applied."""
    def build():
        o = kit.mesh_object("Cookie Tin 2", _body_mesh(4, SMALL), kit.collection(COLL), location=(0, 0, BOX_TOP),
                            parent=body, smooth=True)
        kit.paint(o, "Mustard", "Cream")
        _body_mods(o, 4)
        _small_lid(o)
        return o
    return kit.put("Cookie Tin 2", build)


def _small_lid(small):
    def build():
        o = kit.mesh_object("Cookie Tin 2 Lid", _lid_mesh(7, SMALL), kit.collection(COLL),
                            location=(0, 0, LID_Z * SMALL), parent=small, smooth=True)
        kit.paint(o, "Mustard")
        _lid_mods(o, 7)
        return o
    return kit.put("Cookie Tin 2 Lid", build)


def page(stage):
    def do():
        if stage <= 4:
            kit.show(_body(stage))
            return
        body = kit.need("Cookie Tins", lambda: _body(4))
        if stage <= 7:
            kit.show(_lid(stage, body))
            return
        kit.need("Cookie Tin Lid", lambda: _lid(7, body))
        box = _box(stage, body)
        if stage == 8:
            kit.show(box)
        elif stage == 9:
            kit.show(box.children[0] if box.children else box)
        else:
            kit.show(body, box, _small(body))
    return do


def final():
    body = kit.need("Cookie Tins", lambda: _body(4))
    lid = kit.need("Cookie Tin Lid", lambda: _lid(7, body))
    box = kit.need("Cookie Box", lambda: _box(10, body))
    blid = kit.need("Cookie Box Lid", lambda: _box_lid(box))
    small = kit.need("Cookie Tin 2", lambda: _small(body))
    slid = kit.need("Cookie Tin 2 Lid", lambda: _small_lid(small))
    return [body, lid, box, blid, small, slid]


def check():
    import bpy
    ob = {n: bpy.data.objects[n] for n in OBJECTS}
    body, lid, box, blid, small, slid = (ob[n] for n in OBJECTS)
    stack = lambda o: [m.type for m in o.modifiers]                       # noqa: E731
    assert stack(body) == ["SUBSURF"], stack(body)
    assert stack(lid) == ["SOLIDIFY", "BEVEL", "SUBSURF"], stack(lid)
    assert stack(box) == ["BEVEL", "SUBSURF"] and stack(blid) == ["BEVEL", "SUBSURF"], (stack(box), stack(blid))
    assert lid.parent == body and box.parent == body and blid.parent == box and small.parent == body
    assert slid.parent == small
    # the label band: a face loop in the second slot, between the two middle loop cuts
    assert len(body.data.materials) == 2 and len(small.data.materials) == 2
    band = [p for p in body.data.polygons if p.material_index == 1]
    assert len(band) == SIDES, len(band)
    assert all(TIN_H / 3 < p.center.z < 2 * TIN_H / 3 for p in band)
    # every face of the lid points out (Solidify grows inwards, so the outside stays LID_R)
    top = [p for p in lid.data.polygons if p.center.z > LID_H / 2 - DIP - 1e-4 and abs(p.normal.z) > 0.9]
    assert top and all(p.normal.z > 0 for p in top)
    # real-world size: the round tin with its lid, and the whole stack standing on the worktop
    lo, hi = kit.bounds([body, lid])
    assert abs((hi.x - lo.x) - 2 * LID_R) < 0.003 and abs((hi.y - lo.y) - 2 * LID_R) < 0.003, hi - lo
    assert abs(lo.z - layout.WORKTOP_HEIGHT) < 1e-3 and abs(hi.z - (layout.WORKTOP_HEIGHT + LID_TOP)) < 2e-3, (lo, hi)
    blo, bhi = kit.bounds([box])
    assert abs(blo.z - hi.z) < 2e-3, (blo.z, hi.z)                        # the box stands on the tin's lid
    llo, lhi = kit.bounds([blid])
    assert llo.z < bhi.z < lhi.z, (llo.z, bhi.z, lhi.z)                  # its lid fits over its top
    slo, shi = kit.bounds([small, slid])
    assert abs(slo.z - lhi.z) < 2e-3, (slo.z, lhi.z)                     # the small tin stands on the box
    assert abs(shi.z - (layout.WORKTOP_HEIGHT + STACK_TOP)) < 3e-3, shi.z
    assert abs((shi.x - slo.x) - 2 * LID_R * SMALL) < 0.003, shi - slo
    assert tuple(small.scale) == (1, 1, 1) and tuple(slid.scale) == (1, 1, 1)    # the copy's scale is applied


PAGES = [
    dict(title="What you will make",
         goal="Cookie tins stacked on the worktop: a round tin with a lid, a square box with its own lid, and a small "
              "round tin on top. On the way you use loop cuts, inset and extrude, material slots, Solidify, Bevel and "
              "Subdivision Surface.",
         steps=["Press Ctrl + N > General (File > New > General) for a new file, or keep your kitchen. The tins "
                "stand on the worktop at X 0.42, Y 1.78, 0.9 m up.",
                "Click the default cube, if there is one, press X (delete) and click Delete.",
                "Hover over the 3D view and look around: middle mouse drag to orbit, Shift + middle mouse drag to "
                "pan, mouse wheel to zoom.",
                "Numpad 1 looks from the front; Numpad . zooms in on what is selected."],
         keys=[("Ctrl + N", "new file"), ("Click", "select"), ("X", "delete"), ("Middle mouse drag", "orbit the view"),
               ("Shift + middle mouse drag", "pan the view"), ("Mouse wheel", "zoom"), ("Numpad 1", "front view"),
               ("Numpad .", "zoom to the selection"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="The tin: a cylinder",
         goal="The round tin's body is a cylinder 22 cm across and 10 cm tall, standing on the worktop.",
         steps=["Press Shift + A (add menu) > Mesh > Cylinder. In the Adjust Last Operation panel (bottom left of "
                "the 3D view), set Vertices 32, Radius 0.11 m, Depth 0.1 m.",
                "Press Tab (Edit Mode on and off) and A (select all). Press G (move), Z (only up and down), type "
                "0.05 and press Enter.",
                "The cylinder rises by half its height, so its base sits on the object's origin (the small orange "
                "dot).",
                "Press Tab for Object Mode. Press N (the sidebar) and, in its Item tab, set Location X 0.42, Y 1.78, "
                "Z 0.9.",
                "Press F2 (rename), type Cookie Tins and press Enter. It is the bottom of the stack: the other pieces "
                "will hang under it in the Outliner."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("A", "select all"), ("G", "move"),
               ("Z", "(while moving) only up and down"), ("Enter", "confirm"), ("N", "sidebar on and off"),
               ("F2", "rename")],
         note="Moving the mesh in Edit Mode, rather than the object, puts the origin at the base. Now Location Z is "
              "the height the tin stands at, and anything scaled later shrinks towards the worktop, not into it.",
         do=page(2)),
    dict(title="A label band: loop cuts and material slots",
         goal="A printed label runs round the middle of the tin. Two loop cuts mark its edges, and the ring of faces "
              "between them gets a second material.",
         steps=["Click the tin and press Tab. Hover over a side face and press Ctrl + R (loop cut): a yellow ring "
                "shows where the cut will go.",
                "Scroll the mouse wheel until it shows 2 rings and click. Then right-click, so they stay evenly "
                "spaced.",
                "Press 3 (face select). Alt + click one of the short upright edges between the two new rings: the "
                "whole band of faces lights up.",
                "In the Properties editor, open the Material tab (the red sphere, at the bottom of the tabs). Click "
                "New, name it Teal and give it a deep blue-green Base Color.",
                "Click + beside the slot list for a second slot (an object can hold several materials). Click New, "
                "name it Cream and make it pale cream.",
                "With Cream highlighted and the band still selected, click Assign. Press Tab, then Z (shading menu) "
                "> Material Preview to see the colours."],
         keys=[("Click", "select / confirm"), ("Tab", "Edit Mode on and off"), ("Ctrl + R", "loop cut"),
               ("Mouse wheel", "(loop cut) more or fewer cuts"), ("Right-click", "(loop cut) keep it centred"),
               ("3", "face select"), ("Alt + click", "select a loop of faces"), ("Z", "shading menu")],
         note="Every face starts in the first slot. To check which faces use a slot, highlight it and click Select "
              "(or Deselect) under the list.",
         do=page(3)),
    dict(title="Soft but crisp: Subdivision and support loops",
         goal="Subdivision Surface splits every face and rounds the result, which turns the tin into a soft "
              "marshmallow. Support loops, extra rings close to the rims, keep them tight like rolled metal.",
         steps=["In Object Mode, hover over the 3D view and press Ctrl + 2: a Subdivision Surface modifier at level "
                "2. Then Object > Shade Smooth. See how far the rims round over.",
                "Press Tab. Hover over a side face above the label, press Ctrl + R and click. Slide the new ring up "
                "to about 4 mm under the top rim and click again.",
                "Do the same below the label, sliding down to just above the bottom rim.",
                "The flat ends need a ring too. Press 3, click the top face, press I (inset), type 0.004 and press "
                "Enter.",
                "Middle mouse drag to orbit underneath and do the same for the bottom face.",
                "Press Tab: the rims are crisp again, just slightly rounded."],
         keys=[("Ctrl + 2", "(Object Mode) add Subdivision Surface, level 2"), ("Tab", "Edit Mode on and off"),
               ("Ctrl + R", "loop cut and slide"), ("Click", "select / confirm"), ("3", "face select"),
               ("I", "inset"), ("Enter", "confirm"), ("Middle mouse drag", "orbit the view")],
         note="The closer a support loop is to an edge, the sharper that edge stays. If a rim still looks soft, "
              "check that its loop really went near the edge.",
         do=page(4)),
    dict(title="The lid: a wider cylinder, open underneath",
         goal="The lid is a short cylinder 3 mm wider than the tin, so it slips over the top 2.5 cm of the body. It "
              "is a shell, open underneath, like a real lid.",
         steps=["In Object Mode, press Shift + A > Mesh > Cylinder. In the Adjust Last Operation panel, set Vertices "
                "32, Radius 0.113 m, Depth 0.03 m.",
                "In the same panel, set Location X 0.42, Y 1.78, Z 0.99: its middle, 9 cm above the worktop.",
                "Press F2 and name it Cookie Tin Lid. In the Material tab, click the sphere button left of New and "
                "pick Teal, the tin's own material.",
                "Press Tab, then 3. Middle mouse drag to orbit underneath, click the bottom face and press X > "
                "Faces. Press Tab.",
                "Click the lid, then Shift + click the tin, and press Ctrl + P > Object.",
                "The tin, clicked last, is the parent (the active object): the lid now moves with it."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("3", "face select"),
               ("Middle mouse drag", "orbit the view"), ("Click", "select"), ("X", "delete menu"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent to the active object")],
         note="The lid's top is 5 mm above the tin's, so the two never share a surface. Two faces in the same place "
              "flicker in the viewport: keep a gap, even a tiny one.",
         do=page(5)),
    dict(title="A rim on the lid: inset and extrude",
         goal="Tin lids are pressed with a raised rim round the edge and a slightly sunken middle, which catches "
              "the light. Inset makes the rim; extrude sinks the middle.",
         steps=["Click the lid, press Tab, then 3, and click the top face.",
                "Press I (inset), type 0.012 and press Enter: a ring 12 mm wide round a smaller middle face.",
                "Press E (extrude), type -0.003 and press Enter: the middle sinks 3 mm, leaving the raised rim.",
                "Press Tab to go back to Object Mode."],
         keys=[("Click", "select"), ("Tab", "Edit Mode on and off"), ("3", "face select"), ("I", "inset"),
               ("Enter", "confirm"), ("E", "extrude"), ("Ctrl + Z", "undo")],
         note="A negative number extrudes into the model, against the way the face points. If you moved the mouse "
              "instead of typing and the face went up, press Ctrl + Z and type the number.",
         do=page(6)),
    dict(title="Thickness, and which way faces point",
         goal="Real tin is thin metal. Solidify gives the lid a thickness, grown to one side of each face: which "
              "side depends on its normal, the way the face points.",
         steps=["Open the Viewport Overlays menu (the small arrow beside the two-circle button, top right of the 3D "
                "view). Tick Geometry > Face Orientation: faces pointing into the model show red.",
                "If any of the lid is red: click it, press Tab, A, then Shift + N (Mesh > Normals > Recalculate "
                "Outside), and Tab. Then untick Face Orientation.",
                "In the Modifier tab (the blue wrench), click Add Modifier > Generate > Solidify: Thickness "
                "0.0015 m, Offset -1, tick Even Thickness.",
                "Offset -1 grows the metal inwards, so the outside stays 22.6 cm across.",
                "Add Modifier > Generate > Bevel: Amount 0.0005 m, Segments 2. Its little rounded edges act as "
                "support loops made for you.",
                "Hover over the 3D view, press Ctrl + 2, then pick Object > Shade Smooth."],
         keys=[("Click", "select"), ("Tab", "Edit Mode on and off"), ("A", "select all"),
               ("Shift + N", "(Edit Mode) faces point outwards"), ("Ctrl + 2", "add Subdivision Surface, level 2"),
               ("Alt + N", "(Edit Mode) normals menu")],
         note="Shift + N fixes most inside-out faces. To turn just the selected faces round, press Alt + N (the "
              "Normals menu) > Flip.",
         do=page(7)),
    dict(title="A square box from a cube",
         goal="A square cookie box, 15 cm wide and 7 cm tall, stands beside the tin for now. Bevel rounds its edges "
              "and Subdivision smooths those rounds.",
         steps=["Press Shift + A > Mesh > Cube, then Tab and A. Scale it: S, X, 0.075, Enter; S, Y, 0.075, Enter; "
                "S, Z, 0.035, Enter: 15 x 15 x 7 cm.",
                "Press G, Z, 0.035, Enter, so it stands on its origin. Press Tab.",
                "In the sidebar (N), set Location X 0.63, Y 1.76, Z 0.9. Press F2 and name it Cookie Box.",
                "Parent it to the tin: click the box, Shift + click the tin, press Ctrl + P > Object.",
                "In the Material tab, click New, name it Coral and make it a warm orange-red.",
                "Add Modifier > Generate > Bevel: Amount 0.004 m, Segments 2. Then press Ctrl + 2 and pick Object > "
                "Shade Smooth."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("A", "select all"), ("S", "scale"),
               ("X", "(while scaling) along X"), ("Y", "(while scaling) along Y"),
               ("Z", "(while scaling or moving) along Z"), ("Enter", "confirm"), ("G", "move"),
               ("N", "sidebar on and off"), ("F2", "rename"), ("Click", "select"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent to the active object"),
               ("Ctrl + 2", "add Subdivision Surface, level 2"), ("Ctrl + A", "apply menu")],
         note="Scaling in Edit Mode leaves the object's scale at 1, so the Bevel's 4 mm really is 4 mm. If you scale "
              "in Object Mode, apply it afterwards: Ctrl + A > Scale.",
         do=page(8)),
    dict(title="The box's lid: inset and extrude to hollow it",
         goal="The box's lid is a flat box 4 mm wider than the box. Inset its bottom face, then push that face up "
              "into the lid: it is hollowed out, with walls 1.5 mm thick.",
         steps=["Press Shift + A > Mesh > Cube, then Tab and A. Press S, X, 0.077; S, Y, 0.077; S, Z, 0.011, each "
                "with Enter. Then G, Z, 0.011, Enter, and Tab.",
                "In the sidebar (N), set Location X 0.63, Y 1.76, Z 0.952: it covers the top 1.8 cm of the box. "
                "Press F2: Cookie Box Lid.",
                "Parent it to the box: click the lid, Shift + click the box, press Ctrl + P > Object.",
                "Press Tab, then 3. Middle mouse drag to orbit underneath and click the bottom face. Press I, type "
                "0.0015, Enter.",
                "Press E, type -0.0205, Enter: the face moves up inside the lid, leaving a 1.5 mm top. Press Tab.",
                "In the Material tab, pick Cream with the sphere button left of New (or click New and make one). "
                "Add a Bevel (Amount 0.0005 m, Segments 2), press Ctrl + 2, then Object > Shade Smooth."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("A", "select all"), ("S", "scale"),
               ("X", "(while scaling) along X"), ("Y", "(while scaling) along Y"),
               ("Z", "(while scaling or moving) along Z"), ("Enter", "confirm"), ("G", "move"),
               ("N", "sidebar on and off"), ("F2", "rename"), ("Click", "select"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent to the active object"),
               ("3", "face select"), ("Middle mouse drag", "orbit the view"), ("I", "inset"),
               ("E", "extrude (negative goes inwards)"), ("Ctrl + 2", "add Subdivision Surface, level 2"),
               ("Alt + Z", "X-ray on and off")],
         note="Press Alt + Z (X-ray) and look from the side: the box's top should sit inside the lid without "
              "touching it.",
         do=page(9)),
    dict(title="Stack them",
         goal="Stack the box on the round tin, and a smaller copy of the round tin on the box.",
         steps=["Click the box. In the sidebar, set Location X 0.42, Y 1.78, Z 1.005 (on the tin's lid) and "
                "Rotation Z 20. Its lid comes with it.",
                "Click the round tin and Shift + click its lid. Press Shift + D (duplicate), then right-click so the "
                "copies stay in place.",
                "Click just the copied tin and press S, 0.65, Enter: its lid shrinks with it. Set its Location Z to "
                "1.079, on the box's lid.",
                "Click the copied tin, Shift + click its lid and press Ctrl + A > Scale. Name them Cookie Tin 2 and "
                "Cookie Tin 2 Lid, and parent Cookie Tin 2 to the bottom tin.",
                "The copies share the Teal material. Click the small tin; in the Material tab, click the number "
                "beside Teal's name to give it a copy of its own.",
                "Rename that copy Mustard and make it golden yellow. Click the small lid and pick Mustard from the "
                "sphere button's list."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("Ctrl + R", "loop cut"),
               ("Alt + click", "select a whole loop"), ("I", "inset"), ("E", "extrude"),
               ("Shift + N", "(Edit Mode) faces point outwards"), ("Ctrl + 2", "add Subdivision Surface, level 2"),
               ("Shift + D", "duplicate"), ("Ctrl + A", "apply menu")],
         note="Apply the scale after scaling a copy: Solidify and Bevel measure in the object's own size. On an "
              "object scaled to 0.65, the lid's 1.5 mm metal would come out under 1 mm.",
         do=page(10)),
]
