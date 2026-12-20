"""The character the studio tutorials light and render, and what they share: where things go round her and the
portrait camera.

The character is a Layfigure figure: the one clicked last (see find), else the one the studio's camera and lights
were made for, else any in the scene, else Kat, loaded for you (Genesis 9 with Kat's shape and skin, eyes, mouth and
lashes, the base shirt and shorts and the Pixie Cut, all from Genesis 9 Starter Essentials). Nothing of the figure is
changed here; only the skin page of the Iray tutorial changes its skin.

Everything is placed in the figure's own frame (`frame()`), so it works wherever she stands and whichever way she
faces: x to the camera's right (her left), y away from the camera (behind her), z up, from the floor under her.
"""
import math

import bpy
from mathutils import Matrix, Vector

from .. import core
from ..modelling import kit

runtime = core.lazy("runtime")

COLL = "Studio"
CAMERA = "Studio Camera"
MADE_FOR = "studio_figure"      # (on the camera and the pieces round her: the name of the character they were made for)
MADE_FOR_ID = "studio_figure_id"    # (and her id: see made_for)
UID = "layfigure_uid"              # (Layfigure's id of a figure, a custom property on her rig)
LENS = 85                       # mm: a portrait lens (no wide-angle stretching of the face)
DISTANCE = 1.7                  # m from her face: head and shoulders fill the 4:5 picture
WIDTH, HEIGHT = 1080, 1350      # a 4:5 portrait picture

GLOWING = ("Studio Ghost Light", "Shot Lamp")       # (meshes that light her: the Iray tutorial's, the shots tutorial's)
SWATCHES = ("Swatch Leather", "Swatch Metal", "Swatch Coat", "Swatch Lace")    # (the textures tutorial's, beside her)
VIEW = "studio_view"            # (on the scene: the shots tutorial has changed how its pictures are shown)

LIB = "/People/Genesis 9"
KAT = [f"{LIB}/Anatomy/Daz Originals/Base Anatomy/{p}.duf"
       for p in ("Genesis 9 Eyes", "Genesis 9 Mouth", "Genesis 9 Eyelashes")] + [
      f"{LIB}/Clothing/Daz Originals/Base Clothing/G9 Base Shirt.duf",
      f"{LIB}/Clothing/Daz Originals/Base Clothing/G9 Base Shorts.duf",
      f"{LIB}/Hair/Daz Originals/Base Hair/G9 Base dForce Pixie Hair.duf"]
KAT_SKIN = f"{LIB}/Characters/Daz Originals/Kat G9/Materials/Kat G9 All MAT.duf"
EYES = (("l_eye", "r_eye"), ("lEye", "rEye"))      # Genesis 9's eye bones, then Genesis 8's


def collection():
    return kit.collection(COLL)


def piece(a, name, build, again=False, kind=None):
    """A piece placed round her (the backdrop, a light): build() makes it with kit.put. Built again when the page
    changes it (`again`), or when it is one of ours not made round her: made for another character (you selected
    another one, see made_for), or a light whose Track To points at someone else or at nothing (the character it
    pointed at was deleted); else the one there is, yours or ours (kit.need, `kind` as there). It ends shown and in
    the render, whatever switched it off: H (the Outliner's eye), its own screen icon (Disable in Viewports), its
    camera icon (Disable in Renders), the camera icon of a collection it is in or of one of its parents, or the
    lighting tutorial's dark page, which switches the Iray tutorial's ghost light off. The status line names it, and
    the collections, when they were off."""
    o = bpy.data.objects.get(name)
    round_her = made_for(o, a) and all(c.target is a for c in o.constraints if c.type == "TRACK_TO")
    o = build() if again or (kit.mine(o) and not round_her) else kit.need(name, build, kind)
    if kit.mine(o):
        _mark(o, a)
    hidden = o.name in bpy.context.view_layer.objects and o.hide_get()
    if hidden or o.hide_viewport or o.hide_render:
        where = "its eye and camera icons"
        if o.hide_viewport:
            where += ", and its screen icon, which the funnel's Restriction Toggles show"
        kit.say(f"{o.name} was switched off: this page needs it, so it is switched on again (Outliner: {where}).")
    o.hide_viewport = o.hide_render = False
    kit.hide(o, False)
    ways = list(_ways(o))
    if ways and all(any(c.hide_render for c in way) for way in ways):
        for c in ways[0]:
            if c.hide_render:
                c.hide_render = False
                kit.say(f"The collection '{c.name}' was disabled in renders: this page needs {o.name}, so it is "
                        "switched on again (Outliner: its camera icon).")
    return o


