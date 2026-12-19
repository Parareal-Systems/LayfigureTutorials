"""IK controls and poses: Pip's rig gets control bones for the hands and feet, IK on the arms and legs, pole targets
for the knees and elbows, a pose kept in the pose library and a short wave.

Teaches: posing by turning bones one by one (forward kinematics) and why IK helps; control bones that do not deform
(extrude or Shift + D a bone, Clear Parent, the root as parent, Deform off, Symmetrize) and the foot and hand hung
from them; the IK bone constraint (Target, Chain Length 2, Pole Target, Pole Angle); a bone collection for the
controls and a bone colour; posing with G and R, moving the whole character by the root; Alt + G / R / S; a pose
asset (Pose > Create Pose Asset, the asset shelf); keyframes (I), the timeline and playing; Pose / Rest Position.
"""
import math

import bpy
from mathutils import Quaternion, Vector

from . import character as ch
from . import kit

KEY = "char_pose"
TITLE = "4. IK controls and poses"
OBJECTS = ["Pip Rig"]

# what each page adds (the page numbers)
FK, FEET, LEG_IK, POLES, ARM_BONES, ARM_IK, CONTROLS, POSE, ASSET, WAVE = range(2, 12)
LAST = WAVE

FOOT_BACK = 0.12                # the foot controls: from the ankle, 12 cm back along the floor
HAND_UP = 0.10                  # the hand controls: from the wrist, 10 cm up
POLE = 0.30                     # the pole targets: 30 cm in front of the knees, behind the elbows
POLE_ANGLE = {"shin.L": -90, "shin.R": -90, "forearm.L": 180, "forearm.R": 0}     # (what keeps the rest pose)
CONTROLS_COLL = "Controls"
COLOUR = "THEME09"              # 09 - Theme Color Set: yellow
STRIDE = "Pip Stride"           # the pose asset
WAVE_ACTION = "Pip Wave"        # the animation
END = 60                        # its last frame
SHOW_FRAME = 18                 # the frame Do It for Me leaves it on: mid-wave

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
# (move in metres along the world axes, [(world axis, degrees), ...]) per bone: what G and R do, typed in
ARMS_DOWN = {"hand_ik.L": ((-0.14, 0, -0.22), [(Y, 60)]), "hand_ik.R": ((0.14, 0, -0.22), [(Y, -60)])}
STRIDE_POSE = {"foot_ik.L": ((0, -0.10, 0), []), "foot_ik.R": ((0, 0.08, 0), []), "hips": ((0, 0, -0.04), []),
               "hand_ik.L": ((-0.14, 0.05, -0.20), [(Y, 60)]), "hand_ik.R": ((0.14, -0.05, -0.20), [(Y, -60)])}
HAND_UP_POSE = ((0.11, 0, 0.18), [(Y, 90), (Z, 90)])       # the right hand up beside the head, palm forward
WAVE_KEYS = [(1, None), (12, 0), (18, 20), (24, -20), (30, 20), (36, -20), (42, 0), (54, None)]   # (frame, wave)
# each page's try-it pose
DEMO = {
    LEG_IK: {"foot_ik.L": ((0, -0.08, 0.12), [])},
    POLES: {"hips": ((0, 0, -0.08), [])},
    ARM_IK: ARMS_DOWN,
    POSE: STRIDE_POSE,
    ASSET: STRIDE_POSE,
}
SELECT = {LEG_IK: ["foot_ik.L"], POLES: ["hips"], ARM_BONES: ["hand_ik.L", "hand_ik.R", "elbow_pole.L", "elbow_pole.R"],
          ARM_IK: ["hand_ik.L", "hand_ik.R"], WAVE: ["hand_ik.R"]}


def control_names(stage=LAST):
    """The control bones made by the end of page `stage`."""
    out = []
    if stage >= FEET:
        out += ["foot_ik.L", "foot_ik.R"]
    if stage >= POLES:
        out += ["knee_pole.L", "knee_pole.R"]
    if stage >= ARM_BONES:
        out += ["hand_ik.L", "hand_ik.R", "elbow_pole.L", "elbow_pole.R"]
    return out


