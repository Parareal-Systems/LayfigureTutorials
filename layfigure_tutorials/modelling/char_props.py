"""A hat, a cup and a scarf: three props on Pip, each joined to the rig in its own way.

Teaches: a hat from a cylinder (the bottom face deleted, a brim extruded and scaled out, an inset top, a loop cut for a
band), Solidify and Subdivision Surface; parenting to a bone (Ctrl + P > Bone) and why plain object parenting does not
follow the head; a side table and a cup; keyframing a reach with the IK hand control; picking the cup up with a Child
Of constraint (Set Inverse at the pick-up frame, Influence keyed from 0 to 1); a scarf fitted round the neck with a
Shrinkwrap modifier, its weights copied from the body with a Data Transfer modifier (Vertex Groups, Nearest Face
Interpolated, Generate Data Layers) and bent by an Armature modifier; rigid things on a bone, soft things deformed.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import char_pose as cp
from . import character as ch
from . import kit

KEY = "char_props"
TITLE = "5. A hat, a cup and a scarf"
HAT, TABLE, CUP, SCARF = "Pip Hat", "Pip Table", "Pip Cup", "Pip Scarf"
OBJECTS = [HAT, TABLE, CUP, SCARF]

# what each page adds (the page numbers)
HAT_SHAPE, HAT_LOOK, HAT_BONE, CUP_MADE, REACH, PICK_UP, SCARF_SHAPE, SCARF_FIT, SCARF_WEIGHTS, SCARF_BEND = \
    range(2, 12)
LAST = SCARF_BEND
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)

# the hat: a cylinder 24 sides round, 24 cm across, its bottom where Pip's head is about as wide
HAT_SIDES, HAT_R, HAT_H, HAT_Z = 24, 0.12, 0.11, 1.16
HAT_INSET = 0.015               # the top's inset
BRIM = [(1.4, -0.006), (1.25, -0.02)]   # two rings out: (scale, then down by), so the brim flares down
BAND = 0.03                     # the band: the crown's lowest 3 cm
HAT_THICK = 0.006
HEAD_TURN = [(Z, 30), (X, -10)]                 # page 4's try-it: R, Z, 30, then R, X, -10 on the head

# the table and the cup, in front of Pip's right hand
SPOT = (-0.35, -0.20)           # their middle (x, y)
TABLE_TOP = 0.50
CUP_R, CUP_H, CUP_SIDES = 0.035, 0.08, 16
CUP_THICK = 0.004

# the reach (keys on the hand control, the chest and the head) and the pick-up
END = 60
PICK = 22                       # the pick-up frame: Set Inverse here; Influence 0 at 21, 1 at 22
GRIP = [(Z, 90), (Y, 90)]                       # the right hand pointing forward, its palm facing out, at the cup
REACH_MOVE = (0.16, -0.15, -0.145)              # the hand control at the cup
LIFT_MOVE = (0.30, -0.20, 0.05)                 # and lifted in front of the chest
POSES = {                       # frame: {bone: (move, turns)}; the chest and then the head turned in this order
    1: {"hand_ik.L": cp.ARMS_DOWN["hand_ik.L"], "hand_ik.R": cp.ARMS_DOWN["hand_ik.R"]},
    18: {"hand_ik.R": (REACH_MOVE, GRIP), "chest": ((0, 0, 0), [(X, 8)]), "head": ((0, 0, 0), [(X, 20), (Z, -25)])},
    44: {"hand_ik.R": (LIFT_MOVE, GRIP), "head": ((0, 0, 0), [(X, 10), (Z, -12)])},
}
POSES[26] = POSES[18]           # (the hand holds still while it takes the cup)
KEYED = {1: ["hand_ik.L", "hand_ik.R", "chest", "head"], 18: ["hand_ik.R", "chest", "head"],
         26: ["hand_ik.R", "chest", "head"], 44: ["hand_ik.R", "chest", "head"]}
ACTION, CUP_ACTION = "Pip Pick Up", "Pip Cup Pick Up"
SHOW_FRAME = 44                 # where Do It for Me leaves the timeline from the reach on: the cup lifted

# the scarf: a tube round the neck and a tail down the chest, fitted to the body
SCARF_SIDES, SCARF_R, SCARF_Z, SCARF_H = 16, 0.10, 0.81, 0.08
SCARF_RINGS = 4                 # the tube's rings (2 loop cuts)
TAIL_POINTS = (12, 14)          # the bottom ring's points the tail hangs from (Pip's front left)
TAIL_DROP, TAIL_RINGS = 0.20, 4
SCARF_GAP = 0.012               # the Shrinkwrap's Offset: how far the scarf stands off the skin
SCARF_THICK = 0.012


def _coll():
    return ch.collection()


def _rig():
    """Pip bound to the rig with the IK controls of part 4 (ours is given them when it has not got them). Returns
    (body, rig)."""
    return cp.controls()


# -- the hat -----------------------------------------------------------------------------------------------------------
def _ring(bm, radius, z, sides):
    return [bm.verts.new((radius * math.cos(2 * math.pi * i / sides), radius * math.sin(2 * math.pi * i / sides), z))
            for i in range(sides)]


def _hat_mesh():
    """The hat as modelled on page 2, in its own space (the origin in the middle of the cylinder, as Add Cylinder puts
    it): the crown with a loop cut for the band, an inset top, no bottom face, and two rings of brim."""
    bm = bmesh.new()
    half = HAT_H / 2
    rings = [_ring(bm, HAT_R, z, HAT_SIDES) for z in (-half, -half + BAND, half)]
    r, z = HAT_R, -half
    for scale, down in BRIM:
        r, z = r * scale, z + down
        rings.insert(0, _ring(bm, r, z, HAT_SIDES))
    inner = _ring(bm, HAT_R - HAT_INSET, half, HAT_SIDES)
    rings.append(inner)
    n = HAT_SIDES
    for k, (a, b) in enumerate(zip(rings, rings[1:])):
        for i in range(n):
            f = bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
            f.material_index = 1 if k == len(BRIM) else 0        # (the band: the crown's bottom row of faces)
    bm.faces.new(inner)
    bm.normal_update()
    return bm


def _hat(stage):
    def build():
        o = kit.mesh_object(HAT, _hat_mesh(), _coll(), location=(0, 0, HAT_Z + HAT_H / 2), smooth=stage >= HAT_LOOK)
        if stage >= HAT_LOOK:
            kit.mod(o, "SOLIDIFY", thickness=HAT_THICK, offset=-1.0, use_even_offset=True)
            kit.mod(o, "SUBSURF", "Subdivision", levels=2, render_levels=2)
            kit.paint(o, "Navy", "Coral")
        return o
    o = kit.put(HAT, build)
    if stage >= HAT_BONE:
        _body, rig = ch.bound()
        _on_bone(o, rig, "head")
    return o


def _on_bone(o, rig, bone):
    """Ctrl + P > Bone, done with the rig in its rest position (so the prop sits where it was modelled)."""
    keep = rig.data.pose_position
    rig.data.pose_position = "REST"
    ch.bone_parent(o, rig, bone)
    rig.data.pose_position = keep
    bpy.context.view_layer.update()


# -- the table and the cup ---------------------------------------------------------------------------------------------
def _cylinder(bm, radius, depth, z, sides=24, top=True, bottom=True):
    r = bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=radius, radius2=radius, depth=depth,
                              matrix=Matrix.Translation((0, 0, z)))
    bm.normal_update()
    caps = [f for f in {f for v in r["verts"] for f in v.link_faces} if len(f.verts) == sides
            and ((f.normal.z > 0.9 and not top) or (f.normal.z < -0.9 and not bottom))]
    bmesh.ops.delete(bm, geom=caps, context="FACES_ONLY")


def _table():
    def build():
        bm = bmesh.new()                         # (its origin is the top's: the active one when they were joined)
        top = TABLE_TOP - 0.015
        _cylinder(bm, 0.12, 0.03, 0.0)                                             # the top
        _cylinder(bm, 0.02, TABLE_TOP - 0.05, (TABLE_TOP - 0.03 + 0.02) / 2 - top, 12, False, False)  # the stem, open
        _cylinder(bm, 0.09, 0.02, 0.01 - top)                                      # the foot
        o = kit.mesh_object(TABLE, bm, _coll(), location=(*SPOT, top), smooth=30)
        kit.mod(o, "BEVEL", width=0.004, segments=2, limit_method="ANGLE", harden_normals=True)
        return kit.paint(o, "Light Wood")
    return kit.put(TABLE, build)


def _cup(stage):
    def build():
        bm = bmesh.new()
        _cylinder(bm, CUP_R, CUP_H, 0.0, CUP_SIDES, top=False)
        o = kit.mesh_object(CUP, bm, _coll(), location=(*SPOT, TABLE_TOP + CUP_H / 2), smooth=30)
        kit.mod(o, "SOLIDIFY", thickness=CUP_THICK, offset=-1.0, use_even_offset=True)
        kit.mod(o, "BEVEL", width=0.0015, segments=2, limit_method="ANGLE", harden_normals=True)
        return kit.paint(o, "Sky")
    o = kit.put(CUP, build)                      # (an animation of yours on our old cup is kept: kit.keep_animation)
    if stage >= PICK_UP:
        _child_of(o)
    return o


# -- the reach and the pick-up -----------------------------------------------------------------------------------------
def _turn_now(o, bone, axis, degrees):
    """R, an axis, an angle on a bone as it is posed now: a turn about the world axis through its head."""
    bpy.context.view_layer.update()
    pb = o.pose.bones[bone]
    m = o.matrix_world @ pb.matrix
    head = m.translation.copy()
    turn = Matrix.Translation(head) @ Matrix.Rotation(math.radians(degrees), 4, Vector(axis)) @ \
        Matrix.Translation(-head)
    pb.matrix = o.matrix_world.inverted() @ turn @ m


def _pose_frame(o, frame):
    """The pose keyed at `frame`, from the rest pose: the hand controls moved and turned (G, R), then the chest and the
    head turned (R), in that order."""
    ch.rest_pose(o)
    spec = POSES[frame]
    for bone in ("hand_ik.L", "hand_ik.R"):
        cp.place(o, bone, *spec.get(bone, cp.ARMS_DOWN[bone]))
    for bone in ("chest", "head"):
        for axis, degrees in spec.get(bone, ((), ()))[1]:
            _turn_now(o, bone, axis, degrees)
    bpy.context.view_layer.update()


def _new_action(owner, name):
    """Our action `name` made afresh and put on `owner`. The one there comes off it (see kit.take_off_animation), kept
    with a fake user so it is saved: ours too (e.g. the wave), and for one of yours the status line says so."""
    was = kit.take_off_animation(owner)
    if was is not None:
        was.use_fake_user = True
    old = kit.ours(bpy.data.actions, name)
    if old is not None:
        bpy.data.actions.remove(old)
    ad = owner.animation_data_create()
    ad.action = kit.new_data(bpy.data.actions, name)
    return ad.action


def _has_reach(o):
    ad = o.animation_data
    return ad is not None and ad.action is not None and ad.action is kit.ours(bpy.data.actions, ACTION)


def _reach(o):
    """Page 6: the reach keyed on our action: arms down at frame 1; the right hand at the cup at 18, Pip leaning and
    looking at it; still there at 26; the cup lifted in front of the chest at 44."""
    if not kit.mine(o) or "hand_ik.R" not in o.pose.bones:
        kit.say("The reach is keyed on the hand control of part 4's rig: your own Pip Rig is left as it is.")
        return
    _new_action(o, ACTION)
    for frame in sorted(POSES):
        _pose_frame(o, frame)
        for name in KEYED[frame]:
            pb = o.pose.bones[name]
            for path in ("location", "rotation_quaternion", "scale"):
                pb.keyframe_insert(path, frame=frame, group=name)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, END


def _child_of(cup):
    """Page 7: a Child Of constraint to the hand bone, its inverse set at the pick-up frame (Set Inverse), and its
    Influence keyed 0 at frame 21 and 1 at 22."""
    _body, rig = _rig()
    if not _has_reach(rig):
        _reach(rig)
    if "hand.R" not in rig.pose.bones:
        return None
    scene = bpy.context.scene
    keep = scene.frame_current
    scene.frame_set(PICK)
    con = cup.constraints.new("CHILD_OF")
    con.name = "Child Of"
    con.target, con.subtarget = rig, "hand.R"
    con.inverse_matrix = (rig.matrix_world @ rig.pose.bones["hand.R"].matrix).inverted()
    con.set_inverse_pending = False
    _new_action(cup, CUP_ACTION)
    for frame, value in ((PICK - 1, 0.0), (PICK, 1.0)):
        con.influence = value
        cup.keyframe_insert(f'constraints["{con.name}"].influence', frame=frame)
    scene.frame_set(keep)
    return con


def _take_off_reach(rig):
    """Before page 6 there is no reach: ours comes off the rig (any other animation stays), and our cup lets go of the
    hand (an animation of yours on it is kept, see kit.take_off_animation)."""
    kit.take_off_animation(rig, only=ACTION)
    cup = bpy.data.objects.get(CUP)
    if kit.mine(cup):
        for c in [c for c in cup.constraints if c.type == "CHILD_OF"]:
            cup.constraints.remove(c)
        kit.take_off_animation(cup)


# -- the scarf ---------------------------------------------------------------------------------------------------------
def _scarf_mesh():
    """Page 8: a tube with no caps (Add Cylinder, Cap Fill Type Nothing) and 2 loop cuts round it; two edges of its
    bottom ring, at Pip's front left, extruded down 20 cm into a tail with 3 loop cuts."""
    bm = bmesh.new()
    n, half = SCARF_SIDES, SCARF_H / 2
    rings = [_ring(bm, SCARF_R, -half + SCARF_H * k / (SCARF_RINGS - 1), n) for k in range(SCARF_RINGS)]
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    first, last = TAIL_POINTS
    column = rings[0][first:last + 1]
    for k in range(1, TAIL_RINGS + 1):
        lower = [bm.verts.new((v.co.x, v.co.y, v.co.z - TAIL_DROP * k / TAIL_RINGS)) for v in rings[0][first:last + 1]]
        for i in range(len(lower) - 1):
            bm.faces.new((lower[i], lower[i + 1], column[i + 1], column[i]))
        column = lower
    bm.normal_update()
    return bm


