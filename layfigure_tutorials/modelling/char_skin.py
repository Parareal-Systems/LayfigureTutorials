"""Bind the skin: Pip's body bound to its bones with automatic weights, then the weights checked and fixed by hand.

Teaches: Ctrl + P > With Automatic Weights (vertex groups and an Armature modifier); trying a pose to test the
binding; the modifier order (Armature before Subdivision Surface); Weight Paint mode and reading weights; painting
a fix with the Subtract and Blur brushes, with X symmetry; Weights > Smooth, Normalize All and Clean; parenting
rigid parts (the eyes) to a bone; the rig's Pose Position / Rest Position switch.
"""
import bpy

from . import character as ch
from . import kit

KEY = "char_skin"
TITLE = "3. Bind the skin to the bones"
OBJECTS = ["Pip", "Pip Rig", "Pip Eye.L", "Pip Eye.R"]

# what each page adds (the page numbers)
READY, AUTO, POSE, FIRST, LOOK, HIPS, SMOOTH, CLEAN, EYES, LAST = 2, 3, 4, 5, 6, 7, 8, 9, 10, 11
TEST_POSE = [("upper_arm.L", (0, 1, 0), 55), ("upper_arm.R", (0, 1, 0), -55),
             ("thigh.L", (1, 0, 0), -60), ("shin.L", (1, 0, 0), 75), ("head", (0, 0, 1), 25)]


# -- the binding (character.pip calls bind on a freshly built body) --------------------------------------------------
def _auto_weights(o, rig):
    """Ctrl + P > With Automatic Weights: a vertex group per deforming bone, filled by how near each part of the
    body is to it, an Armature modifier, and the rig as the body's parent. Worked out in the rest position, with
    both selectable whatever is switched off in the Outliner (see character.at_hand)."""
    kit.object_mode()
    keep = rig.data.pose_position
    rig.data.pose_position = "REST"
    vl = bpy.context.view_layer
    vl.update()
    with ch.at_hand(o, rig):
        for x in vl.objects:
            x.select_set(False)
        o.select_set(True)
        rig.select_set(True)
        vl.objects.active = rig
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    rig.data.pose_position = keep


def _weight(group, i):
    try:
        return group.weight(i)
    except RuntimeError:                         # (not in the group)
        return 0.0


def _hips(o):
    """The fix painted on page 7: the thighs let go of the belly and bottom; the hips bone takes it over. Above the
    top of the legs the thighs' weight fades out over 6 cm (on both sides, as X symmetry paints them)."""
    groups = o.vertex_groups
    hips = groups["hips"]
    for v in o.data.vertices:
        if v.co.z < ch.Z0 - 0.005:
            continue
        fade = min(1.0, (v.co.z - (ch.Z0 - 0.005)) / 0.06) * 0.85 + 0.15
        moved = 0.0
        for side in ("thigh.L", "thigh.R"):
            g = groups[side]
            w = _weight(g, v.index)
            if w > 0:
                g.add([v.index], w * (1 - fade), "REPLACE")
                moved += w * fade
        if moved > 0:
            hips.add([v.index], _weight(hips, v.index) + moved, "REPLACE")


def _table(o):
    """Every vertex's weight in every group, as an array (vertices x groups)."""
    import numpy as np
    w = np.zeros((len(o.data.vertices), len(o.vertex_groups)))
    for v in o.data.vertices:
        for g in v.groups:
            w[v.index, g.group] = g.weight
    return w


def _write(o, w):
    for gi, g in enumerate(o.vertex_groups):
        col = w[:, gi]
        g.remove([i for i in range(len(col)) if col[i] <= 0.0])
        for i in [i for i in range(len(col)) if col[i] > 0.0]:
            g.add([i], float(col[i]), "REPLACE")


def _smooth(o, factor=0.5, repeat=2):
    """Weights > Smooth over all groups: each vertex's weights move `factor` of the way to its neighbours' mean."""
    import numpy as np
    w = _table(o)
    pairs = np.array([e.vertices[:] for e in o.data.edges])
    count = np.bincount(pairs.ravel(), minlength=len(w)).astype(float)[:, None]
    for _ in range(repeat):
        total = np.zeros_like(w)
        np.add.at(total, pairs[:, 0], w[pairs[:, 1]])
        np.add.at(total, pairs[:, 1], w[pairs[:, 0]])
        w = w * (1 - factor) + total / np.maximum(count, 1) * factor
    _write(o, w)


