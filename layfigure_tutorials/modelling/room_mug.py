"""3. A mug, a floor lamp, a chest of drawers, shelves with books, and picture frames for the study room.

Teaches: edge loops on a cylinder; inset and extrude to hollow a shape; bevelling edge loops as support for
Subdivision Surface; a handle from two faces with Bridge Edge Loops; an open cone with Solidify; inset and extrude
for a plinth and drawer fronts; loop cuts dividing a face into drawers; duplicates in Edit Mode (knobs, brackets,
books); moving an edge onto another and Merge by Distance; L to select a linked part and colour it; frames made of
an extruded plane with two insets.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import kit, layout, room_shell, room_sofa

KEY = "room_mug"
TITLE = "3. Mug, lamp, drawers and shelves"
OBJECTS = ["Mug", "Floor Lamp", "Floor Lamp Pole", "Floor Lamp Shade", "Chest of Drawers", "Chest of Drawers Knobs",
           "Shelves", "Shelves Brackets", "Books", "Picture Frames"]
COLL = "Study Room"
WALL = layout.ROOM_SIZE / 2          # the inside of the back wall (y) and of the left wall (-x)

# -- the mug: 8 cm across, 10 cm tall, on the coffee table -----------------------------------------------------------
MUG_R, MUG_H, MUG_WALL, MUG_FLOOR, MUG_BEVEL = 0.04, 0.10, 0.005, 0.01, 0.002
MUG_ROWS = (0.02, 0.04, 0.06, 0.08)     # Ctrl + R, 4 cuts
STUB, BRIDGE_CUTS, BRIDGE_SMOOTH = 0.01, 8, 1.0
# -- the floor lamp, in the back left corner ---------------------------------------------------------------------
LAMP_BASE_R, LAMP_BASE_H = 0.15, 0.03
POLE_R, POLE_TOP = 0.012, 1.45
SHADE_R1, SHADE_R2, SHADE_H, SHADE_Z = 0.22, 0.13, 0.28, 1.42     # SHADE_Z: its middle
# -- the chest of drawers, against the back wall ---------------------------------------------------------------------
CHEST_W, CHEST_D, CHEST_TOP, PLINTH, PLINTH_IN = 0.9, 0.45, 0.80, 0.05, 0.03
DRAWER_GAP, DRAWER_OUT = 0.02, 0.012
KNOB_R, KNOB_FLAT = 0.018, 0.7
# -- the shelves: two planks on the back wall, above the chest -------------------------------------------------------
PLANK_W, PLANK_D, PLANK_T, SHELF_GAP = 1.0, 0.19, 0.025, 0.40
BRACKET_T, BRACKET = 0.02, 0.15
BRACKET_X = 0.35                        # either side of the middle
# -- the picture frames: on the left wall, above the sofa ------------------------------------------------------------
FRAME_W, FRAME_H, FRAME_DEPTH, FRAME_BORDER, FRAME_RECESS, FRAME_MAT = 0.4, 0.5, 0.03, 0.04, 0.02, 0.05
FRAME_A, FRAME_STEP = -0.27, 0.55       # frame A's middle, from the object's origin; B is a copy this far along
LAST = 11
# the first knob, from the chest's origin: the top left drawer's middle, 1 cm in front of its face (the flattened
# knob is 2.5 cm deep, so its back sinks a little into the drawer)
KNOB_AT = (-CHEST_W / 4, -CHEST_D / 2 - DRAWER_OUT - 0.01, PLINTH + (CHEST_TOP - PLINTH) * 5 / 6)


def _coll():
    return kit.collection(COLL)


def _spot(key):
    x, y, z, turn = layout.ROOM[key]
    return (x, y, z), math.radians(turn)


def _verts(geom):
    return [v for v in geom if isinstance(v, bmesh.types.BMVert)]


def _extrude(bm, faces, vec):
    """E: extrude faces (as one region) and move them by vec; the old faces go, as with Blender's own E."""
    ext = bmesh.ops.extrude_face_region(bm, geom=faces)
    bmesh.ops.translate(bm, verts=_verts(ext["geom"]), vec=vec)
    bmesh.ops.delete(bm, geom=faces, context="FACES")
    bm.normal_update()
    return [f for f in ext["geom"] if isinstance(f, bmesh.types.BMFace)]


def _box(bm, loc, dims):
    return bmesh.ops.create_cube(bm, size=1.0, matrix=kit.matrix(loc, scale=dims))["verts"]


def _cut(bm, co, no):
    """A loop cut, as a plane through the mesh."""
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no)


def _bevel_finish(o, width, segments=2):
    kit.mod(o, "BEVEL", width=width, segments=segments, limit_method="ANGLE", harden_normals=True)
    kit.shade(o, True)


# -- the mug ------------------------------------------------------------------------------------------------------
def _handle_faces(bm, heights):
    """The two side faces for the handle: in the column facing +X (the one just below the X axis), at these
    heights."""
    side = [f for f in bm.faces if abs(f.normal.z) < 0.1]
    centre = {f: f.calc_center_median() for f in side}
    best = max(side, key=lambda f: (round(centre[f].x, 5), -centre[f].y))
    angle = math.atan2(centre[best].y, centre[best].x)
    column = [f for f in side if abs(math.atan2(centre[f].y, centre[f].x) - angle) < 1e-3]
    return [min(column, key=lambda f: abs(centre[f].z - h)) for h in heights]


