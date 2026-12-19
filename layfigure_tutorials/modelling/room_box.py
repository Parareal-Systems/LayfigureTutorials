"""5. A storage box, and colours from a palette: a lidded box on the study room's floor, coloured from one image.

Teaches: a cube scaled along each axis and its scale applied; a duplicate moved and scaled along one axis (the
lid); Alt + E > Extrude Faces Along Normals (with Offset Even) for the lid's overhang and a rib; Inset and Extrude
to hollow it; loop cuts; a Boolean with a mirrored cutter for a handle hole in each end; parenting; a palette
image (a grid of colour squares) in a single material with Closest interpolation; Smart UV Project and scaling
UVs into one square of the palette in the UV Editing workspace, so one material colours many faces and pieces.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector

from . import kit, layout

KEY = "room_box"
TITLE = "5. A storage box, palette colours"
OBJECTS = ["Storage Box", "Storage Box Lid", "Storage Box Handle Cutter"]
ROOM = "Study Room"

L, Wd, H = 0.44, 0.30, 0.24     # the box: length (X), depth (Y), height (Z)
WALL = 0.012                    # the walls' thickness (the inset)
FLOOR = 0.015                   # the floor left under the hollow
LID = 0.03                      # the lid's thickness
OVERHANG = 0.008                # how far the lid's sides stand out
RIB, RIB_HEIGHT = 0.004, 0.02   # the band round the middle: how far it stands out, how tall it is
HOLE = (0.10, 0.04, 0.065)      # the handle holes: width, height, and their centre above the box's middle
BEVEL = 0.003

# -- the palette: every colour of the tutorials' palette, one square each, 6 across and 5 down -------------------
COLUMNS, ROWS, SWATCH = 6, 5, 16          # squares across, down, and pixels per square
COLOURS = list(kit.PALETTE)[:COLUMNS * ROWS]
BODY, RIB_COLOUR, LID_COLOUR = "Sage", "Warm White", "Mustard"


def _srgb(c):
    """A linear colour (what Base Color holds) as the 0..1 values an ordinary (sRGB) image stores."""
    c = np.clip(np.asarray(c, float), 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def swatch_uv(name):
    """The UV (0..1) of the middle of colour `name`'s square: row 0 is the top row of the image."""
    i = COLOURS.index(name)
    col, row = i % COLUMNS, i // COLUMNS
    return Vector(((col + 0.5) / COLUMNS, 1 - (row + 0.5) / ROWS))


def palette_image():
    img = kit.ours(bpy.data.images, "Palette")
    size = (COLUMNS * SWATCH, ROWS * SWATCH)
    if img is not None and tuple(img.size) != size:
        bpy.data.images.remove(img)
        img = None
    if img is None:
        img = kit.new_data(bpy.data.images, "Palette", *size, alpha=False)
    px = np.ones((ROWS, COLUMNS, 4))
    for i, name in enumerate(COLOURS):
        px[i // COLUMNS, i % COLUMNS, :3] = _srgb(kit.PALETTE[name][0])
    px = np.repeat(np.repeat(px[::-1], SWATCH, axis=0), SWATCH, axis=1)    # (image rows run bottom to top)
    img.pixels.foreach_set(px.astype(np.float32).ravel())
    img.pack()
    return img


def palette_material():
    """The one material: a Principled BSDF whose Base Color is the palette image, read without blurring."""
    m = kit.material("Palette", colour=(0.8, 0.8, 0.8), roughness=0.5)      # (ours, made once)
    nt = m.node_tree
    tex = nt.nodes.get("Palette") or nt.nodes.new("ShaderNodeTexImage")
    tex.name, tex.location = "Palette", (-320, 260)
    yours = tex.image if not kit.mine(tex.image) else None
    tex.image = palette_image()
    kit.keep_unused(yours, f"the {m.name} material", "Shader Editor: the Image Texture node's browse button")
    tex.interpolation = "Closest"
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    m.diffuse_color = (*kit.PALETTE[BODY][0], 1.0)
    return m


def save_palette():
    kit.save_image(palette_image(), "palette.png")


def _uv_into(bm, faces, name, spread=0.15):
    """Every corner of these faces into colour `name`'s square: a box projection, shrunk to `spread` of a square
    round its middle (what S, then G onto the square does in the UV editor)."""
    uv = bm.loops.layers.uv.verify()
    centre, size = swatch_uv(name), Vector((1 / COLUMNS, 1 / ROWS)) * spread
    for f in faces:
        n = f.normal
        axis = max(range(3), key=lambda k: abs(n[k]))
        a, b = [k for k in range(3) if k != axis]
        for loop in f.loops:
            co = loop.vert.co
            loop[uv].uv = centre + Vector(((co[a] / L) * size.x, (co[b] / L) * size.y))


# -- the pieces ----------------------------------------------------------------------------------------------------
def _block(size):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, calc_uvs=True)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    return bm