def _at_rest(rig, fn):
    """fn() with the rig in its rest position (Object Data tab > Pose: Rest Position), then back."""
    keep = rig.data.pose_position
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    try:
        return fn()
    finally:
        rig.data.pose_position = keep
        bpy.context.view_layer.update()


def _scarf(stage):
    """The scarf at the end of page `stage`: 8 the tube and tail; 9 fitted with Shrinkwrap (applied), Solidify,
    Subdivision Surface and its colour; 10 Pip's weights copied with Data Transfer (applied); 11 an Armature modifier
    first in the stack, and the rig its parent."""
    body, rig = _rig()

    def build():
        o = kit.mesh_object(SCARF, _scarf_mesh(), _coll(), location=(0, 0, SCARF_Z), smooth=stage >= SCARF_FIT)
        if stage < SCARF_FIT:
            return o

        def fit():
            kit.mod(o, "SHRINKWRAP", target=body, wrap_method="NEAREST_SURFACEPOINT", wrap_mode="OUTSIDE_SURFACE",
                    offset=SCARF_GAP)
            kit.apply(o, "Shrinkwrap")
            if stage >= SCARF_WEIGHTS:
                m = kit.mod(o, "DATA_TRANSFER", object=body, use_vert_data=True, data_types_verts={"VGROUP_WEIGHTS"},
                            vert_mapping="POLYINTERP_NEAREST")
                with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
                    bpy.ops.object.datalayout_transfer(modifier=m.name)
                kit.apply(o, m)
        _at_rest(rig, fit)
        if stage >= SCARF_BEND:
            kit.mod(o, "ARMATURE", object=rig)
        kit.mod(o, "SOLIDIFY", thickness=SCARF_THICK, offset=1.0, use_even_offset=True)
        kit.mod(o, "SUBSURF", "Subdivision", levels=2, render_levels=2)
        return kit.paint(o, "Mustard")
    o = kit.put(SCARF, build)
    if stage >= SCARF_BEND:
        bpy.context.view_layer.update()
        o.parent = rig
        o.matrix_parent_inverse = rig.matrix_world.inverted()
    return o