def _ways(o, lc=None, above=()):
    """Each way down the view layer to object `o` whose collections are all ticked (the Outliner's checkboxes): the
    collections on it, the scene's own left out."""
    lc = lc or bpy.context.view_layer.layer_collection
    if lc.collection in o.users_collection:
        yield above
    for child in lc.children:
        if not child.exclude:
            yield from _ways(o, child, above + (child.collection,))


def in_renders(o):
    """Is `o` in F12 renders: its own camera icon (Disable in Renders) on, and every collection's on some way down to
    it (see _ways)?"""
    return not o.hide_render and any(not any(c.hide_render for c in way) for way in _ways(o))


def _id(a):
    """The character's id: Layfigure's (layfigure_uid, which it gives each figure once the step that loaded her is
    done, and a copy one of its own); else, while she has none (loaded by this same Do It for Me, or in Blender run
    without a window), the one Blender gives her for this session (session_uid: never given to another, but new each
    time the file is opened)."""
    return str(a.get(UID) or f"session {a.session_uid}")


def made_for(o, a):
    """Was `o` (the camera, a piece round her) made for the character `a`, not for another that has her name now? (Kat
    deleted and Genesis 9 loaded: Blender names the new rig Genesis 9 Rig again.) Her name and her id (see _id) both
    match; the id she had before Layfigure gave her one still does, in this session. A piece marked with a name
    alone (by an older version) counts as another character's."""
    if o is None or o.get(MADE_FOR) != a.name:
        return False
    return o.get(MADE_FOR_ID) in (_id(a), f"session {a.session_uid}")


def _mark(o, a):
    """Mark `o` as made for the character `a` (see made_for)."""
    o[MADE_FOR], o[MADE_FOR_ID] = a.name, _id(a)


# -- the character ----------------------------------------------------------------------------------------------------
def is_figure(o):
    return o is not None and o.type == "ARMATURE" and getattr(getattr(o, "layfigure", None), "is_figure", False)


def _figure_of(o):
    while o is not None and not is_figure(o):
        o = o.parent
    return o


def find():
    """The character in the scene: the one the active object is part of (the one clicked last), even after you
    deselect her; when the active object is not part of a character (a page ends with the backdrop, a light or the
    camera selected), the one the studio's camera and lights were made for; else any that is shown, else any. None
    when there is none."""
    vl = bpy.context.view_layer
    vl.update()                                 # (right after objects are removed it can list a stale entry)
    a = _figure_of(vl.objects.active)
    if a is not None and a.name in vl.objects:
        return a
    a = _studio_figure()
    if a is not None:
        return a
    figures = [o for o in vl.objects if is_figure(o)]
    return next((o for o in figures if o.visible_get()), None) or next(iter(figures), None)


def _studio_figure():
    """The character the studio's pieces were made for: the Studio Camera's (when it is ours), else the one a light of
    ours in the Studio collection points at. None when that character is not in the view layer (another one with her
    name is not her: see made_for)."""
    vl = bpy.context.view_layer
    cam = bpy.data.objects.get(CAMERA)
    if kit.mine(cam):
        a = vl.objects.get(cam.get(MADE_FOR) or "")
        if is_figure(a) and made_for(cam, a):
            return a
    coll = kit.ours(bpy.data.collections, COLL) or bpy.data.collections.get(COLL)
    for o in coll.objects if coll is not None else ():
        for c in o.constraints if kit.mine(o) else ():
            if c.type == "TRACK_TO" and is_figure(c.target) and c.target.name in vl.objects:
                return c.target
    return None


def _load(path, onto):
    kit.object_mode()
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    if onto is not None:
        onto.select_set(True)
        vl.objects.active = onto
    if bpy.ops.layfigure.load(path=path) != {"FINISHED"}:
        raise RuntimeError(f"could not load {path}: is Genesis 9 Starter Essentials in the content library?")


def load_kat():
    """Kat, dressed, with her skin: what Do It for Me loads when the scene has no character."""
    core.base()                                 # (says plainly when Layfigure is not enabled)
    kit.tidy_default_cube()                     # (Blender's startup cube, untouched, would stand inside her)
    ui = bpy.context.window_manager.layfigure
    if not ui.content:
        bpy.ops.layfigure.scan()
    was = ui.auto_skin
    ui.auto_skin = False
    try:
        _load(f"{LIB}/Genesis 9.duf", None)
    finally:
        ui.auto_skin = was
    a = _figure_of(bpy.context.view_layer.objects.active)
    dial = next((m for m in a.layfigure.morphs if m.label == "Kat"), None) or \
        next((m for m in a.layfigure.morphs if m.name == "Kat_figure_ctrl_Character"), None)
    if dial is None:
        raise RuntimeError("no 'Kat' slider: Genesis 9 Starter Essentials is not in the content library")
    runtime.set_values(a, {dial.name: 1.0})
    for path in KAT:
        _load(path, a)
    _load(KAT_SKIN, body(a))                    # (a plain material preset paints the mesh that is active)
    for o in [a] + list(a.children_recursive):
        kit.tag(o)
    kit.say("Kat is loaded (Genesis 9 with Kat's shape and skin, dressed).")
    return a