def _push_out(bm, faces, distance):
    """Alt + E > Extrude Faces Along Normals with Offset Even: the faces move out by `distance`, the region stays
    joined, and new faces close the gaps at its border."""
    r = bmesh.ops.extrude_face_region(bm, geom=faces)
    new = {f for f in r["geom"] if isinstance(f, bmesh.types.BMFace)}
    old = [f for f in faces if f.is_valid]
    if old:
        bmesh.ops.delete(bm, geom=old, context="FACES")
    for v in {v for f in new for v in f.verts}:
        normals = {tuple(round(c, 4) for c in f.normal) for f in v.link_faces if f in new}
        v.co += sum((Vector(n) for n in normals), Vector()) * distance
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new


def _box(stage):
    """The box as it is at the end of page `stage`: 2 a cube to size, 4 hollow with rounded edges, 5 a rib round its
    middle, 6 a handle hole in each end and turned to its spot, 7 the palette material, 8 coloured by its UVs."""
    def cutter(box):
        def build():
            w, h, up = HOLE
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=h / 2, radius2=h / 2, depth=0.08,
                                  calc_uvs=True)
            bmesh.ops.scale(bm, vec=(1, w / h, 1), verts=bm.verts)
            o = kit.mesh_object("Storage Box Handle Cutter", bm, kit.utilities(), location=(L / 2, 0, up),
                                rotation=(0, math.radians(90), 0), parent=box)
            o.display_type = "WIRE"
            o.hide_render = True
            kit.mod(o, "MIRROR", use_axis=(True, False, False), mirror_object=box)
            if stage >= 8:
                bm = bmesh.new()
                bm.from_mesh(o.data)
                _uv_into(bm, bm.faces, BODY)
                bm.to_mesh(o.data)
                bm.free()
            return o
        return kit.put("Storage Box Handle Cutter", build)

    def build():
        bm = _block((L, Wd, H))
        if stage >= 4:
            top = next(f for f in bm.faces if f.normal.z > 0.9)
            bmesh.ops.inset_individual(bm, faces=[top], thickness=WALL, use_even_offset=True)
            r = bmesh.ops.extrude_face_region(bm, geom=[top])
            bmesh.ops.translate(bm, vec=(0, 0, -(H - FLOOR)),
                                verts=[v for v in r["geom"] if isinstance(v, bmesh.types.BMVert)])
            if top.is_valid:
                bmesh.ops.delete(bm, geom=[top], context="FACES")
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if stage >= 5:
            for z in (-RIB_HEIGHT / 2, RIB_HEIGHT / 2):          # two loop cuts round the outside, 2 cm apart
                outer = [f for f in bm.faces if abs(f.normal.z) < 0.1 and _outside(f)]
                geom = outer + list({e for f in outer for e in f.edges}) + list({v for f in outer for v in f.verts})
                bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, z), plane_no=(0, 0, 1))
            band = [f for f in bm.faces
                    if abs(f.normal.z) < 0.1 and _outside(f) and abs(f.calc_center_median().z) < 1e-4]
            _push_out(bm, band, RIB)
        if stage >= 8:
            _uv_into(bm, bm.faces, BODY)
            rib = [f for f in bm.faces if _outside(f, RIB) or (abs(f.normal.z) > 0.9 and _on_rib(f))]
            _uv_into(bm, rib, RIB_COLOUR)
        x, y, _z, turn = layout.ROOM["Storage Box"]
        o = kit.mesh_object("Storage Box", bm, kit.collection(ROOM), location=(x, y, H / 2),
                            rotation=(0, 0, math.radians(turn) if stage >= 6 else 0.0))
        kit.paint(o, palette_material() if stage >= 7 else BODY)
        if stage >= 6:
            kit.mod(o, "BOOLEAN", operation="DIFFERENCE", object=cutter(o), solver="EXACT")
        if stage >= 4:
            kit.mod(o, "BEVEL", width=BEVEL, segments=2, limit_method="ANGLE")
        return o
    return kit.put("Storage Box", build)


