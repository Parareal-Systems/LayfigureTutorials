"""What every modelling tutorial shares: the tutorial's own objects, materials, views and reference images.

Do It for Me on a modelling page means "jump to the end of this page": the page's function builds the
tutorial's own version of everything that exists at that point. Pieces a page changes are built again
(put); pieces from earlier pages that it only needs are built when they are missing (need). So any page
works on its own, in any order, and twice in a row gives the same result.

Everything made here (objects, materials, images, worlds, actions, collections) carries a "tut_made" tag
holding its name: a copy you make of one, under another name, is yours (see mine). An object of the same name
that you made yourself is never deleted: it is renamed "<name> (yours)", hidden, and the page's status line
says so. The one exception is Blender's startup cube, light and camera while they are exactly as a new file
has them (see startup). What of yours is on a piece of ours that a page rebuilds or repaints (an animation, a
material, a reference image, a Geometry Nodes group...) is kept, with a fake user (see keep_animation,
keep_unused); an animation open in NLA tweak mode is taken out of it first (see take_off_animation). When a
material, image, world or action of yours already has the name, ours is "<name>.001" and is still found (see
ours). Collections are shared by name: the page's pieces go into yours of the same name, as they would if you had
followed the page by hand.

What a page works on has to be in the view layer, shown and selectable: a collection it puts pieces into, or an
object it needs is in, that is switched off in the Outliner (its checkbox, eye, Disable in Viewports or Disable
Selection) is switched on again, and the status line says so (see switch_on). An object a page takes out of its
mode is switched on first when Blender no longer evaluates it or it is disabled in viewports itself, and the status
line names the mode (see evaluated).

Nothing here needs Layfigure or a content library: it is plain Blender.
"""
import contextlib
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

TAG = "tut_made"
UTILITIES = "Utilities"        # boolean cutters and other helpers, hidden from renders
REFERENCES = "References"      # reference images


# -- data of ours ---------------------------------------------------------------------------------------------
def _numbered(name, base):
    """Is `name` `base` with the number Blender adds when a name is taken ("Wood.001")?"""
    return name.startswith(base + ".") and name[len(base) + 1:].isdigit()


def ours(store, name):
    """Our datablock made under `name` in `store` (bpy.data.materials, .images, .worlds, .actions, .collections):
    called `name`, or "name.001" and so on when one of yours had the name first. None when there is none. A copy
    you made of ours is yours (see mine), so it is never the one found."""
    d = store.get(name)
    if mine(d):
        return d
    return next((d for d in store if _numbered(d.name, name) and mine(d)), None)


def new_data(store, name, *args, **kwargs):
    """A new datablock of ours in `store`, made under `name`: Blender calls it "name.001" when one of yours has the
    name, and it is tagged with the name it got (see mine)."""
    return tag(store.new(name, *args, **kwargs))


# -- objects --------------------------------------------------------------------------------------------------
def collection(name, parent=None, create=True, keep_switches=False):
    """The collection `name` (ours, else yours of that name), linked into the scene (under `parent` when it is
    new) and switched on in the view layer, as the page's pieces go into it (see switch_on). keep_switches leaves
    its Outliner switches as they are (for one a page switches off on purpose, as kitchen_setup does Trash).
    create=False only looks it up, changing nothing: the collection as it is, in the scene or not, or None."""
    c = ours(bpy.data.collections, name) or bpy.data.collections.get(name)
    if not create:
        return c
    scene = bpy.context.scene
    c = c or new_data(bpy.data.collections, name)
    if c not in scene.collection.children_recursive:
        (collection(parent) if isinstance(parent, str) else (parent or scene.collection)).children.link(c)
    return c if keep_switches else switch_on(c)


def layer(c):
    """The active view layer's entry for collection `c` (it holds the Outliner's checkbox and eye), or None when
    `c` is not in the scene."""
    return next((path[-1] for path in _paths(c)), None)


def _paths(c, lc=None, above=()):
    """Each way down the active view layer to collection `c`: its entries from the scene's own collection to
    `c`'s (a collection linked in two places has two)."""
    lc = lc or bpy.context.view_layer.layer_collection
    here = above + (lc,)
    if lc.collection == c:
        yield here
    for child in lc.children:
        yield from _paths(c, child, here)


# what can be switched off on one entry of the view layer: (attribute, what it was, what it is made again, where it is
# in the Outliner)
SWITCHES = (("exclude", "excluded from the view layer", "switched on", "the checkbox beside it"),
            ("hide_viewport", "hidden", "switched on", "its eye"),
            ("disabled", "disabled in viewports", "switched on",
             "its screen icon, which the funnel's Restriction Toggles show"),
            ("hide_select", "unselectable", "made selectable",
             "its arrow icon, which the funnel's Restriction Toggles show"))


def _switch(lc, s):
    """(what holds switch `s` of entry `lc`, its attribute): Disable in Viewports and Disable Selection belong to the
    collection itself, the others to its entry in the view layer."""
    if s[0] == "disabled":
        return lc.collection, "hide_viewport"
    return (lc.collection if s[0] == "hide_select" else lc), s[0]


def _off(lc):
    """The switches that are off on entry `lc`."""
    return [s for s in SWITCHES if getattr(*_switch(lc, s))]


def _on(c):
    """Is what is in collection `c` in the view layer, shown and selectable, as far as collections go (by one of its
    ways down, the scene's own collection being always on)?"""
    return any(not any(_off(lc) for lc in path[1:]) for path in _paths(c))


def switch_on(c, why="this page works on what is in it"):
    """Switch collection `c` back on in the view layer when it is off, as a page's pieces have to be worked on,
    seen and selected: its checkbox (Exclude from View Layer) ticked, its eye open, Disable in Viewports and Disable
    Selection off, and its parents' too. The status line says what was switched, and why. A collection that is not
    in the scene is left as it is. Returns `c`."""
    switched = []
    while not _on(c):
        path = next(_paths(c), ())                  # (one switch at a time: the view layer is rebuilt after each)
        lc = next((x for x in path[1:] if _off(x)), None)
        s = _off(lc)[0] if lc is not None else None
        if s is None or (lc.collection, s) in switched:
            break
        coll = lc.collection
        setattr(*_switch(lc, s), False)
        if s[0] == "exclude":
            _object_mode_again(coll)
        switched.append((coll, s))
        say(f"The collection '{coll.name}' was {s[1]}: {why}, so it is {s[2]} again (Outliner: {s[3]}).")
    if switched:
        bpy.context.view_layer.update()
    return c


def _object_mode_again(coll):
    """Objects of `coll` that were in Edit, Sculpt or Pose Mode (or a paint mode) when it was excluded keep that mode,
    but are no longer active, so nothing takes them out of it: back to Object Mode, where a page starts."""
    vl = bpy.context.view_layer
    vl.update()
    stuck = [o for o in coll.all_objects if o.mode != "OBJECT" and o.name in vl.objects]
    if not stuck:
        return
    keep = vl.objects.active
    for o in stuck:
        evaluated(o, leave=True)                # (one disabled in viewports itself: see evaluated)
        vl.objects.active = o
        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except RuntimeError:                        # (one Blender will not take out of its mode stays as it is)
            pass
    vl.objects.active = keep if keep is not None and keep.name in vl.objects else None