# -- the pages ---------------------------------------------------------------------------------------------------------
def _kept_or_built(name, make, ready):
    """The object `name` as it is when it is yours (a mesh) or ours and ready(o); otherwise make() builds ours."""
    o = bpy.data.objects.get(name)
    if o is not None and (ready(o) if kit.mine(o) else o.type == "MESH"):
        return o
    return make()


def _hat_ready(o):
    return o.parent_type == "BONE" and o.parent_bone == "head" and bool(o.modifiers)


def _cup_ready(stage):
    return lambda o: any(c.type == "CHILD_OF" for c in o.constraints) == (stage >= PICK_UP)


def _select(rig, names):
    ch.pose_mode(rig)
    for pb in rig.pose.bones:
        pb.select = pb.name in names
    rig.data.bones.active = rig.data.bones[names[0]]


def page(stage):
    def do():
        _body, rig = _rig() if stage >= REACH else ch.bound()
        mine = kit.mine(rig)
        if stage < REACH and mine:
            _take_off_reach(rig)
            ch.rest_pose(rig)
        if stage <= HAT_BONE:
            _hat(stage)
        else:
            _kept_or_built(HAT, lambda: _hat(LAST), _hat_ready)
        if stage == CUP_MADE:
            _table()
        elif stage > CUP_MADE:
            _kept_or_built(TABLE, _table, lambda o: True)
        if stage == REACH or (stage > REACH and not _has_reach(rig)):
            _reach(rig)
        if stage in (CUP_MADE, PICK_UP):
            _cup(stage)
        elif stage > CUP_MADE:
            _kept_or_built(CUP, lambda: _cup(stage), _cup_ready(stage))
        if stage >= SCARF_SHAPE:
            _scarf(stage)
        if stage >= REACH:
            bpy.context.scene.frame_set(SHOW_FRAME)
        elif stage == HAT_BONE and mine:
            for axis, degrees in HEAD_TURN:
                _turn_now(rig, "head", axis, degrees)
        if stage == REACH and mine:
            _select(rig, ["hand_ik.R", "chest", "head"])
            return
        main = {HAT_SHAPE: HAT, HAT_LOOK: HAT, HAT_BONE: HAT, CUP_MADE: CUP, REACH: CUP, PICK_UP: CUP}.get(stage, SCARF)
        kit.show(bpy.data.objects[main])
    return do