def _bridge(bm, faces):
    """Bridge Edge Loops on two faces, as the operator does it (Number of Cuts, Blend Surface, Smoothness): the
    faces go, their loops are joined, and the joining edges are cut along a curve."""
    edges = list({e for f in faces for e in f.edges})
    bmesh.ops.delete(bm, geom=faces, context="FACES_ONLY")
    joined = bmesh.ops.bridge_loops(bm, edges=edges)["edges"]
    bmesh.ops.subdivide_edgering(bm, edges=[e for e in joined if e not in edges], interp_mode="SURFACE",
                                 smooth=BRIDGE_SMOOTH, cuts=BRIDGE_CUTS, profile_shape="SMOOTH",
                                 profile_shape_factor=0.0)


def _mug(stage):
    """2 a cylinder with four edge loops, subdivided; 3 hollowed (inset, extrude down) with bevelled rim and base
    loops; 4 the handle: two faces extruded a little and bridged, the mug turned."""
    def build():
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=MUG_R, radius2=MUG_R, depth=MUG_H,
                              matrix=Matrix.Translation((0, 0, MUG_H / 2)))
        for z in MUG_ROWS:
            _cut(bm, (0, 0, z), (0, 0, 1))
        bm.normal_update()
        if stage >= 3:
            top = next(f for f in bm.faces if f.normal.z > 0.5)
            bottom = next(f for f in bm.faces if f.normal.z < -0.5)
            rim_out = list(top.edges)
            bmesh.ops.inset_region(bm, faces=[top], thickness=MUG_WALL, use_even_offset=True)
            rim_in = list(top.edges)
            floor = next(f for f in _extrude(bm, [top], (0, 0, -(MUG_H - MUG_FLOOR))) if len(f.verts) > 4)
            loops = rim_out + rim_in + list(floor.edges) + list(bottom.edges)
            bmesh.ops.bevel(bm, geom=loops, offset=MUG_BEVEL, offset_type="OFFSET", segments=2, profile=0.5,
                            affect="EDGES", clamp_overlap=True)
        if stage >= 4:
            bm.normal_update()
            pair = _handle_faces(bm, (MUG_ROWS[0] + 0.01, MUG_ROWS[2] + 0.01))
            out = pair[0].normal.copy()
            stubs = _extrude(bm, pair, out * STUB)
            _bridge(bm, sorted((f for f in stubs if f.normal.dot(out) > 0.99), key=lambda f: f.calc_center_median().z))
        where, turn = _spot("Mug")
        o = kit.mesh_object("Mug", bm, _coll(), location=where, rotation=(0, 0, turn if stage >= 4 else 0.0))
        kit.paint(o, "Coral")
        kit.mod(o, "SUBSURF", levels=2, render_levels=2)
        kit.shade(o, True)
        return o
    return kit.put("Mug", build)


# -- the floor lamp -------------------------------------------------------------------------------------------------
def _lamp(stage):
    def build():
        where, _turn = _spot("Floor Lamp")
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=LAMP_BASE_R, radius2=LAMP_BASE_R,
                              depth=LAMP_BASE_H, matrix=Matrix.Translation((0, 0, LAMP_BASE_H / 2)))
        base = kit.mesh_object("Floor Lamp", bm, _coll(), location=where)
        kit.paint(base, "Black")
        _bevel_finish(base, 0.008, 3)

        def pole():
            bm = bmesh.new()
            h = POLE_TOP - LAMP_BASE_H
            bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=POLE_R, radius2=POLE_R, depth=h)
            o = kit.mesh_object("Floor Lamp Pole", bm, _coll(), location=(0, 0, LAMP_BASE_H + h / 2), parent=base)
            kit.paint(o, "Black")
            _bevel_finish(o, 0.003)
            return o

        def shade():
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=False, segments=32, radius1=SHADE_R1, radius2=SHADE_R2, depth=SHADE_H)
            o = kit.mesh_object("Floor Lamp Shade", bm, _coll(), location=(0, 0, SHADE_Z), parent=base)
            kit.paint(o, "Linen")
            kit.mod(o, "SOLIDIFY", thickness=0.004)
            _bevel_finish(o, 0.0015)
            return o
        kit.put("Floor Lamp Pole", pole)
        kit.put("Floor Lamp Shade", shade)
        return base
    return kit.put("Floor Lamp", build)


# -- the chest of drawers -----------------------------------------------------------------------------------------
def _chest(stage):
    """6 the body on a recessed plinth, cut into six drawers by loop cuts; 7 each drawer inset and pushed out,
    and the knobs."""
    def build():
        where, _turn = _spot("Chest of Drawers")
        body_h = CHEST_TOP - PLINTH
        bm = bmesh.new()
        _box(bm, (0, 0, PLINTH + body_h / 2), (CHEST_W, CHEST_D, body_h))
        bm.normal_update()
        bottom = next(f for f in bm.faces if f.normal.z < -0.5)
        bmesh.ops.inset_region(bm, faces=[bottom], thickness=PLINTH_IN, use_even_offset=True)
        _extrude(bm, [bottom], (0, 0, -PLINTH))
        for k in (1, 2):
            _cut(bm, (0, 0, PLINTH + body_h * k / 3), (0, 0, 1))
        _cut(bm, (0, 0, 0), (1, 0, 0))
        if stage >= 7:
            bm.normal_update()
            fronts = [f for f in bm.faces if f.normal.y < -0.5 and f.calc_center_median().z > PLINTH + 1e-4]
            bmesh.ops.inset_individual(bm, faces=fronts, thickness=DRAWER_GAP, use_even_offset=True)
            for f in fronts:
                _extrude(bm, [f], (0, -DRAWER_OUT, 0))
        o = kit.mesh_object("Chest of Drawers", bm, _coll(), location=where)
        kit.paint(o, "Warm White")
        _bevel_finish(o, 0.004)
        if stage >= 7:
            _knobs(o)
        return o
    return kit.put("Chest of Drawers", build)


