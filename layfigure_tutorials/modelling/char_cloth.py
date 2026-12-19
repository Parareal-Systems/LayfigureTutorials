"""A dress that moves: clothes shaped from Pip's own body, then simulated as cloth so the skirt swings in a twirl.

Teaches: copying part of a body into a garment (box select in X-ray, Shift + D, P > Selection: the copy keeps the
skin weights, the parent and the modifiers, so it already follows the bones); lifting it off the skin with
Shrink/Fatten (Alt + S); a skirt extruded from the hem; a pin group (the vertex group cloth is held by); enough
points to bend (Subdivision Surface applied); the Cloth physics settings (a fabric preset, Pin Group, object
collisions and self collisions) and where Cloth goes in the stack (after Armature, before a smoothing Subdivision);
Collision on the body; keying the rig object's Z rotation for a twirl; baking a simulation; Pressure and Field
Weights > Gravity for a cushion that puffs itself up, then kept by applying the Cloth modifier.
"""
import math

import bmesh
import bpy
from mathutils import Vector

from . import character as ch
from . import kit

KEY = "char_cloth"
TITLE = "8. A dress that moves (cloth)"
DRESS, CUSHION = "Pip Dress", "Pip Cushion"
OBJECTS = [DRESS, CUSHION]
COLLISION = "Collision"

# what each page adds (the page numbers)
READY, COPY, LIFT, SKIRT, PIN, DENSE, CLOTH, COLLIDE, TWIRL, BAKE, PUFF, END_PAGE = range(1, 13)

# page 2: the copy. In the front view, with X-ray, a box in vertex select takes in every point of the torso and the
# first ring of each arm (a short sleeve); the faces between the legs are taken out again from below.
BOX_X, BOX_Z = 0.27, (0.38, 0.80)       # |x| up to 0.27 (the arms' second ring is at 0.31); z from 0.38 (the legs'
#                                         first ring is at 0.36) to 0.80 (the neck's first ring is at 0.82)
LIFT_BY = 0.015                         # page 3: Alt + S, 1.5 cm off the skin
NECKLINE = 1.5                          # and the neckline widened (S, X): clear of the neck
DRESS_COLOUR = (0.16, 0.36, 0.62)       # a cornflower blue (linear)
SKIRT_RINGS = [(-0.05, 1.2)] * 3        # page 4: three times E, Z, down 5 cm; S, 1.2
PIN_ROWS = [(0.545, 1.0), (0.45, 0.5)]  # page 5: (points above this height, their Pin weight); the lower ones none
PIN_GROUP = "Pin"
# page 7: the Cotton preset (presets/cloth/Cotton.py), then our collision distances
COTTON = dict(quality=5, mass=0.3, tension_stiffness=15, compression_stiffness=15, shear_stiffness=15,
              bending_stiffness=0.5, tension_damping=5, compression_damping=5, shear_damping=5, air_damping=1.0)
CLOTH_DISTANCE = 0.005                  # Object Collisions > Distance
SELF_DISTANCE = 0.005                   # Self Collisions > Distance
SKIN = 0.004                            # page 8: Pip's Collision, Thickness Outer
# page 9: the twirl, keyed on the rig object's Z rotation (frames)
TWIRL_ACTION = "Pip Twirl"
TWIRL_FROM, TWIRL_TO, END = 20, 44, 80  # still until 20 (the cloth settles), a full turn by 44, still until 80
SHOW_FRAME = 43                         # where Do It for Me leaves the timeline: the turn ending, the skirt flared
# page 11: the cushion, beside Pip (the props' table is at x -0.35, the sculpt at x +1.4)
CUSHION_AT = (-1.2, 0.0)
CUSHION_SIZE = (0.40, 0.40, 0.08)
CUSHION_Z = 0.1                         # (puffed up, its bottom comes down to the floor)
CUSHION_CUTS = 8
PRESSURE = 6.0
PUFF_FRAMES = 30


def _coll():
    return ch.collection()


# -- Pip's Collision (the pip_collide layer of character.pip) ----------------------------------------------------------
def collide(o):
    """Pip's Collision modifier (layer pip_collide of character.pip), last in its stack: the cloth meets the posed,
    smoothed body. Single Sided pushes cloth that slips inside back out. Safe to call again."""
    m = next((m for m in o.modifiers if m.type == "COLLISION"), None) or o.modifiers.new(COLLISION, "COLLISION")
    i = list(o.modifiers).index(m)
    if i != len(o.modifiers) - 1:
        o.modifiers.move(i, len(o.modifiers) - 1)
    o.collision.thickness_outer = SKIN
    o.collision.use_culling = True
    return o