# -- the rig ----------------------------------------------------------------------------------------------------------
def _controls(stage):
    """Edit Mode: the control bones as they are at the end of page `stage`. A foot (hand) control grows out of the
    ankle (wrist) with E, its parent cleared and set to the root, Deform off; the foot (hand) then hangs from it. A pole
    target is a copy of the shin (forearm) moved 30 cm in front of the knee (behind the elbow). The .R side is what
    Armature > Symmetrize makes of the .L one."""
    def extra(a):
        bones = a.edit_bones
        root = bones["root"]

        def new(name, head, tail, roll=0.0):
            b = bones.new(name)
            b.head, b.tail, b.roll = head, tail, roll
            b.parent = root
            b.use_deform = False
            return b
        for side in ("L", "R"):
            if stage >= FEET:
                foot = bones[f"foot.{side}"]
                ik = new(f"foot_ik.{side}", foot.head.copy(), foot.head + Vector((0, FOOT_BACK, 0)))
                foot.use_connect = False
                foot.parent = ik
            if stage >= POLES:
                shin = bones[f"shin.{side}"]
                ahead = Vector((0, -POLE, 0))
                new(f"knee_pole.{side}", shin.head + ahead, shin.tail + ahead, shin.roll)
            if stage >= ARM_BONES:
                hand = bones[f"hand.{side}"]
                ik = new(f"hand_ik.{side}", hand.head.copy(), hand.head + Vector((0, 0, HAND_UP)))
                hand.use_connect = False
                hand.parent = ik
                fore = bones[f"forearm.{side}"]
                new(f"elbow_pole.{side}", fore.head + Vector((0, POLE, 0)), fore.tail + Vector((0, POLE, 0)), fore.roll)
    return extra


def _setup(stage):
    """Object Mode: the IK constraints, the bone collections and the colour, as they are at the end of page `stage`."""
    def setup(o):
        pbs, arm = o.pose.bones, o.data
        for side in ("L", "R"):
            chains = []
            if stage >= LEG_IK:
                chains.append(("shin", "foot_ik", "knee_pole", POLES))
            if stage >= ARM_IK:
                chains.append(("forearm", "hand_ik", "elbow_pole", ARM_IK))
            for chain, target, pole, with_pole in chains:
                ik = pbs[f"{chain}.{side}"].constraints.new("IK")
                ik.target, ik.subtarget = o, f"{target}.{side}"
                ik.chain_count = 2
                if stage >= with_pole:
                    ik.pole_target, ik.pole_subtarget = o, f"{pole}.{side}"
                    ik.pole_angle = math.radians(POLE_ANGLE[f"{chain}.{side}"])
        body = arm.collections[ch.BODY_BONES]
        names = control_names(stage)
        if stage >= CONTROLS:
            coll = arm.collections.new(CONTROLS_COLL)
            for name in names + ["root"]:
                body.unassign(arm.bones[name])
                coll.assign(arm.bones[name])
                arm.bones[name].color.palette = COLOUR
        else:
            for name in names:                      # (a bone made by E or Shift + D is in its source's collection)
                body.assign(arm.bones[name])
        o["pip_pose"] = stage
    return setup


def rig(stage=LAST):
    """Our rig built again as it is at the end of page `stage` (Pip stays bound to it, see character.rig)."""
    return ch.rig(build=lambda: ch.build_rig(extra=_controls(stage), setup=_setup(stage)))


def stage_of(o):
    """How far a rig of ours has got in this tutorial (0: not at all, or not ours)."""
    return int(o.get("pip_pose", 0)) if kit.mine(o) and o.type == "ARMATURE" else 0


def controls():
    """Pip bound to a rig with the IK controls and their collection (this tutorial's rig from page 8 on), building
    what is missing; an animation on it stays. For the later tutorials. Returns (body, rig)."""
    body, r = ch.bound()
    if kit.mine(r) and stage_of(r) < CONTROLS:
        r = rig(CONTROLS)
    return body, r


# -- posing -----------------------------------------------------------------------------------------------------------
def place(o, bone, move=(0, 0, 0), turns=()):
    """Pose `bone` moved by `move` metres along the world axes (G, then X / Y / Z and the distance) and turned by
    `turns`, (world axis, degrees) one after the other (R, an axis, the angle), from its rest position. For bones
    whose parent is not posed: the controls (their parent is the root) and the hips."""
    pb = o.pose.bones[bone]
    rest = o.matrix_world.to_quaternion() @ pb.bone.matrix_local.to_quaternion()
    q = Quaternion()
    for axis, degrees in turns:
        q = Quaternion(Vector(axis), math.radians(degrees)) @ q
    pb.location = rest.inverted() @ Vector(move)
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = rest.inverted() @ q @ rest
    return pb