def _knobs(chest):
    body_h = CHEST_TOP - PLINTH
    first = Vector(KNOB_AT)

    def build():
        bm = bmesh.new()
        for col in (0, 1):
            for row in (0, 1, 2):
                m = kit.matrix((col * CHEST_W / 2, 0, -row * body_h / 3), scale=(1, KNOB_FLAT, 1))
                bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=KNOB_R, matrix=m)
        o = kit.mesh_object("Chest of Drawers Knobs", bm, _coll(), location=first, parent=chest)
        kit.paint(o, "Steel")
        kit.shade(o, True)
        return o
    return kit.put("Chest of Drawers Knobs", build)


# -- the shelves --------------------------------------------------------------------------------------------------
def _shelves(stage):
    def build():
        where, _turn = _spot("Shelves")
        bm = bmesh.new()
        for k in (0, 1):
            _box(bm, (0, 0, k * SHELF_GAP - PLANK_T / 2), (PLANK_W, PLANK_D, PLANK_T))
        o = kit.mesh_object("Shelves", bm, _coll(), location=where)
        kit.paint(o, "Wood")
        _bevel_finish(o, 0.003)
        _brackets(o)
        return o
    return kit.put("Shelves", build)


def _brackets(shelves):
    """A thin box under the plank, its bottom front edge moved onto the bottom back edge and the doubled
    vertices merged: a wedge. Then copies."""
    back = WALL - layout.ROOM["Shelves"][1] - 0.005           # 5 mm off the wall, like the planks
    first = Vector((-BRACKET_X, back - BRACKET / 2, -PLANK_T - BRACKET / 2))

    def build():
        bm = bmesh.new()
        _box(bm, (0, 0, 0), (BRACKET_T, BRACKET, BRACKET))
        low_front = [v for v in bm.verts if v.co.y < 0 and v.co.z < 0]
        bmesh.ops.translate(bm, verts=low_front, vec=(0, BRACKET, 0))
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
        one = bm.verts[:] + bm.edges[:] + bm.faces[:]
        for dx, dz in ((2 * BRACKET_X, 0), (0, SHELF_GAP), (2 * BRACKET_X, SHELF_GAP)):
            copy = bmesh.ops.duplicate(bm, geom=one)["geom"]
            bmesh.ops.translate(bm, verts=_verts(copy), vec=(dx, 0, dz))
        o = kit.mesh_object("Shelves Brackets", bm, _coll(), location=first, parent=shelves)
        kit.paint(o, "Black")
        _bevel_finish(o, 0.002)
        return o
    return kit.put("Shelves Brackets", build)


# -- the books ----------------------------------------------------------------------------------------------------
BOOK_COLOURS = ("Navy", "Coral", "Mustard", "Teal", "Cream", "Sage", "Pink")
# the bottom shelf's row, left to right: (thickness, height, depth)
_ROW = [(0.03, 0.22, 0.16), (0.034, 0.24, 0.17), (0.026, 0.2, 0.15), (0.04, 0.23, 0.17), (0.03, 0.21, 0.16),
        (0.028, 0.19, 0.15), (0.036, 0.24, 0.17)]
LEAN = 18.0                     # degrees: the last book on the bottom shelf leans on its neighbour


def _book_list():
    """(shelf, x of the left side, thickness (x), height (z), depth (y), colour slot, lean in degrees)."""
    books, x = [], -0.45
    for i, (t, h, d) in enumerate(_ROW):                       # the bottom shelf: a row from the left
        books.append((0, x, t, h, d, i % len(BOOK_COLOURS), 0.0))
        x += t + 0.002
    t, h, d = 0.03, 0.22, 0.16                                 # leaning left, its top corner on the last book's side
    books.append((0, x - 0.002 + h * math.sin(math.radians(LEAN)), t, h, d, 2, LEAN))
    x = 0.12                                                   # the top shelf: four from the middle...
    for i, (t, h, d) in enumerate(_ROW[1:5]):
        books.append((1, x, t, h, d, (i + 3) % len(BOOK_COLOURS), 0.0))
        x += t + 0.002
    books.append((1, -0.42, 0.22, 0.035, 0.16, 0, 0.0))       # ...and two lying flat on the left, one on the other
    books.append((1, -0.41, 0.2, 0.03, 0.15, 6, 0.0))
    return books


def _books(stage):
    def build():
        where, _turn = _spot("Books")
        bm = bmesh.new()
        back = WALL - layout.ROOM["Books"][1] - 0.01         # pushed to the back of the shelf, 1 cm off the wall
        under = 0.0                                            # the lying pile: each book on the one below
        for shelf, x, t, h, d, colour, lean in _book_list():
            z = shelf * SHELF_GAP
            if h < 0.05:                                       # a book lying flat (its "height" is its thickness)
                z += under
                under += h
            verts = _box(bm, (x + t / 2, back - d / 2, z + h / 2), (t, d, h))
            if lean:                                           # tipped over to the left on its bottom left edge
                bmesh.ops.rotate(bm, verts=verts, cent=(x, 0, z), matrix=Matrix.Rotation(math.radians(-lean), 3, "Y"))
            for f in {f for v in verts for f in v.link_faces}:
                f.material_index = colour
        o = kit.mesh_object("Books", bm, _coll(), location=where)
        kit.paint(o, *BOOK_COLOURS)
        _bevel_finish(o, 0.0015)
        return o
    return kit.put("Books", build)


# -- the picture frames -------------------------------------------------------------------------------------------
FRAME_TURN = (0.0, math.radians(90), 0.0)      # a plane turned to stand on the left wall, facing the room (+X)