def _outside(f, rib=0.0):
    """Is face `f` on the outside walls (rib: or on the rib, standing out by that much)?"""
    c = f.calc_center_median()
    if rib:
        return abs(f.normal.z) < 0.1 and (abs(abs(c.x) - (L / 2 + rib)) < 1e-4 or abs(abs(c.y) - (Wd / 2 + rib)) < 1e-4)
    return abs(abs(c.x) - L / 2) < 1e-4 or abs(abs(c.y) - Wd / 2) < 1e-4


def _on_rib(f):
    """The rib's little top and bottom faces: horizontal, at its edges, outside the walls."""
    c = f.calc_center_median()
    return abs(abs(c.z) - RIB_HEIGHT / 2) < 1e-4 and (abs(c.x) > L / 2 - 1e-4 or abs(c.y) > Wd / 2 - 1e-4)


def _lid(stage, box=None):
    """The lid: the box's copy moved up and squashed along Z, its sides pushed out (page 3); from page 6 parented to
    the box and turned with it; 7 the palette; 8 coloured by its UVs."""
    def build():
        bm = _block((L, Wd, LID))
        sides = [f for f in bm.faces if abs(f.normal.z) < 0.1]
        _push_out(bm, sides, OVERHANG)
        if stage >= 8:
            _uv_into(bm, bm.faces, LID_COLOUR)
        x, y, _z, _t = layout.ROOM["Storage Box"]
        if stage >= 6:
            o = kit.mesh_object("Storage Box Lid", bm, kit.collection(ROOM), location=(0, 0, H / 2 + LID / 2),
                                parent=box)
        else:
            o = kit.mesh_object("Storage Box Lid", bm, kit.collection(ROOM), location=(x, y, H + LID / 2))
        kit.paint(o, palette_material() if stage >= 7 else BODY)
        kit.mod(o, "BEVEL", width=BEVEL, segments=2, limit_method="ANGLE")
        return o
    return kit.put("Storage Box Lid", build)


def page(stage):
    def do():
        if stage == 3:
            box = kit.need("Storage Box", lambda: _box(2))
            _lid(3)
        else:
            box = _box(stage)
            if stage >= 6:
                _lid(stage, box)
            elif stage >= 4:
                lid = kit.need("Storage Box Lid", lambda: _lid(3))
                kit.hide(lid, stage == 4)           # (hidden while you look inside: Alt + H shows it)
                if stage == 4:
                    kit.say("The lid is hidden so you can see inside: Alt + H over the 3D view shows it again.")
        if stage >= 7:
            _material_preview()
        kit.show(box)
    return do


def _material_preview():
    """Material Preview in the main window's 3D views (not in background mode, which has no Material Preview)."""
    if not bpy.app.background:
        kit.shading("MATERIAL")