def figure():
    """The character's armature: the one in the scene (see find), or Kat loaded."""
    return find() or load_kat()


def body(a):
    """The figure's skin: the biggest of its meshes that came with the figure itself (not a garment)."""
    figs = [c for c in a.children if c.type == "MESH" and c.layfigure_mesh.figure_path == a.layfigure.figure_path]
    figs = figs or [c for c in a.children if c.type == "MESH"]
    return max(figs, key=lambda c: len(c.data.vertices))


# -- her frame: where things go round her ------------------------------------------------------------------------
def frame(a):
    """World matrix of her frame: from the floor under her, turned the way she faces (she faces -y)."""
    yaw = a.matrix_world.to_euler().z
    at = a.matrix_world.translation
    return Matrix.Translation((at.x, at.y, at.z)) @ Matrix.Rotation(yaw, 4, "Z")


def eyes(a):
    """(left, right) eye bone names, or None."""
    return next((pair for pair in EYES if all(n in a.pose.bones for n in pair)), None)


def face(a):
    """Her face, in her frame: between the eyes and 3 cm behind them (else just in front of the head bone's tail)."""
    inv = frame(a).inverted()
    pair = eyes(a)
    if pair:
        mid = sum((a.matrix_world @ a.data.bones[n].head_local for n in pair), Vector()) / 2
        return inv @ mid + Vector((0, 0.03, 0))
    head = a.data.bones.get("head")
    if head is not None:
        return inv @ (a.matrix_world @ head.tail_local) + Vector((0, -0.05, 0))
    lo, hi = kit.bounds([body(a)])
    return inv @ Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z - 0.12))


def place(a, local):
    """A point of her frame in the world."""
    return frame(a) @ Vector(local)


def look_from(at, target):
    """The rotation (Euler) that points an object's -Z (a camera's view, a light's beam) from `at` to `target`."""
    return (Vector(target) - Vector(at)).to_track_quat("-Z", "Y").to_euler()


def around(a, azimuth, elevation, distance):
    """A point round her face, in the world: `azimuth` degrees round from the camera's side (positive towards the
    camera's left), `elevation` degrees up, `distance` metres away."""
    az, el = math.radians(azimuth), math.radians(elevation)
    f = face(a)
    return place(a, f + distance * Vector((-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el),
                                           math.sin(el))))


def point_at(o, a):
    """A Track To constraint: `o` (a light) always points its -Z at her head (DAZ's Point At): the head bone's tail,
    else her face."""
    c = o.constraints.get("Track To") or o.constraints.new("TRACK_TO")
    c.track_axis, c.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
    c.target = a
    if "head" in a.pose.bones:
        c.subtarget, c.head_tail = "head", 1.0
    else:
        o.constraints.remove(c)
        o.rotation_euler = look_from(o.location, place(a, face(a)))
        return None
    return c


# -- the camera -----------------------------------------------------------------------------------------------------
def camera(a, dof=None, name=CAMERA, lens=LENS, distance=DISTANCE, up=-0.02, aim=-0.13, again=False):
    """The portrait camera: 85 mm, 1.7 m in front of her face, framing her head and shoulders (4:5). Built again when
    it is missing, not ours, or was made for another figure (see made_for); then made the scene camera, the picture
    1080 x 1350. dof: True or False switches depth of field on (focused on her eye) or off; None leaves it as it is.
    The shots tutorial has one of its own (name), framed as each page says (lens, distance from her face, how far above
    her face it is and it looks, in metres; again: built again). What the shots tutorial changed in how the picture is
    shown is put back (see plain_view); its pages set it after this."""
    o = bpy.data.objects.get(name)
    if again or not (kit.mine(o) and o.type == "CAMERA" and made_for(o, a)):
        def build():
            cam = bpy.data.cameras.new(name)
            cam.lens, cam.sensor_fit = lens, "AUTO"
            cam.clip_start, cam.clip_end = 0.05, 100.0
            f = face(a)
            at = place(a, f + Vector((0, -distance, up)))
            return kit.new_object(name, cam, collection(), location=at,
                                  rotation=look_from(at, place(a, f + Vector((0, 0, aim)))))
        o = kit.put(name, build)
    _mark(o, a)                                 # (with her Layfigure id, once she has one)
    if dof is not None:
        focus(o, a, dof)
    scene = bpy.context.scene
    scene.camera = o
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = WIDTH, HEIGHT, 100
    plain_view()
    return o