def _pip_collides(on):
    """Our Pip with its Collision (page 8 on) or without it (before): no rebuild, only the modifier and the layer."""
    o = bpy.data.objects.get(ch.BODY)
    if not kit.mine(o) or o.type != "MESH":
        return o
    if on:
        collide(o)
    else:
        for m in [m for m in o.modifiers if m.type == "COLLISION"]:
            o.modifiers.remove(m)
    o["pip_collide"] = 1 if on else 0
    return o


# -- the twirl ---------------------------------------------------------------------------------------------------------
def _has_twirl(rig):
    ad = rig.animation_data
    return ad is not None and ad.action is not None and ad.action is kit.ours(bpy.data.actions, TWIRL_ACTION)


def _take_off_twirl(rig):
    """Before page 9 there is no twirl: ours comes off the rig (see kit.take_off_animation), and the rig faces the
    front again."""
    if kit.take_off_animation(rig, only=TWIRL_ACTION) is not None:
        rig.rotation_euler = (0.0, 0.0, 0.0)


def _twirl(rig):
    """Page 9: our action keyed afresh on the rig object: Rotation Z 0 at frame 20, 360 degrees at 44. An animation
    already on the rig comes off it (see kit.take_off_animation), kept with a fake user so it is saved: ours too, and
    for one of yours the status line says so."""
    if not kit.mine(rig):
        kit.say("The twirl is keyed on the tutorial's own Pip Rig: your own Pip Rig is left as it is.")
        return
    was = kit.take_off_animation(rig)
    if was is not None:
        was.use_fake_user = True
    old = kit.ours(bpy.data.actions, TWIRL_ACTION)
    if old is not None:
        bpy.data.actions.remove(old)
    ad = rig.animation_data_create()
    ad.action = kit.new_data(bpy.data.actions, TWIRL_ACTION)
    rig.rotation_mode = "XYZ"
    for frame, degrees in ((TWIRL_FROM, 0.0), (TWIRL_TO, 360.0)):
        rig.rotation_euler = (0.0, 0.0, math.radians(degrees))
        rig.keyframe_insert("rotation_euler", frame=frame, group="Object Transforms")
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, END


def _turn_curve(rig):
    ad = rig.animation_data
    if ad is None or ad.action is None:
        return None
    return next((f for layer in ad.action.layers for strip in layer.strips for bag in strip.channelbags
                 for f in bag.fcurves if f.data_path == "rotation_euler" and f.array_index == 2), None)


# -- the dress ---------------------------------------------------------------------------------------------------------
def _torso(bm):
    """Page 2's selection: the faces whose points are all inside the box (the torso, and the first ring of each arm),
    without the faces between the legs (they face down, at the bottom of the torso)."""
    def inside(v):
        return abs(v.co.x) < BOX_X and BOX_Z[0] < v.co.z < BOX_Z[1]
    bm.normal_update()
    faces = [f for f in bm.faces if all(inside(v) for v in f.verts)]
    return [f for f in faces if not (f.normal.z < -0.9 and f.calc_center_median().z < ch.Z0 + 0.01)]


def _lift(bm):
    """Alt + S with everything selected: each point moved along its normal (the way the surface faces there)."""
    bm.normal_update()
    moves = [(v, v.normal * LIFT_BY) for v in bm.verts]
    for v, d in moves:
        v.co += d


def _neckline(bm):
    """The edge round the neck hole (Alt + click in edge select) scaled out sideways (S, X): a wider neckline, clear
    of the curve where the neck meets the shoulders."""
    ring = {v for e in bm.edges if e.is_boundary and all(v.co.z > ch.Z1 - 0.01 and abs(v.co.x) < 0.12
                                                       for v in e.verts) for v in e.verts}
    if not ring:
        return
    mid = sum((v.co for v in ring), Vector()) / len(ring)
    for v in ring:
        v.co.x = mid.x + (v.co.x - mid.x) * NECKLINE


def _skirt(bm):
    """The bottom edge (the hem, Alt + click in edge select) extruded down and scaled out, ring after ring."""
    hem = [e for e in bm.edges if e.is_boundary and all(v.co.z < ch.Z0 + 0.01 for v in e.verts)]
    for down, scale in SKIRT_RINGS:
        if not hem:
            return
        r = bmesh.ops.extrude_edge_only(bm, edges=hem)
        ring = [e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)]
        for v in ring:                           # E, Z, the distance
            v.co.z += down
        mid = sum((v.co for v in ring), Vector()) / len(ring)
        for v in ring:                           # S, the factor (about the ring's middle: the Median Point)
            v.co = mid + (v.co - mid) * scale
        hem = [e for e in r["geom"] if isinstance(e, bmesh.types.BMEdge) and all(v in ring for v in e.verts)]