def colour_room():
    """Give every other plain-coloured mesh of the study room the Palette material: each face's UVs go to the square
    nearest its old colour. Pieces with pictures, or whose faces come from modifiers (Screw), are left as they are.
    Only pieces in the view layer are coloured: a room outside the scene, or in an excluded collection, is not."""
    vl = bpy.context.view_layer
    vl.update()                         # (right after the room is unlinked or excluded it can still list its pieces)
    room = kit.collection(ROOM, create=False)
    pieces = [o for o in (room.all_objects if room else ()) if o.name in vl.objects and o.name not in OBJECTS
              and not o.name.endswith("(yours)") and o.type not in ("LIGHT", "CAMERA", "EMPTY")]
    if not pieces:
        kit.say("Nothing to colour: no other piece of the study room is in the view layer. Make the room in parts 1 "
                "to 4, or tick the checkbox beside Study Room in the Outliner.")
        return
    mat = palette_material()
    done, left = [], []
    for o in pieces:
        mats = [s.material for s in o.material_slots]
        if (o.type != "MESH" or not mats or not o.data.polygons or any(m is None or m == mat for m in mats)
                or not all(_plain(m) for m in mats) or any(md.type == "SCREW" for md in o.modifiers)):
            left.append(o.name)
            continue
        names = [_nearest(m) for m in mats]
        bm = bmesh.new()
        bm.from_mesh(o.data)
        for k, name in enumerate(names):
            _uv_into(bm, [f for f in bm.faces if min(f.material_index, len(names) - 1) == k], name, spread=0.0)
        bm.to_mesh(o.data)
        bm.free()
        kit.paint(o, mat)                       # (a material of yours it takes off is kept: see kit.keep_unused)
        done.append(o.name)
    _material_preview()
    kit.say(f"Coloured from the palette: {', '.join(done) or 'nothing'}." +
            (f" Left as they were: {', '.join(left)}." if left else "") + (" Ctrl + Z puts them back." if done else ""))


def _plain(m):
    """A plain colour: no picture, not see-through, not metal (one palette material cannot do those)."""
    if m.node_tree is None:
        return True
    for n in m.node_tree.nodes:
        if n.type == "TEX_IMAGE":
            return False
        if n.type == "BSDF_PRINCIPLED" and (n.inputs["Transmission Weight"].default_value > 0
                                            or n.inputs["Alpha"].default_value < 1
                                            or n.inputs["Metallic"].default_value > 0):
            return False
    return True


def _nearest(m):
    """The palette colour closest to material `m`'s (by name if it is one of ours)."""
    if m.name in COLOURS:
        return m.name
    c = Vector(m.diffuse_color[:3])
    return min(COLOURS, key=lambda n: (Vector(kit.PALETTE[n][0]) - c).length)


def final():
    box = kit.need("Storage Box", lambda: _box(8))
    lid = bpy.data.objects.get("Storage Box Lid") or _lid(8, box)
    return [box, lid] + [c for c in box.children if c is not lid]


