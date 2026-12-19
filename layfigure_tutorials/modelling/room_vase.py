"""4. A photo frame and a vase of flowers, for the top of the study room's chest of drawers.

Teaches: a cube sized with Dimensions and its scale applied; Inset and Extrude for a frame's border and recess;
duplicating a face and separating it (P) into its own object; U > Reset for a face that shows a whole picture;
Set Origin; parenting (Ctrl + P); a profile spun with the Screw modifier (and its Flip for inside-out normals),
Solidify and Subdivision Surface; curves with a bevel for stems; a plane shaped with loop cuts into a petal and
duplicated round a centre with the pivot on the 3D cursor; duplicates sharing a material.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.geometry import interpolate_bezier

from . import kit, layout

KEY = "room_vase"
TITLE = "4. A photo frame and flowers"
OBJECTS = ["Photo Frame", "Photo Frame Picture", "Photo Frame Stand", "Flower Vase", "Vase Flower Stem 1",
           "Vase Flower Stem 2", "Vase Flower Stem 3", "Vase Flower 1", "Vase Flower 2", "Vase Flower 3"]
ROOM = "Study Room"

# -- the photo frame: a portrait frame for a 11 x 16 cm print, leaning back on a stand ----------------------------
W, D, H = 0.15, 0.016, 0.20     # frame width, depth, height
BORDER = 0.02                   # the inset: the frame's border
RECESS = 0.006                  # how far the picture sits in
TILT = -12.0                    # degrees about X: it leans back
STAND = (0.035, 0.15, 0.004)    # the stand's width, length, thickness
STAND_TILT = 25.0               # degrees about X: it leans the other way, its foot behind the frame
TOP = layout.ROOM["Photo Frame"][2]       # the chest of drawers' top, 0.80 m up


def _lift():
    """How high the frame's centre sits above the chest once it leans back (its lowest corner on the chest)."""
    r = Matrix.Rotation(math.radians(TILT), 3, "X")
    return -min((r @ Vector((0, y, -H / 2))).z for y in (-D / 2, D / 2))


def _frame_matrix():
    x, y, z, turn = layout.ROOM["Photo Frame"]
    return kit.matrix((x, y, z + _lift()), (math.radians(TILT), 0, math.radians(turn)))


def _stand_matrix():
    """Where the stand goes, in the frame's own space: its top edge on the frame's back, its foot on the chest."""
    width, length, thick = STAND
    lift = _lift()
    tilt, lean = Matrix.Rotation(math.radians(TILT), 3, "X"), Matrix.Rotation(math.radians(STAND_TILT), 3, "X")
    # (in the frame's turned space: origin on the chest top under the frame's centre, w up)
    back_point, back_normal = Vector((0, 0, lift)) + tilt @ Vector((0, D / 2, 0)), tilt @ Vector((0, 1, 0))
    d = lean @ Vector((0, 0, 1))                  # up the stand
    cw = length / 2 * d.z - 0.0005                # its front foot edge half a millimetre into the chest
    # the top edge (centre + length/2 along d) half a millimetre into the frame's back
    top_w = cw + length / 2 * d.z
    cv = (-0.0005 - back_normal.z * (top_w - back_point.z)) / back_normal.y + back_point.y - length / 2 * d.y
    turned = Matrix.Translation((0, cv, cw)) @ lean.to_4x4()
    frame_turned = Matrix.Translation((0, 0, lift)) @ tilt.to_4x4()
    return frame_turned.inverted() @ turned


def _photo_image():
    """A little painted landscape for the print: sky, sun, hills and a path."""
    c = kit.Canvas(W - 2 * BORDER, H - 2 * BORDER, px_per_m=2000, paper=(0.62, 0.80, 0.95, 1.0))
    c.circle((0.022, 0.045), 0.014, width=0.001, colour=(1.0, 0.86, 0.45), fill=(1.0, 0.90, 0.55))
    c.fill([(-0.06, -0.01), (-0.03, 0.02), (0.0, 0.0), (0.03, 0.025), (0.06, 0.005), (0.06, -0.09), (-0.06, -0.09)],
           colour=(0.45, 0.62, 0.42))
    c.fill([(-0.06, -0.035), (-0.02, -0.02), (0.02, -0.03), (0.06, -0.015), (0.06, -0.09), (-0.06, -0.09)],
           colour=(0.30, 0.52, 0.25))
    c.fill([(-0.004, -0.024), (0.004, -0.024), (0.03, -0.09), (-0.02, -0.09)], colour=(0.86, 0.78, 0.58))
    return c.image("Photo Print")


