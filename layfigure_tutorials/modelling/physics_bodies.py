"""Rigid bodies: a ball rolls down a ramp and knocks a pile of blocks over, and a ring drops over a peg.

Teaches: Active and Passive rigid bodies (what moves, what is only bumped into); collision shapes (Box, Sphere, Convex
Hull, Mesh) and why a ring needs Mesh; Mass, Friction, Bounciness; a pile that waits (Start Deactivated); an Animated
body (a gate moved by keys that the simulation feels); playing from the first frame; the Rigid Body World (Substeps,
Solver Iterations) and its cache; baking to keyframes. Do It for Me plays the simulation through to show the result.
"""
import math

import bmesh
import bpy
from mathutils import Vector

from . import kit

KEY = "physics_bodies"
TITLE = "1. Things that fall and bump (rigid bodies)"
COLL = "Physics"

START, GROUND, PILE, BALL, GATE, RING, STEADY, KEYS, NEXT = range(1, 10)

FLOOR, RAMP, BALLNAME, GATENAME, PEG, RINGNAME = ("Physics Floor", "Physics Ramp", "Physics Ball", "Physics Gate",
                                                  "Physics Peg", "Physics Ring")
ROWS = (4, 3, 2, 1)                             # blocks in each row of the pile, from the floor up
BLOCKS = [f"Physics Block {i + 1}" for i in range(sum(ROWS))]
OBJECTS = [FLOOR, RAMP, *BLOCKS, BALLNAME, GATENAME, PEG, RINGNAME]

END = 120                                       # 5 seconds
FLOOR_SIZE = (6.0, 4.0, 0.1)                    # its top is at 0
RAMP_SIZE, RAMP_AT, RAMP_TILT = (1.6, 0.5, 0.05), (-1.7, 0.0, 0.42), 25
BLOCK, GAP, BLOCK_MASS = 0.16, 0.02, 0.5
RADIUS, BALL_MASS, BALL_AT = 0.12, 5.0, (-2.18, 0.0, 0.81)
GATE_SIZE, GATE_AT, GATE_UP, GATE_FROM, GATE_TO = (0.04, 0.5, 0.3), (-1.97, 0.0, 0.75), 0.5, 20, 30
GATE_ACTION = "Physics Gate Lift"
SPOT = (-0.6, -1.3)                             # the peg and ring, beside the ball's path
PEG_R, PEG_H, RING_R, RING_TUBE, RING_Z = 0.03, 0.5, 0.15, 0.03, 0.9
BALL_DRAG = 0.3                                 # (Damping: it slows down by itself, and stays on the floor)
SUBSTEPS, ITERATIONS = 20, 20
HIT = 68                                        # a frame with the pile coming down


# -- the simulation ------------------------------------------------------------------------------------------------
def _world(steady=False):
    """The scene's Rigid Body World (yours, if it has one), long enough for this; page 7: more careful."""
    scene = bpy.context.scene
    if scene.rigidbody_world is None:
        bpy.ops.rigidbody.world_add()
    w = scene.rigidbody_world
    w.enabled = True
    w.point_cache.frame_start = 1
    w.point_cache.frame_end = max(END, w.point_cache.frame_end)
    if steady:
        w.substeps_per_frame = max(SUBSTEPS, w.substeps_per_frame)      # (yours may be more careful still)
        w.solver_iterations = max(ITERATIONS, w.solver_iterations)
    scene.frame_start, scene.frame_end = 1, END
    return w


def _body(o, kind, shape, **props):
    """Make `o` a rigid body (Physics tab > Rigid Body)."""
    if o.rigid_body is None:
        with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
            bpy.ops.rigidbody.object_add(type=kind)
    rb = o.rigid_body
    rb.type, rb.collision_shape = kind, shape
    for k, v in props.items():
        setattr(rb, k, v)
    return o


def play(to, start=1):
    """Play from the first frame to `to`, as a simulation has to be."""
    for f in range(start, to + 1):
        bpy.context.scene.frame_set(f)


# -- the pieces ----------------------------------------------------------------------------------------------------
def box(dims):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=dims, verts=bm.verts)
    return bm