def bring_in(o, why="this page works on what is in it"):
    """Make sure object `o` can be worked on, seen and selected as far as its collections go: when none of them is
    switched on in the view layer, the first one in the scene is (see switch_on; why: the reason the status line
    gives). Its own eye, screen icon and arrow stay as they are (a page hides some of its pieces on purpose). Returns
    `o`."""
    if o is None:
        return o
    scene = bpy.context.scene
    colls = [c for c in o.users_collection if c == scene.collection or c in scene.collection.children_recursive]
    if colls and not any(_on(c) for c in colls):
        switch_on(colls[0], why)
    return o


def evaluated(o, leave=False):
    """Make sure Blender evaluates object `o`, before a page works on it or (leave) takes it out of its mode: when none
    of its collections is switched on, the first one in the scene is (see bring_in), and its own Disable in Viewports
    is switched off; the status line says so, and why (leave: the mode it takes it out of). Blender stops evaluating
    an object whose collections are excluded or disabled in viewports, or that is disabled in viewports itself, and
    frees what it evaluated for it; one left so in Sculpt Mode with a Multires modifier still points at its freed
    levels, and taking it out of Sculpt Mode reads them: Blender can grow to many GB and crash. With leave, its own
    Disable in Viewports is switched off even while Blender still evaluates it (as it does one that another object
    needs: Pip, whose eyes are parented to it, in Weight Paint, say): Blender takes one disabled in viewports out of
    no mode but Edit Mode ("Cannot edit hidden object"). The status line calls it by the name you know it by (see
    _known). Returns `o`."""
    if o is None:
        return o
    done = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).is_evaluated
    if done and not (leave and o.hide_viewport):
        return o
    mode = bpy.types.Object.bl_rna.properties["mode"].enum_items[o.mode].name if leave else None
    name = _known(o)
    if not done:
        bring_in(o, f"this page takes '{name}' out of {mode}" if mode else "this page works on what is in it")
    if o.hide_viewport:
        o.hide_viewport = False
        say(f"'{name}' was disabled in viewports: this page {f'takes it out of {mode}' if mode else 'works on it'}, "
            "so it is switched on again (Outliner: its screen icon, which the funnel's Restriction Toggles show).")
    bpy.context.view_layer.update()
    return o


def utilities(keep_switches=False):
    """The collection for boolean cutters and other helpers, never rendered. One of yours named Utilities is
    used only if it is already off in renders; otherwise ours is made beside it (Utilities.001). Switched on in
    the view layer as collection() does (keep_switches: as it is)."""
    c = ours(bpy.data.collections, UTILITIES)
    if c is None:
        yours = bpy.data.collections.get(UTILITIES)
        c = yours if yours is not None and yours.hide_render else new_data(bpy.data.collections, UTILITIES)
    if c not in bpy.context.scene.collection.children_recursive:
        bpy.context.scene.collection.children.link(c)
    if mine(c):
        c.hide_render = True
    return c if keep_switches else switch_on(c)


def references():
    return collection(REFERENCES)


def mine(o):
    """Did a tutorial make `o` (an object, material, image, world, action, collection...)? It is ours while it
    keeps the name it was tagged with: a copy you make of one of ours (Shift + D, P > Selection, the duplicate
    button beside a material's or action's name, the Outliner's Copy and Paste) carries the tag along, but
    Blender gives the copy another name, so it is yours.

    The first release of the tutorials tagged its objects with True, not yet with their names. One so tagged is ours
    while its name has no number of the kind Blender gives a copy (".001"), so a copy of it is yours. A page that
    looks one up by its name (see named) tags it with that name, which makes it ours under it (the release's own
    numbered pieces too, such as the vase's flower copies), and a copy you make after that is yours under any name.
    One you renamed before a page did so cannot be told from ours: it counts as ours, as it did then."""
    if o is None:
        return False
    t = o.get(TAG)
    if isinstance(t, str):
        return t == o.name
    head, _dot, number = o.name.rpartition(".")
    return bool(t) and not (head and len(number) >= 3 and number.isdigit())


def tag(o):
    """Mark `o` as ours under the name it has now (see mine)."""
    o[TAG] = o.name
    return o


def named(name):
    """The object `name` (None when there is none), as a page looks its piece up by name. One the first release of the
    tutorials tagged with True (see mine) is ours under this name, which it is now tagged with."""
    o = bpy.data.objects.get(name)
    if o is not None and not isinstance(o.get(TAG), str) and o.get(TAG):
        tag(o)
    return o


def link(o, coll):
    """Put `o` in `coll` only (its own data stays as it is)."""
    coll = collection(coll) if isinstance(coll, str) else coll
    for c in list(o.users_collection):
        if c is not coll:
            c.objects.unlink(o)
    if o.name not in coll.objects:
        coll.objects.link(o)
    return o


def new_object(name, data, coll, location=(0, 0, 0), rotation=(0, 0, 0), parent=None):
    """A new object of ours (mesh, curve, font, light, camera, or None for an empty) in `coll`."""
    o = bpy.data.objects.new(name, data)
    link(o, coll)
    o.location = location
    o.rotation_euler = rotation
    if parent is not None:
        o.parent = parent
    return tag(o)


def mesh_object(name, bm, coll, location=(0, 0, 0), rotation=(0, 0, 0), parent=None, smooth=False):
    """An object from a bmesh (which is freed). smooth: False for flat shading, True for smooth, or an angle
    in degrees for smooth with the edges sharper than that kept sharp."""
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = new_object(name, me, coll, location, rotation, parent)
    shade(o, smooth)
    return o


def shade(o, smooth=True):
    """Flat (False), smooth (True), or smooth with edges over `smooth` degrees sharp (a number).

    By hand: Object > Shade Flat / Shade Smooth / Shade Auto Smooth (its Angle). Shade Auto Smooth does the
    angle part with a "Smooth by Angle" modifier at the bottom of the stack; here the sharp edges are marked
    on the mesh itself, which looks the same unless later modifiers make new edges (give a Bevel modifier
    Harden Normals for those)."""
    if o.type != "MESH":
        return
    if smooth is False:
        o.data.shade_flat()
        return
    o.data.shade_smooth()
    if smooth is not True:
        o.data.set_sharp_from_angle(angle=math.radians(smooth))


def remove_tree(o, name=None):
    """Remove `o`, the objects of ours parented under it, and their data once nothing uses it; what of yours was on them
    is kept (see _remove). name: what the status line calls `o` (its own name by default; replace() gives the one it
    had before it was moved out of the way)."""
    stack, gone = [o], []
    while stack:
        x = stack.pop()
        gone.append(x)
        stack += [c for c in x.children if mine(c)]
    for x in gone:
        for c in x.children:              # yours stay where they are
            if not mine(c):
                mw = c.matrix_world.copy()
                c.parent = None
                c.matrix_world = mw
    _remove(gone, {o: name} if name else None)


def _strips(strips):
    """Each NLA strip of `strips`, and those in a meta strip (the NLA editor's Strip > Make Meta), which can nest."""
    for s in strips:
        yield s
        yield from _strips(s.strips)


def _animations(holder):
    """The actions on `holder` (an object, its data or their shape keys): its own (and, in NLA tweak mode, the one
    put aside meanwhile) and its NLA strips', in meta strips too."""
    ad = getattr(holder, "animation_data", None)
    if ad is None:
        return []
    own = [ad.action, ad.action_tweak_storage] if ad.use_tweak_mode else [ad.action]
    return [a for a in [*own, *(s.action for t in ad.nla_tracks for s in _strips(t.strips))] if a is not None]