def _photo_material():
    m = kit.ours(bpy.data.materials, "Photo Print")
    if m is None:
        m = kit.material("Photo Print", colour=(0.8, 0.8, 0.8), roughness=0.25)
        m.diffuse_color = (0.42, 0.60, 0.62, 1.0)      # (the Solid view shows the picture's main colours)
    nt = m.node_tree
    tex = nt.nodes.get("Photo") or nt.nodes.new("ShaderNodeTexImage")
    tex.name = "Photo"
    yours = tex.image if not kit.mine(tex.image) else None
    tex.image = _photo_image()
    kit.keep_unused(yours, f"the {m.name} material", "Shader Editor: the Image Texture node's browse button")
    tex.location = (-320, 260)
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def _frame(stage):
    """The frame as it is at the end of page `stage`: 2 a cube to size, 3 inset and extruded with a bevel,
    4 its picture, 5 its stand."""
    def picture(frame):
        def build():
            bm = bmesh.new()
            uv = bm.loops.layers.uv.new("UVMap")
            y = -D / 2 + RECESS - 0.001               # a millimetre in front of the recess: no flicker
            hw, hh = W / 2 - BORDER, H / 2 - BORDER
            vs = [bm.verts.new(p) for p in ((-hw, y, -hh), (hw, y, -hh), (hw, y, hh), (-hw, y, hh))]
            f = bm.faces.new(vs)                       # (facing -Y, the front)
            for loop, co in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                loop[uv].uv = co
            o = kit.mesh_object("Photo Frame Picture", bm, kit.collection(ROOM), parent=frame)
            return kit.paint(o, _photo_material())
        return kit.put("Photo Frame Picture", build)

    def stand(frame):
        def build():
            width, length, thick = STAND
            bm = bmesh.new()
            upright = Matrix.Diagonal((width, 1, length, 1)) @ Matrix.Rotation(math.radians(90), 4, "X")
            bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5, matrix=upright)
            o = kit.mesh_object("Photo Frame Stand", bm, kit.collection(ROOM), parent=frame)
            o.matrix_basis = _stand_matrix()
            kit.mod(o, "SOLIDIFY", thickness=thick, offset=-1.0)
            return kit.paint(o, "Dark Wood")
        return kit.put("Photo Frame Stand", build)

    def build():
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(W, D, H), verts=bm.verts)
        if stage >= 3:
            front = next(f for f in bm.faces if f.normal.y < -0.9)
            bmesh.ops.inset_individual(bm, faces=[front], thickness=BORDER, use_even_offset=True)
            r = bmesh.ops.extrude_face_region(bm, geom=[front])
            moved = [v for v in r["geom"] if isinstance(v, bmesh.types.BMVert)]
            bmesh.ops.translate(bm, vec=(0, RECESS, 0), verts=moved)
            if front.is_valid:
                bmesh.ops.delete(bm, geom=[front], context="FACES")
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        o = kit.mesh_object("Photo Frame", bm, kit.collection(ROOM))
        o.matrix_basis = _frame_matrix()
        kit.paint(o, "Dark Wood")
        if stage >= 3:
            kit.mod(o, "BEVEL", width=0.0015, segments=2, limit_method="ANGLE")
        if stage >= 4:
            picture(o)
        if stage >= 5:
            stand(o)
        return o
    return kit.put("Photo Frame", build)


# -- the vase: a profile spun round, with three flowers ------------------------------------------------------------
PROFILE = [(0.0, 0.0), (0.032, 0.0), (0.040, 0.002), (0.046, 0.010), (0.056, 0.045), (0.060, 0.085),
           (0.056, 0.125), (0.044, 0.165), (0.033, 0.195), (0.030, 0.215), (0.033, 0.232), (0.040, 0.245)]
VASE_HEIGHT = PROFILE[-1][1]
WALL = 0.004
# each stem: its foot inside the vase, its top (where the flower is), and the flower's colour
STEMS = [((-0.004, 0.002, 0.03), (-0.075, -0.015, 0.40), "Pink"),
         ((0.002, -0.003, 0.03), (0.012, -0.045, 0.47), "Coral"),
         ((0.005, 0.004, 0.03), (0.080, 0.020, 0.38), "Warm White")]
