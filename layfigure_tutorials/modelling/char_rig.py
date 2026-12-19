"""Bones: build Pip's rig, one bone at a time, then mirror the left side to the right.

Teaches: adding an armature, seeing its bones through the body (In Front, Names); Edit Mode for bones (head, tail,
roll in the sidebar); extruding a chain (E); a new bone (Shift + A) placed by typing its head and tail; parenting
bones with Ctrl + P > Keep Offset (and Connected); the .L / .R naming convention and Auto-Name Left/Right;
Armature > Symmetrize; a non-deforming root bone; bone collections; bone roll (Shift + N); trying the bones in
Pose Mode and clearing a pose. The bones themselves are character.BONES.
"""
import bpy

from . import character as ch
from . import kit

KEY = "char_rig"
TITLE = "2. Bones: build Pip's rig"
OBJECTS = ["Pip Rig"]

ADD, SPINE, NECK, LEG, ARM, NAMES, SYM, ROOT, COLLS, POSE = 2, 3, 4, 5, 6, 7, 8, 9, 10, 11
CHAIN = {ADD: ["hips"], SPINE: ["spine", "chest"], NECK: ["neck", "head"],
         LEG: ["thigh.L", "shin.L", "foot.L"], ARM: ["shoulder.L", "upper_arm.L", "forearm.L", "hand.L"],
         ROOT: ["root"]}


def _rig(stage, pose=0):
    """The rig as it is at the end of page `stage`; with the IK tutorial's controls as they are at its page `pose`
    (from page 10 on, when every bone and the Body collection are there; before that they are dropped, as Pip's
    binding is on the body tutorial's early pages)."""
    names = {n for s, chain in CHAIN.items() if s <= stage for n in chain}
    pose_extra = pose_setup = None
    if pose and stage >= COLLS:
        from . import char_pose
        pose_extra, pose_setup = char_pose._controls(pose), char_pose._setup(pose)

    def extra(a):
        if stage < NAMES:                        # (Auto-Name Left/Right adds the .L on page 7)
            for b in a.edit_bones:
                if b.name.endswith(".L"):
                    b.name = b.name[:-2]
        if pose_extra:
            pose_extra(a)

    def setup(o):
        o.data.show_names = True
        if stage < COLLS:                        # (a new armature's own collection, renamed on page 10)
            bc = o.data.collections.new("Bones")
            for b in o.data.bones:
                bc.assign(b)
        if pose_setup:
            pose_setup(o)
    return ch.build_rig(names=names, symmetric=stage >= SYM, collections=stage >= COLLS, extra=extra, setup=setup)


def page(stage):
    def do():
        ch.body()
        old = bpy.data.objects.get(ch.RIG)
        pose = int(old.get("pip_pose", 0)) if kit.mine(old) and old.type == "ARMATURE" else 0
        o = ch.rig(build=lambda: _rig(stage, pose))
        if stage == POSE:
            ch.pose_mode(o)
            kit.frame_selected()
            return
        kit.show(o, mode="EDIT")
    return do


def final():
    return [ch.rig()]


def check():
    o = bpy.data.objects["Pip Rig"]
    bones = o.data.bones
    assert len(bones) == 20, len(bones)
    assert {b.name for b in bones} == {n for n, *_r in ch.all_bones()}
    for name, head, tail, parent, connect, deform in ch.all_bones():
        b = bones[name]
        assert (b.head_local - ch.Vector(head)).length < 1e-4 and (b.tail_local - ch.Vector(tail)).length < 1e-4, name
        assert (b.parent.name if b.parent else None) == parent and b.use_connect == connect, name
        assert b.use_deform == deform, name
    for b in bones:                              # the two sides mirror each other
        if b.name.endswith(".L"):
            r = bones[ch.mirrored(b.name)]
            assert (r.head_local - ch.Vector((-b.head_local.x, b.head_local.y, b.head_local.z))).length < 1e-5
    assert [c.name for c in o.data.collections_all] == ["Body"]
    assert o.show_in_front and o.data.show_names
    assert abs(bones["head"].tail_local.z - 1.24) < 1e-4 and bones["root"].head_local.length < 1e-6
    body = bpy.data.objects["Pip"]               # every bone that bends the body runs inside it
    for b in bones:
        if b.use_deform:
            for t in (0.25, 0.5, 0.75):
                p = b.head_local.lerp(b.tail_local, t)
                hit, at, normal, _i = body.closest_point_on_mesh(p)
                assert hit and (p - at).dot(normal) < 0, (b.name, t)