def _frames(stage):
    """A plane on the wall, extruded 3 cm; its face inset for the frame and pushed back; inset again for the mat;
    a loop cut across the picture. Frame B is a copy turned a quarter turn. Built in the wall's own directions
    (X out of the wall, Y along it, Z up), then turned to the object's rotation."""
    def build():
        _x, y, z, _turn = layout.ROOM["Picture Frames"]
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5,
                              matrix=Matrix.Translation((0, FRAME_A, 0)) @ Matrix.Rotation(math.radians(90), 4, "Y")
                              @ kit.matrix(scale=(FRAME_H, FRAME_W, 1)))
        face = bm.faces[:][0]
        sides = _extrude(bm, [face], (FRAME_DEPTH, 0, 0))
        front = next(f for f in sides if f.calc_center_median().x > FRAME_DEPTH - 1e-6 and len(f.verts) == 4
                     and abs(f.normal.x) > 0.5)
        bmesh.ops.inset_region(bm, faces=[front], thickness=FRAME_BORDER, use_even_offset=True)
        recess = _extrude(bm, [front], (-FRAME_RECESS, 0, 0))
        picture = next(f for f in recess if abs(f.normal.x) > 0.5)
        mat = bmesh.ops.inset_region(bm, faces=[picture], thickness=FRAME_MAT, use_even_offset=True)["faces"]
        for f in mat:
            f.material_index = 1
        picture.material_index = 2
        _cut(bm, (0, 0, 0), (0, 0, 1))                                    # across the picture: sky and hills
        for f in bm.faces:
            if f.material_index == 2 and f.calc_center_median().z < 0:
                f.material_index = 3
        a = bm.verts[:] + bm.edges[:] + bm.faces[:]
        b = bmesh.ops.duplicate(bm, geom=a)["geom"]
        centre = Vector((FRAME_DEPTH / 2, FRAME_A, 0))
        bmesh.ops.rotate(bm, verts=_verts(b), cent=centre, matrix=Matrix.Rotation(math.radians(90), 3, "X"))
        bmesh.ops.translate(bm, verts=_verts(b), vec=(0, FRAME_STEP, 0))
        for f in b:
            if isinstance(f, bmesh.types.BMFace) and f.material_index in (2, 3):
                f.material_index += 2                                     # its own two colours
        bmesh.ops.transform(bm, verts=bm.verts[:], matrix=Matrix.Rotation(math.radians(-90), 4, "Y"))
        o = kit.mesh_object("Picture Frames", bm, _coll(), location=(-WALL, y, z), rotation=FRAME_TURN)
        kit.paint(o, "Dark Wood", "Warm White", "Sky", "Sage", "Coral", "Mustard")
        _bevel_finish(o, 0.002)
        return o
    return kit.put("Picture Frames", build)


# -- the pages ----------------------------------------------------------------------------------------------------
PIECES = [("Mug", _mug, (2, 3, 4)), ("Floor Lamp", _lamp, (5,)), ("Chest of Drawers", _chest, (6, 7)),
          ("Shelves", _shelves, (8,)), ("Books", _books, (9,)), ("Picture Frames", _frames, (10,))]


def _build(stage):
    """Everything this tutorial has made by the end of page `stage`; the pieces this page works on are built
    again, the others only when they are missing. The mug needs the coffee table (part 2) to stand on, the
    shelves, books and frames the room's walls (part 1): those are built too when they are missing."""
    if stage >= 2:
        room_sofa.coffee_table()
    if stage >= 8 and bpy.data.objects.get("Room") is None:
        room_shell.final()
    shown = None
    for name, fn, pages in PIECES:
        if stage < pages[0]:
            continue
        if stage in pages:
            shown = fn(stage)
        else:
            kit.need(name, lambda fn=fn, s=max(p for p in pages if p <= stage): fn(s))
    return shown


def page(stage):
    def do():
        shown = _build(stage)
        kit.show(shown if shown is not None else bpy.data.objects.get("Room"))
    return do


def final():
    _build(LAST)
    return [bpy.data.objects[n] for n in OBJECTS]