def _clean(o, limit=0.01):
    """Weights > Normalize All (each vertex's weights add up to 1), then Clean (tiny weights removed, at least the
    biggest one kept), then normalised again."""
    import numpy as np
    w = _table(o)
    w /= np.maximum(w.sum(axis=1, keepdims=True), 1e-9)
    top = w.argmax(axis=1)
    small = w < limit
    small[np.arange(len(w)), top] = False
    w[small] = 0.0
    w /= np.maximum(w.sum(axis=1, keepdims=True), 1e-9)
    _write(o, w)


def ready(rig, stage):
    """Before character.pip takes the old Pip apart: can Pip be bound to `rig` as at the end of page `stage`? Not
    without the bones the page needs, named as in tutorial 2 and with Deform on: thigh.L from page 6 on (its weights
    are shown), the hips and thigh.R too from page 7 on (the belly's fix), the head from page 10 on (the eyes; its
    Deform does not matter). The error names the bones that are missing, else those with Deform off, and says how to
    put that right on our rig or yours; Pip and the rig stay as they were (character.pip passes the rig as it is, see
    character.rig). The bones are read as they are now, in Edit Mode too (see character.bones). (Ours lacks none:
    character.rig builds it again when it does.)"""
    need = [n for n, first in (("hips", HIPS), ("thigh.L", LOOK), ("thigh.R", HIPS), ("head", EYES)) if stage >= first]
    bones = ch.bones(rig)
    missing = [n for n in need if n not in bones]
    off = [n for n in need if n in bones and n != "head" and not bones[n].use_deform]
    whose = f"{'our' if kit.mine(rig) else 'your'} rig '{rig.name}'"
    if missing:
        one = len(missing) == 1
        fix = ("Do It for Me on tutorial 2's last page builds the rig again" if kit.mine(rig) else
               f"Add {'it' if one else 'them'}, or rename your rig so that Do It for Me makes its own")
        raise RuntimeError(f"{whose} needs {'this bone' if one else 'these bones'} for this page, named as in tutorial "
                           f"2: {', '.join(missing)}. {fix}")
    if off:
        one = len(off) == 1
        how = (f"click the rig, then the bone (the rig is in {'Edit' if rig.mode == 'EDIT' else 'Pose'} Mode)"
               if rig.mode in ("EDIT", "POSE") else "click the rig, press Ctrl + Tab for Pose Mode and click the bone")
        raise RuntimeError(f"{whose} has Deform off on {', '.join(off)}, but this page needs "
                           f"{'it' if one else 'them'} to bend Pip. To tick Deform{'' if one else ' on each'}, {how}, "
                           f"then Properties editor > Bone tab (the green bone) > the checkbox in the Deform panel's "
                           f"header")


def bind(o, rig, stage):
    """Bind the body `o` to `rig` as it is at the end of page `stage` of this tutorial (0: not bound)."""
    eyes = [bpy.data.objects.get(n) for n in ch.EYES]
    if stage < AUTO:
        return o
    _auto_weights(o, rig)
    i = next((k for k, m in enumerate(o.modifiers) if m.type == "ARMATURE"), None)
    if i is None:
        raise RuntimeError(f"Ctrl + P > With Automatic Weights did not bind {o.name} to {rig.name}: it binds only "
                           f"selected objects, and {o.name} could not be selected")
    if stage >= FIRST:                           # the Armature modifier moved to the top of the stack
        o.modifiers.move(i, 0)
    if stage >= HIPS:
        _hips(o)
    if stage >= SMOOTH:
        _smooth(o)
    if stage >= CLEAN:
        _clean(o)
    if stage >= EYES:
        keep = rig.data.pose_position
        rig.data.pose_position = "REST"
        for e in eyes:
            if kit.mine(e):
                ch.bone_parent(e, rig, "head")
        rig.data.pose_position = keep
    return o


def _pose(rig, on):
    """The test pose on our rig (a rig of yours is not touched)."""
    if not kit.mine(rig):
        return
    ch.rest_pose(rig)
    if on:
        for bone, axis, degrees in TEST_POSE:
            ch.turn(rig, bone, axis, degrees)


def page(stage):
    def do():
        o = ch.pip(stage=ch.FINAL, bound=stage if stage >= AUTO else 0)     # (first, so that ready sees the rig
        rig = ch.rig()                                                      # as it is: in Edit Mode too)
        _pose(rig, POSE <= stage < LAST)
        if stage in (LOOK, HIPS, SMOOTH):       # (these pages end in Weight Paint mode, the thigh's group showing)
            kit.show(o, frame=False)
            rig.select_set(True)
            bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
            o.vertex_groups.active_index = o.vertex_groups["thigh.L"].index
            kit.frame_selected()
            return
        kit.show(o)
    return do