def _floor():
    o = kit.mesh_object(FLOOR, box(FLOOR_SIZE), kit.collection(COLL), location=(0, 0, -FLOOR_SIZE[2] / 2))
    return _body(kit.paint(o, "Warm White"), "PASSIVE", "BOX")


def _ramp():
    o = kit.mesh_object(RAMP, box(RAMP_SIZE), kit.collection(COLL), location=RAMP_AT,
                        rotation=(0, math.radians(RAMP_TILT), 0))
    return _body(kit.paint(o, "Light Wood"), "PASSIVE", "BOX")


def _spots():
    """Where each block of the pile starts: rows across the ball's path (along Y), each half a block in."""
    step = BLOCK + GAP
    return [(0.0, (i - (n - 1) / 2) * step, BLOCK * (row + 0.5)) for row, n in enumerate(ROWS) for i in range(n)]


def _block(i):
    def build():
        o = kit.mesh_object(BLOCKS[i], box((BLOCK,) * 3), kit.collection(COLL), location=_spots()[i])
        kit.mod(o, "BEVEL", width=0.008, segments=2)
        kit.paint(o, ("Coral", "Mustard", "Teal")[i % 3])
        return _body(o, "ACTIVE", "BOX", mass=BLOCK_MASS, use_deactivation=True, use_start_deactivated=True)
    return build


def _ball():
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=RADIUS)
    o = kit.mesh_object(BALLNAME, bm, kit.collection(COLL), location=BALL_AT, smooth=True)
    return _body(kit.paint(o, "Navy"), "ACTIVE", "SPHERE", mass=BALL_MASS,
                 angular_damping=BALL_DRAG, linear_damping=BALL_DRAG)


def _gate():
    """A board across the ramp, keyed to lift out of the ball's way: an Animated body."""
    o = kit.mesh_object(GATENAME, box(GATE_SIZE), kit.collection(COLL), location=GATE_AT,
                        rotation=(0, math.radians(RAMP_TILT), 0))
    old = kit.ours(bpy.data.actions, GATE_ACTION)
    if old is not None:
        bpy.data.actions.remove(old)
    o.animation_data_create().action = kit.new_data(bpy.data.actions, GATE_ACTION)
    for frame, up in ((GATE_FROM, 0.0), (GATE_TO, GATE_UP)):
        o.location.z = GATE_AT[2] + up
        o.keyframe_insert("location", index=2, frame=frame)
    return _body(kit.paint(o, "Coral"), "PASSIVE", "BOX", kinematic=True)


def _peg():
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=PEG_R, radius2=PEG_R, depth=PEG_H)
    o = kit.mesh_object(PEG, bm, kit.collection(COLL), location=(*SPOT, PEG_H / 2), smooth=30)
    return _body(kit.paint(o, "Dark Wood"), "PASSIVE", "CONVEX_HULL")


def _torus(major=48, minor=12):
    bm = bmesh.new()
    rings = []
    for i in range(major):
        a = 2 * math.pi * i / major
        rings.append([bm.verts.new(((RING_R + RING_TUBE * math.cos(b)) * math.cos(a),
                                    (RING_R + RING_TUBE * math.cos(b)) * math.sin(a), RING_TUBE * math.sin(b)))
                      for b in (2 * math.pi * j / minor for j in range(minor))])
    for r, s in zip(rings, rings[1:] + rings[:1]):
        for j in range(minor):
            bm.faces.new((r[j], s[j], s[(j + 1) % minor], r[(j + 1) % minor]))
    return bm


def _ring():
    o = kit.mesh_object(RINGNAME, _torus(), kit.collection(COLL), location=(SPOT[0] + 0.03, SPOT[1], RING_Z),
                        rotation=(math.radians(8), 0, 0), smooth=True)
    return _body(kit.paint(o, "Mustard"), "ACTIVE", "MESH", mass=0.3)