def check():
    def size(objs):
        lo, hi = kit.bounds(objs)
        return lo, hi, hi - lo
    mug = bpy.data.objects["Mug"]
    lo, hi, s = size([mug])
    assert [m.type for m in mug.modifiers] == ["SUBSURF"], [m.type for m in mug.modifiers]
    assert abs(lo.z - layout.ROOM["Mug"][2]) < 1e-3 and abs(s.z - MUG_H) < 2e-3, (lo.z, s.z)   # on the table top
    dg = bpy.context.evaluated_depsgraph_get()
    box = [Vector(c) for c in mug.evaluated_get(dg).bound_box]                  # (its own axes)
    across = Vector(map(max, *box)) - Vector(map(min, *box))
    assert 0.11 < across.x < 0.13 and abs(across.y - 2 * MUG_R) < 2e-3, across  # 8 cm across, a 4 cm handle
    bm = bmesh.new()
    bm.from_mesh(mug.data)
    assert all(e.is_manifold for e in bm.edges), "the mug is one closed surface, handle and all"
    bm.free()
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromObject(mug, dg)
    down = tree.ray_cast(Vector((0, 0, 0.2)), Vector((0, 0, -1)), 1.0)[0]   # (object space) into the mug
    assert down is not None and abs(down.z - MUG_FLOOR) < 2e-3, down          # it is hollow, with a floor
    lamp = [bpy.data.objects[n] for n in ("Floor Lamp", "Floor Lamp Pole", "Floor Lamp Shade")]
    assert all(o.parent == lamp[0] for o in lamp[1:])
    lo, hi, s = size(lamp)
    assert abs(lo.z) < 1e-3 and abs(hi.z - (SHADE_Z + SHADE_H / 2)) < 0.01 and abs(s.x - 2 * SHADE_R1) < 0.02, (lo, hi)
    assert [m.type for m in lamp[2].modifiers] == ["SOLIDIFY", "BEVEL"]
    chest = bpy.data.objects["Chest of Drawers"]
    knobs = bpy.data.objects["Chest of Drawers Knobs"]
    lo, hi, s = size([chest])
    assert abs(hi.z - CHEST_TOP) < 1e-3 and abs(lo.z) < 1e-3 and abs(s.x - CHEST_W) < 1e-3, (lo, hi)
    assert hi.y < WALL and abs(s.y - (CHEST_D + DRAWER_OUT)) < 1e-3, (hi.y, s.y)
    assert knobs.parent == chest and len(knobs.data.vertices) == 6 * (16 * 7 + 2)
    klo, khi, _s = size([knobs])
    assert khi.y > lo.y and klo.y < lo.y, "the knobs sit on the drawer fronts"
    shelves, brackets = bpy.data.objects["Shelves"], bpy.data.objects["Shelves Brackets"]
    assert brackets.parent == shelves and len(brackets.data.vertices) == 4 * 6, len(brackets.data.vertices)
    assert len(brackets.data.polygons) == 4 * 5                             # wedges: the doubles were merged
    lo, hi, s = size([shelves, brackets])
    assert WALL - 0.01 < hi.y < WALL and abs(hi.z - (layout.ROOM["Shelves"][2] + SHELF_GAP)) < 1e-3, (lo, hi)
    books = bpy.data.objects["Books"]
    assert len(books.data.materials) == len(BOOK_COLOURS) and len(books.data.vertices) == 8 * len(_book_list())
    lo, hi, s = size([books])
    assert abs(lo.z - layout.ROOM["Books"][2]) < 1e-3 and hi.y < WALL, (lo, hi)     # standing on the bottom shelf
    frames = bpy.data.objects["Picture Frames"]
    lo, hi, s = size([frames])
    assert abs(lo.x + WALL) < 1e-4 and abs(s.x - FRAME_DEPTH) < 1e-3, (lo.x, s.x)   # on the wall, 3 cm deep
    assert abs(s.y - (FRAME_STEP + FRAME_W / 2 + FRAME_H / 2)) < 1e-3 and abs(s.z - FRAME_H) < 1e-3, s
    used = {p.material_index for p in frames.data.polygons}
    assert used == set(range(6)), used


def _v(t):
    return ", ".join(f"{c:g}" for c in t)


MUG_AT = layout.ROOM["Mug"]
LAMP_AT = layout.ROOM["Floor Lamp"]
CHEST_AT = layout.ROOM["Chest of Drawers"]
SHELF_AT = layout.ROOM["Shelves"]
FRAMES_AT = layout.ROOM["Picture Frames"]
BRACKET_AT = (SHELF_AT[0] - BRACKET_X, round(WALL - 0.005 - BRACKET / 2, 4),
              round(SHELF_AT[2] - PLANK_T - BRACKET / 2, 4))
BOOK_AT = (SHELF_AT[0] - 0.435, round(WALL - 0.01 - 0.08, 4), SHELF_AT[2])     # the first book, 3 x 16 x 22 cm