def pose(o, spec):
    """Every bone back to its rest position, then the bones of `spec` ({bone: (move, turns)}) placed."""
    ch.rest_pose(o)
    for bone, (move, turns) in spec.items():
        place(o, bone, move, turns)


def _fk(o):
    """Page 2: the left knee lifted and the left arm raised by turning bones (R, X, -50 on the thigh, R, X, 70 on the
    shin, R, Y, -30 on the upper arm)."""
    ch.rest_pose(o)
    ch.turn(o, "thigh.L", X, -50)
    o.pose.bones["shin.L"].rotation_quaternion = Quaternion(Vector(X), math.radians(70))    # (its X is the world's)
    ch.turn(o, "upper_arm.L", Y, -30)


def _select(o, names):
    """Pose Mode on the rig with these bones selected (the first one active)."""
    ch.pose_mode(o)
    for pb in o.pose.bones:
        pb.select = pb.name in names
    if names:
        o.data.bones.active = o.data.bones[names[0]]


def _take_off_animation(o):
    """Before the wave page there is no animation on the rig. The one there is taken off (see kit.take_off_animation)
    but kept, with a fake user so it is saved: ours too (the props tutorial's reach is not lost), and for one of yours
    the status line says so."""
    act = kit.take_off_animation(o)
    if act is not None:
        act.use_fake_user = True


def _key(o, names, frame):
    for name in names:
        pb = o.pose.bones[name]
        for path in ("location", "rotation_quaternion", "scale"):
            pb.keyframe_insert(path, frame=frame, group=name)


def _wave(o):
    """Page 11: our wave action, keyed afresh: both arms down at frame 1, the right hand up at 12, turned 20 degrees
    either way every 6 frames, up again at 42 and down at 54 (I on the hand controls). The animation there comes off
    as before the wave page (see _take_off_animation)."""
    _take_off_animation(o)
    old = kit.ours(bpy.data.actions, WAVE_ACTION)
    if old is not None:
        bpy.data.actions.remove(old)
    ad = o.animation_data_create()
    ad.action = kit.new_data(bpy.data.actions, WAVE_ACTION)
    for frame, wave in WAVE_KEYS:
        spec = dict(ARMS_DOWN)
        if wave is not None:
            move, turns = HAND_UP_POSE
            spec["hand_ik.R"] = (move, turns + ([(Y, wave)] if wave else []))
        pose(o, spec)
        _key(o, ["hand_ik.L", "hand_ik.R"] if frame == 1 else ["hand_ik.R"], frame)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, END
    scene.frame_set(SHOW_FRAME)


def _stride_asset(o):
    """Page 10: the stride saved as our pose asset (Pose > Create Pose Asset, with every bone selected), the pose
    cleared (Alt + G, Alt + R, Alt + S) and put back from the asset (a click in the asset shelf)."""
    old = kit.ours(bpy.data.actions, STRIDE)
    if old is not None:
        bpy.data.actions.remove(old)
    pose(o, STRIDE_POSE)
    _select(o, [b.name for b in o.data.bones])
    before = set(bpy.data.actions)
    bpy.ops.poselib.create_pose_asset(pose_name=STRIDE, asset_library_reference="LOCAL")     # (Library: Current File)
    made = [a for a in bpy.data.actions if a not in before]
    asset = made[0] if made else None
    if asset is not None:
        kit.tag(asset)                          # (under the name it got: "Pip Stride.001" when yours has the name)
        ch.rest_pose(o)
        o.pose.apply_pose_from_action(asset)
    return asset


def page(stage):
    def do():
        ch.bound()
        o = rig(stage)
        if stage < WAVE:
            _take_off_animation(o)
        if stage == FK:
            _fk(o)
        elif stage == ASSET:
            _stride_asset(o)
        elif stage == WAVE:
            _wave(o)
        else:
            pose(o, DEMO.get(stage, {}))
        if stage == FK:
            _select(o, ["upper_arm.L"])
        elif stage == FEET:
            kit.show(o)
        elif stage in (CONTROLS, POSE):
            _select(o, control_names() + ["root"])
        elif stage == ASSET:
            _select(o, [b.name for b in o.data.bones])
        else:
            _select(o, SELECT.get(stage, []))
    return do


def final():
    """The finished rig (with the stride pose asset and the wave), built if ours is not there yet."""
    _body, o = ch.bound()
    if kit.mine(o) and (stage_of(o) < LAST or kit.ours(bpy.data.actions, WAVE_ACTION) is None):
        page(ASSET)()
        page(WAVE)()
        o = bpy.data.objects[ch.RIG]
        kit.object_mode()
    return [o]


