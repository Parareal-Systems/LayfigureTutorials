"""A retro refrigerator: a rounded body and two doors from cubes, matched to a front-view drawing.

Teaches: a reference image behind the model; a blockout cube sized to it (front and side views, X-ray); big rounded
corners from an Edit Mode bevel; a Subdivision Surface kept tight by a Bevel modifier's support loops; copying
modifiers and materials between objects (Ctrl + L); origins on the hinge line so doors swing; bent cylinders (Simple
Deform) for chrome handles, with a linked duplicate; feet duplicated in Edit Mode; an extruded, bevelled Text logo.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import kit, layout

KEY = "kitchen_fridge"
TITLE = "A retro refrigerator"
OBJECTS = ["Refrigerator", "Refrigerator Freezer Door", "Refrigerator Main Door", "Refrigerator Hinges",
           "Refrigerator Door Handle", "Refrigerator Freezer Handle", "Refrigerator Feet", "Refrigerator Logo"]
REFERENCE = "Refrigerator Reference"

# Sizes in metres. "Local" positions are from the fridge's spot on the floor (layout.KITCHEN), front facing -Y.
W, BODY_D, DOOR_T = 0.75, 0.66, 0.06          # width, body depth, door thickness: 0.72 deep in all
H, FEET = 1.62, 0.05                          # overall height; the body stands on 5 cm feet
BODY_Y = 0.03                                 # the body's centre, behind the doors (it spans y -0.30 .. 0.36)
BODY_Z = FEET + (H - FEET) / 2                # 0.835
FRONT = BODY_Y - BODY_D / 2                   # the body's front face, y = -0.30
DOOR_BACK = FRONT - 0.002                     # doors stand 2 mm off the body
DOOR_FRONT = DOOR_BACK - DOOR_T               # y = -0.362
DOOR_Y = (DOOR_BACK + DOOR_FRONT) / 2
SHOULDER = 0.12                               # radius of the body's rounded top corners
INSET = 0.008                                 # doors sit this far inside the body's outline
DOOR_W = W - 2 * INSET                        # 0.734
SPLIT = 1.15                                  # main door top; the freezer door starts 1 cm higher
GAP = 0.01
MAIN_Z = (0.10, SPLIT)
FREEZER_Z = (SPLIT + GAP, H - INSET)          # 1.16 .. 1.612
SUPPORT = 0.012                               # the support bevel's amount
HINGE_X, HINGE_Y = -DOOR_W / 2, DOOR_FRONT    # the hinge line: the doors' front left edge
HINGE_Z = (0.16, SPLIT + GAP / 2, 1.45)
HANDLE_X, HANDLE_L, HANDLE_R = 0.30, 0.28, 0.011
HANDLE_SAG = HANDLE_L / (math.pi / 2) * (1 - math.cos(math.pi / 4))     # how far a 90 degree bend bows out
HANDLE_Y = DOOR_FRONT + 0.010 - HANDLE_SAG    # the ends sink 1 cm into the door
HANDLE_Z = (0.95, 1.31)                       # main door, freezer door
FOOT_X, FOOT_Y, FOOT_R = 0.31, 0.27, 0.022
LOGO = "Frostella"
LOGO_SIZE = 0.08

SHEET_W, SHEET_H = 0.9, 2.0                   # the reference drawing, centred on the fridge, 0.9 m up
SHEET_Z = 0.9


# -- placement ------------------------------------------------------------------------------------------------------
def _base():
    x, y, z, turn = layout.KITCHEN["Refrigerator"]
    return Matrix.LocRotScale(Vector((x, y, z)), Matrix.Rotation(math.radians(turn), 3, "Z").to_quaternion(),
                              None)


_WORLD = {}       # world matrices of the parts made in this build (parents' matrices before the scene updates)


def _part(name, data, local, parent=None, smooth=False):
    """Our object `name` at `local` (a Matrix from the fridge's spot), parented the way Ctrl + P > Object does it
    (it keeps its place, its Location stays the world position). A person's own object of that name is kept."""
    old = bpy.data.objects.get(name)
    if old is not None:
        kit.remove_tree(old) if kit.mine(old) else kit.park(old)
    o = kit.new_object(name, data, kit.collection("Kitchen"))
    world = _base() @ local
    if parent is not None:
        o.parent = parent
        o.matrix_parent_inverse = _WORLD[parent.name].inverted()
    o.matrix_basis = world
    _WORLD[name] = world
    kit.shade(o, smooth)
    return o


def _box(bm, lo, hi):
    """A box from corner `lo` to corner `hi` into `bm`; returns its verts."""
    r = bmesh.ops.create_cube(bm, size=1.0)
    for v in r["verts"]:
        v.co = Vector(lo[i] + (hi[i] - lo[i]) * (v.co[i] + 0.5) for i in range(3))
    return r["verts"]


def _round_top(bm, radius):
    """Bevel the two top edges that run front to back (Ctrl + B on them): the rounded shoulders."""
    top = max(v.co.z for v in bm.verts)
    xs = [v.co.x for v in bm.verts]
    edges = [e for e in bm.edges
             if all(abs(v.co.z - top) < 1e-6 for v in e.verts)
             and all(abs(v.co.x - min(xs)) < 1e-6 or abs(v.co.x - max(xs)) < 1e-6 for v in e.verts)
             and abs(e.verts[0].co.x - e.verts[1].co.x) < 1e-6]
    bmesh.ops.bevel(bm, geom=edges, offset=radius, offset_type="OFFSET", segments=4, profile=0.5,
                    affect="EDGES", clamp_overlap=False)


def _soft(o, stage):
    """The rounded look: Subdivision Surface from page 5, held by a Bevel modifier's support loops from page 6."""
    if stage >= 6:
        kit.mod(o, "BEVEL", width=SUPPORT, segments=2, limit_method="ANGLE", angle_limit=math.radians(30))
    if stage >= 5:
        kit.mod(o, "SUBSURF", levels=2, render_levels=2)
        kit.shade(o, True)


# -- the pieces -----------------------------------------------------------------------------------------------------
def _body_mesh(stage):
    bm = bmesh.new()
    _box(bm, (-W / 2, -BODY_D / 2, -(H - FEET) / 2), (W / 2, BODY_D / 2, (H - FEET) / 2))
    if stage >= 4:
        _round_top(bm, SHOULDER)
    return _mesh("Refrigerator", bm)


def _door(name, z0, z1, stage, body, shoulder=0.0):
    """A door slab with its origin at its centre (on the hinge line from page 9)."""
    pivot = Vector((HINGE_X, HINGE_Y, HINGE_Z[0])) if stage >= 9 else Vector((0, DOOR_Y, (z0 + z1) / 2))
    bm = bmesh.new()
    _box(bm, Vector((-DOOR_W / 2, DOOR_FRONT, z0)) - pivot, Vector((DOOR_W / 2, DOOR_BACK, z1)) - pivot)
    if shoulder:
        _round_top(bm, shoulder)
    o = _part(name, _mesh(name, bm), Matrix.Translation(pivot), parent=body)
    kit.paint(o, _enamel())
    _soft(o, 6)
    return o


def _mesh(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def _hinges(body):
    bm = bmesh.new()
    for z in HINGE_Z:
        bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.012, radius2=0.012, depth=0.07,
                              matrix=Matrix.Translation((0, 0, z - HINGE_Z[0])))
    o = _part("Refrigerator Hinges", _mesh("Refrigerator Hinges", bm),
              Matrix.Translation((HINGE_X, HINGE_Y, HINGE_Z[0])), parent=body, smooth=30)
    kit.mod(o, "BEVEL", width=0.002, segments=2, limit_method="ANGLE")
    return kit.paint(o, "Chrome")


def _handles(main, freezer):
    """One bent cylinder, and a linked duplicate of it (Alt + D) on the freezer door: they share one mesh."""
    bm = bmesh.new()
    r = bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=HANDLE_R, radius2=HANDLE_R, depth=HANDLE_L)
    sides = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > HANDLE_L / 2]
    bmesh.ops.subdivide_edgering(bm, edges=sides, cuts=15, profile_shape="LINEAR", smooth=0.0)
    del r
    me = _mesh("Refrigerator Handle", bm)
    out = []
    for name, z, door in (("Refrigerator Door Handle", HANDLE_Z[0], main),
                          ("Refrigerator Freezer Handle", HANDLE_Z[1], freezer)):
        o = _part(name, me, Matrix.Translation((HANDLE_X, HANDLE_Y, z)), parent=door, smooth=30)
        kit.mod(o, "SIMPLE_DEFORM", deform_method="BEND", deform_axis="X", angle=math.radians(90))
        out.append(o)
    kit.paint(out[0], "Chrome")             # (the mesh is shared: both are chrome)
    return out