STEM_RADIUS = 0.0022
PETALS = 6
# one petal, from the flower's centre outwards along +Y: (distance, half width, lift) of its four edges
PETAL = [(0.003, 0.0025, 0.0), (0.013, 0.008, 0.0), (0.023, 0.008, 0.003), (0.033, 0.008, 0.009)]


def _stem_ends(i):
    """The stem's top and the direction it points there (where its flower faces)."""
    foot, top, _c = STEMS[i]
    foot, top = Vector(foot), Vector(top)
    handle = top - Vector((top.x - foot.x, top.y - foot.y, 0)) * 0.5 - Vector((0, 0, 0.09))
    return top, (top - handle).normalized(), handle


def _outline_image():
    """The vase's outline as a drawing on 1 cm squares: one side solid, the other faint, its points marked."""
    c = kit.Canvas(0.3, 0.3, px_per_m=1500)
    c.grid(0.01)
    base = -0.13
    pts = [(x, z + base) for x, z in PROFILE]
    c.line([(0, -0.15), (0, 0.15)], width=0.0008, colour=(0.6, 0.6, 0.65))
    c.line([(-x, y) for x, y in pts], width=0.0012, colour=(0.65, 0.72, 0.85))
    c.line(pts, width=0.0018)
    for p in pts:
        c.circle(p, 0.0022, width=0.0008, colour=(0.85, 0.30, 0.15), fill=(0.85, 0.30, 0.15))
    return c.image("Flower Vase Outline")


def show_outline():
    """Put the vase's outline up as a reference image, in the front view (Numpad 1), where the vase goes."""
    x, y, z, _t = layout.ROOM["Flower Vase"]
    o = kit.reference("Flower Vase Outline", _outline_image(), 0.3, location=(x, y + 0.08, z + 0.13))
    o.empty_image_depth = "DEFAULT"         # (in front of the room's back wall, which "Back" would draw over it)
    kit.say("The outline is up behind the vase's spot: press Numpad 1 and zoom in (Numpad . on a selected object). "
            "Its 1 cm squares give the sizes; the red dots are the points to click.")
    return o


def _flower_mesh(petals, centre):
    bm = bmesh.new()
    for k in range(petals):
        rot = Matrix.Rotation(2 * math.pi * k / PETALS, 3, "Z")
        rows = [(bm.verts.new(rot @ Vector((-w, y, z))), bm.verts.new(rot @ Vector((w, y, z)))) for y, w, z in PETAL]
        for (a, b), (c, d) in zip(rows, rows[1:]):
            bm.faces.new((a, b, d, c))
    if centre:
        r = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.0055)
        for f in {f for v in r["verts"] for f in v.link_faces}:
            f.material_index = 1
    return bm


def _vase(stage):
    """The vase as it is at the end of page `stage`: 6 the outline, 7 spun with Screw, given a wall (Solidify) and
    smoothed, 8 with three stems, 9 a first petal, 10 a whole first flower, 11 three flowers."""
    def stem(vase, i):
        def build():
            foot, _top, _c = STEMS[i]
            top, _d, handle = _stem_ends(i)
            cu = bpy.data.curves.new(f"Vase Flower Stem {i + 1}", "CURVE")
            cu.dimensions = "3D"
            cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = STEM_RADIUS, 2, True
            cu.resolution_u = 10
            sp = cu.splines.new("BEZIER")
            sp.bezier_points.add(1)
            p0, p1 = sp.bezier_points
            p0.co, p1.co = Vector(foot), top
            p0.handle_left_type = p0.handle_right_type = p1.handle_left_type = p1.handle_right_type = "FREE"
            p0.handle_left, p0.handle_right = Vector(foot) - Vector((0, 0, 0.05)), Vector(foot) + Vector((0, 0, 0.24))
            p1.handle_left, p1.handle_right = handle, top + (top - handle) * 0.3
            o = kit.new_object(f"Vase Flower Stem {i + 1}", cu, kit.collection(ROOM), parent=vase)
            return kit.paint(o, "Leaf")
        return kit.put(f"Vase Flower Stem {i + 1}", build)

    def flower(vase, i, petals, centre, turned):
        def build():
            top, direction, _h = _stem_ends(i)
            o = kit.mesh_object(f"Vase Flower {i + 1}", _flower_mesh(petals, centre), kit.collection(ROOM),
                                location=top, parent=vase, smooth=True)
            if turned:
                o.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
            kit.paint(o, STEMS[i][2], "Mustard")
            if centre:
                kit.mod(o, "SUBSURF", levels=2, render_levels=2)
            return o
        return kit.put(f"Vase Flower {i + 1}", build)

    def build():
        x, y, z, _t = layout.ROOM["Flower Vase"]
        o = kit.profile("Flower Vase", PROFILE, kit.collection(ROOM), location=(x, y, z))
        kit.paint(o, "Teal")
        if stage >= 7:
            kit.mod(o, "SCREW", angle=math.tau, steps=32, render_steps=32, use_merge_vertices=True,
                    use_normal_flip=True)
            kit.mod(o, "SOLIDIFY", thickness=WALL, offset=-1.0, use_even_offset=True)
            kit.mod(o, "SUBSURF", levels=2, render_levels=2)
            kit.shade(o, True)
        if stage >= 8:
            for i in range(len(STEMS)):
                stem(o, i)
        if stage == 9:
            flower(o, 0, 1, False, False)
        if stage >= 10:
            for i in range(len(STEMS) if stage >= 11 else 1):
                flower(o, i, PETALS, True, True)
        return o
    return kit.put("Flower Vase", build)