PIECES = [(GROUND, FLOOR, _floor), (GROUND, RAMP, _ramp)] + [(PILE, n, _block(i)) for i, n in enumerate(BLOCKS)] + \
         [(BALL, BALLNAME, _ball), (GATE, GATENAME, _gate), (RING, PEG, _peg), (RING, RINGNAME, _ring)]
MOVERS = [*BLOCKS, BALLNAME, RINGNAME]


def _pieces(stage):
    """Every piece there is at the end of page `stage`: the page's own built again, the others as they are when they
    are rigid bodies (one of yours is made one). Pages 8 and 9, which turn them into keyframes, build all of ours again:
    the result depends a little on the order the bodies were made in, so this keeps it the same every time."""
    for first, name, build in PIECES:
        if stage < first:
            continue
        o = kit.named(name)
        if stage == first or (kit.mine(o) and (stage >= KEYS or o.rigid_body is None)):
            kit.put(name, build)
            continue
        o = kit.need(name, build, kind="MESH")
        if o.rigid_body is None:
            _body(o, "ACTIVE" if name in MOVERS else "PASSIVE", "CONVEX_HULL")


def _to_keys():
    """What Object > Rigid Body > Bake to Keyframes does to everything that moves: its place and turn on every frame as
    keys, and no rigid body any more. (The operator itself needs a window.)"""
    scene = bpy.context.scene
    objs = [bpy.data.objects[n] for n in MOVERS]
    seen = {o: [] for o in objs}
    for f in range(1, END + 1):
        scene.frame_set(f)
        for o in objs:
            seen[o].append(o.matrix_world.copy())
    with bpy.context.temp_override(object=objs[0], active_object=objs[0], selected_objects=objs,
                                   selected_editable_objects=objs):
        bpy.ops.rigidbody.objects_remove()
    for o in objs:
        kit.take_off_animation(o)
        if kit.mine(o):
            old = kit.ours(bpy.data.actions, f"{o.name} Fall")
            if old is not None:
                bpy.data.actions.remove(old)
            o.animation_data_create().action = kit.new_data(bpy.data.actions, f"{o.name} Fall")
        turn = o.rotation_euler.copy()
        for f, m in enumerate(seen[o], 1):
            turn = m.to_euler(o.rotation_mode if len(o.rotation_mode) == 3 else "XYZ", turn)
            o.location, o.rotation_euler = m.translation, turn
            o.keyframe_insert("location", frame=f)
            o.keyframe_insert("rotation_euler", frame=f)


SHOWN = {GROUND: (RAMP, 1), PILE: (BLOCKS[0], 24), BALL: (BALLNAME, 40), GATE: (GATENAME, HIT), RING: (RINGNAME, 60),
         STEADY: (BLOCKS[0], HIT), KEYS: (BALLNAME, HIT), NEXT: (BALLNAME, HIT)}


def page(stage):
    def do():
        kit.object_mode()
        _world(stage >= STEADY)
        bpy.context.scene.frame_set(1)
        _pieces(stage)
        if stage >= KEYS:
            _to_keys()
        name, frame = SHOWN[stage]
        play(frame)
        kit.show(*[bpy.data.objects[n] for _f, n, _b in PIECES if n in bpy.data.objects], frame=True)
        kit.show(bpy.data.objects[name], frame=False)
    return do


def final():
    page(KEYS)()
    return [bpy.data.objects[n] for n in OBJECTS]