def _pin(o):
    """Page 5: the vertex group Pin: weight 1 from the armpits up, 0.5 on the row at the belly, none below."""
    g = o.vertex_groups.new(name=PIN_GROUP)
    done = set()
    for above, weight in PIN_ROWS:
        idx = [v.index for v in o.data.vertices if v.co.z > above and v.index not in done]
        if idx:
            g.add(idx, weight, "REPLACE")
            done.update(idx)
    return g


def _cloth(o, bake=False):
    """Page 7: Cloth after the Armature (the Cotton preset, the Pin group, small collision distances, self
    collisions), then Subdivision level 1 (Ctrl + 1) after it. Page 10: its cache over the twirl, then baked."""
    m = o.modifiers.new("Cloth", "CLOTH")
    s = m.settings
    for k, v in COTTON.items():
        setattr(s, k, v)
    s.vertex_group_mass = PIN_GROUP
    c = m.collision_settings
    c.distance_min = CLOTH_DISTANCE
    c.use_self_collision = True
    c.self_distance_min = SELF_DISTANCE
    kit.mod(o, "SUBSURF", "Subdivision", levels=1, render_levels=2)
    if bake:
        m.point_cache.frame_start, m.point_cache.frame_end = 1, END
    return m


def _bake(o):
    """Cache > Bake: every frame of the cache worked out and kept."""
    m = _cloth_of(o)
    bpy.context.scene.frame_set(1)
    with bpy.context.temp_override(point_cache=m.point_cache, active_object=o, object=o):
        bpy.ops.ptcache.bake(bake=True)


def _dress(stage):
    """The dress at the end of page `stage`, built from scratch from Pip's own mesh."""
    body, rig = ch.bound()

    def build():
        bm = bmesh.new()
        if body.type == "MESH":
            bm.from_mesh(body.data)
        else:                                    # (a Pip of yours that is not a mesh: our body's shape, no weights)
            bm.free()
            bm = ch.cage(ch.FINAL)
        keep = set(_torso(bm))
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in keep], context="FACES")
        if stage >= LIFT:
            _lift(bm)
            _neckline(bm)
        if stage >= SKIRT:
            _skirt(bm)
        me = bpy.data.meshes.new(DRESS)
        bm.to_mesh(me)
        bm.free()
        o = kit.new_object(DRESS, me, _coll())
        if body.type == "MESH":                  # (P > Selection keeps the vertex groups and the materials)
            for g in body.vertex_groups:
                o.vertex_groups.new(name=g.name)
            for mat in body.data.materials:
                me.materials.append(mat)
        if stage >= LIFT:
            kit.paint(o, kit.material(DRESS, colour=DRESS_COLOUR, roughness=0.8))
        o.parent = body.parent
        o.matrix_parent_inverse = body.matrix_parent_inverse.copy()
        o.matrix_basis = body.matrix_basis.copy()
        if stage >= PIN:
            _pin(o)
        if stage < DENSE:
            kit.mod(o, "ARMATURE", object=rig)
            kit.mod(o, "SUBSURF", "Subdivision", levels=2, render_levels=2)
        else:                                    # Subdivision moved to the top and applied: only Armature is left
            kit.mod(o, "SUBSURF", "Subdivision", levels=2, render_levels=2)
            kit.apply(o, "Subdivision")
            kit.mod(o, "ARMATURE", object=rig)
        if stage >= CLOTH:
            _cloth(o, bake=stage >= BAKE)
        return o
    o = kit.put(DRESS, build)
    if stage >= BAKE:
        _bake(o)
    return o


def _cloth_of(o):
    return next((m for m in o.modifiers if m.type == "CLOTH"), None) if o is not None else None


def _dress_ready(stage):
    """Is our dress as a later page needs it: cloth (pages 8 and 9), baked (pages 11 and 12)?"""
    def ready(o):
        m = _cloth_of(o)
        return m is not None and (stage < BAKE or m.point_cache.is_baked)
    return ready


def _kept_or_built(name, make, ready):
    """The object `name` as it is when it is yours (a mesh) or ours and ready(o); otherwise make() builds ours."""
    o = bpy.data.objects.get(name)
    if o is not None and (ready(o) if kit.mine(o) else o.type == "MESH"):
        return o
    return make()


def _play_to(frame):
    """Shift + Left Arrow, then Space, stopped at `frame`: the cloth worked out frame by frame from the first."""
    scene = bpy.context.scene
    for f in range(1, frame + 1):
        scene.frame_set(f)