PAGES = [
    dict(title="What you will make",
         goal="The small things that make the study room lived in: a mug, a floor lamp, a chest of drawers, shelves "
              "with books and two pictures. Each is a simple shape changed with a few edit tools: edge loops, inset, "
              "extrude, bridge, duplicate.",
         steps=["Keep the room from parts 1 and 2, or start a new file: press Ctrl + N > General.",
                "Without them, Do It for Me adds what a piece needs. The mug gets the coffee table (part 2); the "
                "shelves and pictures get the room (part 1).",
                "Small pieces are easier to work on alone. Select one and press Numpad / (Local View: only it is "
                "shown). Numpad / again brings everything back.",
                "New to Blender? Part 1 shows the screen and the basic keys: Tab for Edit Mode; G, R and S to move, "
                "rotate and scale.",
                "After G, R or S, press X, Y or Z to lock to one axis, and type a number for an exact amount."],
         keys=[("Ctrl + N", "new file"), ("Numpad /", "Local View on and off"), ("Tab", "Edit Mode on and off"),
               ("G / R / S", "move / rotate / scale"), ("X / Y / Z", "(after G, R or S) one axis"),
               ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me. Leave Local "
              "View before you click it, so you see what it made."),
    dict(title="Mug: a cylinder with edge loops",
         goal="The mug starts as a cylinder 8 cm across and 10 cm tall. Edge loops (rings of edges) round it give the "
              "faces you need later for the handle.",
         steps=["Press Shift + A (add menu) > Mesh > Cylinder. In the Add Cylinder panel (F9): Vertices 16, Radius "
                f"{MUG_R:g}, Depth {MUG_H:g}, Location {_v(MUG_AT[:3])} (on the coffee table). Name it Mug (F2).",
                f"Press Tab, A (select all), then G, Z, {MUG_H / 2:g}, Enter: the mug sits on the table, and its "
                "origin is at its base.",
                "Press Ctrl + R (loop cut) over one of the upright edges. Roll the mouse wheel to 4 cuts (or set "
                "Number of Cuts 4 in the panel). Click, then right-click: four rings, 2 cm apart.",
                "Press Tab. Press Ctrl + 2 (Subdivision Surface, level 2), then Object > Shade Smooth. Material tab: "
                "New, called Coral.",
                "Look: the subdivided mug has a domed top and a rounded bottom. The next page fixes that."],
         keys=[("Shift + A", "add menu"), ("F9", "last action's settings"), ("F2", "rename"),
               ("Tab", "Edit Mode on and off"), ("A", "select all"), ("G", "move"), ("Z", "(while moving) only Z"),
               ("Enter", "confirm"), ("Ctrl + R", "loop cut"), ("Mouse wheel", "(during a loop cut) more cuts"),
               ("Click", "place the cut"), ("Right-click", "leave it in the middle"),
               ("Ctrl + 2", "Subdivision Surface, level 2")],
         note="Subdivision rounds a shape more where its loops are far apart. Rings close to an edge (support loops) "
              "keep it crisp; here the top and bottom edges have nothing near them yet.",
         do=page(2)),
    dict(title="Mug: hollow it and round the rim",
         goal="Inset the top face and push it down inside: the mug is hollow, with a 5 mm wall. Then bevel the rim "
              "and the base, so Subdivision gives them a small, crisp roundness.",
         steps=[f"Press Tab, then 3 (face select), and click the top face. Press I (inset), {MUG_WALL:g}, Enter: a 5 "
                "mm ring for the rim.",
                f"Press E (extrude), {-(MUG_H - MUG_FLOOR):g}, Enter: the middle goes down "
                f"{(MUG_H - MUG_FLOOR) * 100:g} cm, leaving a 1 cm thick bottom.",
                "Press 2 (edge select). Alt + click the outer edge of the rim to select its whole loop. Shift + Alt + "
                "click its inner edge to add that loop.",
                "Shift + Alt + click the edge round the inside bottom (orbit to see in, or use X-ray: Alt + Z). Then "
                "Shift + Alt + click the edge round the outside bottom.",
                f"Press Ctrl + B (bevel), type {MUG_BEVEL:g}, roll the mouse wheel to 2 segments (or set Segments 2 in "
                "the panel) and press Enter.",
                "Press Tab: the rim is round and the base flat."],
         keys=[("Tab", "Edit Mode on and off"), ("3", "face select"), ("Click", "select"), ("I", "inset"),
               ("Enter", "confirm"), ("E", "extrude (minus goes the other way)"), ("2", "edge select"),
               ("Alt + click", "select a whole loop"), ("Shift + Alt + click", "add a loop"),
               ("Alt + Z", "X-ray (see through)"), ("Ctrl + B", "bevel edges"),
               ("Mouse wheel", "(during a bevel) segments"), ("Ctrl + Z", "undo"), ("Alt + A", "select nothing")],
         note="If Ctrl + B makes a mess, the selection had more than the four loops in it. Press Ctrl + Z, then Alt + "
              "A, and select again.",
         do=page(3)),
    dict(title="Mug: a handle with Bridge Edge Loops",
         goal="Two faces on the side become a handle: pull them out a little, then bridge them with a curved tube.",
         steps=["Press Tab, then 3 (face select). Count the 2 cm bands from the bottom, not the thin bevel strips.",
                "On the side facing right, click a face in the second band. Shift + click the one straight above it, "
                "in the fourth band.",
                f"Press E, {STUB:g}, Enter: two short stubs.",
                f"Press Ctrl + E (Edge menu) > Bridge Edge Loops. In its panel: Number of Cuts {BRIDGE_CUTS}, "
                f"Interpolation Blend Surface, Smoothness {BRIDGE_SMOOTH:g}. A round handle joins them.",
                f"Press Tab. In the sidebar (N), Item tab, set Rotation Z {MUG_AT[3]:g} to turn the handle round a "
                "little."],
         keys=[("Tab", "Edit Mode on and off"), ("3", "face select"), ("Click", "select"),
               ("Shift + click", "add to the selection"), ("E", "extrude"), ("Enter", "confirm"),
               ("Ctrl + E", "edge menu"), ("N", "sidebar")],
         note="Handle too long or too flat? Change Smoothness or Number of Cuts in the panel straight away: the panel "
              "closes once you do anything else.",
         do=page(4)),
    dict(title="A floor lamp",
         goal="A lamp in the back left corner: a heavy round base, a thin upright pole and an open shade. The shade "
              "is a cone with no caps, given a thickness by Solidify.",
         steps=[f"Press Shift + A > Mesh > Cylinder: Vertices 32, Radius {LAMP_BASE_R:g}, Depth {LAMP_BASE_H:g}, "
                f"Location {_v(LAMP_AT[:3])}. Press Tab, A, G, Z, {LAMP_BASE_H / 2:g}, Enter, Tab. Name it Floor Lamp "
                "(F2).",
                "Add a Bevel: 0.008 m, 3 segments, Harden Normals; then Shade Smooth.",
                f"Press Shift + A > Mesh > Cylinder: Vertices 16, Radius {POLE_R:g}, Depth {POLE_TOP - LAMP_BASE_H:g}, "
                f"Location {_v((LAMP_AT[0], LAMP_AT[1], (POLE_TOP + LAMP_BASE_H) / 2))}. Name it Floor Lamp Pole. "
                "Bevel 0.003 m, Harden Normals; Shade Smooth.",
                f"Press Shift + A > Mesh > Cone: Vertices 32, Radius 1 {SHADE_R1:g}, Radius 2 {SHADE_R2:g}, Depth "
                f"{SHADE_H:g}, Base Fill Type Nothing, Location {_v((LAMP_AT[0], LAMP_AT[1], SHADE_Z))}. Name it Floor "
                "Lamp Shade.",
                "Add Modifier > Generate > Solidify: Thickness 0.004 m. Then a Bevel: 0.0015 m, Harden Normals; Shade "
                "Smooth.",
                "Materials: Black for the base and pole, Linen for the shade. Click the pole, Shift + click the "
                "shade, then the base, and press Ctrl + P (parent) > Object."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("A", "select all"), ("G", "move"),
               ("Z", "(while moving) only Z"), ("Enter", "confirm"), ("F2", "rename"), ("Click", "select"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent to active")],
         note="Without Solidify the shade would have no thickness at all: it would vanish when you look at its edge. "
              "Base Fill Type Nothing leaves both ends open (the top too, because Radius 2 is not 0).",
         do=page(5)),
    dict(title="Chest of drawers: the body",
         goal="A box against the back wall, standing on a recessed plinth (a narrower base), divided into six drawers "
              "by loop cuts.",
         steps=[f"Press Shift + A > Mesh > Cube, Size 1, Location {_v(CHEST_AT[:3])}. Name it Chest of Drawers (F2).",
                f"Press Tab, A, then S, X, {CHEST_W:g}; S, Y, {CHEST_D:g}; S, Z, {CHEST_TOP - PLINTH:g}; G, Z, "
                f"{PLINTH + (CHEST_TOP - PLINTH) / 2:g}. Press Enter after each.",
                "Press 3 (face select) and click the bottom face. Ctrl + Numpad 7 looks from below; Numpad 7 goes "
                "back to the top.",
                f"Press I, {PLINTH_IN:g}, Enter, then E, {PLINTH:g}, Enter: a plinth 3 cm in from the edges, down to "
                "the floor.",
                "Press Ctrl + R over an upright edge of the body, roll the wheel to 2 cuts, click, right-click: three "
                "rows of drawers. Ctrl + R over the top front edge, 1 cut, click, right-click: two columns.",
                "Press Tab. Bevel: 0.004 m, Segments 2, Harden Normals; Shade Smooth. Material: Warm White."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("A", "select all"),
               ("S", "scale"), ("X / Y / Z", "(while scaling or moving) one axis"), ("G", "move"),
               ("Enter", "confirm"), ("3", "face select"), ("Ctrl + Numpad 7", "bottom view"),
               ("Numpad 7", "top view"), ("I", "inset"), ("E", "extrude"), ("Ctrl + R", "loop cut"),
               ("Mouse wheel", "(during a loop cut) more cuts"), ("Click", "place the cut"),
               ("Right-click", "leave it in the middle")],
         note="A loop cut runs all the way round the shape, through every face in its ring. Here the column cut also "
              "crosses the top, the back and the plinth, which is harmless.",
         do=page(6)),
    dict(title="Chest of drawers: fronts and knobs",
         goal="Each drawer gets its own front: inset the six faces one by one and push them out. Then one knob, "
              "duplicated onto every drawer.",
         steps=["Press Tab, then 3 (face select). Click one drawer's front face, then Shift + click the other five.",
                f"Press I, I (each face on its own), {DRAWER_GAP:g}, Enter. The six middles stay selected: press E, "
                f"{DRAWER_OUT:g}, Enter. Six drawer fronts, with a 4 cm gap between them. Press Tab.",
                f"Press Shift + A > Mesh > UV Sphere: Segments 16, Rings 8, Radius {KNOB_R:g}, Location "
                f"{_v((round(a + b, 4) for a, b in zip(CHEST_AT, KNOB_AT)))} (the top left drawer). Name it Chest of "
                "Drawers Knobs (F2).",
                "Press Tab, A, S, Y, 0.7, Enter: a flattened knob.",
                f"Press Shift + D (duplicate), X, {CHEST_W / 2:g}, Enter. Then A, Shift + D, Z, "
                f"{-(CHEST_TOP - PLINTH) / 3:g}, Enter; once more Shift + D, Z, {-(CHEST_TOP - PLINTH) / 3:g}, Enter: "
                "six knobs. Press Tab.",
                "Material: Steel (Metallic 1); Shade Smooth. Click the knobs, Shift + click the chest, and press Ctrl "
                "+ P > Object."],
         keys=[("Tab", "Edit Mode on and off"), ("3", "face select"), ("Click", "select"),
               ("Shift + click", "add to the selection"), ("I, I", "inset each face on its own"), ("Enter", "confirm"),
               ("E", "extrude"), ("Shift + A", "add menu"), ("F2", "rename"), ("A", "select all"), ("S", "scale"),
               ("Y", "(while scaling) only Y"), ("Shift + D", "duplicate"), ("X / Z", "(while moving) one axis"),
               ("Ctrl + P", "parent to active")],
         note="Duplicating the new copies (the second Shift + D, Z) repeats the step: two knobs, then four, then six. "
              "To space many things evenly, an Array modifier is quicker.",
         do=page(7)),
    dict(title="Shelves on the wall",
         goal="Two planks on the back wall above the chest, each held up by two wedge-shaped brackets. A wedge is a "
              "box with one edge moved onto another, and the doubled vertices merged.",
         steps=[f"Press Shift + A > Mesh > Cube, Size 1, Location {_v(SHELF_AT[:3])}. Press Tab, A, then S, Y, "
                f"{PLANK_D:g}; S, Z, {PLANK_T:g}; G, Z, {-PLANK_T / 2:g} (Enter after each).",
                f"Press Shift + D, Z, {SHELF_GAP:g}, Enter: the second plank. Press Tab and name it Shelves (F2). "
                "Bevel 0.003 m, Harden Normals; Shade Smooth; a wood material.",
                f"Press Shift + A > Mesh > Cube, Size 1, Location {_v(BRACKET_AT)}. Press Tab, A, then S, X, "
                f"{BRACKET_T:g}; S, Y, {BRACKET:g}; S, Z, {BRACKET:g}. Name it Shelves Brackets.",
                f"Press 2 (edge select) and click the bottom front edge. Press G, Y, {BRACKET:g}, Enter: it lands on "
                "the bottom back edge, and the box becomes a wedge.",
                "Press A, then M (merge) > By Distance: the status bar says 2 vertices were removed (the doubles).",
                f"Press Shift + D, X, {2 * BRACKET_X:g}, Enter; A, Shift + D, Z, {SHELF_GAP:g}, Enter: four brackets. "
                "Press Tab. Black, Bevel 0.002 m, Harden Normals, Shade Smooth; parent the brackets to the shelves "
                "(Ctrl + P)."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("A", "select all"), ("S", "scale"),
               ("X / Y / Z", "(while scaling or moving) one axis"), ("G", "move"), ("Enter", "confirm"),
               ("Shift + D", "duplicate"), ("F2", "rename"), ("2", "edge select"), ("Click", "select"),
               ("M", "merge menu"), ("Ctrl + P", "parent to active")],
         note="Vertices on top of each other look like one but are two, and bevels and Subdivision come out wrong "
              "there. M > By Distance welds them: try it first when shading looks odd along a seam.",
         do=page(8)),
    dict(title="Books",
         goal="A row of books on each shelf: one book, duplicated, then made taller, shorter or thicker. Each gets "
              "its own colour from the material slots, and one leans on its neighbour.",
         steps=[f"Press Shift + A > Mesh > Cube, Size 1, Location {_v(BOOK_AT)}. Press Tab, A, then S, X, 0.03; S, Y, "
                "0.16; S, Z, 0.22; G, Z, 0.11 (Enter after each). Name it Books (F2).",
                "With the book selected, press Shift + D, X, 0.032, Enter. Repeat until there are seven in a row.",
                "Vary them. Press 3 (face select), click a book's top face and press G, Z to move it a few "
                "centimetres up or down. Click a side face and press G, X to make the book thicker.",
                "Material tab: add seven slots with seven colours. Hover over a book and press L (it selects the "
                "whole book), pick a colour and click Assign. Repeat for each.",
                "One more, leaning: Shift + D one book, then R, Y, -18 (its top tips towards the others; if not, type "
                "18). Move it (G) until it rests on the shelf and against the last book.",
                "The top shelf: select a few books with L, then Shift + D, Z, 0.4, Enter. Lay two flat (R, Y, 90). "
                "Press Tab. Bevel 0.0015 m, Harden Normals; Shade Smooth."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("A", "select all"), ("S", "scale"),
               ("X / Y / Z", "(while moving or scaling) one axis"), ("G", "move"), ("Enter", "confirm"),
               ("F2", "rename"), ("Shift + D", "duplicate"), ("3", "face select"), ("Click", "select"),
               ("L", "select the part under the mouse"), ("R", "rotate"), ("Ctrl + L", "select linked")],
         note="L selects everything joined to the part under the mouse: one book out of many in the same object. Ctrl "
              "+ L does the same for everything joined to what is already selected.",
         do=page(9)),
    dict(title="Picture frames",
         goal="Two frames above the sofa, made from one plane: extruded, inset for the frame, pushed back and inset "
              "again for the mat (the white card round a picture). The second frame is a turned copy.",
         steps=[f"Press Shift + A > Mesh > Plane: Size 1, Location {_v((-WALL, FRAMES_AT[1], FRAMES_AT[2]))}, Rotation "
                "Y 90. It lies flat on the left wall, facing the room. Name it Picture Frames (F2).",
                f"Press Tab, A, then S, Y, {FRAME_W:g}; S, Z, {FRAME_H:g}; G, Y, {FRAME_A:g} (Enter after each).",
                f"Press E, {FRAME_DEPTH:g}, Enter: 3 cm out from the wall. Then I, {FRAME_BORDER:g}, Enter (the "
                f"frame); E, {-FRAME_RECESS:g}, Enter (the picture goes back in); I, {FRAME_MAT:g}, Enter (the mat).",
                "Press Ctrl + R over an upright edge of the picture, click, right-click: the picture is cut in two.",
                "Materials: slot 1 a dark wood (the frame), slot 2 white. Select the picture, press Ctrl + Numpad + "
                "to grow the selection over the mat, and Assign slot 2. Then give the picture's top half a sky blue "
                "and its bottom half a green.",
                f"Press A, Shift + D, right-click (it stays put), R, X, 90, Enter, then G, Y, {FRAME_STEP:g}, Enter: a "
                "landscape frame beside the first. Give its halves new colours. Press Tab. Bevel 0.002 m, Harden "
                "Normals; Shade Smooth."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("A", "select all"),
               ("S", "scale"), ("Y / Z", "(while scaling or moving) one axis"), ("G", "move"), ("Enter", "confirm"),
               ("E", "extrude"), ("I", "inset"), ("Ctrl + R", "loop cut"), ("Click", "place the cut"),
               ("Right-click", "leave it in the middle"), ("Ctrl + Numpad +", "grow the selection"),
               ("Shift + D", "duplicate"), ("R", "rotate")],
         note="The two frames are one object: move it and both go. For a real photo, give the picture its own "
              "material whose Base Color is an Image Texture of your photo.",
         do=page(10)),
    dict(title="The furnished room",
         goal="The study room has its furniture and the small things on and around it. Look round it in Material "
              "Preview.",
         steps=["Press Z > Material Preview and orbit (middle mouse drag) round the room.",
                "In the Outliner, the parts of each piece sit under it (click the arrows).",
                "Save: press Ctrl + S (File > Save)."],
         keys=[("Numpad /", "Local View on and off"), ("Ctrl + R", "loop cut"), ("I", "inset"), ("E", "extrude"),
               ("Alt + click", "select a whole loop"), ("Ctrl + B", "bevel edges"), ("Shift + D", "duplicate"),
               ("L", "select the part under the mouse"), ("Z", "shading menu"), ("Ctrl + S", "save")],
         note="Try a second mug: Shift + D and move it along the table. Then, in Edit Mode, Alt + click its top rings "
              "and scale them out (S) for a wider cup.",
         do=page(11)),
]