def final():
    o, rig = ch.bound()
    return [o, rig] + [bpy.data.objects[n] for n in ch.EYES if n in bpy.data.objects]


def check():
    from mathutils import Vector
    o, rig = bpy.data.objects["Pip"], bpy.data.objects["Pip Rig"]
    assert [m.type for m in o.modifiers] == ["ARMATURE", "SUBSURF"], [m.type for m in o.modifiers]
    assert o.modifiers[0].object == rig and o.parent == rig
    deform = {b.name for b in rig.data.bones if b.use_deform}
    assert {g.name for g in o.vertex_groups} == deform, {g.name for g in o.vertex_groups} ^ deform
    names = [g.name for g in o.vertex_groups]
    for v in o.data.vertices:                    # normalised, nothing left unweighted
        total = sum(g.weight for g in v.groups)
        assert abs(total - 1) < 1e-3, (v.index, total)
        if v.co.z > ch.Z0 + 0.06 and abs(v.co.x) < ch.W:     # the belly and bottom: the thighs let go
            thigh = max([g.weight for g in v.groups if names[g.group].startswith("thigh")] or [0])
            assert thigh < (0.2 if v.co.z < ch.Z0 + 0.15 else 0.03), (v.index, tuple(v.co), thigh)
    for name in ch.EYES:
        e = bpy.data.objects[name]
        assert e.parent == rig and e.parent_type == "BONE" and e.parent_bone == "head", name
    # posed: the eyes turn with the head, the lifted foot comes forward
    left_foot = [v.index for v in o.data.vertices if v.co.x > 0.05 and v.co.z < 0.08]
    dg = bpy.context.evaluated_depsgraph_get()

    def feet_y():
        me = o.evaluated_get(dg).to_mesh()
        y = min(me.vertices[i].co.y for i in left_foot if i < len(me.vertices))
        o.evaluated_get(dg).to_mesh_clear()
        return y
    o.modifiers["Subdivision"].show_viewport = False     # (vertex indices of the cage)
    bpy.context.view_layer.update()
    rest_y, eye_rest = feet_y(), bpy.data.objects["Pip Eye.L"].matrix_world.translation.copy()
    _pose(rig, True)
    bpy.context.view_layer.update()
    posed_y, eye_posed = feet_y(), bpy.data.objects["Pip Eye.L"].matrix_world.translation.copy()
    _pose(rig, False)
    o.modifiers["Subdivision"].show_viewport = True
    bpy.context.view_layer.update()
    assert posed_y < rest_y - 0.1, (rest_y, posed_y)       # the knee lifted forward
    head = rig.data.bones["head"].head_local
    turned = (eye_rest - head)
    from mathutils import Quaternion
    import math
    want = head + Quaternion((0, 0, 1), math.radians(25)) @ turned
    assert (eye_posed - want).length < 0.01, (eye_posed, want)