def page(stage):
    def do():
        if stage <= 5:
            kit.show(_frame(stage))
            return
        kit.need("Photo Frame", lambda: _frame(5))
        kit.show(_vase(stage))
    return do


def final():
    frame = kit.need("Photo Frame", lambda: _frame(5))
    vase = kit.need("Flower Vase", lambda: _vase(11))
    return [frame, vase] + [c for c in frame.children_recursive + vase.children_recursive]


def check():
    dg = bpy.context.evaluated_depsgraph_get()
    obs = bpy.data.objects
    frame, picture, stand = obs["Photo Frame"], obs["Photo Frame Picture"], obs["Photo Frame Stand"]
    assert [m.type for m in frame.modifiers] == ["BEVEL"], [m.type for m in frame.modifiers]
    assert picture.parent == frame and stand.parent == frame
    assert any(n.type == "TEX_IMAGE" and n.image for n in picture.active_material.node_tree.nodes)
    assert len(frame.data.polygons) == 14, len(frame.data.polygons)      # 6 + the 4 border faces + 4 recess walls
    lo, hi = kit.bounds([frame])
    assert abs(lo.z - TOP) < 0.001, lo.z                                  # it stands on the chest
    assert abs((hi.z - lo.z) - (H * math.cos(math.radians(TILT)) + D * abs(math.sin(math.radians(TILT))))) < 0.003
    # the picture sits in the recess, in front of its floor (no flicker), behind the border
    me = picture.evaluated_get(dg).to_mesh()
    ys = {round(v.co.y, 5) for v in me.vertices}
    assert ys == {round(-D / 2 + RECESS - 0.001, 5)}, ys
    picture.evaluated_get(dg).to_mesh_clear()
    # the stand's foot is on the chest and its top against the frame's back
    slo, _shi = kit.bounds([stand])
    assert abs(slo.z - TOP) < 0.002, slo.z
    back = frame.matrix_world @ Vector((0, D / 2, 0))
    normal = (frame.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()
    me = stand.evaluated_get(dg).to_mesh()
    gap = min((stand.matrix_world @ v.co - back).dot(normal) for v in me.vertices)
    stand.evaluated_get(dg).to_mesh_clear()
    assert -0.002 < gap < 0.0005, gap

    vase = obs["Flower Vase"]
    assert [m.type for m in vase.modifiers] == ["SCREW", "SOLIDIFY", "SUBSURF"], [m.type for m in vase.modifiers]
    lo, hi = kit.bounds([vase])
    size = hi - lo
    assert abs(lo.z - TOP) < 0.001 and abs(size.z - VASE_HEIGHT) < 0.01, (lo.z, size.z)
    assert 0.10 < size.x < 0.13 and abs(size.x - size.y) < 0.002, size
    # the outside faces point outwards (Screw's Flip), so Solidify grows the wall inwards
    me = vase.evaluated_get(dg).to_mesh()
    centre = vase.matrix_world.translation
    far = max(me.polygons, key=lambda f: Vector((f.center.x, f.center.y, 0)).length)
    assert far.normal.dot(Vector((far.center.x, far.center.y, 0)).normalized()) > 0.5
    vase.evaluated_get(dg).to_mesh_clear()
    stems = [obs[f"Vase Flower Stem {i}"] for i in (1, 2, 3)]
    flowers = [obs[f"Vase Flower {i}"] for i in (1, 2, 3)]
    for s, f in zip(stems, flowers):
        assert s.parent == vase and f.parent == vase and s.data.bevel_depth > 0
        p0, p1 = s.data.splines[0].bezier_points
        assert p0.co.z < 0.1 and Vector(p0.co[:2]).length < 0.02            # its foot inside the vase
        assert p1.co.z > VASE_HEIGHT + 0.1                                    # its flower well above the lip
        assert (f.location - p1.co).length < 1e-4                             # the flower on the stem's top
        assert len(f.data.polygons) > PETALS * 3 and len(f.data.materials) == 2
        assert [m.type for m in f.modifiers] == ["SUBSURF"]
    # the stems pass through the neck: at the neck's height, inside its opening
    neck_z, neck_r = 0.215, 0.030 - WALL
    for s in stems:
        p0, p1 = s.data.splines[0].bezier_points
        line = interpolate_bezier(p0.co, p0.handle_right, p1.handle_left, p1.co, 400)
        at = min(line, key=lambda c: abs(c.z - neck_z))
        assert Vector(at[:2]).length + STEM_RADIUS < neck_r, (s.name, Vector(at[:2]).length)
    assert {flowers[i].active_material.name for i in range(3)} == {"Pink", "Coral", "Warm White"}
    room = kit.collection(ROOM, create=False)
    assert all(o.name in room.objects for o in [frame, picture, stand, vase] + stems + flowers)


PAGES = [
    dict(title="What you will make",
         goal="Two small things for the top of the chest of drawers: a photo frame leaning on its stand, and a vase "
              "with three flowers. The frame teaches inset, extrude and duplicating faces; the vase is one outline "
              "spun round.",
         steps=["Keep your study room open if you made parts 1 to 3: both pieces stand on the chest of drawers by the "
                "back wall, 80 cm up.",
                "Or start a new file (Ctrl + N > General): the pieces go to the same spot, standing on nothing for "
                "now.",
                "Delete the default cube if it is there: click it, press X (delete) and pick Delete.",
                "Press N to open the sidebar on the right of the 3D view. Its Item tab shows the selected object's "
                "Location, Rotation, Scale and Dimensions, and you can type into all of them.",
                "Look around as in part 1: middle mouse drag orbits, Shift + middle mouse drag pans, the mouse wheel "
                "zooms. Numpad . zooms in on the selection."],
         keys=[("Ctrl + N", "new file"), ("Click", "select"), ("X", "delete"), ("N", "sidebar"),
               ("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom"), ("Numpad .", "zoom in on the selection"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="The frame: a cube to size",
         goal="The frame starts as a cube made 15 cm wide, 1.6 cm deep and 20 cm tall. Then it leans back a little, "
              "the way a photo frame stands on a shelf.",
         steps=["Press Shift + A (add menu) > Mesh > Cube.",
                "In the sidebar's Item tab (N), type Dimensions X 0.15, Y 0.016, Z 0.2. Click a field, type the "
                "number and press Enter.",
                "Press Ctrl + A > Scale (Object menu > Apply > Scale). Scale goes back to 1, 1, 1, and the mesh "
                "itself is now that size.",
                "Set Location X 0.5, Y 1.2, Z 0.9. Set Rotation X -12 (it leans back) and Z -15 (it turns a little to "
                "face the room).",
                "Press F2, type Photo Frame and press Enter.",
                "Material tab (the red sphere near the bottom of the Properties editor's tabs): New, name it Dark "
                "Wood and make its Base Color a dark brown."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar"), ("Click", "edit a field"), ("Enter", "confirm"),
               ("Ctrl + A", "apply menu"), ("F2", "rename")],
         note="Dimensions are the easiest way to size a box, but they scale the object, so apply the scale "
              "afterwards. With Scale left at 0.075 or 0.008, Inset, Bevel and Solidify would come out uneven.",
         do=page(2)),
    dict(title="The border: inset and extrude",
         goal="A frame is a border round a recess. Inset makes a smaller face inside the front face, leaving a 2 cm "
              "border; Extrude pushes that face in, so the picture sits below the border.",
         steps=["Press Tab (Edit Mode on and off), then 3 (face select). Click the front face, the big face that "
                "looks into the room.",
                "Press I (inset), type 0.02 and press Enter: a border 2 cm wide.",
                "Press E (extrude), type -0.006 and press Enter. The minus sends the middle face 6 mm into the "
                "frame.",
                "Press Tab to go back to Object Mode.",
                "Properties editor > Modifier tab (the blue wrench) > Add Modifier > Generate > Bevel: Amount 0.0015 "
                "m, Segments 2, Limit Method Angle. The frame's edges catch the light."],
         keys=[("Tab", "Edit Mode on and off"), ("3", "face select"), ("Click", "select"), ("I", "inset"),
               ("Enter", "confirm"), ("E", "extrude"), ("Right-click", "cancel"), ("Ctrl + Z", "undo"),
               ("A", "select all"), ("M", "merge menu")],
         note="If you cancel an extrude with right-click, its new faces stay behind, on top of the old ones. Press "
              "Ctrl + Z, or A (select all) then M > By Distance to merge the doubled points.",
         do=page(3)),
    dict(title="The picture: a duplicated face",
         goal="The picture is a copy of the recessed face, made into its own object so it can have its own material: "
              "a photo.",
         steps=["Select the frame and press Tab (Edit Mode). Click the recessed face.",
                "Press Shift + D (duplicate), then Y twice: the second Y follows the frame's own axes. Type -0.001 "
                "and press Enter: a copy a millimetre in front of the recess.",
                "Press P (separate) > Selection: the copy becomes a new object. Press Tab, click the copy, press F2 "
                "and name it Photo Frame Picture.",
                "With it selected, press Tab, A, then U (the UV menu: how an image lies on the faces) > Reset. Now "
                "the face shows the whole of a picture. Press Tab.",
                "Material tab: click the X beside the material's name, then New, and name it Photo Print.",
                "Click the small yellow dot beside Base Color > Image Texture, then Open, and pick a photo of yours. "
                "(Do It for Me paints a little landscape instead.)"],
         keys=[("Tab", "Edit Mode on and off"), ("Click", "select"), ("Shift + D", "duplicate"),
               ("Y, Y", "(while moving) the object's own Y"), ("Enter", "confirm"), ("P", "separate menu"),
               ("F2", "rename"), ("A", "select all"), ("U", "UV menu")],
         note="Two faces in exactly the same place flicker, showing bits of each (z-fighting). That is why the copy "
              "moves out by a millimetre.",
         do=page(4)),
    dict(title="The stand",
         goal="A strip at the back holds the frame up: a copy of the picture, made narrow, given a thickness and "
              "leant the other way. The picture and the stand are then parented to the frame, so all three move "
              "together.",
         steps=["In Object Mode, click the picture. Press Shift + D, then right-click: a copy in the same place. Name "
                "it Photo Frame Stand (F2).",
                "Object > Set Origin > Origin to Geometry, so it scales and turns about its own middle.",
                "In the Item tab: Dimensions X 0.035 and Z 0.15, then press Ctrl + A > Scale. Material tab: pick Dark "
                "Wood from the browse list (the sphere button left of the name).",
                "Add Modifier > Generate > Solidify, Thickness 0.004 m. Set Rotation X to 25.",
                "Press Numpad 3 for a side view. Press G and move it until its top touches the frame's back and its "
                "foot rests on the chest top (Z 0.8).",
                "Click the picture, Shift + click the stand, then Shift + click the frame last (the active one, "
                "lighter orange). Press Ctrl + P (parent) > Object."],
         keys=[("Click", "select"), ("Shift + D", "duplicate"), ("Right-click", "(after Shift + D) stay in place"),
               ("F2", "rename"), ("Ctrl + A", "apply menu"), ("Numpad 3", "side view"), ("G", "move"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent to active")],
         note="The origin (the orange dot) is what an object scales and rotates about. A copy keeps the origin of the "
              "object it came from, here the middle of the frame: that is why Origin to Geometry comes first.",
         do=page(5)),
    dict(title="The vase's outline",
         goal="A vase is round, so you draw only half its outline, as a line of points. It runs from the middle of "
              "the base out to the foot, up the belly, in at the neck and out at the lip.",
         steps=["Put the 3D cursor where the vase goes: sidebar (N), View tab > 3D Cursor: Location X 1, Y 1.22, Z "
                "0.8.",
                "Click Show the Vase Outline below for a drawing to trace.",
                "Press Shift + A > Mesh > Plane. Press Tab, A, then M (merge) > At Center: the plane becomes one "
                "vertex, at the cursor.",
                "Press Numpad 1 (front view) and zoom in with the mouse wheel. The vertex is on the first red dot.",
                "Ctrl + right-click on each of the other dots in turn, upwards. Each click adds a vertex joined to "
                "the last one; Ctrl + Z undoes a wrong one.",
                "Press Tab and name the object Flower Vase (F2). Material: New, a teal colour, named Teal."],
         keys=[("N", "sidebar"), ("Click", "press a button"), ("Shift + A", "add menu"),
               ("Tab", "Edit Mode on and off"), ("A", "select all"), ("M", "merge menu"), ("Numpad 1", "front view"),
               ("Mouse wheel", "zoom"), ("Ctrl + right-click", "add a joined vertex"), ("Ctrl + Z", "undo"),
               ("F2", "rename")],
         actions=[("Show the Vase Outline", "IMAGE_REFERENCE", show_outline)],
         note="The first point must be exactly on the middle line (X 0 in the object's space), or the base gets a "
              "hole. If it is off, select it and type 0 in the sidebar's Vertex X.",
         do=page(6)),
    dict(title="Spin it: Screw, Solidify, Subdivision",
         goal="Three modifiers turn the outline into a vase: Screw spins it round the Z axis, Solidify gives it a 4 "
              "mm wall, and Subdivision Surface makes it smooth.",
         steps=["Select the vase. Add Modifier > Generate > Screw: Angle 360, Steps Viewport 32, Render 32. Tick "
                "Merge (it closes the base's middle).",
                "Open the Viewport Overlays menu (the small arrow beside the two overlapping circles, top right of "
                "the 3D view). Tick Face Orientation: blue is a face's outside, red its inside.",
                "If the vase is red, open the Screw modifier's Normals panel (normals: the way faces point) and tick "
                "Flip. Untick Face Orientation again.",
                "Add Modifier > Generate > Solidify: Thickness 0.004 m, tick Even Thickness.",
                "Press Ctrl + 2 (Add Modifier > Generate > Subdivision Surface, Levels Viewport 2, Render 2). Then "
                "Object > Shade Smooth."],
         keys=[("Click", "select"), ("Ctrl + 2", "Subdivision Surface, level 2")],
         note="A profile drawn upwards from the middle ends up inside out after the spin: its faces point into the "
              "vase. Solidify then grows the wall outwards and renders shade it wrongly; Flip puts it right.",
         do=page(7)),
    dict(title="Stems: curves with a bevel",
         goal="Each stem is a curve, a line with no faces, given a round cross-section 4 mm thick by its Bevel "
              "setting. Three stems start low inside the vase, rise through the neck and lean outwards.",
         steps=["Press Shift + A > Curve > Bézier. Press Tab (Edit Mode): two points, each with two handles.",
                "It starts 2 m long: press A, then S, 0.1, Enter. Press Numpad 1 (front view).",
                "Click the left point and move it (G) down into the vase, 3 cm above its base. Click the right point "
                "and move it to where the first flower goes: about 40 cm above the base, leaning out.",
                "Move the handles (click a handle's end, press G) so the stem rises straight out of the vase and "
                "bends out near the top. Press Tab.",
                "Object Data Properties (the green curve icon) > Geometry > Bevel: Depth 0.0022 m, Resolution 2, tick "
                "Fill Caps. Material: New, green, named Leaf. Name it Vase Flower Stem 1 (F2).",
                "Make stems 2 and 3: press Shift + D and right-click, twice, and name the copies Vase Flower Stem 2 "
                "and 3. In Edit Mode, move their top points: one taller in the middle, one leaning the other way."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("A", "select all"), ("S", "scale"),
               ("Enter", "confirm"), ("Numpad 1", "front view"), ("Click", "select a point or handle"), ("G", "move"),
               ("F2", "rename"), ("Shift + D", "duplicate"), ("Right-click", "(after Shift + D) stay in place"),
               ("Numpad 7", "top view")],
         note="Check from above (Numpad 7) that every stem passes through the neck's opening, not through the glaze.",
         do=page(8)),
    dict(title="A petal: a plane with loop cuts",
         goal="A petal is a small plane made longer, cut across twice so it can bend, narrowed at its base and curled "
              "up at its tip.",
         steps=["Put the 3D cursor on the first stem's top: select the stem, press Tab, click its top point, then "
                "Shift + S (snap menu) > Cursor to Selected. Press Tab.",
                "Press Shift + A > Mesh > Plane and name it Vase Flower 1 (F2). Press Tab, A, then S, 0.008, Enter "
                "and S, Y, 1.9, Enter: a petal 1.6 cm by 3 cm.",
                "Press G, Y, 0.018, Enter to move it out from the centre. Press Ctrl + R over a long side, roll the "
                "wheel to 2 cuts, click, then right-click: two loops, evenly spaced.",
                "Press 2 (edge select). Click the edge nearest the centre and press S, X, 0.3, Enter: a narrow base.",
                "Click the far edge and press G, Z, 0.009, Enter. Click the edge next to it: G, Z, 0.003, Enter. The "
                "tip curls up.",
                "Material: New, pink, named Pink. Press Tab."],
         keys=[("Tab", "Edit Mode on and off"), ("Click", "select"), ("Shift + S", "snap menu"),
               ("Shift + A", "add menu"), ("F2", "rename"), ("A", "select all"), ("S", "scale"),
               ("X / Y / Z", "(while scaling or moving) one axis"), ("Enter", "confirm"), ("G", "move"),
               ("Ctrl + R", "loop cut"), ("Mouse wheel", "(during a loop cut) more cuts"),
               ("Right-click", "leave the cuts evenly spaced"), ("2", "edge select")],
         note="Loop cuts give a flat face places to bend: a plane with no cuts can only tilt. Do not cut more than "
              "you need, though: every extra loop is more to move by hand.",
         do=page(9)),
    dict(title="A flower: petals round the centre",
         goal="Copies of the petal, each turned 60 degrees round the flower's centre, make a six-petal flower. A "
              "small ball sits in the middle.",
         steps=["Select the flower and press Tab, then 3. With the mouse over the 3D view, press . (full stop, the "
                "pivot menu) > 3D Cursor: turning now happens round the cursor, the stem's top.",
                "Press A, then Shift + D and right-click (the copy stays in place). Press R, Z, 60, Enter: a second "
                "petal, turned round the stem's top.",
                "The new petal stays selected: Shift + D, right-click, R, Z, 60, Enter four more times makes six.",
                "Press Shift + A > Ico Sphere. In its panel (bottom left, or F9) set Radius 0.0055 and Subdivisions "
                "2. Add a second material slot (+), New, mustard yellow, named Mustard, and click Assign.",
                "Press . > Median Point to put the pivot back. Press Tab, then Ctrl + 2 (Subdivision Surface) and "
                "Object > Shade Smooth.",
                "Turn the flower to face along its stem: press R and move the mouse, or type a Rotation in the Item "
                "tab."],
         keys=[("Tab", "Edit Mode on and off"), ("3", "face select"), (". (full stop)", "pivot menu"),
               ("A", "select all"), ("Shift + D", "duplicate"), ("Right-click", "(after Shift + D) stay in place"),
               ("R", "rotate"), ("Z", "(while rotating) about Z"), ("Enter", "confirm"), ("Shift + A", "add menu"),
               ("F9", "last action's settings"), ("Ctrl + 2", "Subdivision Surface, level 2")],
         note="The pivot point is what turning and scaling happen round. On Median Point each copy would spin on the "
              "spot; on 3D Cursor it swings round the flower's middle. Left on 3D Cursor, scaling would later pull "
              "everything towards the cursor.",
         do=page(10)),
    dict(title="More flowers, and their colours",
         goal="Two copies of the flower go on the other stems, in other colours. That finishes the vase, and the top "
              "of the chest.",
         steps=["Put the cursor on stem 2's top: select the stem, Tab, click the top point, Shift + S > Cursor to "
                "Selected, Tab.",
                "Click the flower, press Shift + D and right-click. Press Shift + S > Selection to Cursor, and turn "
                "it to face along that stem (R). Name it Vase Flower 2 (F2).",
                "Do the same for stem 3, and name that flower Vase Flower 3.",
                "Material tab, on a copy: the petals' material shows a 3 beside its name (three flowers share it). "
                "Click the 3 to give this flower its own copy.",
                "Rename the copy and change its colour: Coral for flower 2, Warm White for flower 3.",
                "Press Z > Material Preview to see the colours. Parent the stems and flowers to the vase: click them, "
                "Shift + click the vase last, Ctrl + P > Object."],
         keys=[("Ctrl + A", "apply menu"), ("I", "inset"), ("E", "extrude"), ("Shift + D", "duplicate"),
               ("P", "separate menu"), ("Ctrl + right-click", "add a joined vertex"), ("Shift + S", "snap menu"),
               (". (full stop)", "pivot menu"), ("Ctrl + P", "parent to active"), ("Z", "shading menu")],
         note="Duplicates share their materials, so changing the colour of one changes them all. Clicking that number "
              "(Make Single User) gives a copy its own.",
         do=page(11)),
]