def _feet(body):
    bm = bmesh.new()
    for i in (-1, 1):
        for j in (-1, 1):
            bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=FOOT_R, radius2=FOOT_R, depth=FEET,
                                  matrix=Matrix.Translation(((i + 1) * FOOT_X, (j + 1) * FOOT_Y, 0)))
    o = _part("Refrigerator Feet", _mesh("Refrigerator Feet", bm),
              Matrix.Translation((-FOOT_X, BODY_Y - FOOT_Y, FEET / 2)), parent=body, smooth=30)
    kit.mod(o, "BEVEL", width=0.004, segments=2, limit_method="ANGLE")
    return kit.paint(o, "Rubber")


def _logo(freezer):
    cu = bpy.data.curves.new("Refrigerator Logo", "FONT")
    cu.body = LOGO
    cu.size = LOGO_SIZE
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.extrude = 0.002
    cu.bevel_depth = 0.0008
    cu.bevel_resolution = 2
    local = Matrix.Translation((-0.03, DOOR_FRONT - 0.0015, 1.40)) @ Matrix.Rotation(math.radians(90), 4, "X")
    o = _part("Refrigerator Logo", cu, local, parent=freezer)
    return kit.paint(o, "Chrome")


def _enamel():
    return kit.material("Fridge Enamel", colour=(0.50, 0.78, 0.68), roughness=0.25)