def check():
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    obs = bpy.data.objects
    box, lid, cutter = obs["Storage Box"], obs["Storage Box Lid"], obs["Storage Box Handle Cutter"]
    assert [m.type for m in box.modifiers] == ["BOOLEAN", "BEVEL"], [m.type for m in box.modifiers]
    assert box.modifiers["Boolean"].object == cutter and box.modifiers["Boolean"].operation == "DIFFERENCE"
    assert [m.type for m in cutter.modifiers] == ["MIRROR"] and cutter.modifiers[0].mirror_object == box
    assert cutter.hide_render and cutter.display_type == "WIRE" and cutter.parent == box and lid.parent == box
    assert abs(box.rotation_euler.z - math.radians(layout.ROOM["Storage Box"][3])) < 1e-4
    assert all(abs(s - 1) < 1e-6 for o in (box, lid, cutter) for s in o.scale)       # scale applied
    # real-world size, in the box's own axes: the rib and the lid's overhang stand out
    def extent(o):
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        ev.to_mesh_clear()
        co = co.reshape(-1, 3)
        return co.min(0), co.max(0)
    lo, hi = extent(box)
    assert np.allclose(hi - lo, (L + 2 * RIB, Wd + 2 * RIB, H), atol=1e-3), hi - lo
    lo2, hi2 = extent(lid)
    assert np.allclose(hi2 - lo2, (L + 2 * OVERHANG, Wd + 2 * OVERHANG, LID), atol=1e-3), hi2 - lo2
    assert abs((lid.matrix_local.translation.z + lo2[2]) - hi[2]) < 1e-4            # the lid sits on the box
    wlo, _whi = kit.bounds([box])
    assert abs(wlo.z) < 1e-4, wlo.z                                                   # on the floor
    # the handle holes go right through both ends: a ray along the box's length at the holes' height passes, one
    # just under them hits the end wall
    tree = BVHTree.FromObject(box, dg)
    w, h, up = HOLE
    assert tree.ray_cast(Vector((L, 0, up)), Vector((-1, 0, 0)), 2 * L)[0] is None, "no handle holes"
    hit = tree.ray_cast(Vector((L, 0, up - h)), Vector((-1, 0, 0)), 2 * L)[0]
    assert hit is not None and abs(hit.x - L / 2) < 1e-3, hit
    # hollow: straight down through the middle, the first thing under the lid is the floor
    hit = tree.ray_cast(Vector((0, 0, H)), Vector((0, 0, -1)), 2 * H)[0]
    assert hit is not None and abs(hit.z - (-H / 2 + FLOOR)) < 1e-3, hit
    # one material for both, the palette image read with Closest
    for o in (box, lid):
        assert [m.name for m in o.data.materials] == ["Palette"], [m.name for m in o.data.materials]
    tex = next(n for n in box.data.materials[0].node_tree.nodes if n.type == "TEX_IMAGE")
    assert tex.interpolation == "Closest" and tex.image.name == "Palette"
    assert tuple(tex.image.size) == (COLUMNS * SWATCH, ROWS * SWATCH)
    # every face (also the bevels and the holes' walls) takes its whole colour from one square, and the colours
    # seen are the box's, the rib's and the lid's
    px = np.empty(COLUMNS * SWATCH * ROWS * SWATCH * 4, np.float32)
    tex.image.pixels.foreach_get(px)
    px = px.reshape(ROWS * SWATCH, COLUMNS * SWATCH, 4)
    for o, want in ((box, {BODY, RIB_COLOUR}), (lid, {LID_COLOUR})):
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        uv = me.uv_layers.active.data
        seen = set()
        for f in me.polygons:
            cells = {(min(int(uv[i].uv.x * COLUMNS), COLUMNS - 1), min(int((1 - uv[i].uv.y) * ROWS), ROWS - 1))
                     for i in f.loop_indices}
            assert len(cells) == 1, (o.name, f.index, cells)
            col, row = cells.pop()
            seen.add(COLOURS[row * COLUMNS + col])
        ev.to_mesh_clear()
        assert seen == want, (o.name, seen)
    # the picture's squares hold the palette's colours
    c = swatch_uv(BODY)
    got = px[int(c.y * ROWS * SWATCH), int(c.x * COLUMNS * SWATCH), :3]
    assert np.allclose(got, _srgb(kit.PALETTE[BODY][0]), atol=0.01), got
    assert box.users_collection[0].name == ROOM and cutter.users_collection[0].name == kit.UTILITIES