# -- the check ---------------------------------------------------------------------------------------------------------
def _world(o, bone, end="head"):
    pb = o.pose.bones[bone]
    return o.matrix_world @ (pb.head if end == "head" else pb.tail)


def _bend(o, upper, lower):
    """Where a knee (elbow) has gone: its offset from the straight line from hip to ankle (shoulder to wrist)."""
    a, k, b = _world(o, upper), _world(o, lower), _world(o, lower, "tail")
    line = (b - a).normalized()
    return (k - a) - line * (k - a).dot(line)


def check():
    o = bpy.data.objects[ch.RIG]
    arm = o.data
    assert stage_of(o) == LAST
    assert len(arm.bones) == 28, len(arm.bones)
    for name in control_names():
        b = arm.bones[name]
        assert not b.use_deform and b.parent.name == "root", name
        assert [c.name for c in b.collections] == [CONTROLS_COLL] and b.color.palette == COLOUR, name
    for side in ("L", "R"):
        assert arm.bones[f"foot.{side}"].parent.name == f"foot_ik.{side}"
        assert arm.bones[f"hand.{side}"].parent.name == f"hand_ik.{side}"
        for chain, target, pole in (("shin", "foot_ik", "knee_pole"), ("forearm", "hand_ik", "elbow_pole")):
            iks = [c for c in o.pose.bones[f"{chain}.{side}"].constraints if c.type == "IK"]
            assert len(iks) == 1, (chain, side)
            ik = iks[0]
            assert (ik.target, ik.subtarget, ik.pole_target, ik.pole_subtarget, ik.chain_count) == \
                (o, f"{target}.{side}", o, f"{pole}.{side}", 2), (chain, side)
    body = bpy.data.objects[ch.BODY]
    assert next(m for m in body.modifiers if m.type == "ARMATURE").object is o and body.parent is o
    assert {b.name for b in arm.collections[CONTROLS_COLL].bones} == set(control_names() + ["root"])
    # the pose asset, and the wave on the rig
    asset = kit.ours(bpy.data.actions, STRIDE)
    assert asset is not None and asset.asset_data is not None
    paths = {f.data_path for layer in asset.layers for strip in layer.strips for bag in strip.channelbags
             for f in bag.fcurves}
    assert {f'pose.bones["{n}"].location' for n in STRIDE_POSE} <= paths, "the stride is in the pose asset"
    act = o.animation_data.action
    assert kit.mine(act) and act.name.startswith(WAVE_ACTION)
    scene = bpy.context.scene
    keep_frame = scene.frame_current
    keep = {pb.name: (pb.location.copy(), pb.rotation_quaternion.copy()) for pb in o.pose.bones}
    vl = bpy.context.view_layer
    try:
        # the IK leaves the rest pose as it is (the pole angles are right)
        o.animation_data.action = None
        ch.rest_pose(o)
        vl.update()
        for pb in o.pose.bones:
            assert (pb.matrix.translation - pb.bone.head_local).length < 1e-3, pb.name
            assert pb.matrix.to_quaternion().rotation_difference(pb.bone.matrix_local.to_quaternion()).angle < 0.01, \
                pb.name
        # crouch and drop the arms: knees bend forward (-Y), elbows back (+Y), feet and hands stay with the controls
        pose(o, {"hips": ((0, 0, -0.08), []), **ARMS_DOWN})
        vl.update()
        for side in ("L", "R"):
            knee = _bend(o, f"thigh.{side}", f"shin.{side}")
            elbow = _bend(o, f"upper_arm.{side}", f"forearm.{side}")
            assert knee.y < -0.03 and abs(knee.x) < 0.02, (side, knee)
            assert elbow.y > 0.005, (side, elbow)
            for end in ("foot", "hand"):
                gap = (_world(o, f"{end}.{side}") - _world(o, f"{end}_ik.{side}")).length
                assert gap < 1e-3, (end, side, gap)
        # the wave: the right hand above the shoulder mid-wave, down by the side at the start
        ch.rest_pose(o)
        o.animation_data.action = act
        scene.frame_set(SHOW_FRAME)
        assert _world(o, "hand.R").z > _world(o, "upper_arm.R").z + 0.12
        scene.frame_set(1)
        assert _world(o, "hand.R").z < _world(o, "upper_arm.R").z - 0.15
        assert _world(o, "hand.L").z < _world(o, "upper_arm.L").z - 0.15
    finally:
        o.animation_data.action = act
        for name, (loc, rot) in keep.items():
            o.pose.bones[name].location, o.pose.bones[name].rotation_quaternion = loc, rot
        scene.frame_set(keep_frame)