def _fridge(stage):
    """The fridge as it is at the end of page `stage`: 3 the blockout cube, 4 rounded shoulders, 5 Subdivision
    Surface, 6 support loops (Bevel), 7 the freezer door, 8 the main door, 9 hinges (doors' origins on the hinge
    line), 10 handles, 11 feet, 12 the logo."""
    def build():
        _WORLD.clear()
        body = kit.new_object("Refrigerator", _body_mesh(stage), kit.collection("Kitchen"))
        local = Matrix.Translation((0, BODY_Y, BODY_Z))
        body.matrix_basis = _base() @ local
        _WORLD["Refrigerator"] = body.matrix_basis.copy()
        kit.paint(body, _enamel())
        _soft(body, stage)
        if stage >= 7:
            freezer = _door("Refrigerator Freezer Door", *FREEZER_Z, stage, body, shoulder=SHOULDER - INSET)
        if stage >= 8:
            main = _door("Refrigerator Main Door", *MAIN_Z, stage, body)
        if stage >= 9:
            _hinges(body)
        if stage >= 10:
            _handles(main, freezer)
        if stage >= 11:
            _feet(body)
        if stage >= 12:
            _logo(freezer)
        return body
    return kit.put("Refrigerator", build)


# -- the reference drawing --------------------------------------------------------------------------------------------
def _rounded(x0, x1, z0, z1, top=0.0, bottom=0.0):
    """The outline of a rectangle with rounded corners, in the drawing's coordinates (metres from its middle)."""
    def arc(cx, cz, r, a0, a1):
        if r <= 0:
            return [(cx, cz)]
        n = max(2, round(r * 50))            # (each segment is a pass over the whole sheet: few for small corners)
        return [(cx + r * math.cos(a0 + (a1 - a0) * k / n), cz + r * math.sin(a0 + (a1 - a0) * k / n))
                for k in range(n + 1)]
    z0, z1 = z0 - SHEET_Z, z1 - SHEET_Z
    return (arc(x1 - bottom, z0 + bottom, bottom, -math.pi / 2, 0) + arc(x1 - top, z1 - top, top, 0, math.pi / 2)
            + arc(x0 + top, z1 - top, top, math.pi / 2, math.pi)
            + arc(x0 + bottom, z0 + bottom, bottom, math.pi, 3 * math.pi / 2))


def _drawing():
    c = kit.Canvas(SHEET_W, SHEET_H, px_per_m=400)
    ink, chrome, dark = (0.10, 0.25, 0.60), (0.62, 0.64, 0.68), (0.22, 0.22, 0.24)
    c.line([(-SHEET_W / 2, -SHEET_Z), (SHEET_W / 2, -SHEET_Z)], width=0.006, colour=(0.2, 0.2, 0.2))   # the floor
    for i in (-1, 1):
        foot = _rounded(i * FOOT_X - FOOT_R, i * FOOT_X + FOOT_R, 0, FEET)
        c.fill(foot, dark)
    body = _rounded(-W / 2, W / 2, FEET, H, top=SHOULDER, bottom=SUPPORT)
    freezer = _rounded(-DOOR_W / 2, DOOR_W / 2, *FREEZER_Z, top=SHOULDER - INSET, bottom=SUPPORT)
    main = _rounded(-DOOR_W / 2, DOOR_W / 2, *MAIN_Z, top=SUPPORT, bottom=SUPPORT)
    c.fill(body, (0.74, 0.88, 0.84))
    c.fill(freezer, (0.84, 0.94, 0.91))
    c.fill(main, (0.84, 0.94, 0.91))
    c.grid(0.1, colour=(0.70, 0.79, 0.92), width=0.003)       # 10 cm squares, over the shapes so sizes read off
    chord = 2 * HANDLE_L / (math.pi / 2) * math.sin(math.pi / 4)
    for z in HANDLE_Z:
        bar = _rounded(HANDLE_X - HANDLE_R, HANDLE_X + HANDLE_R, z - chord / 2, z + chord / 2, top=HANDLE_R,
                       bottom=HANDLE_R)
        c.fill(bar, chrome)
        c.line(bar, width=0.002, colour=ink, closed=True)
    for z in HINGE_Z:
        hinge = _rounded(HINGE_X - 0.012, HINGE_X + 0.012, z - 0.035, z + 0.035)
        c.fill(hinge, chrome)
        c.line(hinge, width=0.002, colour=ink, closed=True)
    for shape in (body, freezer, main):
        c.line(shape, width=0.004, colour=ink, closed=True)
    logo = _rounded(-0.03 - 0.17, -0.03 + 0.17, 1.40 - 0.025, 1.40 + 0.025, top=0.01, bottom=0.01)
    c.line(logo, width=0.003, colour=(0.80, 0.30, 0.20), closed=True)        # where the logo goes
    return c