PAGES = [
    dict(title="What you will make",
         goal="Pip's body bound to its bones, so turning a bone bends the body: an arm lifts, a knee bends, the head "
              "turns with the eyes. Blender makes a first binding; you test it in a pose and fix it by hand.",
         steps=["Open your Pip and its rig from the first two tutorials, or start a new file: Do It for Me on any "
                "page brings the tutorial's own.",
                "You switch between Object Mode, Pose Mode and Weight Paint mode (painting how much each bone moves "
                "the body). Ctrl + Tab and the mode menu (top left of the 3D view) do it.",
                "Save before you start (Ctrl + S)."],
         keys=[("Ctrl + Tab", "(rig) Pose Mode on / off; (body) mode pie"), ("Ctrl + S", "save"),
               ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="Ready to bind",
         goal="Before binding, the body and the rig must line up, with no leftover scale or rotation: the binding "
              "remembers them as they are now.",
         steps=["Click Pip. In the sidebar (N), Item tab: Location and Rotation should be 0, and Scale 1, 1, 1.",
                "If not, press Ctrl + A > All Transforms (Object menu > Apply > All Transforms).",
                "Do the same for Pip Rig.",
                "The Mirror must already be applied: only Subdivision Surface is in Pip's Modifier tab.",
                "Every bone must be in its rest pose. Click Pip Rig, press Ctrl + Tab for Pose Mode, then A (select "
                "all), Alt + R and Alt + G (clear rotation and location). Ctrl + Tab again."],
         keys=[("N", "sidebar"), ("Ctrl + A", "apply menu"), ("Ctrl + Tab", "Pose Mode on / off"),
               ("A", "select all"), ("Alt + R / Alt + G", "clear rotation / location")],
         note="A body bound at a scale of 0.5 keeps that scale in the binding, and posing then shrinks or grows parts. "
              "Always apply transforms on both objects first.",
         do=page(READY)),
    dict(title="Bind with automatic weights",
         goal="One command binds Pip: each bone gets a vertex group (the vertices it moves, and how strongly), filled "
              "from the body nearest it. An Armature modifier then does the moving.",
         steps=["In Object Mode click Pip, then Shift + click Pip Rig (the rig last, so it is active).",
                "Press Ctrl + P (parent) > With Automatic Weights.",
                "Click Pip. Object Data tab (the green triangle) > Vertex Groups: one group per bone, hips to hand.R. "
                "The root has none: its Deform is off.",
                "The Modifier tab has a new Armature modifier, with Pip Rig as its Object."],
         keys=[("Shift + click", "add to the selection"), ("Ctrl + P", "parent menu"),
               ("M", "(Edit Mode) merge menu: By Distance")],
         note="If Blender says 'Bone Heat Weighting: failed to find solution for one or more bones', the mesh has a "
              "problem. Look for doubled vertices (Edit Mode, M > By Distance), faces inside the body, or a bone "
              "outside the mesh, then bind again.",
         do=page(AUTO)),
    dict(title="Try a pose",
         goal="Pose the rig to see how the body follows: lift a knee, lower the arms, turn the head. You will come "
              "back to this test after each fix.",
         steps=["Click Pip Rig and press Ctrl + Tab for Pose Mode.",
                "Click upper_arm.L and press R (rotate), Y (about Y), 55, Enter: the arm comes down. Then upper_arm.R: "
                "R, Y, -55, Enter.",
                "Click thigh.L: R, X, -60, Enter (the knee comes up). Click shin.L: R, X, 75, Enter (the lower leg "
                "hangs down).",
                "Click head: R, Z, 25, Enter.",
                "Look from the front and the side. The belly stretches with the lifted leg, and the eyes stay behind "
                "when the head turns. The next pages fix both."],
         keys=[("Ctrl + Tab", "Pose Mode on / off"), ("Click", "select a bone"),
               ("R then X / Y / Z", "rotate about that axis"), ("Enter", "confirm")],
         note="Leave the pose on while you fix the weights, so you see each fix at once. To see the body unposed "
              "without losing the pose: the rig's Object Data tab > Pose > Rest Position.",
         do=page(POSE)),
    dict(title="Armature before Subdivision",
         goal="Ctrl + P put the Armature modifier at the bottom of the stack. At the top, it bends only the simple "
              "cage and the smoothing comes after: quicker, and smoother at the joints.",
         steps=["Click Pip. In the Modifier tab, click the drop-down arrow in the Armature modifier's header > Move "
                "to First.",
                "The stack now reads Armature, then Subdivision.",
                "Orbit round the bent knee (middle mouse drag): the bend is the same, and the viewport is quicker on "
                "a heavy model."],
         keys=[("Middle mouse drag", "orbit the view")],
         note="Modifiers work top to bottom: deform first (Armature), then add detail (Subdivision). The Armature then "
              "moves 340 points instead of over 5,000.",
         do=page(FIRST)),
    dict(title="See the weights",
         goal="Weight Paint mode shows one bone's vertex group in colour. Red means the bone has all the say (weight "
              "1), blue none (0), and green and yellow are in between.",
         steps=["In Object Mode click Pip Rig, then Shift + click Pip (the body last).",
                "Press Ctrl + Tab > Weight Paint.",
                "Alt + click a bone in the 3D view, thigh.L: its weights show in colour on the body.",
                "Orbit to the belly: it is red and yellow, so the thigh drags the belly along when it lifts.",
                "To leave Weight Paint later: Ctrl + Tab > Object Mode."],
         keys=[("Shift + click", "add to the selection"), ("Ctrl + Tab", "mode pie: Weight Paint"),
               ("Alt + click", "(Weight Paint) pick a bone"), ("Middle mouse drag", "orbit the view")],
         note="The Vertex Groups list jumps to the group of the bone you pick. Each vertex's weights should add up to "
              "1: what one bone has, the others do not.",
         mode="PAINT_WEIGHT", do=page(LOOK)),
    dict(title="Paint a fix: the belly",
         goal="Take the belly away from the thighs and give it to the hips, with the weight brushes. X symmetry "
              "paints both sides at once.",
         steps=["Click the X beside the mirror (butterfly) icon, top right of the 3D view: strokes on one side paint "
                "the other too.",
                "Pick Set Weight in the brush asset shelf along the bottom of the 3D view (or press Shift + Space). "
                "In the tool settings at the top, set Weight 0.",
                "With thigh.L picked (Alt + click), drag over the belly and the bottom above the leg. F sets the "
                "brush's radius, Shift + F its strength.",
                "Alt + click the hips bone, pick the Add Weight brush and paint the same area until it is red. (Ctrl "
                "+ drag would take weight away instead.)",
                "Pick the Blur brush (or hold Shift with any brush) and stroke along the top of the thigh: the edge "
                "between them softens.",
                "Check the lifted knee: the belly stays put."],
         keys=[("Shift + Space", "brushes under the mouse"), ("Alt + click", "pick a bone"), ("Drag", "paint"),
               ("F", "brush radius (move the mouse, click)"), ("Shift + F", "brush strength"),
               ("Ctrl + drag", "paint the other way"), ("Shift + drag", "blur")],
         note="Taking weight from one bone and giving it to the bone that should have it keeps the sum at 1. Auto "
              "Normalize (tool settings > Options) does that for you as you paint.",
         mode="PAINT_WEIGHT", do=page(HIPS)),
    dict(title="Smooth the weights",
         goal="Automatic weights and painting leave hard edges between bones. Smoothing every group a little gives "
              "softer bends at the shoulders, hips and knees.",
         steps=["In Weight Paint mode: Weights menu (in the header) > Smooth.",
                "In the Adjust Last Operation panel (bottom left), set Subset to All Groups, Factor 0.5, Iterations "
                "2.",
                "Look at the lowered arms and the bent knee: the creases are softer."],
         keys=[("Ctrl + Z", "undo")],
         note="Smooth too much and joints go rubbery: the elbow bends like a hose. Two passes at 0.5 is a gentle "
              "start; check in a pose, and press Ctrl + Z if it went too far.",
         mode="PAINT_WEIGHT", do=page(SMOOTH)),
    dict(title="Normalise and clean",
         goal="Two tidying steps: make each vertex's weights add up to exactly 1, then remove the tiny ones that only "
              "slow things down.",
         steps=["Weights > Normalize All. In the Adjust Last Operation panel, set Subset to All Groups and untick Lock "
                "Active.",
                "Weights > Clean: Subset All Groups, Limit 0.01, and tick Keep Single (no vertex is left without a "
                "bone).",
                "Go back to Object Mode: Ctrl + Tab > Object Mode."],
         keys=[("Ctrl + Tab", "mode pie: Object Mode")],
         note="Game engines often allow only four bones per vertex. Weights > Limit Total (Limit 4) keeps the four "
              "biggest.",
         do=page(CLEAN)),
    dict(title="The eyes go with the head",
         goal="The eyes are separate objects, so the weights do not move them. Parent them to the head bone: they "
              "then turn with the head, never bending.",
         steps=["Click Pip Eye.L, Shift + click Pip Eye.R, then Shift + click Pip Rig last.",
                "Press Ctrl + Tab for Pose Mode and click the head bone, so it is the active bone.",
                "Press Ctrl + P > Bone.",
                "Turn the head (R, Z, move the mouse, click): the eyes follow."],
         keys=[("Shift + click", "add to the selection"), ("Ctrl + Tab", "Pose Mode"), ("Click", "select a bone"),
               ("Ctrl + P", "(Pose Mode) parent menu: Bone"), ("R then Z", "rotate about Z")],
         note="Rigid parts (eyes, teeth, a helmet, buttons) go on a bone with Ctrl + P > Bone. Soft parts (the body, "
              "a scarf, clothes) are bent by weights; tutorial 5 does both.",
         do=page(EYES)),
    dict(title="Try it all, then reset",
         goal="Pose Pip once more to check everything bends well, then put the rig back in its rest pose, ready for "
              "the next tutorial.",
         steps=["In Pose Mode, lift an arm, bend a knee, turn the head and twist the chest (R, Z).",
                "If a part pulls the wrong way, go back to Weight Paint and fix that bone's group, as you did for the "
                "belly.",
                "Press A, then Alt + R, Alt + G and Alt + S: the rest pose.",
                "Press Ctrl + Tab to go back to Object Mode, and Ctrl + S to save."],
         keys=[("Ctrl + Tab", "Pose Mode on / off, or the mode pie"), ("Ctrl + P", "parent menu"),
               ("R then X / Y / Z", "rotate about that axis"), ("Alt + click", "(Weight Paint) pick a bone"),
               ("F / Shift + F", "brush radius / strength"), ("Ctrl + drag", "paint the other way"),
               ("Shift + drag", "blur"), ("A", "select all"),
               ("Alt + R / Alt + G / Alt + S", "clear rotation / location / scale"), ("Ctrl + S", "save")],
         note="A binding is rarely right first time: pose, fix, pose again.",
         do=page(LAST)),
]