PAGES = [
    dict(title="What you will make",
         goal="A storage box with a lid for the study room floor, with a handle hole in each end. Then you colour it "
              "from one small image of colour squares, with one material for everything.",
         steps=["Keep your study room open if you made the earlier parts: the box goes on the floor at the front "
                "right.",
                "Or start a new file (Ctrl + N > General): the box goes to the same spot.",
                "Delete the default cube if it is there: click it, press X (delete) and pick Delete.",
                "Press N for the sidebar: its Item tab shows Location, Rotation, Scale and Dimensions.",
                "Look around as in part 1: middle mouse drag orbits, Shift + middle mouse drag pans, the mouse wheel "
                "zooms. Numpad . zooms in on the selection."],
         keys=[("Ctrl + N", "new file"), ("Click", "select"), ("X", "delete"), ("N", "sidebar"),
               ("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom"), ("Numpad .", "zoom in on the selection"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="A box from a cube",
         goal="Scale a cube to 44 cm long, 30 cm deep and 24 cm tall, one axis at a time, then apply the scale.",
         steps=["Press Shift + A (add menu) > Mesh > Cube. The cube is 2 m across, so each scale below is half the "
                "size you want.",
                "Press S, X, type 0.22 and press Enter. Then S, Y, 0.15, Enter, and S, Z, 0.12, Enter.",
                "Press Ctrl + A > Scale (Object menu > Apply > Scale). Scale reads 1, 1, 1 again, and the mesh is the "
                "real size (Dimensions 0.44, 0.3, 0.24).",
                "In the sidebar's Item tab (N), set Location X 1.05, Y -0.85, Z 0.12: the bottom is on the floor.",
                "Press F2 and name it Storage Box. Material tab (the red sphere): New, a soft green, named Sage."],
         keys=[("Shift + A", "add menu"), ("S", "scale"), ("X / Y / Z", "(while scaling) one axis"),
               ("Enter", "confirm"), ("Ctrl + A", "apply menu"), ("N", "sidebar"), ("F2", "rename")],
         note="Always apply the scale before modelling further. The inset and bevels to come measure in the object's "
              "own space, and an unapplied 0.12 would shrink them.",
         do=page(2)),
    dict(title="The lid: a duplicate along one axis",
         goal="The lid starts as a copy of the box, moved up and squashed along Z to 3 cm thick. Pushing its sides "
              "out makes it overhang the box by 8 mm all round.",
         steps=["With the box selected, press Shift + D (duplicate), Z, type 0.135 and press Enter: a copy straight "
                "above it.",
                "Press S, Z, type 0.125, Enter: 24 cm x 0.125 = 3 cm thick, sitting on the box. Press Ctrl + A > "
                "Scale and name it Storage Box Lid (F2).",
                "Press Tab (Edit Mode), then 3 (face select), then Alt + Z (X-ray, to see through it). Click one side "
                "face, then Shift + click the other three sides.",
                "Press Alt + E (extrude menu) > Extrude Faces Along Normals, type 0.008, Enter. In the panel at the "
                "bottom left, tick Offset Even.",
                "Press Alt + Z (X-ray off) and Tab.",
                "Modifier tab (the blue wrench) > Add Modifier > Generate > Bevel: Amount 0.003 m, Segments 2, Limit "
                "Method Angle."],
         keys=[("Shift + D", "duplicate"), ("Z", "(while moving or scaling) only Z"), ("Enter", "confirm"),
               ("S", "scale"), ("Ctrl + A", "apply menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"),
               ("3", "face select"), ("Alt + Z", "X-ray on and off"), ("Click", "select"),
               ("Shift + click", "add to the selection"), ("Alt + E", "extrude menu")],
         note="Extrude Faces Along Normals moves every face out the way it points, keeping the sides joined. Without "
              "Offset Even the corners move diagonally and the faces come out short: 5.7 mm instead of 8.",
         do=page(3)),
    dict(title="Hollow the box",
         goal="A box with handle holes needs room inside: inset the top for 12 mm walls and extrude the middle down. "
              "A bevel then rounds the edges.",
         steps=["Click the lid and press H to hide it for now (Alt + H shows it again).",
                "Click the box, press Tab, then 3 (face select), and click the top face.",
                "Press I (inset), type 0.012, Enter: the walls' thickness.",
                "Press E (extrude), type -0.225, Enter: the middle sinks to 1.5 cm above the bottom. Press Tab.",
                "Add Modifier > Generate > Bevel: Amount 0.003 m, Segments 2, Limit Method Angle."],
         keys=[("Click", "select"), ("H", "hide"), ("Alt + H", "show hidden"), ("Tab", "Edit Mode on and off"),
               ("3", "face select"), ("I", "inset"), ("Enter", "confirm"), ("E", "extrude"),
               ("Ctrl + A", "apply menu")],
         note="If the inset comes out uneven, check Scale in the Item tab: it should read 1, 1, 1. If not, press Ctrl "
              "+ A > Scale and inset again.",
         do=page(4)),
    dict(title="A rib: loop cuts",
         goal="Two loop cuts round the middle of the box mark out a band 2 cm tall. Pushed out 4 mm, it becomes a rib "
              "that makes the box look moulded.",
         steps=["Select the box and press Tab. Hover over one of its outside upright edges and press Ctrl + R (loop "
                "cut): a yellow loop goes round the outside.",
                "Roll the mouse wheel to 2 cuts, click, then right-click so they stay put.",
                "With both new loops selected, press S, Z, type 0.25, Enter: they close up to 2 cm apart round the "
                "middle.",
                "Press 3 (face select). Alt + click one of the band's short upright edges, between the two new loops: "
                "the ring of faces between them is selected, all round the box.",
                "Press Alt + E > Extrude Faces Along Normals, type 0.004, Enter, and tick Offset Even. Press Tab."],
         keys=[("Tab", "Edit Mode on and off"), ("Ctrl + R", "loop cut"),
               ("Mouse wheel", "(during a loop cut) more cuts"), ("Click", "place the cuts"),
               ("Right-click", "leave them in place"), ("S", "scale"), ("Z", "(while scaling) only Z"),
               ("Enter", "confirm"), ("3", "face select"), ("Alt + click", "select a ring of faces"),
               ("Alt + E", "extrude menu")],
         note="If Alt + click picks the ring going the wrong way, click closer to the other edge of the face.",
         do=page(5)),
    dict(title="Handle holes: a mirrored cutter",
         goal="A Boolean modifier cuts one object out of another. One oval cutter at one end, copied to the other end "
              "by a Mirror modifier, makes both handle holes.",
         steps=["Press Shift + A > Mesh > Cylinder. In its panel (bottom left, or F9): Vertices 32, Radius 0.02, "
                "Depth 0.08, Location X 1.27, Y -0.85, Z 0.185, Rotation Y 90.",
                "Press S, Y, 2.5, Enter (a 10 cm oval), then Ctrl + A > Scale. Name it Storage Box Handle Cutter "
                "(F2).",
                "Add Modifier > Generate > Mirror: Axis X only, Mirror Object: Storage Box. A second cutter appears "
                "at the other end.",
                "Object tab (the orange square) > Viewport Display > Display As: Wire. Under Visibility, untick "
                "Renders.",
                "Click the box. Add Modifier > Generate > Boolean: Difference, Object: the cutter, Solver Exact. Drag "
                "it above the Bevel by its grip (the dots at the right of its header), so the holes' edges are "
                "rounded too.",
                "Show the lid (Alt + H) if it is hidden. Click the lid, Shift + click the cutter and then the box, "
                "and press Ctrl + P (parent) > Object. Set the box's Rotation Z to 20: all three turn."],
         keys=[("Shift + A", "add menu"), ("F9", "last action's settings"), ("S", "scale"),
               ("Y", "(while scaling) only Y"), ("Enter", "confirm"), ("Ctrl + A", "apply menu"), ("F2", "rename"),
               ("Click", "select"), ("Drag", "reorder modifiers"), ("Alt + H", "show hidden"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent to active")],
         note="A Boolean needs closed meshes, with no holes or loose faces, or it cuts strangely. Keep the cutter: "
              "move or scale it, and the holes follow.",
         do=page(6)),
    dict(title="A palette image and one material",
         goal="Make the one material everything will share. Its colour comes from a small picture of colour squares, "
              "read square by square without blurring.",
         steps=["Click Save the Palette Image below: it writes palette.png (30 colour squares) into the tutorials' "
                "output folder and copies its path.",
                "Select the box. Material tab: click the X beside the material's name, then New, and name it "
                "Palette.",
                "Click the yellow dot beside Base Color > Image Texture, then Open.",
                "In the file browser, click the path field at the top. Press Ctrl + A (select all), Ctrl + V (paste) "
                "and Enter, then click Open Image.",
                "Under the image's name, change Linear to Closest.",
                "Select the lid and pick Palette in the Material tab's browse list (the sphere left of the name). "
                "Press Z > Material Preview: both are covered in squares, for now."],
         keys=[("Click", "press a button"), ("Ctrl + A", "(in a text field) select all"), ("Ctrl + V", "paste"),
               ("Enter", "confirm"), ("Z", "shading menu")],
         actions=[("Save the Palette Image", "IMAGE_DATA", save_palette)],
         note="Closest keeps each pixel a hard-edged square. Linear blends neighbouring pixels, so a face near the "
              "edge of a square would get a mix of two colours.",
         do=page(7)),
    dict(title="Colour by UVs",
         goal="UVs say which part of the image each face shows. Unwrap the box, then shrink each face's UVs into its "
              "square: sage for the box, white for the rib, mustard for the lid.",
         steps=["Click the box and Shift + click the lid. In the Outliner, Ctrl + click the cutter too: its faces "
                "make the holes' walls.",
                "Click the UV Editing tab at the top: all three are in Edit Mode, and the left half is the UV editor. "
                "Pick Palette in its image list (the picture icon in its header).",
                "Hover over the 3D view (right), press 3 (face select), A, then U (UV menu) > Smart UV Project, and "
                "click OK.",
                "Hover over the UV editor (left). Press S, 0.05, Enter to shrink all the faces together, then G and "
                "drag them onto the sage square.",
                "In the 3D view, select only the rib: Alt + click its ring of faces, then Shift + Alt + click the "
                "thin rings above and below it. In the UV editor, press G and drag them onto the warm white square.",
                "For the lid: press Alt + A, hover over the lid and press L (all of it), then G onto mustard. Press "
                "Tab and click the Layout tab: Material Preview shows the colours."],
         keys=[("Click", "select"), ("Shift + click", "add to the selection"),
               ("Ctrl + click", "(Outliner) add to the selection"), ("3", "face select"), ("A", "select all"),
               ("U", "UV menu"), ("S", "scale"), ("Enter", "confirm"), ("G", "move"),
               ("Alt + click", "select a ring of faces"), ("Shift + Alt + click", "add a ring"),
               ("Alt + A", "select nothing"), ("L", "select the part under the mouse"),
               ("Tab", "Edit Mode on and off")],
         note="The UV editor's selection follows the 3D view's (the two-arrow button in its header). What you select "
              "on the right is what moves on the left.",
         do=page(8)),
    dict(title="One palette for a whole room",
         goal="That is the box. The same material and its 96 x 80 pixel image can colour every piece of a stylised "
              "scene: one thing to manage, and the colours always match.",
         steps=["Try it on your other study room pieces: give a piece the Palette material, unwrap it and move its "
                "faces' UVs onto the squares you want.",
                "Or click Colour the Room from the Palette below. Every other plain-coloured piece of the study room "
                "gets the Palette material, each face going to the square nearest its old colour.",
                "The button leaves glass, metal, pictures, the stems and the vase as they are: one flat colour cannot "
                "do them. Ctrl + Z takes it all back.",
                "To recolour everything at once, change the picture: the Texture Paint workspace paints straight onto "
                "it. Save it afterwards with Alt + S (Image > Save)."],
         keys=[("Ctrl + A", "apply menu"), ("Shift + D", "duplicate"), ("Alt + E", "extrude menu"), ("I", "inset"),
               ("E", "extrude"), ("Ctrl + R", "loop cut"), ("Alt + click", "select a ring of faces"), ("U", "UV menu"),
               ("L", "select the part under the mouse"), ("Ctrl + Z", "undo")],
         actions=[("Colour the Room from the Palette", "COLOR", colour_room)],
         note="To try next: a second palette image with darker squares, swapped into the Image Texture node, gives "
              "the whole room an evening look."),
]