def _reference(rebuild=True):
    """The drawing as a reference image standing behind the fridge, facing the front view (Numpad 1)."""
    o = bpy.data.objects.get(REFERENCE)
    if o is not None and not rebuild:
        return o
    if o is not None and kit.mine(o):
        kit.remove_tree(o)                  # (its image goes with it: a fresh one is drawn)
    img = _drawing().image(REFERENCE)
    loc = _base() @ Vector((0, BODY_Y + BODY_D / 2 + 0.03, SHEET_Z))
    o = kit.reference(REFERENCE, img, SHEET_H, location=loc)
    o.empty_image_depth = "DEFAULT"         # in front of the kitchen's back wall, behind the fridge
    return o


def _save_reference():
    """The page's button: the drawing as a PNG to load by hand (the scene is left as it is)."""
    o = bpy.data.objects.get(REFERENCE)
    mine = o is not None and kit.mine(o) and isinstance(o.data, bpy.types.Image)
    kit.save_image(o.data if mine else _drawing().image(REFERENCE), "refrigerator_front.png")


def page(stage):
    def do():
        if stage == 2:
            kit.show(_reference())       # (framed; a reference cannot be clicked, so it is not left selected)
            kit.say("The drawing stands where the fridge goes, in the References collection. Press Numpad 1 to "
                    "look at it from the front.")
            return
        _reference(rebuild=False)
        kit.show(_fridge(stage))
    return do


def final():
    o = kit.need("Refrigerator", lambda: _fridge(12))
    return [o] + [bpy.data.objects[n] for n in OBJECTS[1:] if n in bpy.data.objects]


def check():
    o = bpy.data.objects["Refrigerator"]
    parts = [bpy.data.objects[n] for n in OBJECTS]
    for p in (o, bpy.data.objects["Refrigerator Freezer Door"], bpy.data.objects["Refrigerator Main Door"]):
        assert [m.type for m in p.modifiers] == ["BEVEL", "SUBSURF"], (p.name, [m.type for m in p.modifiers])
        assert p.modifiers[0].limit_method == "ANGLE" and p.modifiers[1].levels == 2
        assert p.data.materials[0].name == "Fridge Enamel"
    lo, hi = kit.bounds(parts)
    size = hi - lo
    assert abs(size.x - W) < 0.02 and abs(size.z - H) < 0.01 and 0.72 < size.y < 0.80, size
    assert abs(lo.z) < 1e-3, lo.z                                     # standing on its feet on the floor
    # the doors: two pieces with a gap, on the hinge line, inside the body's outline
    _flo, fhi = kit.bounds([bpy.data.objects["Refrigerator Main Door"]])
    flo2, _fhi2 = kit.bounds([bpy.data.objects["Refrigerator Freezer Door"]])
    assert 0.005 < flo2.z - fhi.z < 0.02, (fhi.z, flo2.z)
    hinge = _base() @ Vector((HINGE_X, HINGE_Y, 0))
    for n in ("Refrigerator Freezer Door", "Refrigerator Main Door"):
        p = bpy.data.objects[n]
        assert p.parent == o and (p.matrix_world.translation.xy - hinge.xy).length < 1e-4, n
    # the handles: bent cylinders sharing one mesh, their ends in the door
    a, b = bpy.data.objects["Refrigerator Door Handle"], bpy.data.objects["Refrigerator Freezer Handle"]
    assert a.data == b.data and a.modifiers[0].type == "SIMPLE_DEFORM" and a.modifiers[0].deform_method == "BEND"
    hlo, hhi = kit.bounds([a])
    front = (_base() @ Vector((0, DOOR_FRONT, 0))).y
    assert hhi.y > front + 0.005 and hlo.y < front - 0.04, (hlo.y, hhi.y, front)
    logo = bpy.data.objects["Refrigerator Logo"]
    assert logo.type == "FONT" and logo.data.body == LOGO and logo.data.extrude > 0 and logo.data.bevel_depth > 0
    assert logo.parent.name == "Refrigerator Freezer Door"
    assert all(p.parent is not None for p in parts[1:])
    ref = bpy.data.objects.get(REFERENCE)
    assert ref is not None and ref.empty_display_type == "IMAGE" and ref.data is not None