def final():
    _body, rig = _rig()
    if not all(n in bpy.data.objects for n in OBJECTS) or (kit.mine(rig) and not _has_reach(rig)):
        page(LAST)()
    return [bpy.data.objects[n] for n in OBJECTS]


def _relative(o, rig, bone):
    """`o` as seen from a bone: what stays the same while it is carried by that bone."""
    return (rig.matrix_world @ rig.pose.bones[bone].matrix).inverted() @ o.matrix_world


def _clearance(o, body):
    """The least distance of `o`'s points outside `body`'s skin, as they are now (negative: inside it)."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev, skin = o.evaluated_get(dg), body.evaluated_get(dg)
    me = ev.to_mesh()
    to_body = body.matrix_world.inverted() @ o.matrix_world
    least = 1.0
    for v in me.vertices:
        p = to_body @ v.co
        ok, at, normal, _i = skin.closest_point_on_mesh(p)
        if ok:
            least = min(least, (p - at).dot(normal))
    ev.to_mesh_clear()
    return least


def check():
    hat, table, cup, scarf = (bpy.data.objects[n] for n in OBJECTS)
    body, rig = bpy.data.objects[ch.BODY], bpy.data.objects[ch.RIG]
    assert (hat.parent, hat.parent_type, hat.parent_bone) == (rig, "BONE", "head")
    assert [m.type for m in hat.modifiers] == ["SOLIDIFY", "SUBSURF"] and len(hat.data.materials) == 2
    assert [m.type for m in table.modifiers] == ["BEVEL"] and [m.type for m in cup.modifiers] == ["SOLIDIFY", "BEVEL"]
    con = cup.constraints["Child Of"]
    assert (con.type, con.target, con.subtarget) == ("CHILD_OF", rig, "hand.R")
    curves = [f for layer in cup.animation_data.action.layers for strip in layer.strips for bag in strip.channelbags
              for f in bag.fcurves if f.data_path == 'constraints["Child Of"].influence']
    assert len(curves) == 1
    assert [tuple(k.co) for k in curves[0].keyframe_points] == [(PICK - 1, 0.0), (PICK, 1.0)]
    assert [m.type for m in scarf.modifiers] == ["ARMATURE", "SOLIDIFY", "SUBSURF"]
    assert scarf.modifiers[0].object is rig and scarf.parent is rig
    groups = {g.name: g.index for g in scarf.vertex_groups}
    assert {g.name for g in body.vertex_groups} <= set(groups)
    for name in ("neck", "head", "spine"):          # (the collar follows the neck and head, the tail the body)
        assert any(g.group == groups[name] and g.weight > 0.3 for v in scarf.data.vertices for g in v.groups), name
    assert all(sum(g.weight for g in v.groups) > 0.5 for v in scarf.data.vertices), "every point has its weights"
    lo, hi = kit.bounds([table])
    assert abs(hi.z - TABLE_TOP) < 0.005 and abs(lo.z) < 0.005
    lo, hi = _at_rest(rig, lambda: kit.bounds([hat]))
    assert 0.40 < hi.x - lo.x < 0.46 and HAT_Z - 0.04 < lo.z < HAT_Z, (lo, hi)       # on the head, in the rest pose
    scene = bpy.context.scene
    keep = scene.frame_current
    try:
        scene.frame_set(1)
        on_hat, rest_cup = _relative(hat, rig, "head"), cup.matrix_world.copy()
        lo, _hi = kit.bounds([cup])
        assert abs(lo.z - TABLE_TOP) < 0.003, ("the cup stands on the table", lo.z)
        scene.frame_set(PICK - 1)
        assert (cup.matrix_world.translation - rest_cup.translation).length < 1e-4, "not picked up yet"
        scene.frame_set(PICK)
        assert (cup.matrix_world.translation - rest_cup.translation).length < 1e-4, "no jump at the pick-up"
        in_hand = _relative(cup, rig, "hand.R")
        for frame in (18, 30, SHOW_FRAME):
            scene.frame_set(frame)
            assert (_relative(hat, rig, "head").translation - on_hat.translation).length < 1e-4, ("the hat", frame)
            if frame > PICK:
                assert (_relative(cup, rig, "hand.R").translation - in_hand.translation).length < 1e-4, frame
            assert _clearance(scarf, body) > 0.001, ("the scarf pokes through", frame)
        assert cup.matrix_world.translation.z > rest_cup.translation.z + 0.15, "the cup is lifted"
    finally:
        scene.frame_set(keep)


PAGES = [
    dict(title="What you will make",
         goal="Three props for Pip: a hat that turns with the head, a cup it picks up from a table, and a scarf that "
              "bends with its neck. Each joins the rig in its own way.",
         steps=["You need Pip bound to its rig (parts 1 to 3), and for the cup the hand controls of part 4. Keep your "
                "scene, or let any Do It for Me here make what is missing.",
                "Everything goes round Pip: the hat on its head, the table in front of its right hand, the scarf round "
                "its neck.",
                "Press Numpad 1 for the front view and Numpad . to zoom in on what is selected. Middle mouse drag "
                "orbits."],
         keys=[("Numpad 1", "front view"), ("Numpad .", "zoom to the selection"), ("Middle mouse drag", "orbit"),
               ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="A hat: crown and brim",
         goal="A felt hat from a cylinder: open underneath, a flat top with a soft edge, a brim that flares down, and "
              "a loop for a band. It sits on Pip's head, where the head is as wide as the hat.",
         steps=["In Object Mode, Shift + A (add menu) > Mesh > Cylinder. In its panel (bottom left): Vertices 24, "
                "Radius 0.12 m, Depth 0.11 m. Sidebar (N): Location X 0, Y 0, Z 1.215. F2: name it Pip Hat.",
                "Press Tab (Edit Mode), then 3 for face select. Press Alt + Z to see through, click the bottom face "
                "and press X (delete) > Faces: the hat is open underneath. Alt + Z again.",
                "Click the top face and press I (inset), type 0.015, Enter: a ring that keeps the top's edge crisp "
                "later.",
                "Press 2 for edge select and Alt + click the bottom edge ring. Press E, then S (the new ring scales "
                "out instead of moving), 1.4, Enter; then G, Z (move down), -0.006, Enter.",
                "Again: E, S, 1.25, Enter; G, Z, -0.02, Enter. That is the brim, flaring down.",
                "Hover over the crown's side, press Ctrl + R (loop cut), click, then right-click so the cut stays in "
                "the middle. G, Z, -0.025, Enter: a loop 3 cm above the brim, for the band. Press Tab."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar"), ("F2", "rename"), ("Tab", "Edit Mode on / off"),
               ("3 / 2", "face / edge select"), ("Alt + Z", "see through (X-ray)"), ("X", "delete menu"),
               ("I", "inset faces"), ("Alt + click", "select a ring of edges or faces"),
               ("E then S", "extrude, then scale it"), ("G then Z", "move up or down"), ("Ctrl + R", "loop cut"),
               ("Right-click", "(while sliding) keep it centred"), ("Ctrl + Z", "undo")],
         note="If the brim tilts up instead of down, the G, Z went the wrong way: press Ctrl + Z and type the minus "
              "sign.",
         do=page(HAT_SHAPE)),
    dict(title="The hat: thickness, a soft shape and a band",
         goal="Give the felt a little thickness, round off its edges and colour it: navy with a coral band.",
         steps=["With the hat selected: Properties editor > Modifier tab (the blue wrench) > Add Modifier > Generate > "
                "Solidify (it adds thickness). Thickness 0.006 m, Offset -1 (inwards), tick Even Thickness.",
                "Add Modifier > Generate > Subdivision Surface: Levels Viewport 2, Render 2. Right-click the hat > "
                "Shade Smooth.",
                "Material tab (the red sphere): New, name it Navy, Base Color dark blue. Click + to add a second slot, "
                "then New, name it Coral, Base Color orange-pink.",
                "Press Tab, then 3, and Alt + click the row of faces between the band loop and the brim. With Coral "
                "highlighted, click Assign. Press Tab.",
                "Press Z (the shading pie) > Material Preview to see the colours."],
         keys=[("Right-click", "object menu: Shade Smooth"), ("Tab", "Edit Mode on / off"), ("3", "face select"),
               ("Alt + click", "(face select) a ring of faces"), ("Z", "shading pie: Material Preview")],
         note="The inset ring and the band loop hold the shape: without them, Subdivision Surface would melt the "
              "crown into a dome.",
         do=page(HAT_LOOK)),
    dict(title="Put the hat on the head bone",
         goal="Parent the hat to the head bone, so it turns whenever the head turns. Parenting it to the rig object "
              "(Ctrl + P > Object) would not: the hat would follow only the rig as a whole.",
         steps=["In Object Mode, click the hat, then Shift + click Pip Rig (click one of its bones, drawn in front). "
                "Both are selected, the rig active.",
                "Press Ctrl + Tab: the rig goes into Pose Mode, the hat still selected. Click the head bone.",
                "Press Ctrl + P > Bone. The hat now hangs from the head bone.",
                "Try it: with the head bone selected, R, Z (rotate about Z), 30, Enter, then R, X, -10, Enter. Pip "
                "looks to its left and up, the hat with it. Alt + R puts the head back."],
         keys=[("Shift + click", "add to the selection (the last one clicked is active)"), ("Ctrl + Tab", "Pose Mode"),
               ("Click", "select a bone"), ("Ctrl + P", "parent menu: Bone"),
               ("R then Z / X", "rotate about that axis"), ("Alt + R", "clear the rotation"),
               ("Alt + P", "(Object Mode) clear parent menu")],
         note="To take the hat off again, in Object Mode: Alt + P > Clear and Keep Transformation.",
         do=page(HAT_BONE)),
    dict(title="A table and a cup",
         goal="A small round table half a metre high, in front of Pip's right hand, and a plain cup on it.",
         steps=["In Object Mode, Shift + A > Mesh > Cylinder. In its panel: Vertices 24, Radius 0.12 m, Depth 0.03 m, "
                "Location X -0.35, Y -0.2, Z 0.485: the table top.",
                "Another cylinder: Vertices 12, Radius 0.02 m, Depth 0.45 m, Cap Fill Type Nothing, Location Z "
                "0.245: the stem. One more: Vertices 24, Radius 0.09 m, Depth 0.02 m, Z 0.01: the foot. Both at X "
                "-0.35, Y -0.2.",
                "Click the stem, Shift + click the foot, then Shift + click the top, and press Ctrl + J (join): one "
                "object. Name it Pip Table (F2).",
                "Modifier tab: Bevel, Amount 0.004 m, Segments 2, and under Shading tick Harden Normals (flat faces "
                "stay flat). Object menu > Shade Auto Smooth. A material: Light Wood.",
                "The cup: a cylinder of Vertices 16, Radius 0.035 m, Depth 0.08 m, Location X -0.35, Y -0.2, Z 0.54. "
                "Tab, 3, click the top face, X > Faces, Tab. Name it Pip Cup.",
                "Cup modifiers: Solidify, Thickness 0.004 m; Bevel, Amount 0.0015 m, Segments 2, Harden Normals. "
                "Shade Auto Smooth. A material: Sky."],
         keys=[("Shift + A", "add menu"), ("Shift + click", "add to the selection"),
               ("Ctrl + J", "join the selected objects into the active one"), ("F2", "rename"),
               ("Tab", "Edit Mode on / off"), ("3", "face select"), ("X", "(Edit Mode) delete menu")],
         note="Ctrl + J keeps the name, origin and modifiers of the active object (the last one clicked) and adds the "
              "others to it.",
         do=page(CUP_MADE)),
    dict(title="Reach for the cup",
         goal="Animate a reach with the hand control from part 4. The right hand gets to the cup at frame 18, holds "
              "until 26 and rises to the chest at 44; the cup stays put, for now.",
         steps=["In the Timeline, set End to 60 and press Shift + Left Arrow for frame 1. Select Pip Rig, press Ctrl + "
                "Tab for Pose Mode, then A (select all), Alt + G and Alt + R.",
                "Let the arms hang (Enter after each value): click hand_ik.L, then G, X, -0.14; G, Z, -0.22; R, Y, 60. "
                "Then hand_ik.R: G, X, 0.14; G, Z, -0.22; R, Y, -60.",
                "Shift + click hand_ik.L, the chest and the head, and press I (insert a keyframe). Go to frame 18: "
                "type it in the Timeline's frame box.",
                "Click hand_ik.R: Alt + G, Alt + R, then G, X, 0.16; G, Y, -0.15; G, Z, -0.145; R, Z, 90; R, Y, 90. "
                "The hand is at the cup, palm against it.",
                "The chest: R, X, 8. The head: R, X, 20, then R, Z, -25. Select hand_ik.R, the chest and the head; "
                "press I. At frame 26, press I again: the hand holds still.",
                "At frame 44, hand_ik.R: Alt + G, then G, X, 0.3; G, Y, -0.2; G, Z, 0.05. The chest: Alt + R. The "
                "head: Alt + R, then R, X, 10; R, Z, -12. I on all three. Shift + Left Arrow, then Space (play)."],
         keys=[("Shift + Left Arrow", "first frame"), ("Ctrl + Tab", "Pose Mode"), ("A", "select every bone"),
               ("Alt + G / Alt + R", "clear the move / rotation"), ("G then X / Y / Z", "move along that axis"),
               ("R then X / Y / Z", "rotate about that axis"), ("Enter", "confirm"),
               ("Shift + click", "add a bone to the selection"), ("I", "insert a keyframe on the selected bones"),
               ("Space", "play / stop")],
         note="No hand_ik.R on your rig? Do part 4 first. Or click Do It for Me here: it adds the controls to the "
              "tutorial's own rig, and leaves a rig of yours as it is.",
         mode="POSE", play=True,
         do=page(REACH)),
    dict(title="Pick up the cup: Child Of",
         goal="A Child Of constraint (like parenting that can be turned on and off) makes the cup follow the hand "
              "bone. Its Influence is keyed: 0 until frame 21, then 1 from frame 22, when the hand takes hold.",
         steps=["Press Ctrl + Tab for Object Mode and click the cup. Properties editor > Object Constraints tab > Add "
                "Object Constraint > Relationship > Child Of. Target: Pip Rig, Bone: hand.R.",
                "Go to frame 22, where the hand holds the cup. Click Set Inverse: the cup stays where it is, and from "
                "now on moves with the hand.",
                "Still at frame 22, hover over Influence (1.000) and press I: it turns yellow, keyed.",
                "Go to frame 21 (Left Arrow), set Influence to 0 and press I over it.",
                "Press Shift + Left Arrow, then Space (play): the cup stands on the table until frame 22, then goes up "
                "with the hand."],
         keys=[("Ctrl + Tab", "Object Mode"), ("I", "(over a field) key that value"),
               ("Left / Right Arrow", "one frame back / on"), ("Shift + Left Arrow", "first frame"),
               ("Space", "play / stop")],
         note="Set Inverse stores where the hand is at that frame, so the cup does not jump onto the bone. Set it "
              "again if you change the reach.",
         play=True,
         do=page(PICK_UP)),
    dict(title="A scarf: a ring and a tail",
         goal="A scarf is a ring round the neck with a tail hanging down the chest. Model it roughly: the next page "
              "fits it to Pip's skin.",
         steps=["In Object Mode, Shift + A > Mesh > Cylinder: Vertices 16, Radius 0.1 m, Depth 0.08 m, Cap Fill Type "
                "Nothing. Location X 0, Y 0, Z 0.81. Name it Pip Scarf (F2).",
                "Press Tab, then 2 for edge select. Hover over one of its upright edges, press Ctrl + R, roll the "
                "mouse wheel up to 2 cuts, click, then right-click: two rings round it.",
                "Press Numpad 1 (front view). Click the bottom edge just to the right of the middle (Pip's left), then "
                "Shift + "
                "click the next one along.",
                "Press E, Z, type -0.2, Enter: a tail 20 cm long.",
                "Hover over a long edge of the tail and press Ctrl + R: 3 cuts across it, click, right-click. Press "
                "Tab.",
                "Parts of the scarf are inside Pip: that is fine for now."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on / off"), ("2", "edge select"),
               ("Ctrl + R", "loop cut"), ("Mouse wheel", "(in a loop cut) more or fewer cuts"),
               ("Right-click", "(while sliding) keep it centred"), ("Numpad 1", "front view"),
               ("Shift + click", "add to the selection"), ("E then Z", "extrude straight down")],
         note="Cloth can only bend where it has edges: the loop cuts give the scarf rings to bend at, round the neck "
              "and down the tail.",
         do=page(SCARF_SHAPE)),
    dict(title="Fit it to Pip: Shrinkwrap",
         goal="A Shrinkwrap modifier moves every point of the scarf onto Pip's skin, and an Offset keeps it a little "
              "way out. Fit it to Pip's rest pose, apply it, then give the scarf thickness.",
         steps=["With the scarf selected: Modifier tab > Add Modifier > Deform > Shrinkwrap. Target: Pip. Wrap Method: "
                "Nearest Surface Point. Snap Mode: Outside Surface. Offset: 0.012 m.",
                "Click Pip Rig: Object Data tab (the green stick figure) > Pose: click Rest Position.",
                "Click the scarf again. Hover over the Shrinkwrap and press Ctrl + A (or its drop-down arrow > "
                "Apply). Click the rig: Pose Position.",
                "Add Modifier > Generate > Solidify: Thickness 0.012 m, Offset 1 (outwards, away from the skin), tick "
                "Even Thickness.",
                "Add Modifier > Generate > Subdivision Surface: Levels 2, Render 2. Right-click > Shade Smooth.",
                "Give it a material: Mustard."],
         keys=[("Click", "select an object"), ("Ctrl + A", "(over a modifier) apply it"),
               ("Right-click", "object menu: Shade Smooth")],
         note="Fitted in the rest pose, the scarf matches the skin before any bending. A live Shrinkwrap would pull "
              "the scarf onto the skin on every frame instead: slow, and the scarf loses its own shape.",
         do=page(SCARF_FIT)),
    dict(title="Pip's weights for the scarf: Data Transfer",
         goal="To bend with Pip, the scarf needs weights: how much each bone moves each point. A Data Transfer "
              "modifier copies them from the skin underneath, so the scarf moves just as that skin does.",
         steps=["With the scarf selected: Add Modifier > Edit > Data Transfer. Source: Pip. Tick Vertex Data, and "
                "click Vertex Groups in it. Mapping: Nearest Face Interpolated.",
                "Click Generate Data Layers: the scarf gets every one of Pip's vertex groups (Object Data tab > "
                "Vertex Groups).",
                "The new modifier is at the bottom of the stack: its drop-down arrow > Move to First.",
                "Set the rig to Rest Position again. Hover over the Data Transfer and press Ctrl + A to apply it. Set "
                "the rig back to Pose Position.",
                "To see the weights: mode menu (top left of the 3D view) > Weight Paint, then click neck in the "
                "Vertex Groups list.",
                "Red is where the neck carries the scarf, blue where it does not. Go back with Ctrl + Tab > Object "
                "Mode."],
         keys=[("Ctrl + A", "(over a modifier) apply it"), ("Ctrl + Tab", "mode pie: Object Mode")],
         note="Generate Data Layers makes the groups: without it, the modifier has nothing to fill and the scarf will "
              "not bend.",
         do=page(SCARF_WEIGHTS)),
    dict(title="Bend it with the bones: Armature",
         goal="An Armature modifier lets the bones move the scarf by its weights, exactly as they move the skin. As "
              "Pip leans and looks at the cup, the scarf bends with its neck and chest.",
         steps=["With the scarf selected: Add Modifier > Deform > Armature. Object: Pip Rig.",
                "Its drop-down arrow > Move to First: the bones bend the scarf before Solidify and Subdivision Surface "
                "thicken and smooth it.",
                "Parent it to the rig too: click the scarf, Shift + click the rig, Ctrl + P > Object. It then also "
                "goes wherever the rig object goes.",
                "Press Shift + Left Arrow, then Space. The scarf bends with the neck and chest as Pip reaches, and "
                "stays on the skin."],
         keys=[("Shift + click", "add to the selection"), ("Ctrl + P", "parent menu"),
               ("Shift + Left Arrow", "first frame"), ("Space", "play / stop")],
         note="Ctrl + P > With Automatic Weights would also work: it works the weights out from the bones and adds "
              "the Armature modifier. That suits loose things; for something lying on the skin, the skin's own "
              "weights fit better.",
         play=True,
         do=page(SCARF_BEND)),
    dict(title="Rigid or soft: which way, when",
         goal="Three ways to join a prop to a character, and what each is for.",
         steps=["Rigid, and never leaving its bone: parent it to the bone (Ctrl + P > Bone). Hats, glasses, a badge.",
                "Rigid, but changing hands: a Child Of constraint with its Influence keyed. Anything picked up, put "
                "down or passed on.",
                "Soft, bending with the body: weights and an Armature modifier. Scarves, sleeves, a belt.",
                "Try it: a second cup on the table, picked up by the left hand at frame 40. Or a belt round Pip's "
                "waist, fitted and bound like the scarf."],
         keys=[("Ctrl + P", "parent menu: Object or Bone"), ("Alt + P", "clear parent"),
               ("Ctrl + Tab", "Pose Mode on / off"), ("I", "insert a keyframe (over a field: key it)"),
               ("Shift + Left Arrow", "first frame"), ("Space", "play / stop"),
               ("Ctrl + A", "(over a modifier) apply it"), ("E then S", "extrude, then scale"),
               ("Ctrl + J", "join objects"), ("Alt + click", "select a loop")],
         note="If a soft piece pokes through the skin as Pip moves, fit it a little further out: a bigger Shrinkwrap "
              "Offset before applying. Or smooth its weights in Weight Paint (Weights > Smooth)."),
]