# -- the cushion -------------------------------------------------------------------------------------------------------
def _cushion():
    """Page 11: a box 40 x 40 x 8 cm, subdivided (8 cuts), made cloth with Pressure and no gravity, played until it
    has puffed up, and its Cloth modifier applied at that frame: an ordinary mesh again, keeping the shape."""
    def build():
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=CUSHION_SIZE, verts=bm.verts)      # (Ctrl + A > Scale: the size is in the mesh)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=CUSHION_CUTS, use_grid_fill=True)
        o = kit.mesh_object(CUSHION, bm, _coll(), location=(*CUSHION_AT, CUSHION_Z))
        m = o.modifiers.new("Cloth", "CLOTH")
        s = m.settings
        for k, v in COTTON.items():
            setattr(s, k, v)
        s.use_pressure = True
        s.uniform_pressure_force = PRESSURE
        s.effector_weights.gravity = 0.0
        m.point_cache.frame_start, m.point_cache.frame_end = 1, PUFF_FRAMES
        scene = bpy.context.scene
        keep = scene.frame_current
        _play_to(PUFF_FRAMES)
        kit.apply(o, m.name)
        scene.frame_set(keep)
        kit.shade(o, True)
        kit.mod(o, "SUBSURF", "Subdivision", levels=1, render_levels=2)
        return kit.paint(o, "Coral")
    return kit.put(CUSHION, build)


# -- the pages ---------------------------------------------------------------------------------------------------------
def page(stage):
    def do():
        body, rig = ch.bound()
        if kit.mine(rig):
            ch.rest_pose(rig)
            if stage < TWIRL:
                _take_off_twirl(rig)
        _pip_collides(stage >= COLLIDE)
        if stage == TWIRL or (stage > TWIRL and not _has_twirl(rig)):
            _twirl(rig)
        if COPY <= stage <= CLOTH or stage == BAKE:
            dress = _dress(stage)
        elif stage > CLOTH:
            dress = _kept_or_built(DRESS, lambda: _dress(BAKE if stage > BAKE else CLOTH), _dress_ready(stage))
        else:
            dress = None
        if stage == PUFF:
            _cushion()
        elif stage > PUFF:
            _kept_or_built(CUSHION, _cushion, lambda o: _cloth_of(o) is None)
        if stage >= TWIRL:
            _play_to(SHOW_FRAME)                 # (instant once baked)
        else:
            bpy.context.scene.frame_set(1)
        main = {READY: body, TWIRL: rig if kit.mine(rig) else dress, PUFF: bpy.data.objects.get(CUSHION)}
        kit.show(main.get(stage, dress))
    return do


def final():
    dress = bpy.data.objects.get(DRESS)
    if not all(n in bpy.data.objects for n in OBJECTS) or (kit.mine(dress) and not _dress_ready(BAKE)(dress)):
        page(END_PAGE)()
    return [bpy.data.objects[n] for n in OBJECTS]


# -- the check ---------------------------------------------------------------------------------------------------------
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


def _hem_radius(o, hem):
    """The hem's mean distance from the axis Pip turns about (the world Z axis), as the cloth has it now."""
    sub = o.modifiers["Subdivision"]
    sub.show_viewport = False                    # (the cloth's own points, numbered as in the mesh)
    bpy.context.view_layer.update()
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        pts = [o.matrix_world @ me.vertices[i].co for i in hem]
        ev.to_mesh_clear()
    finally:
        sub.show_viewport = True
        bpy.context.view_layer.update()
    return sum(math.hypot(p.x, p.y) for p in pts) / len(pts)