PAGES = [
    dict(title="What you will make",
         goal="A rounded 1950s-style refrigerator, 75 cm wide, 72 cm deep and 1.62 m tall, in mint enamel with chrome "
              "handles. Block it out from a drawing, round it, then add the doors, hinges, handles, feet and a logo.",
         steps=["Keep your kitchen scene if you made one: the fridge goes in the back left corner, against the walls.",
                "Or start a new file (Ctrl + N > General) and delete the cube: click it, press X and pick Delete.",
                "The pieces go in a collection called Kitchen. If there is none, right-click in the Outliner (top "
                "right) > New Collection.",
                "Double-click the new collection, type Kitchen and press Enter. Click it, so new objects go there.",
                "Hover over the 3D view to look around: middle mouse drag orbits, Shift + middle mouse drag pans and "
                "the mouse wheel zooms.",
                "Numpad 1, 3 and 7 show the front, right side and top views. Numpad . zooms to the selected object."],
         keys=[("Ctrl + N", "new file menu"), ("Click", "select"), ("X", "delete menu"),
               ("Right-click", "context menu"), ("Double-click", "(Outliner) rename"), ("Enter", "confirm"),
               ("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom in and out"), ("Numpad 1 / 3 / 7", "front / right side / top view"),
               ("Numpad .", "zoom to the selection"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="A reference drawing",
         goal="Model from a drawing, not from memory: a front view of the fridge on 10 cm squares. It stands behind "
              "the model, so you can match every edge to it.",
         steps=["Click Save the Reference Image below. It saves the drawing as a PNG in your LayfigureTutorials folder "
                "(References) and copies its path.",
                "Hover over the 3D view, press Numpad 1 (front view), then Shift + A > Image > Reference. In the file "
                "browser, click the path field at the top, press Ctrl + V (paste) and Enter.",
                "Click the blue button at the bottom right to load it. Press F2, name it Refrigerator Reference, "
                "then press M > References (+ New Collection if there is none).",
                "In the sidebar (N) > Item tab: Location X -1.55, Y 1.97, Z 0.9; Rotation X 90, Y 0, Z 0.",
                "Properties editor > Object Data tab (the last tab for an empty): Size 2 (the sheet is 2 m tall), "
                "Depth Default, Opacity ticked at 0.6.",
                "Under Show In, tick Orthographic (the flat views) and Perspective; untick Only Axis Aligned. Object "
                "tab (the orange square) > Visibility: untick Selectable, so you cannot click it by mistake."],
         keys=[("Numpad 1", "front view"), ("Shift + A", "add menu"), ("Ctrl + V", "paste the path"),
               ("Enter", "confirm"), ("F2", "rename"), ("M", "move to a collection"), ("N", "sidebar on and off")],
         note="Any picture works the same way: a photo or a scanned sketch. Measure one known length on it (a door, "
              "a tile) and change Size until that length matches the grid in the front view.",
         actions=[("Save the Reference Image", "IMAGE_DATA", _save_reference)],
         do=page(2)),
    dict(title="Block it out",
         goal="Start with one box the size of the fridge's body, so the proportions are right before any detail. "
              "The doors go in front of it later, so the box is 66 cm deep, standing on 5 cm feet.",
         steps=["Press Shift + A > Mesh > Cube. Press F2 and name it Refrigerator.",
                "In the Item tab: Location X -1.55, Y 1.61, Z 0.835; Dimensions X 0.75, Y 0.66, Z 1.57.",
                "Press Ctrl + A > Scale (Object menu > Apply > Scale), so Scale reads 1, 1, 1 and the size is in "
                "the mesh itself.",
                "Press Alt + Z for X-ray, to see the drawing through the box. In the front view (Numpad 1), its "
                "outline should match the drawing, apart from the rounded top.",
                "Press Numpad 3 for the side view and check the depth on the grid: 66 cm, its back 6 cm off the "
                "kitchen's back wall.",
                "Material tab (the red sphere): click New, name it Fridge Enamel and give it a mint Base Color."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Ctrl + A", "apply menu: Scale"),
               ("Alt + Z", "X-ray on and off"), ("Numpad 1", "front view"), ("Numpad 3", "side view")],
         note="A blockout is the cheapest moment to fix proportions: moving one box is easy, moving a finished "
              "model is not.",
         do=page(3)),
    dict(title="Rounded shoulders",
         goal="Retro fridges have big rounded top corners. Bevel the two top edges that run from front to back, "
              "with a 12 cm radius.",
         steps=["Click the fridge, press Tab for Edit Mode and 2 for edge select.",
                "Click the top left edge that runs from front to back, then Shift + click the top right one.",
                "Press Ctrl + B (bevel) and move the mouse a little. Roll the mouse wheel up to 4 segments, type "
                "0.12 and press Enter.",
                "Or set the numbers afterwards in the Bevel panel at the bottom left: Width 0.12, Segments 4.",
                "Press Tab to go back to Object Mode. In the front view, the shoulders follow the drawing."],
         keys=[("Click", "select"), ("Tab", "Edit Mode on and off"), ("2", "edge select"),
               ("Shift + click", "add to the selection"), ("Ctrl + B", "bevel edges"),
               ("Mouse wheel", "(while bevelling) more or fewer segments"), ("Enter", "confirm"),
               ("Ctrl + Z", "undo"), ("Ctrl + A", "apply menu: Scale")],
         note="If the bevel comes out lopsided or tiny, the object's scale was not applied. Press Ctrl + Z, Tab out, "
              "press Ctrl + A > Scale and bevel again.",
         do=page(4)),
    dict(title="Subdivision makes it soft",
         goal="A Subdivision Surface modifier (it splits every face and smooths the result) turns the faceted "
              "shoulders into one curve. Try it, and see what it does to the rest of the box.",
         steps=["In Object Mode, with the fridge selected, press Ctrl + 2: a Subdivision Surface modifier at level 2.",
                "Open the Object menu (in the header, the bar along the top of the 3D view) > Shade Smooth.",
                "Look at it: the shoulders are smooth, but every other corner has gone soft too, like a bar of soap. "
                "The whole box is a little smaller than the drawing."],
         keys=[("Ctrl + 2", "Subdivision Surface, level 2")],
         note="Subdivision rounds each corner over the distance to the next edge loop (ring of edges). On a plain "
              "box that is the far side of the face, so the rounding spreads over the whole face. The next page "
              "fixes that with support loops.",
         do=page(5)),
    dict(title="Support loops",
         goal="Edge loops close to a corner keep it tight under subdivision. A Bevel modifier placed above the "
              "Subdivision Surface adds them for you, along every sharp edge.",
         steps=["Properties editor > Modifier tab (the blue wrench) > Add Modifier > Generate > Bevel.",
                "Set Amount 0.012 m, Segments 2 and Limit Method Angle (30°).",
                "The Bevel goes below the Subdivision Surface. Open its drop-down arrow (the v in its header) > "
                "Move to First, so it runs before the subdivision.",
                "The edges are crisp again with a small, even roundness, and the shoulders stay smooth."],
         keys=[("Ctrl + Z", "undo")],
         note="The closer the support loops sit to an edge, the tighter the corner: try Amount 0.005 and 0.03.",
         do=page(6)),
    dict(title="The freezer door",
         goal="The doors are separate pieces in front of the body. The small freezer door on top follows the body's "
              "rounded shoulders, 8 mm inside its outline.",
         steps=["Press Shift + A > Mesh > Cube, then F2: Refrigerator Freezer Door. Item tab: Location X -1.55, "
                "Y 1.248, Z 1.386; Dimensions X 0.734, Y 0.06, Z 0.452.",
                "Press Ctrl + A > Scale. Press Tab, then 2, and select its two top edges that run front to back "
                "(click, then Shift + click).",
                "Press Ctrl + B, move the mouse a little and click. In the Bevel panel, set Width 0.112, Segments 4. "
                "Press Tab.",
                "Copy the body's modifiers and colour: click the door, then Shift + click the fridge body (it becomes "
                "the active one). Press Ctrl + L > Copy Modifiers, then Ctrl + L > Link Materials.",
                "Click the door alone and pick Object menu > Shade Smooth.",
                "Keep it with the fridge: click the door, Shift + click the body, then press Ctrl + P > Object."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Ctrl + A", "apply menu: Scale"),
               ("Tab", "Edit Mode on and off"), ("2", "edge select"), ("Click", "select"),
               ("Shift + click", "add to the selection"), ("Ctrl + B", "bevel"),
               ("Ctrl + L", "link / copy menu"), ("Ctrl + P", "parent")],
         note="The active object (the last one clicked, outlined lighter) is the one copied from, and the parent. "
              "A child moves, turns and scales with its parent, so the whole fridge moves with its body.",
         do=page(7)),
    dict(title="The main door",
         goal="The main door fills the rest of the front, with a 1 cm gap below the freezer door. Gaps between "
              "parts are what make them read as separate pieces.",
         steps=["Press Shift + A > Mesh > Cube, then F2: Refrigerator Main Door. Location X -1.55, Y 1.248, Z 0.625; "
                "Dimensions X 0.734, Y 0.06, Z 1.05. Press Ctrl + A > Scale.",
                "Click it, Shift + click the body, then press Ctrl + L > Copy Modifiers and Ctrl + L > Link Materials.",
                "Click it alone and pick Object menu > Shade Smooth.",
                "Click it, Shift + click the body, then press Ctrl + P > Object.",
                "Press Numpad 1 (front view): the door tops line up with the drawing's split, 1.15 m and 1.16 m up."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Ctrl + A", "apply menu: Scale"), ("Click", "select"),
               ("Shift + click", "add to the selection"), ("Ctrl + L", "copy modifiers / link materials"),
               ("Ctrl + P", "parent"), ("Numpad 1", "front view")],
         note="The doors stand 2 mm in front of the body. Faces in exactly the same place flicker (z-fighting) "
              "where both show, so leave a hair of space between parts that touch.",
         do=page(8)),
    dict(title="Hinges, and doors that swing",
         goal="Three chrome hinge barrels on the left edge, where the doors turn. Put each door's origin (its orange "
              "dot) on the hinge line, and it swings open when you rotate it.",
         steps=["Press Shift + A > Mesh > Cylinder; in the panel at the bottom left: Vertices 16, Radius 0.012, Depth "
                "0.07. F2: Refrigerator Hinges. Location X -1.917, Y 1.218, Z 0.16.",
                "Press Tab and A. Press Shift + D, Z, type 0.995 and press Enter (the middle hinge, across the door "
                "gap). Then Shift + D, Z, 0.295, Enter (the top one). Press Tab.",
                "Object menu > Shade Auto Smooth. Material tab: New, name it Chrome, Metallic 1, Roughness 0.06. Add "
                "a Bevel modifier: Amount 0.002 m, Segments 2.",
                "Parent the hinges to the body: click them, Shift + click the body, then Ctrl + P > Object.",
                "Click the hinges and press Shift + S > Cursor to Selected: the 3D cursor goes to the hinge line. "
                "Click each door in turn and pick Object menu > Set Origin > Origin to 3D Cursor.",
                "Try it: click a door, press R, then Z, and move the mouse: it swings on its hinges. Right-click to "
                "cancel."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("A", "select all"),
               ("Shift + D", "duplicate"), ("Z", "(while moving or rotating) Z axis only"), ("Enter", "confirm"),
               ("Click", "select"), ("Shift + click", "add to the selection"), ("Ctrl + P", "parent"),
               ("Shift + S", "snap menu: Cursor to Selected"), ("R", "rotate"), ("Right-click", "cancel")],
         note="Objects rotate and scale around their origin. Shift + S > Cursor to World Origin puts the cursor back "
              "afterwards, so the next object you add appears in the middle.",
         do=page(9)),
    dict(title="Chrome handles: bent cylinders",
         goal="Each door gets a chrome handle that bows out from it: a thin cylinder bent into an arc by a Simple "
              "Deform modifier. The freezer's handle is a linked copy of the main one.",
         steps=["Press Shift + A > Mesh > Cylinder: Vertices 16, Radius 0.011, Depth 0.28. F2: Refrigerator Door "
                "Handle. Location X -1.25, Y 1.176, Z 0.95.",
                "Press Tab, hover over a long side edge and press Ctrl + R. Click, then right-click so the loop stays "
                "in the middle. In the Loop Cut and Slide panel (bottom left), set Number of Cuts 15. Press Tab.",
                "Add Modifier > Deform > Simple Deform: Bend, Angle 90, Axis X. The ends curl back into the door.",
                "Object menu > Shade Auto Smooth. Material: Chrome (the sphere button left of New lists your "
                "materials).",
                "Parent it to the main door: click the handle, Shift + click the door, then Ctrl + P > Object.",
                "Click the handle alone and press Alt + D (a linked duplicate: it shares the mesh), Z, 0.36, Enter. "
                "F2: Refrigerator Freezer Handle; parent it to the freezer door."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("Ctrl + R", "loop cut"),
               ("Click", "place the loop; select"), ("Right-click", "keep the loop in the middle"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent"), ("Alt + D", "linked duplicate"),
               ("Z", "(while moving) up and down only"), ("Enter", "confirm")],
         note="Bending needs edges to bend: without the 15 loops, the cylinder has nothing between its ends and "
              "stays straight.",
         do=page(10)),
    dict(title="Feet",
         goal="Four short rubber feet lift the fridge 5 cm off the floor. Make one, then duplicate it in Edit Mode "
              "so all four are one object.",
         steps=["Press Shift + A > Mesh > Cylinder: Vertices 16, Radius 0.022, Depth 0.05. F2: Refrigerator Feet. "
                "Location X -1.86, Y 1.34, Z 0.025.",
                "Press Tab and A. Press Shift + D, X, type 0.62 and press Enter: a second foot.",
                "Press A, then Shift + D, Y, 0.54, Enter: four feet. Press Tab.",
                "Object menu > Shade Auto Smooth. Add a Bevel modifier: Amount 0.004 m, Segments 2.",
                "Material: New, name it Rubber (nearly black, Roughness 0.8). Parent the feet to the body (click, "
                "Shift + click the body, Ctrl + P > Object).",
                "Press Numpad 1 (front view): the feet stand on the drawing's floor line and meet the body's "
                "underside."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("A", "select all"),
               ("Shift + D", "duplicate"), ("X / Y", "(while moving) only along that axis"), ("Enter", "confirm"),
               ("Click", "select"), ("Shift + click", "add to the selection"), ("Ctrl + P", "parent"),
               ("Numpad 1", "front view"), ("Alt + Z", "X-ray on and off"), ("Mouse wheel", "zoom in and out")],
         note="Parts that should touch must really touch: look along the floor in the front view with X-ray "
              "(Alt + Z), and zoom in. A foot floating a millimetre above the floor casts no contact shadow.",
         do=page(11)),
    dict(title="A logo",
         goal="An invented brand name in chrome letters on the freezer door: a Text object, given depth with Extrude "
              "and rounded with Bevel.",
         steps=["Press Shift + A > Text. Press Tab to edit it, then Backspace four times to delete 'Text'. Type "
                "Frostella and press Tab.",
                "F2: Refrigerator Logo. Item tab: Location X -1.58, Y 1.2165, Z 1.40; Rotation X 90.",
                "Object Data tab (the 'a' icon) > Paragraph > Alignment: Horizontal Center, Vertical Middle. Font > "
                "Transform: Size 0.08.",
                "Geometry: Extrude 0.002 m; its Bevel: Round, Depth 0.0008 m, Resolution 2.",
                "Material: Chrome. Parent it to the freezer door (click the logo, Shift + click the door, Ctrl + P > "
                "Object), so it swings with it."],
         keys=[("Shift + A", "add menu"), ("Tab", "edit the text / back"), ("Backspace", "delete a letter"),
               ("F2", "rename"), ("Click", "select"), ("Shift + click", "add to the selection"),
               ("Ctrl + P", "parent")],
         note="Text stays editable: press Tab to change the words at any time. Object menu > Convert > Mesh makes "
              "the letters real geometry, once the words are final.",
         do=page(12)),
    dict(title="Finished",
         goal="That is the refrigerator: a blockout matched to a drawing and rounded with bevels and support loops. "
              "Its parts fit together and move like the real thing.",
         steps=["Check the hinges: click a door, press R, then Z, and move the mouse. Right-click to cancel.",
                "Press Z > Material Preview to see the enamel and chrome.",
                "Try a variation: give Fridge Enamel another Base Color (cream, red, sky blue). Or make the freezer "
                "door taller, or add a third handle for a side-by-side model."],
         keys=[("Shift + A", "add menu"), ("Ctrl + A", "apply menu: Scale"), ("Alt + Z", "X-ray on and off"),
               ("Ctrl + B", "bevel edges"), ("Ctrl + 2", "Subdivision Surface, level 2"),
               ("Ctrl + L", "copy modifiers and materials"), ("Ctrl + P", "parent"), ("Alt + D", "linked duplicate"),
               ("R", "rotate"), ("Z", "shading menu; while rotating, Z axis")],
         note="Move the whole fridge by its body: the doors, hinges, handles, feet and logo are all its children."),
]