PAGES = [
    dict(title="What you will make",
         goal="A rig for Pip: a skeleton of 20 bones that the next tutorial binds the body to. You build the middle "
              "and the left side, and Blender makes the right side from them.",
         steps=["Open your Pip from the first tutorial, or start a new file: Do It for Me on any page brings the "
                "tutorial's own Pip.",
                "You place each bone by typing where its two ends go, so the numbers put it exactly inside Pip.",
                "Press Numpad 1 for the front view and Numpad 3 for the side view as you go. Middle mouse drag "
                "orbits."],
         keys=[("Numpad 1", "front view"), ("Numpad 3", "side view"), ("Middle mouse drag", "orbit the view"),
               ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="An armature, and the first bone",
         goal="An armature is the object that holds bones. Its first bone becomes Pip's hips, from 44 to 56 cm up, "
              "drawn in front of the body so you can see it.",
         steps=["In Object Mode press Shift + A (add menu) > Armature: one bone appears at the 3D cursor, 1 m tall. "
                "Press F2 and name the object Pip Rig.",
                "Properties editor > Object Data tab (the green stick figure) > open Viewport Display: tick Names "
                "and In Front (bones drawn over the body).",
                "Press Tab for the armature's Edit Mode, where bones are placed. Click the bone to select it.",
                "In the sidebar (N), Item tab, set Head X 0, Y 0, Z 0.44 and Tail X 0, Y 0, Z 0.56.",
                "Press F2 and name the bone hips."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on / off"),
               ("Click", "select a bone"), ("N", "sidebar")],
         note="A bone has a head (the wide end, which it turns about) and a tail (the point). The armature's origin "
              "stays on the floor at the centre, like Pip's, so the two line up.",
         mode="EDIT", do=page(ADD)),
    dict(title="The spine: extrude a chain",
         goal="Two more bones carry on up from the hips: the spine and the chest. Extruding from a bone's tail makes "
              "a new bone joined to it, so they bend as a chain.",
         steps=["Click the small ball at the top of the hips bone (its tail), so only the tail is selected.",
                "Press E (extrude), then Z (straight up), type 0.11 and press Enter: a new bone, joined to the hips. "
                "Press F2 and name it spine.",
                "With its tail still selected: E, Z, 0.13, Enter. Name it chest. Its tail is 80 cm up, at the "
                "bottom of the neck."],
         keys=[("Click", "select a bone's end"), ("E", "extrude a bone from the selected tail"),
               ("Z", "(while moving) only up and down"), ("Enter", "confirm"), ("F2", "rename")],
         note="A bone extruded from a tail is a connected child: its head is glued to the parent's tail, so turning "
              "the parent carries it along. Extruding from a head (the bottom ball) makes a loose bone instead.",
         mode="EDIT", do=page(SPINE)),
    dict(title="Neck and head",
         goal="Two more bones up the chain: a short neck and a long head bone that runs to the top of Pip's head.",
         steps=["With the chest's tail selected: E, Z, 0.07, Enter. Press F2 and name it neck.",
                "E, Z, 0.37, Enter. Name it head: its tail is at 1.24 m, just above the head.",
                "Press Numpad 3 (side view): the chain runs up the middle of the body, a little behind the face."],
         keys=[("E then Z", "extrude straight up"), ("F2", "rename"), ("Numpad 3", "side view")],
         note="A long head bone is easy to grab in Pose Mode. Anything parented to it later, like the eyes or a hat, "
              "turns about the neck, as a real head does.",
         mode="EDIT", do=page(NECK)),
    dict(title="The left leg",
         goal="A leg is its own chain: thigh, shin and foot. The thigh is a new bone, placed by typing its two ends, "
              "then parented to (made a child of) the hips, so the leg moves with them.",
         steps=["Press Shift + A: a new bone at the 3D cursor. In the sidebar set Head X 0.12, Y 0, Z 0.42 and Tail "
                "X 0.12, Y -0.012, Z 0.235.",
                "That tail is the knee, a little forward. Press F2 and name the bone thigh.",
                "With its tail selected, press E, then Enter. Set the new bone's Tail to X 0.12, Y 0, Z 0.065: the "
                "ankle. Name it shin.",
                "E, Enter, and set the Tail to X 0.12, Y -0.14, Z 0.02: the toe. Name it foot.",
                "Click the thigh, then Shift + click the hips to add them (the parent last). Press Ctrl + P > Keep "
                "Offset: the thigh stays where it is (Connected would pull it up to the hips)."],
         keys=[("Shift + A", "(Edit Mode) a new bone"), ("F2", "rename"),
               ("E then Enter", "extrude, then type the tail"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent menu")],
         note="The knee is 1 cm forward on purpose. A perfectly straight leg gives IK (tutorial 4: the foot pulls the "
              "leg) no hint which way to bend, and it may fold backwards.",
         mode="EDIT", do=page(LEG)),
    dict(title="The left arm",
         goal="The arm chain starts with a shoulder bone inside the chest, then the upper arm, forearm and hand. It "
              "runs straight out along the arm, with a slight bend back at the elbow.",
         steps=["Press Shift + A. Set Head X 0.02, Y 0, Z 0.74 and Tail X 0.18, Y 0, Z 0.685. Name it shoulder (F2).",
                "E, Enter, Tail X 0.325, Y 0.012, Z 0.685: upper_arm.",
                "E, Enter, Tail X 0.445, Y 0, Z 0.685: forearm. E, Enter, Tail X 0.545, Y 0, Z 0.685: hand.",
                "Click the shoulder, Shift + click the chest, then Ctrl + P > Keep Offset.",
                "Press Numpad 7 for the top view: the arm bones run down the middle of the arm."],
         keys=[("Shift + A", "a new bone"), ("F2", "rename"), ("E then Enter", "extrude, then type the tail"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent menu"), ("Numpad 7", "top view")],
         note="Bones run through the middle of the limb they move: check from the front and from the top. A bone near "
              "the edge of the mesh bends it unevenly.",
         mode="EDIT", do=page(ARM)),
    dict(title="Left and right names",
         goal="Blender mirrors bones by their names: .L for the left side, .R for the right. Name the leg and arm "
              "bones .L in one go.",
         steps=["Press A to select every bone.",
                "Armature menu (in the header) > Names > Auto-Name Left/Right. The bones on Pip's left (+X) get .L: "
                "thigh becomes thigh.L. The middle bones keep their names.",
                "Check a few in the Outliner (top right: open Pip Rig's arrows), or read them in the 3D view."],
         keys=[("A", "select all")],
         note="Pip's left is your right in the front view, so its left bones are on the +X side. Blender also reads "
              "_L, -L, .l and Left at the end of a name, but keep to one style.",
         mode="EDIT", do=page(NAMES)),
    dict(title="Symmetrize: the right side",
         goal="Blender makes the right side for you: a mirror copy of every .L bone, named .R, with the parents to "
              "match.",
         steps=["Press A to select every bone.",
                "Armature menu > Symmetrize. The right leg and arm appear, named thigh.R, upper_arm.R and so on.",
                "Turn on the X mirror: the X button beside the mirror (butterfly) icon, top right of the 3D view.",
                "From now on, moving a .L bone in Edit Mode moves its .R twin too."],
         keys=[("A", "select all")],
         note="Symmetrize copies from the side the selected bones are on, so select the side you finished. If a bone "
              "has no .L, its copy gets no .R and the names collide: rename it and Symmetrize again.",
         mode="EDIT", do=page(SYM)),
    dict(title="A root bone",
         goal="A root bone lies on the floor between the feet and is the parent of everything: moving it moves the "
              "whole character. It does not bend the body, so its Deform is off.",
         steps=["Press Shift + A and set Head X 0, Y 0, Z 0 and Tail X 0, Y 0.3, Z 0: a bone lying flat, pointing "
                "back. Name it root (F2).",
                "Properties editor > Bone tab (the green bone): untick the checkbox in the Deform panel's header.",
                "Click the hips, Shift + click the root, then Ctrl + P > Keep Offset."],
         keys=[("Shift + A", "a new bone"), ("F2", "rename"), ("Shift + click", "add to the selection"),
               ("Ctrl + P", "parent menu")],
         note="A bone with Deform off never bends the body. Use it for every bone that is only a handle: the root "
              "here, the IK controls in tutorial 4.",
         mode="EDIT", do=page(ROOT)),
    dict(title="Bone collections and roll",
         goal="Bone collections sort bones into groups you can show, hide or select at once. Each bone also has a "
              "roll (how it is turned about its own length), which decides which way it bends.",
         steps=["Object Data tab > Bone Collections: double-click Bones and rename it Body. Every bone is in it.",
                "Object Data tab > Viewport Display: tick Axes to see each bone's own axes.",
                "Press A, then Shift + N > Global +Z Axis (Armature menu > Bone Roll > Recalculate Roll). Every "
                "bone's roll is set the same way, so the two sides match.",
                "Untick Axes again."],
         keys=[("Double-click", "rename in a list"), ("A", "select all"), ("Shift + N", "recalculate roll"),
               ("R then X, X", "rotate about the bone's own X")],
         note="If the two sides' rolls differ, R, X, X (the bone's own X) bends one arm forward and the other back. "
              "Set the rolls together, as here, and the sides mirror.",
         mode="EDIT", do=page(COLLS)),
    dict(title="Try the bones in Pose Mode",
         goal="Pose Mode is where you turn bones to pose a character. The body does not move yet (the next tutorial "
              "binds it), but you can see the chains work.",
         steps=["Press Ctrl + Tab for Pose Mode (Ctrl + Tab again leaves it), or pick it in the mode menu, top left.",
                "Click upper_arm.L and press R (rotate), then move the mouse: the forearm and hand follow, as its "
                "children. Click to keep the turn.",
                "Click the root and press G (move): the whole rig moves. Right-click to cancel.",
                "Press A (select all), then Alt + R (clear rotation) and Alt + G (clear location): every bone is back "
                "where it started.",
                "Press Ctrl + Tab to leave Pose Mode, and Ctrl + S to save the file."],
         keys=[("Ctrl + Tab", "Pose Mode on / off"), ("Tab", "Edit Mode on / off"),
               ("Shift + A", "(Edit Mode) a new bone"),
               ("E", "extrude a bone"), ("Ctrl + P", "parent menu"), ("R / G", "rotate / move"),
               ("Right-click", "cancel"), ("A", "select all"),
               ("Alt + R / Alt + G / Alt + S", "clear rotation / location / scale"), ("Ctrl + S", "save")],
         note="Where the bones sit in Edit Mode is the rest pose; Pose Mode only adds a turn or a move on top. "
              "Alt + R, Alt + G and Alt + S always bring a bone back to its rest pose.",
         mode="POSE", do=page(POSE)),
]