def check():
    scene = bpy.context.scene
    obj = bpy.data.objects
    w = scene.rigidbody_world
    assert w and (w.substeps_per_frame, w.solver_iterations) == (SUBSTEPS, ITERATIONS) and w.point_cache.frame_end >= END
    for n in MOVERS:
        assert obj[n].rigid_body is None and obj[n].animation_data.action, f"{n} is keyframes now"
    assert obj[FLOOR].rigid_body.type == obj[RAMP].rigid_body.type == obj[PEG].rigid_body.type == "PASSIVE"
    assert obj[GATENAME].rigid_body.kinematic

    def at(frame):
        scene.frame_set(frame)
        return {n: obj[n].matrix_world.translation.copy() for n in MOVERS}
    keep = scene.frame_current
    first, held, end = at(1), at(GATE_FROM), at(END)
    scene.frame_set(keep)
    spots = dict(zip(BLOCKS, map(Vector, _spots())))
    assert all((held[n] - spots[n]).length < 0.01 for n in BLOCKS), "the pile waits for the ball"
    assert (held[BALLNAME] - first[BALLNAME]).length < 0.12, "the gate holds the ball"
    assert end[BALLNAME].x > -0.6, ("the ball reached the pile", end[BALLNAME])
    assert sum((end[n] - spots[n]).length > 0.1 for n in BLOCKS) >= 6, "the pile comes down"
    assert all(end[n].z > 0 for n in MOVERS), "nothing falls through the floor"
    assert end[RINGNAME].z < 0.1 and (end[RINGNAME].xy - Vector(SPOT)).length < RING_R, \
        ("the ring lies round the peg", end[RINGNAME])