def plain_view():
    """Color Management as the other tutorials expect it, once the shots tutorial has left its own (a darkened
    Exposure, False Color): AgX, no Look, Exposure 0. Yours is left alone."""
    scene = bpy.context.scene
    if scene.get(VIEW):
        v = scene.view_settings
        v.view_transform, v.look, v.exposure = "AgX", "None", 0.0
        del scene[VIEW]


def focus(cam, a, on, fstop=2.8):
    """Depth of field on (focused on her left eye, f/2.8) or off."""
    d = cam.data.dof
    d.use_dof = on
    pair = eyes(a)
    d.focus_object = a if on else None
    d.focus_subtarget = pair[0] if (on and pair) else ""
    d.aperture_fstop = fstop
    d.focus_distance = DISTANCE


def look_through(on=True):
    """Look through the scene camera (Numpad 0), its frame filling the view (Home)."""
    for win, area, region in kit.views():
        area.spaces.active.region_3d.view_perspective = "CAMERA" if on else "PERSP"
        if on:
            with bpy.context.temp_override(window=win, area=area, region=region):
                bpy.ops.view3d.view_center_camera()


def cycles(preview_samples=32):
    """Cycles, with a light preview (the Rendered view is quick enough to work in)."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    cy = scene.cycles
    cy.preview_samples = preview_samples
    cy.use_preview_denoising = True


def other_light(o, own):
    """Is `o` a light that is not one of `own` (a tutorial's names): yours, another tutorial's (the study room's Room
    Sun), or a mesh of another tutorial's that glows (GLOWING)? (One of yours with one of the tutorial's names, made by
    hand on its page, is the one its later pages use.)"""
    return o.name not in own and (o.type == "LIGHT" or o.name in GLOWING)


def _switch_off(objs):
    for o in objs:
        kit.hide(o)
        o.hide_render = True


def _seen():
    vl = bpy.context.view_layer
    vl.update()                                 # (right after objects are removed it can list a stale entry)
    return [o for o in vl.objects if o is not None and (o.visible_get() or not o.hide_render)]


def hide_others(own):
    """Every light in the view layer that is not one of `own` is hidden and left out of the render (Outliner: the eye
    and the camera icon), and what another studio tutorial put beside her too (put_away). A page does it last, once its
    pieces are in place: a collection switched on for them (the Studio collection, ticked again or its camera icon
    switched on again) can hold another light, the ghost light too."""
    others = [o for o in _seen() if other_light(o, own)]
    _switch_off(others)
    if others:
        kit.say("Other lights are switched off (Outliner: click their eye and camera icons to switch them on again): "
                + ", ".join(o.name for o in others) + ".")
    put_away(own)


def put_away(own=()):
    """The other studio tutorials' pieces that stand in the picture beside her (the textures tutorial's swatches, the
    shots tutorial's lamp) are hidden and left out of the render: not those of `own`, nor ones you made."""
    props = [o for o in _seen() if o.name in (*SWATCHES, "Shot Lamp") and o.name not in own and kit.mine(o)]
    _switch_off(props)
    if props:
        kit.say("Put away, as they are not part of this picture (Outliner: their eye and camera icons): "
                + ", ".join(o.name for o in props) + ".")


def rendered_view():
    if not bpy.app.background:
        kit.shading("RENDERED")


def own_world(name):
    """Our world `name`, made the scene's world; yours is kept (fake user) and the page says so."""
    scene = bpy.context.scene
    old = scene.world
    w = kit.ours(bpy.data.worlds, name) or kit.new_data(bpy.data.worlds, name)
    if old is not None and old != w and not kit.mine(old) and not _untouched_world(old):
        old.use_fake_user = True
        kit.say(f"Your world '{old.name}' is kept (World tab, browse list), but no longer used.")
    scene.world = w
    w.use_nodes = True
    w.node_tree.nodes.clear()
    return w


def _untouched_world(w):
    nt = w.node_tree
    if w.name != "World" or nt is None or len(nt.nodes) != 2:
        return False
    bg = nt.nodes.get("Background")
    return bg is not None and abs(bg.inputs["Strength"].default_value - 1) < 1e-6 and \
        all(abs(c - 0.0509) < 1e-3 for c in bg.inputs["Color"].default_value[:3])