def check():
    dress, cushion = (bpy.data.objects[n] for n in OBJECTS)
    body, rig = bpy.data.objects[ch.BODY], bpy.data.objects[ch.RIG]
    assert kit.mine(dress) and dress.parent is rig
    assert [m.type for m in dress.modifiers] == ["ARMATURE", "CLOTH", "SUBSURF"], [m.type for m in dress.modifiers]
    assert dress.modifiers[0].object is rig and dress.modifiers[2].levels == 1
    assert [s.material.name for s in dress.material_slots] == [DRESS]
    me = dress.data
    assert 1500 < len(me.vertices) < 2600, len(me.vertices)         # dense enough to fold, light enough to be quick
    groups = {g.name: g.index for g in dress.vertex_groups}
    assert {g.name for g in body.vertex_groups} <= set(groups) and PIN_GROUP in groups
    pin = groups[PIN_GROUP]

    def weight(v, group):
        return next((g.weight for g in v.groups if g.group == group), 0.0)
    zs = [v.co.z for v in me.vertices]
    bottom = min(zs)
    assert all(weight(v, pin) > 0.99 for v in me.vertices if v.co.z > ch.Z1 - 0.01), "held at the shoulders"
    assert all(weight(v, pin) == 0.0 for v in me.vertices if v.co.z < bottom + 0.004), "the hem hangs free"
    assert all(weight(v, pin) < 0.05 for v in me.vertices if v.co.z < ch.Z0 - 0.03), "the skirt hangs free"
    assert any(0.2 < weight(v, pin) < 0.8 for v in me.vertices), "the hold fades towards the waist"
    for bone in ("hips", "upper_arm.L", "upper_arm.R"):     # (Pip's skin weights came over: the sleeves follow)
        assert any(weight(v, groups[bone]) > 0.5 for v in me.vertices), bone
    assert 0.20 < bottom < 0.27, ("the skirt reaches the knees", bottom)
    cloth = dress.modifiers["Cloth"]
    s, c = cloth.settings, cloth.collision_settings
    assert s.vertex_group_mass == PIN_GROUP and s.quality == COTTON["quality"] and abs(s.mass - COTTON["mass"]) < 1e-6
    assert c.use_self_collision and abs(c.distance_min - CLOTH_DISTANCE) < 1e-6
    cache = cloth.point_cache
    assert cache.is_baked and (cache.frame_start, cache.frame_end) == (1, END)
    assert body.modifiers[-1].type == "COLLISION" and int(body.get("pip_collide", 0)) == 1
    assert abs(body.collision.thickness_outer - SKIN) < 1e-6 and body.collision.use_culling
    # the twirl: one turn of the rig object, on our action
    assert _has_twirl(rig) and rig.animation_data.action.name == TWIRL_ACTION
    turn = _turn_curve(rig)
    assert [tuple(round(x, 4) for x in k.co) for k in turn.keyframe_points] == \
        [(TWIRL_FROM, 0.0), (TWIRL_TO, round(2 * math.pi, 4))]
    scene = bpy.context.scene
    assert (scene.frame_start, scene.frame_end) == (1, END)
    hem = [v.index for v in me.vertices if v.co.z < bottom + 0.004]
    keep = scene.frame_current
    try:
        scene.frame_set(TWIRL_FROM - 1)
        rest = _hem_radius(dress, hem)
        for frame in (TWIRL_FROM + TWIRL_TO) // 2, SHOW_FRAME:     # the fastest frame, and Do It for Me's
            scene.frame_set(frame)
            flared = _hem_radius(dress, hem)
            assert flared > rest + 0.08, ("the skirt flares out in the twirl", frame, rest, flared)
        assert abs(rig.rotation_euler.z - 2 * math.pi) < math.radians(30), "nearly round at Do It for Me's frame"
        for frame in range(1, END + 1, 4):
            scene.frame_set(frame)
            assert _clearance(dress, body) > 0.0, ("the dress pokes into Pip", frame)
    finally:
        scene.frame_set(keep)
    # the cushion: an ordinary mesh again, puffed up (taller in the middle than at its edges), on the floor
    assert _cloth_of(cushion) is None and [m.type for m in cushion.modifiers] == ["SUBSURF"]
    pts = [v.co for v in cushion.data.vertices]
    middle = max(p.z for p in pts if abs(p.x) < 0.03 and abs(p.y) < 0.03)
    edge = max(p.z for p in pts if abs(p.x) > CUSHION_SIZE[0] / 2 - 0.03 and abs(p.y) < 0.03)
    assert middle > edge + 0.03 and middle > CUSHION_SIZE[2], (middle, edge)
    lo, hi = kit.bounds([cushion])
    assert -0.01 < lo.z < 0.02 and abs((lo.x + hi.x) / 2 - CUSHION_AT[0]) < 0.01, (lo, hi)
    # an animation already on the rig survives the twirl (kept, with a fake user, off the rig)
    other = bpy.data.actions.new("Pip Test Wave")
    rig.animation_data.action = other
    _twirl(rig)
    assert other.name in bpy.data.actions and other.use_fake_user and _has_twirl(rig)
    bpy.data.actions.remove(other)