PAGES = [
    dict(title="What you will make",
         goal="A gate lifts, a ball rolls down a ramp and knocks a pile of blocks over, and a ring drops over a peg. "
              "You place the pieces; Blender works out how they fall and bump.",
         steps=["A rigid body is an object that moves but never bends: a ball, a block, a plate. Cloth, which bends, is "
                "the next tutorial.",
                "A simulation is worked out frame by frame. Each frame starts from the one before, so it always has to "
                "be played from the first frame.",
                "Start with a new scene: File > New > General. Click the startup cube and press X > Delete.",
                "Sizes matter: gravity is in metres, so a 10 m ball falls like a giant's. Keep things at their real "
                "size."],
         keys=[("Click", "select"), ("X", "delete"), ("Middle mouse drag", "orbit the view"), ("Mouse wheel", "zoom"),
               ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page and plays the simulation to a good moment, so "
              "you can start anywhere. An object of yours with the same name is kept (renamed and hidden). Ctrl + Z "
              "undoes a Do It for Me."),
    dict(title="What stays put: Passive",
         goal="A floor and a ramp. They are Passive rigid bodies: other things land on them, and they never move.",
         steps=["Press Shift + A > Mesh > Cube. Press N (the sidebar), Item tab: Location Z -0.05, Dimensions X 6, Y 4, "
                "Z 0.1. F2 (rename): Physics Floor.",
                f"Shift + A > Mesh > Cube again: Location X {RAMP_AT[0]}, Y 0, Z {RAMP_AT[2]}, Rotation Y {RAMP_TILT}, "
                f"Dimensions X {RAMP_SIZE[0]}, Y {RAMP_SIZE[1]}, Z {RAMP_SIZE[2]}. F2: Physics Ramp.",
                "Press A (select all), then Ctrl + A > Scale. An unapplied scale gives a simulation the wrong sizes.",
                "With both selected: Object > Rigid Body > Add Passive. (For one object: Properties editor > Physics "
                "tab, the blue circle with an orbit round it > Rigid Body, Type Passive.)",
                "On each one, Physics tab > Rigid Body > Collisions: set Shape to Box."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar"), ("F2", "rename"), ("A", "select all"),
               ("Ctrl + A", "apply menu")],
         note="Shape is what the simulation bumps into, not what you see. Box and Sphere are the quickest and the "
              "steadiest: use them whenever they fit.",
         do=page(GROUND)),
    dict(title="A pile that waits: Active",
         goal="Ten blocks in a pile, across the end of the ramp. They are Active: gravity pulls them and bumps move "
              "them, but they start asleep, so the pile stands still until it is hit.",
         steps=["Press Shift + A > Mesh > Cube, Size 0.16 m in the Add Cube panel (bottom left). Location X 0, Y -0.27, "
                "Z 0.08.",
                "Object > Rigid Body > Add Active. Physics tab: Mass 0.5 kg, Collisions > Shape Box.",
                "Open Dynamics > Deactivation (tick it) and tick Start Deactivated: it sleeps until something touches "
                "it.",
                "Press Shift + D (duplicate), Y, type 0.18, Enter. Then Shift + R (repeat) twice: a row of four. The "
                "copies are rigid bodies too.",
                "Select the first three: Shift + D, Y, type 0.09, Enter, then G, Z, type 0.16, Enter. The next row sits "
                "half a block along, on top of the first.",
                "Do the same for a row of two and one on top."],
         keys=[("Shift + A", "add menu"), ("Shift + D", "duplicate"), ("Y", "(while moving) only front to back"),
               ("Shift + R", "repeat the last step"), ("G", "move"), ("Z", "(while moving) only up and down"),
               ("Enter", "confirm")],
         note="Leave a small gap or let faces just touch. Bodies that overlap at the start push each other apart, and "
              "the pile explodes on frame 2.",
         slow=True, do=page(PILE)),
    dict(title="A heavy ball",
         goal="A ball at the top of the ramp. Mass decides who wins a bump: at 5 kg it ploughs through half-kilo "
              "blocks.",
         steps=[f"Press Shift + A > Mesh > UV Sphere, Radius {RADIUS} m. Location X {BALL_AT[0]}, Y 0, Z {BALL_AT[2]}. "
                "F2: Physics Ball. Right-click > Shade Smooth.",
                f"Object > Rigid Body > Add Active. Physics tab: Mass {BALL_MASS:g} kg, Collisions > Shape Sphere.",
                "Surface Response: Friction 0.5 makes it roll rather than slide; Bounciness 0 for a heavy ball, about "
                "0.8 for a rubber one.",
                f"Dynamics: Damping Translation {BALL_DRAG} and Rotation {BALL_DRAG}, so it slows down and stops. With "
                "little damping it rolls off the floor.",
                f"In the Timeline (along the bottom), set End to {END}. Properties editor > Scene tab > Rigid Body World "
                f"> Cache: End {END} too.",
                "Press Shift + Left Arrow (first frame), then Space (play). Space again stops."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Right-click", "object menu"),
               ("Shift + Left Arrow", "back to the first frame"), ("Space", "play / stop")],
         note="Two things bounce only if both have some Bounciness: give the floor some as well. Mass does not change "
              "how fast a thing falls, only how hard it hits.",
         play=True, slow=True, do=page(BALL)),
    dict(title="A gate you animate",
         goal="Your own animation can push a simulation. A gate holds the ball, then lifts: its movement is keyed, and "
              "the ball feels it.",
         steps=[f"Press Shift + A > Mesh > Cube: Location X {GATE_AT[0]}, Y 0, Z {GATE_AT[2]}, Rotation Y {RAMP_TILT}, "
                f"Dimensions X {GATE_SIZE[0]}, Y {GATE_SIZE[1]}, Z {GATE_SIZE[2]}. Ctrl + A > Scale. F2: Physics Gate.",
                "Object > Rigid Body > Add Passive, Shape Box. In its Settings, tick Animated: it now follows its keys "
                "instead of standing still.",
                f"Go to frame {GATE_FROM}. In the sidebar, hover over Location Z and press I (insert keyframe).",
                f"Go to frame {GATE_TO}, set Location Z to {GATE_AT[2] + GATE_UP}, hover over it and press I again.",
                "Press Shift + Left Arrow, then Space: the ball waits, then rolls."],
         keys=[("Shift + A", "add menu"), ("Ctrl + A", "apply menu"), ("F2", "rename"),
               ("I", "(over a field) insert a keyframe"), ("Shift + Left Arrow", "back to the first frame"),
               ("Space", "play / stop")],
         note="You can key the Animated tick itself on an Active body. Ticked, it follows your hand animation; from the "
              "frame it is unticked, it flies on by itself: that is how a thrown cup is made.",
         play=True, slow=True, do=page(GATE)),
    dict(title="The right shape: a ring on a peg",
         goal="The usual Convex Hull shape is shrink-wrap: it closes every hole. A ring with it lands on top of the peg "
              "like a lid. With Mesh, the hole is a hole.",
         steps=[f"Press Shift + A > Mesh > Cylinder: Radius {PEG_R} m, Depth {PEG_H} m. Location X {SPOT[0]}, Y {SPOT[1]}, "
                f"Z {PEG_H / 2}. F2: Physics Peg. Object > Rigid Body > Add Passive.",
                f"Press Shift + A > Mesh > Torus: Major Radius {RING_R} m, Minor Radius {RING_TUBE} m. Location X "
                f"{SPOT[0] + 0.03:.2f}, Y {SPOT[1]}, Z {RING_Z}; Rotation X 8. F2: Physics Ring.",
                "Object > Rigid Body > Add Active, Mass 0.3 kg. Leave Shape at Convex Hull and play from the first "
                "frame: it sits on the peg's tip, or slides off.",
                "Set Shape to Mesh and play again: it drops over the peg."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Shift + Left Arrow", "back to the first frame"),
               ("Space", "play / stop")],
         note="Mesh is slower and less steady, so keep it for cups, rings and bowls. Many small ones? Build the "
              "shape from a few boxes parented to one object, with Shape Compound Parent.",
         play=True, slow=True, do=page(RING)),
    dict(title="When it shakes or falls through",
         goal="Small, fast or stacked bodies can jitter or slip through a floor. Make the simulation look more often.",
         steps=["Properties editor > Scene tab (the cone and spheres) > Rigid Body World > Settings.",
                f"Substeps Per Frame {SUBSTEPS}: how many times it looks between two frames. Raise it first when fast "
                "things go through thin ones.",
                f"Solver Iterations {ITERATIONS}: how hard it works on each look. Raise it when a pile shakes or sinks.",
                "Still falling through? Make the floor thicker: give it 10 cm, not a flat plane.",
                "A gap between things that should touch? Physics tab > Collisions > Sensitivity: tick Collision Margin "
                "and set it to 0.001 m or so.",
                "Play it again from the first frame: every change throws the old result away."],
         keys=[("Shift + Left Arrow", "back to the first frame"), ("Space", "play / stop")],
         note="A simulation gives the same result each time until you change something. To get a different tumble, nudge "
              "one block by a millimetre.",
         play=True, slow=True, do=page(STEADY)),
    dict(title="Keep it: bake to keyframes",
         goal="Once you like the tumble, turn it into ordinary keyframes: it can never change by accident, any frame "
              "shows at once, and you can edit it.",
         steps=["Click the ball, then Shift + click every block and the ring: all the Active ones.",
                f"Object > Rigid Body > Bake to Keyframes. In its box: Start Frame 1, End Frame {END}, then OK.",
                "They are no longer rigid bodies: the Physics tab shows nothing on them, and the Timeline is full of "
                "keys.",
                "Press Space: it plays the same, at full speed, and the Timeline can be dragged to any frame."],
         keys=[("Click", "select"), ("Shift + click", "add to the selection"), ("Space", "play / stop"),
               ("Drag", "(in the Timeline) move the playhead")],
         note="Want to keep the simulation as well? Use Bake in Rigid Body World > Cache instead: it keeps the frames, "
              "and Delete Bake lets you change things again.",
         play=True, slow=True, do=page(KEYS)),
    dict(title="What next",
         goal="The same few settings make dice, dropped cutlery and collapsing walls. Some things to try.",
         steps=["Dominoes: one thin block, Shift + D and Shift + R for a long row, and a push from the ball.",
                "Things that break: Physics tab > Rigid Body Constraint on an Empty, Type Fixed, between two blocks; "
                "tick Breakable.",
                "A hinged door or a swinging sign: the same constraint, Type Hinge.",
                "Something soft landing on all this: give the pieces Collision as well (Physics tab > Collision). Rigid "
                "bodies and cloth do not see each other otherwise. Next comes cloth."],
         keys=[("Shift + A", "add menu"), ("Shift + D", "duplicate"), ("Shift + R", "repeat the last step"),
               ("Ctrl + A", "apply menu"), ("I", "(over a field) insert a keyframe"),
               ("Shift + Left Arrow", "back to the first frame"), ("Space", "play / stop")],
         note="For a still picture, play to the frame you like and render that: nobody sees the rest.",
         slow=True, do=page(NEXT)),
]