def _constrained(o):
    """(action, what it is on) of the Action constraints on object `o` ("Action constraint") and on its bones ("Action
    constraint on a bone")."""
    cons = [(c, "Action constraint") for c in o.constraints]
    if o.pose:
        cons += [(c, "Action constraint on a bone") for pb in o.pose.bones for c in pb.constraints]
    return [(c.action, kind) for c, kind in cons if c.type == "ACTION" and c.action is not None]


def _tweaked(holder):
    """Is the animation on `holder` (an object, its data, their shape keys...) in NLA tweak mode?"""
    ad = getattr(holder, "animation_data", None)
    return ad is not None and ad.use_tweak_mode


def _kind(holder):
    """What `holder` is, as the status line says it: "object", "shape keys", or its object's kind of data ("mesh")."""
    if isinstance(holder, bpy.types.Object):
        return "object"
    if isinstance(holder, bpy.types.Key):
        return "shape keys"
    t = holder.id_type
    return t.lower() if t in ("MESH", "CURVE", "ARMATURE", "LIGHT", "CAMERA", "LATTICE") else "data"


def _remove(objs, called=None):
    """Remove these objects, and their data once nothing uses it. An animation of yours on one of them, on its data or
    on its data's shape keys (in an NLA meta strip too), or in an Action constraint on it or on one of its bones, is
    kept (see keep_animation). So is any other datablock of yours that they or their data used and nothing uses now:
    a material in their slots, a reference empty's image, a Geometry Nodes group, particle settings, a camera's
    background image... (see keep_unused). An animation on what goes that is open in NLA tweak mode is taken out of it
    first, and the scene too, while it is all there (see _tweak_mode_off). called: {object: the name the status line
    gives it}."""
    called = called or {}
    # (images stay: a reference empty's image is reused by name, see Canvas.image)
    datas = [(x.data, called.get(x, x.name)) for x in objs
             if x.data is not None and not isinstance(x.data, bpy.types.Image)]
    gone = {x: called.get(x, x.name) for x in objs}      # what goes: the name of the object it is, or is on
    for d, n in datas:
        gone.setdefault(d, n)
    taken = _used(gone)                         # (looked up while it is all there)
    stays = {d for d, _n in datas if d.users > sum(x.data == d for x in objs)}     # (data another object uses too)
    tweaked = [h for d in gone if d not in stays for h in (d, getattr(d, "shape_keys", None)) if _tweaked(h)]
    for h in tweaked:                           # (out of NLA tweak mode, the scene too, while it is all there)
        h.animation_data.use_tweak_mode = False
    if tweaked:
        _tweak_mode_off()
    off = {}                                    # animation: (the object it comes off, what it was on), said once

    def came_off(a, owner, kind):               # (what of the object it was on: of the first object it is said off)
        first, on = off.setdefault(a, (owner, []))
        if first == owner:
            on.append(kind)
    for x in objs:
        n = called.get(x, x.name)
        for a in _animations(x):
            came_off(a, n, "object")
        for a, kind in _constrained(x):
            came_off(a, n, kind)
        bpy.data.objects.remove(x, do_unlink=True)
    unused = [(d, n) for d, n in datas if d.users == 0]
    for d, n in unused:
        for holder in (d, getattr(d, "shape_keys", None)):
            for a in _animations(holder):
                came_off(a, n, _kind(holder))
    if unused:
        bpy.data.batch_remove([d for d, _n in unused])
    for a, (n, on) in off.items():               # (once their data is gone too: what nothing uses now)
        keep_animation(a, n, on)
    for d, (n, where) in taken.items():
        keep_unused(d, n, where)


def _used(gone):
    """The datablocks of yours in use that what goes (`gone`: objects and their data, each with the name of the object
    it is or is on) uses: {datablock: (the object's name, where it comes back: None for keep_unused's own)}. Not what
    goes with it (each other, shape keys), actions (see keep_animation), Blender's own font (a text's), nor what is
    linked from a library file (see keep_unused)."""
    order = {x: i for i, x in enumerate(gone)}
    out = {}
    for d, users in (bpy.data.user_map(value_types={x.id_type for x in gone}) if gone else {}).items():
        on = [u for u in users if u in gone]
        if on and d not in gone and d.id_type not in ("KEY", "ACTION") and not mine(d) and d.users > 0 \
                and d.library is None and getattr(d, "filepath", None) != "<builtin>":
            u = min(on, key=order.get)
            out[d] = (gone[u], _where(d, u))
    return out


def _where(d, u):
    """Where datablock `d`, which `u` used (an object that goes, or its data), comes back when WHERE's for its type
    would not say (see keep_unused): a camera's background image or movie clip (a new entry of the Background Images
    panel), a modifier's texture (that modifier added again), an image that is not the one a reference empty shows, a
    node group that is not a Geometry Nodes modifier's. None otherwise."""
    if isinstance(u, bpy.types.Camera):
        clip = ", Movie Clip" if d.id_type == "MOVIECLIP" else ""
        return f"Properties editor > Object Data tab > Background Images: Add Image{clip}, then the {_noun(d)}'s " \
            "browse button"
    if d.id_type == "TEXTURE":
        m = next((m for m in getattr(u, "modifiers", ()) if m.type in TEXTURED
                  and d in (getattr(m, "texture", None), getattr(m, "mask_texture", None))), None)
        if m is None:
            return ELSEWHERE
        kind = bpy.types.Modifier.bl_rna.properties["type"].enum_items[m.type].name
        return f"Properties editor > Modifier tab: Add Modifier > {TEXTURED[m.type]} > {kind}, then its texture's " \
            "browse button"
    if (d.id_type == "IMAGE" and getattr(u, "data", None) != d) or \
            (d.id_type == "NODETREE" and not isinstance(u, bpy.types.Object)):
        return ELSEWHERE
    return None


def hide(o, state=True):
    """Hide (or show) `o` in the viewport, as H / Alt + H do. An object outside the view layer (in an excluded
    collection, or only in another scene) is not shown anyway: it is left as it is."""
    if o is not None and o.name in bpy.context.view_layer.objects:
        o.hide_set(state)


def park(o, name=None):
    """Keep your own object `o`: renamed '<name> (yours)' and hidden. name: the name it is kept under (its own by
    default; replace() gives the one it had before it was moved out of the way)."""
    base = name or o.name
    hide(o)
    o.hide_render = True
    o.name = f"{base} (yours)"
    say(f"Your own '{base}' is kept, hidden, as '{o.name}' (Outliner: click its eye to show it).")


def _and(words):
    """'a', 'a and b', 'a, b and c'."""
    return ", ".join(words[:-1]) + " and " + words[-1] if len(words) > 1 else "".join(words)


# where an animation that came off comes back (Blender 5.3), by what it was on (see keep_animation); off its data or
# shape keys: Properties editor > Object Data tab > Animation
PLACES = {"object": "Dope Sheet > Action Editor",
          "Action constraint": "Properties editor > Object Constraint tab: Add Object Constraint > Action, then its "
                               "Action field",
          "Action constraint on a bone": "Properties editor > Bone Constraint tab: Add Bone Constraint > Action, then "
                                         "its Action field"}