PAGES = [
    dict(title="What you will make",
         goal="A dress for Pip, cut from a copy of its own body, with a skirt that swings out when Pip twirls. Then "
              "a cushion that puffs itself up.",
         steps=["You need Pip bound to its rig (parts 1 to 3). Keep your scene, or click Do It for Me: it brings "
                "the tutorial's own Pip, in its rest pose.",
                "The dress starts as a copy of Pip's skin, so it fits and already follows the bones. A cloth "
                "simulation then works out how the skirt moves. The cushion goes on the floor to Pip's right.",
                "Look around: middle mouse drag orbits, Shift + middle mouse drag pans, the mouse wheel zooms.",
                "Save before you start: press Ctrl + S."],
         keys=[("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom"), ("Ctrl + S", "save"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere (pages that "
              "simulate take a few seconds). An object of yours with the same name is kept (renamed and hidden). "
              "Ctrl + Z undoes a Do It for Me.",
         do=page(READY)),
    dict(title="Copy the body",
         goal="Copy the faces of Pip's torso, with a short sleeve on each arm, into an object of its own. It keeps "
              "Pip's skin weights (how much each bone moves each point), parent and modifiers, so it already bends "
              "with the bones.",
         steps=["In Object Mode, click Pip in the Outliner (top right). With the mouse over the 3D view, press Tab "
                "(Edit Mode), then 1 (vertex select), Alt + Z (X-ray: see through) and Numpad 1 (front view).",
                "Press B (box select) and drag a box round the torso. Its bottom edge goes just below the torso's "
                "lowest row of points, its top just above the shoulders: not the legs' or the neck's first ring.",
                "Make the box wide enough to take in the first ring of points on each arm, not the second: a short "
                "sleeve. Then press 3 (face select): only faces with every corner selected stay selected.",
                "Press Ctrl + Numpad 7 (view from below). Press B and drag with the middle mouse button round the "
                "four face dots between the legs: those faces leave the selection.",
                "Press Shift + D (duplicate), then right-click: the copy stays in place. Press P (separate) > "
                "Selection: the copy becomes an object of its own.",
                "Press Tab and Alt + Z. In the Outliner, click Pip.001, press F2 (rename), type Pip Dress and press "
                "Enter."],
         keys=[("Click", "select"), ("Tab", "Edit Mode on and off"), ("1", "vertex select"),
               ("Alt + Z", "X-ray on and off"), ("Numpad 1", "front view"), ("B", "box select"),
               ("Drag", "draw the box"), ("3", "face select"), ("Ctrl + Numpad 7", "view from below"),
               ("Middle mouse drag", "(box select) take out of the selection"), ("Shift + D", "duplicate"),
               ("Right-click", "(while moving) stay in place"), ("P", "separate menu"), ("F2", "rename"),
               ("Enter", "confirm")],
         note="The copy lies exactly on the skin, so the two flicker where they overlap (z-fighting). The next page "
              "lifts the dress off.",
         do=page(COPY)),
    dict(title="Lift it off the skin",
         goal="Fabric sits a little off the body. Push the dress out 1.5 cm, open the neckline, and give the dress a "
              "colour of its own.",
         steps=["With Pip Dress selected, press Tab, then A (select all).",
                "Press Alt + S (shrink / fatten: every point moves straight out from the surface). Type 0.015 and "
                "press Enter: the dress stands 1.5 cm off the skin.",
                "Press 2 (edge select) and Alt + click the edge round the neck hole: the whole ring is selected.",
                "Press S (scale), then X (sideways only), type 1.5, Enter: a wider neckline, clear of the neck. "
                "Press Tab.",
                "Material tab (the red sphere): the slot holds Pip Skin. Click the X beside its name (it comes off "
                "the dress only), then New.",
                "Double-click the new material's name, type Pip Dress, Enter. Set its Base Color to a blue."],
         keys=[("Tab", "Edit Mode on and off"), ("A", "select all"), ("Alt + S", "shrink / fatten"),
               ("Enter", "confirm"), ("2", "edge select"), ("Alt + click", "select a ring of edges"),
               ("S", "scale"), ("X", "(while scaling) sideways only"), ("Double-click", "rename")],
         note="Alt + S moves each point the way its own surface faces, so the dress keeps its shape. G would slide "
              "the whole dress one way: off the body on one side, into it on the other.",
         do=page(LIFT)),
    dict(title="A skirt",
         goal="Pull a skirt out of the dress's bottom edge: three rings, each 5 cm lower and a little wider, down to "
              "just above Pip's knees.",
         steps=["With Pip Dress selected, press Tab, then 2 (edge select) and Numpad 1 (front view).",
                "Alt + click the bottom edge of the dress, round the hips: the whole hem ring is selected.",
                "Press E (extrude), Z (straight down), type -0.05, Enter. Then S, type 1.2, Enter: the first ring, "
                "5 cm lower and a fifth wider.",
                "Do it twice more: E, Z, -0.05, Enter; S, 1.2, Enter. The hem is now 15 cm below the hips.",
                "Press Tab. The skirt sticks out stiffly for now: the cloth will let it fall."],
         keys=[("Tab", "Edit Mode on and off"), ("2", "edge select"), ("Numpad 1", "front view"),
               ("Alt + click", "select the hem ring"), ("E", "extrude"),
               ("Z", "(while moving) only up and down"), ("Enter", "confirm"), ("S", "scale")],
         note="A wide hem gives the skirt spare cloth. At rest it falls into folds; in a twirl it has room to swing "
              "out.",
         do=page(SKIRT)),
    dict(title="Where it is held",
         goal="Cloth needs to know which parts the body holds. A vertex group (a named set of points, each with a "
              "weight from 0 to 1) does that. This one, Pin, holds the chest fully and the belly half.",
         steps=["With Pip Dress selected: Object Data tab (the green triangle) > Vertex Groups. Click + (right of "
                "the list), then double-click the new Group and rename it Pin.",
                "Press Tab, then 1 (vertex select). Press Alt + A (select none), Alt + Z (X-ray) and Numpad 1 (front "
                "view).",
                "Press B and drag a box round every point from the armpits up: chest, shoulders and sleeves.",
                "Under the list, set Weight to 1 and click Assign.",
                "Press Alt + A. Press B and box the next row of points down, round the belly. Set Weight to 0.5 and "
                "click Assign.",
                "The hips and the skirt stay out of the group: weight 0, free. Press Tab and Alt + Z."],
         keys=[("Double-click", "rename"), ("Tab", "Edit Mode on and off"), ("1", "vertex select"),
               ("Alt + A", "select none"), ("Alt + Z", "X-ray on and off"), ("Numpad 1", "front view"),
               ("B", "box select"), ("Ctrl + Tab", "mode pie: Weight Paint")],
         note="To see the group: Ctrl + Tab > Weight Paint, with Pin picked in the list. Red is held, blue is free. "
              "Ctrl + Tab > Object Mode goes back.",
         do=page(PIN)),
    dict(title="Enough points to bend",
         goal="Cloth bends only at its points: a big face stays flat however the cloth moves. Apply the Subdivision "
              "modifier, so the dress gets about 2,100 points and folds smoothly.",
         steps=["With Pip Dress selected: Modifier tab (the blue wrench). It has Pip's two modifiers: Armature, then "
                "Subdivision.",
                "Click the drop-down arrow in Subdivision's header > Move to First. A modifier can only be applied "
                "cleanly from the top of the stack.",
                "Hover over Subdivision and press Ctrl + A (apply): the smooth shape becomes real points.",
                "Press Tab to see the fine grid of faces, then Tab again. Only the Armature is left: the dress still "
                "follows the bones.",
                "The Pin weights came along too, blended between the rows: a smooth fade from the chest to the "
                "waist."],
         keys=[("Ctrl + A", "(over a modifier) apply it"), ("Tab", "Edit Mode on and off")],
         note="About 2,000 points is plenty for a small dress. Too few and the skirt swings like cardboard; too many "
              "and the simulation crawls.",
         do=page(DENSE)),
    dict(title="Make it cloth",
         goal="Turn the dress into cloth: a cotton fabric, held by the Pin group, keeping a small gap from what it "
              "touches and from itself.",
         steps=["With Pip Dress selected: Properties editor > Physics tab (the blue circle with an orbit, below "
                "the blue wrench) > Cloth.",
                "Click the presets icon at the right of the Cloth panel's header > Cotton. It also has Denim, "
                "Leather, Rubber and Silk.",
                "Open Shape and set Pin Group to Pin.",
                "Open Collisions. Under Object Collisions set Distance 0.005 m. Tick Self Collisions (in its header) "
                "and set its Distance to 0.005 m.",
                "Hover over the 3D view and press Ctrl + 1: Subdivision Surface, level 1, goes below the Cloth.",
                "The Modifier tab now reads Armature, Cloth, Subdivision: the bones move the held part, the cloth "
                "does the rest, then it is smoothed."],
         keys=[("Ctrl + 1", "add Subdivision Surface, level 1")],
         note="Self Collisions keeps the skirt's folds from passing through each other. It costs time, so it starts "
              "off.",
         do=page(CLOTH)),
    dict(title="Pip is what it rests on",
         goal="Cloth only stops at objects with Collision; it falls through everything else. Give Pip Collision, so "
              "the skirt slides over its legs.",
         steps=["Click Pip in the Outliner (top right). (In the 3D view, a click on the body may pick a bone of "
                "the rig, drawn in front.)",
                "Physics tab > Collision.",
                "Under Softbody & Cloth, set Thickness Outer to 0.004 m: the gap the cloth keeps from the skin.",
                "Leave Single Sided ticked (it starts on): cloth that slips inside Pip is pushed back out.",
                "Modifier tab: Collision is last, after Armature and Subdivision. The cloth meets the posed, smooth "
                "body."],
         keys=[("Click", "select")],
         note="The two gaps add up: the cloth's 0.005 m and Pip's 0.004 m. If together they were more than the 1.5 "
              "cm between dress and skin, the dress would jump away from Pip on the first frame.",
         do=page(COLLIDE)),
    dict(title="A twirl",
         goal="Spin Pip once on the spot, so the skirt has something to do. Key the rig object's Z rotation: still "
              "until frame 20 while the cloth settles, then a full turn by frame 44.",
         steps=["Click Pip Rig (one of its bones). If the Object tab (the orange square) > Animation shows an "
                "action, keep it: click its shield icon (Fake User), then the X.",
                "In the Timeline (along the bottom), set End to 80. Type 20 in the current frame box.",
                "Press N (the sidebar), Item tab. Hover over Rotation Z (it reads 0) and press I (insert keyframe): "
                "it turns yellow.",
                "Type 44 in the current frame box. Set Rotation Z to 360, Enter, and press I over it again.",
                "In Object tab > Animation, double-click the action's name (Pip RigAction) and rename it Pip Twirl.",
                "Press Shift + Left Arrow (frame 1), then Space (play). Pip stands, turns once and stops, and the "
                "skirt swings out."],
         keys=[("Click", "select"), ("N", "sidebar on and off"), ("I", "(over a field) insert a keyframe"),
               ("Enter", "confirm"), ("Double-click", "rename"), ("Shift + Left Arrow", "back to frame 1"),
               ("Space", "play / stop")],
         note="Turn the rig object, not a bone. Bones turn by quaternion, which takes the shortest way round: a "
              "360 degree key would not move at all. The object's Rotation counts the whole turn.",
         play=True, slow=True,
         do=page(TWIRL)),
    dict(title="Bake and play",
         goal="Baking works the cloth out over the whole twirl once and keeps it, so every frame is ready at once.",
         steps=["Click Pip Dress. Physics tab > Cloth > Cache: set Simulation Start 1 and End 80.",
                "Click Bake. Blender works through the 80 frames, which takes a few seconds.",
                "Press Shift + Left Arrow, then Space: it plays at full speed. Drag the playhead in the Timeline: "
                "any frame shows at once.",
                "Baked settings are greyed out. To change one, click Delete Bake, change it, then Bake again.",
                "Poking through Pip? Raise Quality Steps or the collision Distance. Jittery folds? Raise the Self "
                "Collisions Distance. Too stretchy? Try the Denim preset."],
         keys=[("Click", "select"), ("Shift + Left Arrow", "back to frame 1"), ("Space", "play / stop"),
               ("Drag", "(in the Timeline) move the playhead")],
         note="Without a bake, cloth is worked out while you play, from frame 1 on. Jump ahead in the Timeline and "
              "it has nothing to show yet.",
         play=True, slow=True,
         do=page(BAKE)),
    dict(title="Pressure: a cushion",
         goal="Cloth can hold air. A flat box made cloth, with Pressure on and no gravity, puffs up into a cushion; "
              "applying the Cloth modifier then keeps that shape.",
         steps=["Press Shift + A (add menu) > Mesh > Cube. Sidebar (N), Item: Location X -1.2, Y 0, Z 0.1; Scale X "
                "0.2, Y 0.2, Z 0.04. Press F2 and name it Pip Cushion.",
                "Press Ctrl + A > Scale (apply it: the mesh itself is now 40 cm wide). Press Tab, A, then "
                "right-click > Subdivide. In its panel (bottom left), set Number of Cuts 8. Press Tab.",
                "Physics tab > Cloth, then its presets icon > Cotton. Open Physical Properties > Pressure, tick it "
                "and set Pressure 6. Open Field Weights and set Gravity 0.",
                "In Cache, set End to 30. Press Shift + Left Arrow, then Space: the box swells. After frame 30 it "
                "keeps its shape; press Space to stop.",
                "Modifier tab: hover over Cloth and press Ctrl + A. The puffed shape is kept as an ordinary mesh.",
                "Right-click > Shade Smooth, then Ctrl + 1. Material tab > New, and a coral pink Base Color."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar"), ("F2", "rename"), ("Ctrl + A", "apply menu; over a "
               "modifier, apply it"), ("Tab", "Edit Mode on and off"), ("A", "select all"),
               ("Right-click", "context menu"), ("Shift + Left Arrow", "back to frame 1"), ("Space", "play / stop"),
               ("Ctrl + 1", "add Subdivision Surface, level 1")],
         note="Pressure pushes every face outwards, like air in a balloon. With Gravity left at 1, the box would "
              "fall while it filled: there is no floor here for it to land on.",
         slow=True,
         do=page(PUFF)),
    dict(title="What next",
         goal="Pip has a dress that swings and a cushion to sit on. A few things to try with the same tools.",
         steps=["A cape: copy the back of Pip's chest, extrude its bottom edge down, and pin only the top row round "
                "the neck.",
                "Silk or Denim: Delete Bake, pick another preset, Bake again. Silk floats and folds finely; Denim "
                "swings heavily.",
                "A longer twirl: key Rotation Z 720 at frame 68, set the Cache End to 100, and bake again.",
                "Wind: Shift + A > Force Field > Wind, turned to blow at Pip, then bake again."],
         keys=[("Tab", "Edit Mode on and off"), ("B", "box select"), ("Shift + D", "duplicate"),
               ("P", "separate"), ("Alt + S", "shrink / fatten"), ("E", "extrude"),
               ("I", "(over a field) insert a keyframe"), ("Ctrl + A", "(over a modifier) apply it"),
               ("Space", "play / stop"), ("Shift + A", "add menu")],
         note="A new simulation never looks right first time. Bake, look, change one setting, bake again.",
         slow=True,
         do=page(END_PAGE)),
]