PAGES = [
    dict(title="What you will make",
         goal="Pip gets controls that make posing quick: move a hand or a foot, and the arm or leg bends to follow: "
              "inverse kinematics (IK). Then you pose a stride, keep it in the pose library and animate a wave.",
         steps=["You need Pip bound to its rig (parts 1 to 3). If you did them, keep your scene. If not, any Do It "
                "for Me here makes Pip, its rig and the binding first.",
                "Click Pip Rig in the Outliner (top right). With the mouse over the 3D view, press Ctrl + Tab: the rig "
                "goes into Pose Mode.",
                "In Pose Mode you click bones and pose them one at a time. Ctrl + Tab again goes back to Object Mode.",
                "Pip faces you in the front view (Numpad 1), so its left side is on your right. Bones whose names "
                "end in .L are on its left."],
         keys=[("Ctrl + Tab", "Pose Mode on / off (with the rig selected)"), ("Click", "select a bone"),
               ("Numpad 1", "front view"), ("Middle mouse drag", "orbit the view"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="Turning bones one by one",
         goal="So far Pip is posed by turning one bone after another, each carrying the ones after it: forward "
              "kinematics (FK). It suits a swinging arm, but placing a foot on a step this way is slow.",
         steps=["Select Pip Rig and press Ctrl + Tab for Pose Mode.",
                "Click Pip's left thigh bone (thigh.L). Press R (rotate), then X (about X), type -50 and press Enter: "
                "the leg swings forward.",
                "Click the left shin (shin.L): R, X, 70, Enter. The lower leg folds back down: Pip lifts its knee.",
                "Click the left upper arm (upper_arm.L): R, Y, -30, Enter. The arm goes up, the forearm and the hand "
                "with it.",
                "Now imagine putting the left foot on a box 10 cm high: the thigh, then the shin, then the thigh "
                "again, a little at a time. IK does that for you."],
         keys=[("Ctrl + Tab", "Pose Mode on / off"), ("Click", "select a bone"),
               ("R then X / Y / Z", "rotate about that axis (type the angle)"), ("Enter", "confirm"),
               ("A", "select every bone"), ("Alt + R", "clear the rotation")],
         note="To put every bone back in its rest pose, press A (select every bone), then Alt + R (clear the "
              "rotation).",
         mode="POSE",
         do=page(FK)),
    dict(title="Control bones for the feet",
         goal="A control is a bone you move by hand that does not bend the skin. Each foot gets one: a short bone "
              "behind the ankle, owned by the root, that the foot bone hangs from.",
         steps=["Select Pip Rig and press Tab (Edit Mode, where bones are added). Click the ball at Pip's left ankle, "
                "where shin.L meets foot.L (the joint, not the bone).",
                "Press E (extrude), then Y, type 0.12 and press Enter: a bone 12 cm long grows backwards. Press F2 "
                "and name it foot_ik.L.",
                "Press Alt + P > Clear Parent. In the Properties editor's Bone tab (the green bone) > Relations, set "
                "Parent to root.",
                "In the same tab, untick the Deform panel's checkbox: a control must not bend the skin.",
                "Click the foot bone (foot.L), press Alt + P > Clear Parent, and set its Parent to foot_ik.L: the foot "
                "now hangs from the control.",
                "Shift + click foot_ik.L, so both are selected. Armature menu > Symmetrize: foot_ik.R appears behind "
                "the right ankle, with foot.R hanging from it. Press Tab."],
         keys=[("Tab", "Edit Mode on / off"), ("Click", "select a joint or a bone"), ("E then Y", "extrude along Y"),
               ("F2", "rename"), ("Alt + P", "(Edit Mode) clear parent"), ("Shift + click", "add to the selection"),
               ("G", "(Pose Mode) move")],
         note="Move foot_ik.L in Pose Mode now (G) and only the foot follows, coming away from the leg. The next page "
              "makes the leg follow too.",
         do=page(FEET)),
    dict(title="IK: the leg follows the foot",
         goal="An IK constraint (a rule that moves bones for you) on the shin makes the shin and thigh reach for the "
              "foot control. Move the control and the leg bends to follow; the hip stays put.",
         steps=["Select Pip Rig, press Ctrl + Tab for Pose Mode and click the left shin (shin.L).",
                "Properties editor > Bone Constraints tab (the blue bone, just below the green Bone tab) > Add Bone "
                "Constraint > Tracking > Inverse Kinematics.",
                "Set Target to Pip Rig and Bone to foot_ik.L. Set Chain Length to 2, so only the shin and the thigh "
                "bend (0 would bend the whole body).",
                "Do the same for the right shin (shin.R), with foot_ik.R.",
                "Try it: click foot_ik.L and press G (move), Z, type 0.12, Enter, then G, Y, -0.08, Enter. Pip lifts "
                "its foot, the knee bends forward and the foot stays flat."],
         keys=[("Ctrl + Tab", "Pose Mode"), ("Click", "select a bone"),
               ("G then X / Y / Z", "move along that axis (type the distance)"), ("Enter", "confirm"),
               ("Shift + click", "add to the selection"),
               ("Shift + I", "add IK (the control selected, the shin clicked last)")],
         note="Quicker: click the control, Shift + click the shin, press Shift + I > Target Selected Bone, then set "
              "Chain Length to 2.",
         mode="POSE",
         do=page(LEG_IK)),
    dict(title="Pole targets for the knees",
         goal="In some poses IK turns a knee where it should not. A pole target (a control the knee always points "
              "at) sits 30 cm in front of each knee.",
         steps=["Press Tab for Edit Mode (from Pose Mode, Tab goes to Edit Mode and back). Click the left shin.",
                "Press Shift + D (duplicate), then right-click: the copy stays where the shin is. Press F2 and name "
                "it knee_pole.L.",
                "Press Alt + P > Clear Parent, then G, Y, -0.3, Enter: 30 cm forward. In the Bone tab, set Parent to "
                "root and untick Deform.",
                "Armature menu > Symmetrize makes knee_pole.R. Press Tab to go back to Pose Mode.",
                "Click the left shin. In its IK constraint, set Pole Target Pip Rig, Bone knee_pole.L: the leg twists "
                "sideways. Set Pole Angle to -90 to straighten it. Do the same on shin.R with knee_pole.R.",
                "Try it: click the hips bone, G, Z, -0.08, Enter: Pip crouches, both knees forward. Move knee_pole.L "
                "out to the side (G, X) and the knee follows; Alt + G puts it back."],
         keys=[("Tab", "Edit Mode and back"), ("Click", "select a bone"), ("Shift + D", "duplicate"),
               ("Right-click", "cancel the move: the copy stays in place"), ("F2", "rename"),
               ("Alt + P", "(Edit Mode) clear parent"), ("G then X / Y / Z", "move along that axis"),
               ("Alt + G", "clear the move")],
         note="Pole Angle turns the whole leg about the line from the hip to the ankle; the right value depends on "
              "the bones' roll. If the leg still twists, try 0, 90, -90 and 180. If a knee bends backwards, its "
              "pole is behind it.",
         mode="POSE",
         do=page(POLES)),
    dict(title="Hand controls and elbow poles",
         goal="The arms get the same: a control at each wrist that the hand hangs from. A pole target 30 cm behind "
              "each elbow makes the elbows bend back, as real ones do.",
         steps=["Press Tab for Edit Mode. Click the ball at Pip's left wrist, where forearm.L meets hand.L. Press E, "
                "Z, 0.1, Enter: a bone pointing up. Press F2: hand_ik.L.",
                "Alt + P > Clear Parent. Bone tab: Parent root, untick Deform.",
                "Click the hand (hand.L), Alt + P > Clear Parent, and set its Parent to hand_ik.L.",
                "Click the forearm (forearm.L): Shift + D, right-click, F2: elbow_pole.L. Alt + P > Clear Parent, "
                "then G, Y, 0.3, Enter: 30 cm back. Parent root, untick Deform.",
                "Click hand_ik.L, Shift + click hand.L and elbow_pole.L, then Armature > Symmetrize. Press Tab to go "
                "back to Pose Mode."],
         keys=[("Tab", "Edit Mode and back"), ("Click", "select a joint or a bone"),
               ("E then Z", "extrude straight up"),
               ("F2", "rename"), ("Alt + P", "(Edit Mode) clear parent"), ("Shift + D", "duplicate"),
               ("Right-click", "cancel the move"), ("G then Y", "move along Y"),
               ("Shift + click", "add to the selection")],
         note="The hand control points up so it is easy to click, away from the hand bone. What counts is where its "
              "head (the thick end) is, and that the hand hangs from it.",
         mode="POSE",
         do=page(ARM_BONES)),
    dict(title="IK for the arms",
         goal="IK on each forearm, two bones long, reaches for the hand control and aims the elbow at its pole. The "
              "hands then go wherever you put them, and the arms follow.",
         steps=["In Pose Mode, click the left forearm (forearm.L). Bone Constraints tab > Add Bone Constraint > "
                "Tracking > Inverse Kinematics.",
                "Target Pip Rig, Bone hand_ik.L. Pole Target Pip Rig, Bone elbow_pole.L. Chain Length 2.",
                "The arm twists: set Pole Angle to 180, which puts the left arm back.",
                "The right forearm the same, with hand_ik.R and elbow_pole.R. Its Pole Angle is 0.",
                "Let the arms hang: click hand_ik.L, then G, X, -0.14, Enter; G, Z, -0.22, Enter; R, Y, 60, Enter. "
                "The hand hangs in line with the arm.",
                "Then hand_ik.R: G, X, 0.14; G, Z, -0.22; R, Y, -60 (Enter after each). Both elbows bend slightly "
                "back."],
         keys=[("Click", "select a bone"), ("G then X / Y / Z", "move along that axis"),
               ("R then X / Y / Z", "rotate about that axis"), ("Enter", "confirm")],
         note="The two arms need different Pole Angles because a bone's X axis is mirrored on the right side. To see "
              "the axes: Object Data tab > Viewport Display > tick Axes.",
         mode="POSE",
         do=page(ARM_IK)),
    dict(title="A bone collection for the controls",
         goal="Put the controls and the root in a bone collection of their own and colour them yellow. They stand "
              "out, and you can hide the body's bones while you pose.",
         steps=["In Pose Mode: Object Data tab (the green stick figure) > Bone Collections, click +. A collection "
                "called Bones appears: double-click it and name it Controls.",
                "Click foot_ik.L in the 3D view. Shift + click the other controls (foot_ik.R, knee_pole.L and .R, "
                "hand_ik.L and .R, elbow_pole.L and .R) and the root, the long bone on the floor.",
                "With Controls highlighted in the list, click Assign. Then highlight Body and click Remove: the "
                "controls are now in Controls only.",
                "Bone tab > Viewport Display > Bone Color: pick 09 - Theme Color Set (yellow). Click the small button "
                "beside it (Copy Colors to Selected), so every selected bone gets it.",
                "Click the eye beside Body in the list: only the controls are left to click. Click it again to bring "
                "the body's bones back."],
         keys=[("Double-click", "rename in a list"), ("Click", "select a bone"),
               ("Shift + click", "add a bone to the selection"), ("M", "move the selected bones to a collection"),
               ("Shift + M", "add them to a collection as well")],
         note="Quicker: M moves the selected bones to a collection in one go, out of the others. Shift + M adds them "
              "to one as well.",
         mode="POSE",
         do=page(CONTROLS)),
    dict(title="Pose Pip with the controls",
         goal="Pose a stride: one foot forward, the other back, the hips a little lower, the arms swinging the "
              "opposite way. With IK you place the hands and feet; the knees and elbows follow.",
         steps=["In Pose Mode, click foot_ik.L: G, Y, -0.1, Enter (forward). Then foot_ik.R: G, Y, 0.08, Enter "
                "(back).",
                "Click the hips bone: G, Z, -0.04, Enter, so the legs can reach.",
                "hand_ik.L: G, X, -0.14; G, Y, 0.05; G, Z, -0.2; R, Y, 60, pressing Enter after each. That arm swings "
                "back.",
                "hand_ik.R: G, X, 0.14; G, Y, -0.05; G, Z, -0.2; R, Y, -60: forward.",
                "To move the whole of Pip, click the root, press G and move the mouse: the body, the controls and the "
                "eyes all go with it. Right-click cancels; Alt + G puts it back later."],
         keys=[("Click", "select a bone"), ("G then X / Y / Z", "move along that axis"), ("Enter", "confirm"),
               ("R then Y", "rotate about Y"), ("Right-click", "cancel a move"), ("Alt + G", "clear the move")],
         note="Moving the hips down while the feet stay where they are is the quickest way to bend both knees at "
              "once.",
         mode="POSE",
         do=page(POSE)),
    dict(title="Keep the pose in the pose library",
         goal="Save the stride as a pose asset: a pose you put back on Pip with one click, from the asset shelf at "
              "the bottom of the 3D view.",
         steps=["In Pose Mode, with Pip in the stride, press A to select every bone.",
                "Pose menu > Create Pose Asset. Set Pose Name to Pip Stride and Library to Current File, and confirm.",
                "The asset shelf along the bottom of the 3D view now shows Pip Stride. If the shelf is not there: "
                "View menu > Asset Shelf.",
                "Clear the pose: with every bone selected, press Alt + G, Alt + R and Alt + S. Pip is back in its "
                "T-pose.",
                "Click Pip Stride in the asset shelf: the stride is back."],
         keys=[("A", "select every bone"), ("Alt + G / Alt + R / Alt + S", "clear the move / rotation / scale"),
               ("Click", "(asset shelf) put a pose on"), ("Right-click", "(asset shelf) pose menu")],
         note="Right-click a pose in the shelf > Apply Pose Flipped for its mirror image: the right foot forward.",
         mode="POSE",
         do=page(ASSET)),
    dict(title="Animate a wave",
         goal="A keyframe stores a pose at one frame, and Blender works out the frames between. Key the hand "
              "controls: arms down at frame 1, the right hand up at 12, waving every 6 frames, down again at 54.",
         steps=["In the Timeline at the bottom of the window, set End to 60. Press Shift + Left Arrow for frame 1.",
                "Press A, then Alt + G and Alt + R, and let the arms hang as on page 7. Select both hand controls and "
                "press I (insert a keyframe): diamonds appear in the Timeline.",
                "Go to frame 12 (Right Arrow steps one frame on; or type 12 in the Timeline's frame box). Click "
                "hand_ik.R and press Alt + G and Alt + R.",
                "Then G, X, 0.11; G, Z, 0.18; R, Y, 90; R, Z, 90 (Enter after each): the hand is up beside the head, "
                "palm forward. Press I.",
                "Wave: at frame 18 press R, Y, 20, Enter, then I. At 24: R, Y, -40, I. At 30: R, Y, 40, I. At 36: "
                "R, Y, -40, I. At 42: R, Y, 20 (straight up again), I.",
                "At frame 54 let it hang again: Alt + G, Alt + R, then G, X, 0.14; G, Z, -0.22; R, Y, -60, and I. "
                "Press Shift + Left Arrow, then Space to play; Space again stops."],
         keys=[("Shift + Left Arrow", "back to the first frame"), ("A", "select every bone"),
               ("Alt + G / Alt + R", "clear the move / rotation"), ("I", "insert a keyframe on the selected bones"),
               ("Right Arrow", "one frame on"), ("G then X / Z", "move along that axis"),
               ("R then Y / Z", "rotate about that axis"), ("Enter", "confirm"), ("Space", "play / stop"),
               ("X", "(Dope Sheet) delete the selected keys")],
         note="The Dope Sheet (pick it in the editor menu at the Timeline's top left) shows each key as a diamond. "
              "Drag diamonds to change the timing; X deletes them.",
         mode="POSE", play=True,
         do=page(WAVE)),
    dict(title="Rest Position, and what next",
         goal="One last switch, and some things to try with your controls.",
         steps=["Object Data tab > Pose: click Rest Position. Pip stands in its T-pose, and the pose and the keys are "
                "all kept.",
                "That is handy for checking the binding or changing bones. Click Pose Position to go back.",
                "Try a step: key both foot controls at frame 1. At frame 10, move foot_ik.L 15 cm forward and 5 cm "
                "up; at frame 20, put it down on the floor.",
                "Key the hips moving forward as the weight goes onto that foot.",
                "Try a jump: the hips and both foot controls up 20 cm at frame 12, with a crouch (hips down 8 cm) "
                "before and after it."],
         keys=[("Ctrl + Tab", "Pose Mode on / off"), ("Tab", "Edit Mode and back"),
               ("G / R then an axis", "move / rotate along that axis"), ("Shift + D", "duplicate a bone"),
               ("Alt + P", "(Edit Mode) clear parent"), ("Shift + I", "add IK"),
               ("Alt + G / Alt + R / Alt + S", "clear the pose"), ("I", "insert a keyframe"),
               ("Space", "play / stop"), ("Shift + Left Arrow", "first frame")],
         note="A rig often mixes IK for the hands and feet with FK for the rest: the spine, neck and head are still "
              "posed by turning them (R)."),
]