def keep_animation(action, owner, on=("object",)):
    """An animation that comes off the object called `owner`: off the object itself, its data or its shape keys, or out
    of an Action constraint on it or on one of its bones, as `on` lists them ("object", "mesh" or another kind of data,
    "shape keys", "Action constraint", "Action constraint on a bone"). One of yours that nothing uses now is kept, with
    a fake user so saving keeps it, and the status line says so and where it comes back, as Blender 5.3 has it
    (PLACES): Dope Sheet > Action Editor puts an action on the active object itself; the Object Data tab's Animation
    panel on its data, and on its shape keys while it has some (the Shape Keys row); a new Action constraint's Action
    field (Object Constraint tab, or Bone Constraint tab for a bone's) in a constraint. One of ours is not kept (its
    page makes it again), and one still in use (an NLA strip's, say) needs nothing. Nor does one linked from a library
    file: it stays in that file, and a fake user would not keep it in this one."""
    if mine(action) or action.users > 0 or action.library is not None:
        return
    action.use_fake_user = True
    on = list(dict.fromkeys(on))
    parts = [k for k in on if k != "object"]
    if not parts:
        off = owner
    elif "object" in on:
        off = _and([owner] + [f"its {k}" for k in parts])
    else:
        off = f"{owner}'s {_and(parts)}"
    places = list(dict.fromkeys(PLACES.get(k, "Properties editor > Object Data tab > Animation") for k in on))
    then = f", once {owner} has those shape keys again" if "shape keys" in on else ""
    say(f"The animation '{action.name}' is kept, off {off} ({' and '.join(places)} "
        f"{'brings' if len(places) == 1 else 'bring'} it back{then}).")


# where a datablock of yours that a page took off one of our objects comes back (Blender 5.3), by its type (see
# keep_unused): a material in a slot, an image a reference empty shows, a new Geometry Nodes modifier's group, a new
# particle system's settings... (the rebuilt piece has no modifier or particle system of yours: the step that adds
# one comes first)
WHERE = {"MATERIAL": "Properties editor > Material tab: the browse button left of the material's name",
         "IMAGE": "Properties editor > Object Data tab > Image: the browse button left of the image's name",
         "NODETREE": "Properties editor > Modifier tab: Add Modifier > Geometry Nodes, then its browse button",
         "PARTICLE": "Properties editor > Particle tab: + right of the list, then the browse button left of the "
                     "settings' name",
         "FONT": "Properties editor > Object Data tab > Font: the browse button left of the font's name"}
ELSEWHERE = "the field it was in"               # (any other)
NOUNS = {"NODETREE": "node group", "PARTICLE": "particle settings"}     # (else Blender's name for its type)
# the Add Modifier submenu (Blender 5.3) of each modifier that takes a texture: where a texture comes back (see _where)
TEXTURED = {"DISPLACE": "Deform", "WARP": "Deform", "WAVE": "Deform", "VERTEX_WEIGHT_EDIT": "Edit",
            "VERTEX_WEIGHT_MIX": "Edit", "VERTEX_WEIGHT_PROXIMITY": "Edit"}


def _noun(d):
    """What the status line calls datablock `d`: 'material', 'node group'..."""
    return NOUNS.get(d.id_type) or bpy.types.ID.bl_rna.properties["id_type"].enum_items[d.id_type].name.lower()


def keep_unused(d, owner, where=None):
    """A datablock of yours that a page has taken off the object called `owner` (a material, an image, a node group,
    particle settings...): once nothing uses it, it is kept, with a fake user so saving keeps it, and the status line
    says so and where it comes back (`where`, else WHERE's for its type: an image off a reference empty, a node group
    off a Geometry Nodes modifier). One of ours is left as it is (its page makes it again), and so is one still in
    use. So is one linked from a library file (File > Link; Blender's own Smooth by Angle group, which Shade Auto
    Smooth links, too): it stays in that file, and a fake user would not keep it in this one. A kept material keeps
    its images in use."""
    if d is None or mine(d) or d.users > 0 or d.library is not None:
        return
    d.use_fake_user = True
    noun = _noun(d)
    one = not noun.endswith("s")                # (particle settings are kept, and brought back)
    say(f"The {noun} '{d.name}' {'is' if one else 'are'} kept, off {owner} ({where or WHERE.get(d.id_type, ELSEWHERE)} "
        f"brings {'it' if one else 'them'} back).")


def take_off_animation(holder, owner=None, keep=True, only=None):
    """Take the animation off `holder` (an object, its data or their shape keys): its action is cleared, with its
    slot, and returned (None when it has none). First out of NLA tweak mode (the NLA editor's Tab), where an action
    cannot be changed, and the scene too once nothing is left in it (see _tweak_mode_off): the action is the one
    assigned before it (tweak mode only lends a strip's, which stays in its strip). One of yours is kept (see
    keep_animation), unless keep is False (it moves somewhere else); owner: what the status line calls the object (the
    holder's name by default). only: the name one of our actions was made under (see ours): any other action is left
    on, and tweak mode as it is."""
    ad = getattr(holder, "animation_data", None)
    if ad is None:
        return None
    action = ad.action_tweak_storage if ad.use_tweak_mode else ad.action
    if only is not None and (action is None or action != ours(bpy.data.actions, only)):
        return None
    tweaked = ad.use_tweak_mode
    if tweaked:
        ad.use_tweak_mode = False
    if action is not None:
        ad.action = None                        # (its slot goes with it)
        if keep:
            keep_animation(action, owner or holder.name, (_kind(holder),))
    if tweaked:
        _tweak_mode_off()
    return action


def _holders(scene=None):
    """Everything in the file that can hold an animation: every datablock, and the node tree of a material, world,
    light, texture or line style (part of it, so in none of bpy.data's lists). With `scene`, not the other scenes nor
    the objects that are not in `scene`: Tab in its NLA editor leaves those as they are."""
    for store in (getattr(bpy.data, a) for a in dir(bpy.data)):
        if isinstance(store, bpy.types.bpy_prop_collection):
            for d in store:
                if scene is not None and (isinstance(d, bpy.types.Scene) and d != scene
                                          or isinstance(d, bpy.types.Object) and scene not in d.users_scene):
                    continue
                yield d
                tree = getattr(d, "node_tree", None)
                if tree is not None and tree.is_embedded_data:
                    yield tree


def _tweak_mode_off():
    """The scene out of NLA tweak mode once no animation is left in it: taking one out of it (AnimData.use_tweak_mode)
    leaves the scene flagged as in it (scene.is_nla_tweakmode, which only the NLA editor's Tab clears), and the NLA
    editor refuses to add or change strips until then. So, when nothing in the file is in tweak mode any more (an
    animation of yours on a material's node tree, say, is left as it is, and the scene with it; another scene's are
    not looked at, as Tab here does not reach them), Tab is pressed for you (nla.tweakmode_exit) in an NLA editor of a
    window that shows the scene: one that is open, else another area (the Timeline first, a 3D Viewport last) switched
    to one for the moment (see _nla_editor). An Image Editor in Paint or Mask mode is never switched: Blender would
    bring it back in View mode. Tab only works where the editor shows an animation, so for the moment its filters show
    them all, and the scene has an empty one of its own when it has none. Only with no such window (the tutorial's own
    does not count) does the status line say how to leave it by hand: with an Empty keyed for the moment, which Tab can
    then show."""
    scene = bpy.context.scene
    if not scene.is_nla_tweakmode or any(_tweaked(h) for h in _holders(scene)):
        return
    wm = bpy.context.window_manager
    spots = [(w, a) for w in (wm.windows if wm else ()) if w.scene == scene and not w.screen.is_temporary
             and not w.screen.get("layfigure_tutorial") for a in w.screen.areas
             if not (a.type == "IMAGE_EDITOR" and a.spaces.active.mode in {"PAINT", "MASK"})]
    for win, area in sorted(spots, key=lambda wa: (wa[1].type != "NLA_EDITOR", wa[1].type != "DOPESHEET_EDITOR",
                                                   wa[1].type == "VIEW_3D")):
        try:
            with _nla_editor(win, area) as region:
                lent = scene.animation_data is None
                if lent:
                    scene.animation_data_create()
                try:
                    with bpy.context.temp_override(window=win, area=area, region=region):
                        bpy.ops.nla.tweakmode_exit()
                finally:
                    if lent:
                        scene.animation_data_clear()
        except (RuntimeError, TypeError):       # (no NLA editor to be had there, or nothing shown in it to leave)
            pass
        if not scene.is_nla_tweakmode:
            return
    say("The NLA editor is still in tweak mode, though nothing is in it. To leave it, add an Empty in the 3D Viewport "
        "(Shift + A > Empty > Plain Axes) and press I. Press Tab in an NLA editor, then Delete in the 3D Viewport.")


@contextlib.contextmanager
def _nla_editor(win, area):
    """Area `area` of window `win` as an NLA editor that shows every animation, for the moment: switched to one when it
    is another editor (Editor Type: Nonlinear Animation), its filters as a new NLA editor has them, with Show Hidden on
    (Only Show Selected off, every type shown, no collection or name filter...). Yields its main region. Afterwards
    the area is the editor it was, with the filters it had, also when what ran meanwhile failed."""
    was = area.ui_type
    try:
        if area.type != "NLA_EDITOR":
            area.ui_type = "NLA_EDITOR"
        ds = area.spaces.active.dopesheet
        props = [p for p in ds.bl_rna.properties if not p.is_readonly and p.type in ("BOOLEAN", "STRING", "POINTER")
                 and not getattr(p, "array_length", 0)]
        had = [(p.identifier, getattr(ds, p.identifier)) for p in props]
        try:
            for p in props:
                setattr(ds, p.identifier, True if p.identifier == "show_hidden" else getattr(p, "default", None))
            yield next((r for r in area.regions if r.type == "WINDOW"), None)
        finally:
            for k, v in had:
                setattr(ds, k, v)
    finally:
        if area.ui_type != was:
            area.ui_type = was


def put(name, build):
    """Build our version of the object `name` again: build() makes and returns it (with its helpers parented
    to it). An earlier one of ours is removed first (what of yours was on it is kept, see _remove); one of yours is
    parked (see park)."""
    object_mode()
    tidy_default_cube()
    old = named(name)
    if old is not None:
        remove_tree(old) if mine(old) else park(old)
    o = build()
    o.name = name
    return tag(o)


HELD = "tut_bone_inverse"       # (a child's bone offset, kept while its bone is missing from a rebuilt rig)


def _object_refs(owner, old):
    """(holder, attribute) of every Object pointer on `owner`'s modifiers and constraints that points at `old`:
    Armature, Shrinkwrap and Surface Deform targets, Child Of and IK targets and poles, Armature constraint targets."""
    holders = list(owner.modifiers) + list(owner.constraints)
    if owner.pose:
        holders += [c for pb in owner.pose.bones for c in pb.constraints]
    holders += [t for h in list(holders) for t in getattr(h, "targets", ()) if hasattr(t, "target")]
    out = []
    for h in holders:
        for prop in h.bl_rna.properties:
            if prop.type == "POINTER" and getattr(prop, "fixed_type", None) is not None \
                    and prop.fixed_type.identifier == "Object" and not prop.is_readonly \
                    and getattr(h, prop.identifier, None) is old:
                out.append((h, prop.identifier))
    return out


ASIDE = {}                      # (session_uid: the name of an object _build_aside has renamed out of the way meanwhile)


def _build_aside(old, build, with_data):
    """build(), with `old` (if any) renamed out of the way while it runs, so the new one is made under its name;
    with_data: its data too, when nothing else uses it. What is linked from a library cannot be renamed: it keeps
    its name. When build() fails, every object it made is removed (with its data), and `old` gets back the names
    it gave up, so it is still what it was (see mine). Meanwhile the status line still calls `old` by its name (see
    _known)."""
    if old is None:
        return build()
    before = {x.session_uid for x in bpy.data.objects}
    aside = []                                  # (what was renamed, its name)
    try:
        for d in (old, old.data if with_data and old.data is not None and old.data.users == 1 else None):
            if d is not None and d.library is None:
                n = d.name
                d.name = n + " (replaced)"
                aside.append((d, n))
                if d == old:
                    ASIDE[old.session_uid] = n
        return build()
    except BaseException:
        _remove([x for x in bpy.data.objects if x.session_uid not in before])
        for d, n in aside:
            d.name = n
        raise
    finally:
        ASIDE.pop(old.session_uid, None)


def _known(o):
    """The name the status line calls object `o`: the one you know it by, also while replace() has it renamed out of
    the way (see _build_aside)."""
    return ASIDE.get(o.session_uid, o.name)


def replace(name, build):
    """put(), keeping what hangs on our old object: its children (ours and yours) are parented to the new one as
    they were (same parent type, bone and offsets: they stay where they were relative to it), modifiers and
    constraints that pointed at it point at the new one, and its action stays assigned. For a piece other pieces
    are attached to: a character's body or rig. One of yours of that name is parked, as put does, with what hangs
    on it, except our own pieces: they move to the new one.

    A child on a bone the new rig does not have (yet) keeps that bone as its parent bone and stays where it is;
    its offset from the bone is kept on it and put back when a later rig has the bone again.

    The old one is taken apart only once build() has worked. While it runs, the old one is only renamed out of the
    way, so a build that fails leaves the scene as it was: what it made is removed, the old one gets its name
    back, and the error goes on to the page. What can still fail after that (taking its action off it) is done
    before anything is taken off it. In NLA tweak mode, the action that moves is the one assigned before tweak mode
    (see take_off_animation): the tweaked one belongs to a strip, and the old one's strips go with it."""
    object_mode()
    tidy_default_cube()
    old = named(name)
    kept, refs, ours_old = [], [], False
    if old is not None:
        ours_old = mine(old)                     # (before it is renamed: mine() goes by the name)
        bpy.context.view_layer.update()
        kept = [(c, c.parent_type, c.parent_bone, c.matrix_parent_inverse.copy(), c.matrix_basis.copy(),
                 c.matrix_world.copy()) for c in old.children if ours_old or mine(c)]
        for o in bpy.data.objects:
            if o is not old and (ours_old or mine(o)):     # (the old one's own constraints go with it)
                refs += _object_refs(o, old)
    o = _build_aside(old, build, ours_old)
    action = slot = None
    if ours_old and (o.animation_data is None or o.animation_data.action is None):
        # (it moves to the new one, below; when the new one has its own, the old one's goes with it, see _remove)
        action = take_off_animation(old, keep=False)
        slot = old.animation_data.last_slot_identifier if action is not None else None
    if old is not None:
        for c, *_rest in kept:
            c.parent = None
        remove_tree(old, name) if ours_old else park(old, name)
    o.name = name
    tag(o)
    bpy.context.view_layer.update()
    for c, ptype, bone, inverse, basis, world in kept:
        c.parent = o
        c.parent_type = ptype
        if ptype == "BONE":
            c.parent_bone = bone
            if o.type == "ARMATURE" and bone in o.data.bones:
                held = c.get(HELD)
                if held is not None:             # (the bone is back: its own offset again)
                    inverse = Matrix([held[i:i + 4] for i in range(0, 16, 4)])
                    del c[HELD]
            else:                                # (no such bone: stays where it is, on the rig itself, meanwhile)
                if c.get(HELD) is None:
                    c[HELD] = [x for row in inverse for x in row]
                inverse = o.matrix_world.inverted() @ world @ basis.inverted()
        c.matrix_parent_inverse = inverse
        c.matrix_basis = basis
    for owner, attr in refs:
        setattr(owner, attr, o)
    if action is not None:
        ad = o.animation_data_create()
        ad.action = action
        suitable = list(ad.action_suitable_slots)
        if ad.action_slot is None and suitable:
            ad.action_slot = next((s for s in suitable if s.identifier == slot), suitable[0])
    return o


def need(name, build, kind=None):
    """The object `name` as it is (yours or ours), or ours built when there is none. kind: the object type the
    page works on ('MESH', ...); one of yours of another type (an empty, say) is parked and ours built. The page
    works on it, so its collection is switched on when it is off (see bring_in)."""
    o = named(name)
    if o is not None and (kind is None or o.type == kind or mine(o)):
        return bring_in(o)
    return put(name, build)


# Blender's startup objects as a new General file has them: name: (type, location, rotation)
STARTUP = {
    "Cube": ("MESH", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
    "Light": ("LIGHT", (4.076245, 1.005454, 5.903862), (0.650328, 0.055217, 1.866391)),
    "Camera": ("CAMERA", (7.358891, -6.925791, 4.958309), (1.109319, 0.0, 0.814928)),
}


def startup(o):
    """Is `o` Blender's startup cube, light or camera exactly as a new file has it (so nothing of yours is in it)?"""
    want = STARTUP.get(o.name) if o is not None else None
    if want is None or mine(o) or o.type != want[0]:
        return False

    def near(a, b):
        return all(abs(x - y) < 1e-4 for x, y in zip(a, b))
    d = o.data
    if not (near(o.location, want[1]) and near(o.rotation_euler, want[2]) and near(o.scale, (1, 1, 1))
            and o.rotation_mode == "XYZ" and o.parent is None and not o.children and not o.modifiers
            and not o.constraints and o.animation_data is None and d.users == 1 and d.animation_data is None):
        return False
    if o.type == "MESH":
        return (len(d.vertices) == 8 and len(d.polygons) == 6 and d.shape_keys is None and not o.vertex_groups
                and all(abs(abs(c) - 1) < 1e-6 for v in d.vertices for c in v.co)
                and len(o.material_slots) <= 1
                and all(s.material is None or s.material.name == "Material" for s in o.material_slots))
    if o.type == "LIGHT":
        return d.type == "POINT" and abs(d.energy - 1000) < 1e-3 and near(d.color, (1, 1, 1))
    return d.type == "PERSP" and abs(d.lens - 50) < 1e-3 and not d.dof.use_dof


def clear_startup(*names, keep_changed=True):
    """Delete Blender's startup objects of these names (Cube, Light, Camera) while they are untouched. One you
    have changed stays where it is (keep_changed) or is parked (False). Returns the names deleted."""
    gone = []
    for name in names:
        o = bpy.data.objects.get(name)
        if o is None or mine(o):
            continue
        if startup(o):
            data = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if data is not None and data.users == 0:
                bpy.data.batch_remove([data])
            gone.append(name)
        elif not keep_changed and o.type == STARTUP[name][0]:
            park(o)
    return gone


def tidy_default_cube():
    """Blender's startup cube, if it is still there untouched, is in the way of every model: remove it."""
    clear_startup("Cube")


def mod(o, kind, name=None, **props):
    """The modifier `name` (default: the type's usual name) on `o`, added if missing, with these settings."""
    name = name or kind.replace("_", " ").title().replace("Subsurf", "Subdivision")
    m = o.modifiers.get(name) or o.modifiers.new(name, kind)
    for k, v in props.items():
        setattr(m, k, v)
    return m


def apply(o, modifier):
    """Apply one modifier (its result becomes the mesh)."""
    name = modifier if isinstance(modifier, str) else modifier.name
    with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
        bpy.ops.object.modifier_apply(modifier=name)


# -- modes, selection, views ----------------------------------------------------------------------------------
def object_mode():
    """Object Mode, where a page starts. An active object Blender has stopped evaluating, or that is disabled in
    viewports itself, is switched on first (see evaluated)."""
    o = bpy.context.object
    if o is not None and o.mode != "OBJECT":
        evaluated(o, leave=True)
        bpy.ops.object.mode_set(mode="OBJECT")


def show(*objs, mode=None, frame=True):
    """Select these objects (the first one active), frame them in the 3D views, then switch to `mode` (e.g.
    'EDIT'). The usual end of a Do It for Me: you see what the page made."""
    object_mode()
    vl = bpy.context.view_layer
    vl.update()                         # (right after objects are removed it can still list a stale entry)
    for o in vl.objects:
        if o is not None:
            o.select_set(False)
    objs = [o for o in objs if o is not None]
    locked = [o for o in objs if o.hide_select]     # (a reference image cannot be clicked: framed, not left selected)
    for o in locked:
        o.hide_select = False
    for o in objs:
        if o.name in vl.objects and o.visible_get():
            o.select_set(True)
    if objs and objs[0].name in vl.objects:
        vl.objects.active = objs[0]
    if frame:
        frame_selected()
    for o in locked:
        o.select_set(False)
        o.hide_select = True
    if mode and objs:
        bpy.ops.object.mode_set(mode=mode)


def views():
    """(window, area, region) of every 3D view outside the tutorial's own window."""
    wm = bpy.context.window_manager
    for win in wm.windows if wm else ():
        if win.screen.get("layfigure_tutorial"):
            continue
        for area in win.screen.areas:
            if area.type == "VIEW_3D":
                region = next((r for r in area.regions if r.type == "WINDOW"), None)
                if region is not None:
                    yield win, area, region


def frame_selected():
    for win, area, region in views():
        with bpy.context.temp_override(window=win, area=area, region=region):
            bpy.ops.view3d.view_selected()


def shading(kind="SOLID", color_type=None):
    """Viewport shading in the main window: SOLID, MATERIAL (Material Preview) or RENDERED."""
    for _w, area, _r in views():
        sp = area.spaces.active
        try:
            sp.shading.type = kind
            if color_type and kind == "SOLID":
                sp.shading.color_type = color_type
        except (TypeError, AttributeError):         # (a view that cannot show it, e.g. without a GPU)
            pass


def edit_select(o, verts=None, edges=None, faces=None, mode="FACE"):
    """Enter Edit Mode on `o` with only these element indices selected (select mode VERT, EDGE or FACE)."""
    show(o, frame=False)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.context.tool_settings.mesh_select_mode = (mode == "VERT", mode == "EDGE", mode == "FACE")
    bm = bmesh.from_edit_mesh(o.data)
    for seq in (bm.verts, bm.edges, bm.faces):
        for e in seq:
            e.select = False
    for seq, idx in ((bm.verts, verts), (bm.edges, edges), (bm.faces, faces)):
        if idx:
            seq.ensure_lookup_table()
            for i in idx:
                seq[i].select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(o.data)


# -- materials -----------------------------------------------------------------------------------------------
# One palette for every tutorial, so pieces made in different tutorials look like one scene.
# name: (base colour (linear), roughness, metallic)
PALETTE = {
    "Cream": ((0.80, 0.70, 0.52), 0.55, 0.0),
    "Warm White": ((0.85, 0.82, 0.76), 0.45, 0.0),
    "Plaster": ((0.72, 0.62, 0.52), 0.85, 0.0),
    "Wood": ((0.40, 0.20, 0.08), 0.55, 0.0),
    "Light Wood": ((0.62, 0.40, 0.20), 0.5, 0.0),
    "Dark Wood": ((0.16, 0.07, 0.03), 0.5, 0.0),
    "Mint": ((0.30, 0.62, 0.50), 0.4, 0.0),
    "Teal": ((0.05, 0.30, 0.32), 0.45, 0.0),
    "Coral": ((0.85, 0.28, 0.20), 0.45, 0.0),
    "Mustard": ((0.80, 0.52, 0.08), 0.5, 0.0),
    "Sky": ((0.32, 0.52, 0.80), 0.45, 0.0),
    "Navy": ((0.04, 0.07, 0.20), 0.5, 0.0),
    "Pink": ((0.85, 0.42, 0.48), 0.45, 0.0),
    "Leaf": ((0.12, 0.38, 0.10), 0.5, 0.0),
    "Sage": ((0.36, 0.48, 0.30), 0.6, 0.0),
    "Terracotta": ((0.55, 0.20, 0.09), 0.7, 0.0),
    "Ceramic": ((0.86, 0.85, 0.80), 0.15, 0.0),
    "Steel": ((0.62, 0.62, 0.64), 0.25, 1.0),
    "Chrome": ((0.85, 0.85, 0.86), 0.06, 1.0),
    "Black": ((0.02, 0.02, 0.02), 0.45, 0.0),
    "Rubber": ((0.03, 0.03, 0.03), 0.8, 0.0),
    "Glass": ((0.80, 0.90, 0.95), 0.02, 0.0),
    "Fabric": ((0.55, 0.15, 0.12), 0.9, 0.0),
    "Linen": ((0.82, 0.78, 0.70), 0.95, 0.0),
    "Wicker": ((0.55, 0.36, 0.16), 0.8, 0.0),
    "Bread": ((0.62, 0.34, 0.12), 0.8, 0.0),
    "Egg": ((0.80, 0.62, 0.45), 0.6, 0.0),
    "Tile Light": ((0.80, 0.78, 0.72), 0.3, 0.0),
    "Tile Dark": ((0.10, 0.12, 0.14), 0.3, 0.0),
    "Grout": ((0.45, 0.43, 0.40), 0.9, 0.0),
}


def material(name, colour=None, roughness=0.5, metallic=0.0, alpha=1.0, transmission=0.0):
    """Our material `name` (a palette name, or give the colour), made once and reused."""
    m = ours(bpy.data.materials, name)
    if m is not None:
        return m
    if colour is None:
        colour, roughness, metallic = PALETTE[name]
    if name == "Glass" and not transmission:
        transmission = 1.0
    m = new_data(bpy.data.materials, name)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*colour, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if transmission:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if alpha < 1:
        bsdf.inputs["Alpha"].default_value = alpha
    m.diffuse_color = (*colour, alpha)            # the Solid view's Material colour
    m.roughness, m.metallic = roughness, metallic
    return m


def paint(o, *names):
    """Give `o` these materials, one slot each, in order (palette names or materials). Faces keep their
    material index, so slot 2 shows on faces whose material_index is 1, and so on. A material of yours it takes off
    (in a slot of `o`, or of another object sharing its data) is kept (see keep_unused)."""
    me = o.data
    keep = None
    if isinstance(me, bpy.types.Mesh) and me.polygons:
        keep = np.zeros(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", keep)       # (clearing the slots resets every face to 0)
    sharing = [o] + [x for x in bpy.data.objects if x.data == me and x != o]
    was = {}                                    # material: the object it comes off
    for x in sharing:
        for m in [s.material for s in x.material_slots] + list(me.materials):
            if m is not None:
                was.setdefault(m, x.name)
    for x in sharing:
        for s in x.material_slots:
            if s.link == "OBJECT":
                s.material = None               # (clearing the data's slots drops it without letting go of it)
    me.materials.clear()
    for n in names:
        me.materials.append(n if isinstance(n, bpy.types.Material) else material(n))
    if keep is not None:
        me.polygons.foreach_set("material_index", np.minimum(keep, max(len(names) - 1, 0)))
        me.update()
    for m, owner in was.items():
        keep_unused(m, owner)
    return o


# -- reference images ----------------------------------------------------------------------------------------
class Canvas:
    """A drawing in metres for a reference image: lines and filled shapes on a paper-coloured sheet.

    (0, 0) is the middle of the sheet; x to the right, y up. Draw, then .image(name) gives a packed image.
    """

    def __init__(self, width, height, px_per_m=400, paper=(0.95, 0.95, 0.92, 1.0)):
        self.w, self.h, self.s = width, height, px_per_m
        self.px = np.empty((int(round(height * px_per_m)), int(round(width * px_per_m)), 4), np.float32)
        self.px[:] = paper
        ys, xs = np.mgrid[0:self.px.shape[0], 0:self.px.shape[1]]
        self.x = (xs + 0.5) / px_per_m - width / 2          # pixel centres in metres
        self.y = (ys + 0.5) / px_per_m - height / 2

    def _paint(self, mask, colour, box=None):
        (self.px[box] if box else self.px)[mask] = (*colour[:3], 1.0)

    def _box(self, x0, y0, x1, y1):
        """The pixel rows and columns covering x0..x1, y0..y1 metres (so a shape only looks at its own pixels)."""
        h, w = self.px.shape[:2]
        c0 = max(0, int((x0 + self.w / 2) * self.s) - 1)
        c1 = min(w, int((x1 + self.w / 2) * self.s) + 2)
        r0 = max(0, int((y0 + self.h / 2) * self.s) - 1)
        r1 = min(h, int((y1 + self.h / 2) * self.s) + 2)
        return (slice(r0, max(r0, r1)), slice(c0, max(c0, c1)))

    def fill(self, points, colour=(0.75, 0.82, 0.92)):
        """A filled polygon (even-odd rule)."""
        pts = list(points)
        box = self._box(min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
        x, y = self.x[box], self.y[box]
        inside = np.zeros(x.shape, bool)
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            if y0 == y1:
                continue
            crosses = (y >= min(y0, y1)) & (y < max(y0, y1))
            xc = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
            inside ^= crosses & (x < xc)
        self._paint(inside, colour, box)

    def line(self, points, width=0.004, colour=(0.10, 0.25, 0.60), closed=False):
        """A polyline `width` metres wide."""
        pts = [Vector(p) for p in points]
        if closed:
            pts.append(pts[0])
        r = width / 2
        for a, b in zip(pts, pts[1:]):
            box = self._box(min(a.x, b.x) - r, min(a.y, b.y) - r, max(a.x, b.x) + r, max(a.y, b.y) + r)
            x, y = self.x[box], self.y[box]
            d = b - a
            ll = max(d.length_squared, 1e-12)
            t = np.clip(((x - a.x) * d.x + (y - a.y) * d.y) / ll, 0, 1)
            dist2 = (x - (a.x + t * d.x)) ** 2 + (y - (a.y + t * d.y)) ** 2
            self._paint(dist2 <= r * r, colour, box)

    def circle(self, centre, radius, width=0.004, colour=(0.10, 0.25, 0.60), fill=None):
        e = radius + width
        box = self._box(centre[0] - e, centre[1] - e, centre[0] + e, centre[1] + e)
        d = np.hypot(self.x[box] - centre[0], self.y[box] - centre[1])
        if fill is not None:
            self._paint(d <= radius, fill, box)
        self._paint(np.abs(d - radius) <= width / 2, colour, box)

    def grid(self, step=0.1, colour=(0.82, 0.86, 0.92), width=0.0015):
        """Faint squares `step` metres apart, so sizes can be read off the sheet."""
        for k in range(-int(self.w / step / 2) - 1, int(self.w / step / 2) + 2):
            self._paint(np.abs(self.x - k * step) <= width / 2, colour)
        for k in range(-int(self.h / step / 2) - 1, int(self.h / step / 2) + 2):
            self._paint(np.abs(self.y - k * step) <= width / 2, colour)

    def image(self, name):
        size = (self.px.shape[1], self.px.shape[0])
        img = ours(bpy.data.images, name)
        if img is not None and tuple(img.size) != size:
            bpy.data.images.remove(img)
            img = None
        if img is None:
            img = new_data(bpy.data.images, name, *size, alpha=True)
        img.pixels.foreach_set(self.px.ravel())      # (rows bottom to top, like the canvas)
        img.pack()
        return img


def reference(name, image, size, location=(0, 0, 0), rotation=(math.radians(90), 0, 0), opacity=0.6):
    """A reference image empty (what Add > Image > Reference makes): `size` metres wide, standing upright
    facing -Y by default (the front view, Numpad 1), half see-through."""
    def build():
        o = new_object(name, None, references(), location, rotation)
        o.empty_display_type = "IMAGE"
        o.data = image
        o.empty_display_size = size
        o.use_empty_image_alpha = True
        o.color[3] = opacity
        o.show_empty_image_perspective = True
        o.show_empty_image_orthographic = True
        o.show_empty_image_only_axis_aligned = False
        o.empty_image_depth = "DEFAULT"          # (BACK would let walls and floors behind the model hide it)
        o.hide_render = True
        o.hide_select = True                   # you cannot click it by mistake while modelling
        return o
    return put(name, build)


def out_dir(*sub):
    """The tutorials' output folder (the Tutorials tab's Save In, else LayfigureTutorials in your home folder)."""
    wm = bpy.context.window_manager
    base = bpy.path.abspath(getattr(wm, "layfigure_tut_out", "") or "") or os.path.join(os.path.expanduser("~"),
                                                                                       "LayfigureTutorials")
    d = os.path.join(base, *sub)
    os.makedirs(d, exist_ok=True)
    return d


def save_image(image, filename, folder=REFERENCES, copy=True):
    """Write an image as a PNG in a folder of the output folder (References for reference drawings); the path is
    copied to the clipboard, ready to paste into the file browser.

    copy=True writes a copy (a drawing to load by hand): the image in Blender is left exactly as it was. copy=False
    is Image > Save As (a painted image: Save the Painted Image, Save the Normal Map): the image's path becomes the PNG
    and it is no longer unsaved. An unpacked one reads from the PNG from then on; a packed one (as the paint
    tutorial's Do It for Me leaves it from page 9 on) stays packed (Save As would unpack it) and keeps using its
    packed copy, which holds the pixels as they are now."""
    path = os.path.join(out_dir(folder), filename)
    if copy:
        _save_copy(image, path)
    else:
        if image.packed_file is not None and image.is_dirty:
            image.pack()                        # (packs the pixels as they are now)
        image.filepath_raw, image.file_format = path, "PNG"
        image.save()
    bpy.context.window_manager.clipboard = path
    say(f"Saved {path} (the path is copied: paste it with Ctrl + V in the file browser).")
    return path


def _save_copy(image, path):
    """Write `image`'s pixels as they are now to `path` as a PNG, through a temporary image of the same size, alpha,
    float-ness and colour space: Image.save() would make the image itself read from the file."""
    w, h = image.size
    if not w * h:
        raise RuntimeError(f"Image '{image.name}' does not have any image data")
    px = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(px)
    # (depth: the bits a pixel, 32 with alpha, 128 for floats)
    tmp = bpy.data.images.new(image.name + " (copy)", w, h, alpha=image.depth == (128 if image.is_float else 32),
                              float_buffer=image.is_float)
    try:
        tmp.colorspace_settings.name = image.colorspace_settings.name
        tmp.alpha_mode = image.alpha_mode
        tmp.pixels.foreach_set(px)              # (after the colour space: setting it clears a new image's pixels)
        tmp.filepath_raw, tmp.file_format = path, "PNG"
        tmp.save()
    finally:
        bpy.data.images.remove(tmp)


# -- small geometry helpers ------------------------------------------------------------------------------------
def profile(name, points, coll, location=(0, 0, 0), parent=None):
    """A mesh of connected edges through `points` (x, z) in the object's XZ plane: the outline a Screw
    modifier spins round the Z axis (a mug, a bowl, a vase)."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, 0.0, z)) for x, z in points]
    for a, b in zip(vs, vs[1:]):
        bm.edges.new((a, b))
    return mesh_object(name, bm, coll, location, parent=parent)


def bounds(objs):
    """World-space (min, max) corners of the evaluated objects."""
    dg = bpy.context.evaluated_depsgraph_get()
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in objs:
        ev = o.evaluated_get(dg)
        if o.type == "MESH":
            pts = [Vector(c) for c in ev.bound_box]
        else:
            # (an evaluated curve's bound_box is not its shape in Blender 5.3: measure what it draws)
            try:
                me = ev.to_mesh()
                pts = [v.co.copy() for v in me.vertices]
                ev.to_mesh_clear()
            except RuntimeError:
                pts = []
            if not pts:
                pts = [Vector(c) for c in o.bound_box] if o.type in ("CURVE", "FONT", "SURFACE") else []
        for c in pts:
            c = ev.matrix_world @ c
            lo = Vector(map(min, lo, c))
            hi = Vector(map(max, hi, c))
    return lo, hi


def say(msg):
    """Add to the tutorial page's status line."""
    from .. import tutorials
    st = tutorials.state
    if not st["status"] or st["status"].startswith(("Working", "Done")):
        st["status"] = msg
    elif msg not in st["status"]:
        st["status"] += " " + msg


def matrix(location=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1)):
    from mathutils import Euler
    return Matrix.LocRotScale(Vector(location), Euler(rotation), Vector(scale))
