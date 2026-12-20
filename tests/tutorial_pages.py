"""What the tutorial checks share (modelling_check, studio_check): run a tutorial module's pages in order, each on its
own (as in a new Blender) and each twice in a row, its final(), with an object of yours of the same name in the scene,
with a copy you made of one of ours (Shift + D), and with copies you made of its images, then of its materials, worlds
and actions, put in place of ours. Not a check by itself: imported by them, after the add-ons are registered.
"""
import os
import sys
import time

import bpy
from mathutils import Vector

from layfigure_tutorials import tutorials
from layfigure_tutorials.modelling import kit


def forget():
    """Forget what the tutorial modules worked out earlier in this Blender session (every module-level dict named
    *_cache: UVs, painted pixels, a sculpt's stages...), so what runs next starts as in a new Blender."""
    pkg = tutorials.__package__
    for name, m in list(sys.modules.items()):
        if m is not None and (name == pkg or name.startswith(pkg + ".")):
            for k, v in list(vars(m).items()):
                if k.endswith("_cache") and isinstance(v, dict):
                    v.clear()


def fresh(cold=False):
    """Blender's startup scene; cold: nothing worked out earlier is kept either (see forget)."""
    bpy.ops.wm.read_homefile(use_factory_startup=True)
    tutorials.state.update(status="", page=0, done=set())
    if cold:
        forget()


def run(mod, i):
    page = mod.PAGES[i]
    tutorials.state.update(tutorial=mod.KEY, page=i, status="Working...")
    page["do"]()
    mode = bpy.context.mode
    want = page.get("mode", "OBJECT")
    assert mode.startswith(want.split("_")[0]), f"page {i + 1} ends in {mode}, expected {want}"


def shape():
    """What the scene holds: names and evaluated vertex counts of everything we made."""
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for o in bpy.data.objects:
        if not kit.mine(o):
            continue
        n = 0
        if o.type in ("MESH", "CURVE", "FONT", "SURFACE"):
            ev = o.evaluated_get(dg)
            try:
                me = ev.to_mesh()
                n = len(me.vertices)
                ev.to_mesh_clear()
            except RuntimeError:
                n = -1
        out[o.name] = (o.type, n, tuple(round(c, 4) for c in o.matrix_world.translation))
    return out


def render(path, objs=None):
    """A quick Workbench picture of our visible objects, from the front right and above (orthographic)."""
    scene = bpy.context.scene
    objs = [o for o in (objs or bpy.data.objects) if o.visible_get() and not o.hide_render
            and o.type in ("MESH", "CURVE", "FONT", "SURFACE", "META")]
    if not objs:
        return
    lo, hi = kit.bounds(objs)
    centre, size = (lo + hi) / 2, max((hi - lo).length, 0.05)
    cam = bpy.data.objects.get("Check Camera")
    if cam is None:
        cam = bpy.data.objects.new("Check Camera", bpy.data.cameras.new("Check Camera"))
        scene.collection.objects.link(cam)
    view = Vector((1.0, -1.25, 0.9)).normalized()
    cam.location = centre + view * size * 3
    cam.rotation_euler = (-view).to_track_quat("-Z", "Y").to_euler()
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = size * 1.08
    cam.data.clip_end = size * 10
    r = scene.render
    sh = scene.display.shading
    keep = (scene.camera, r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath,
            sh.light, sh.color_type, sh.show_cavity, sh.cavity_type, sh.show_shadows, sh.show_object_outline)
    scene.camera = cam
    r.engine = "BLENDER_WORKBENCH"
    r.resolution_x, r.resolution_y, r.resolution_percentage = 900, 700, 100
    sh.light, sh.color_type = "STUDIO", "MATERIAL"
    sh.show_cavity, sh.cavity_type = True, "BOTH"
    sh.show_shadows = True
    sh.show_object_outline = True
    r.filepath = path
    bpy.ops.render.render(write_still=True)
    (scene.camera, r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath,
     sh.light, sh.color_type, sh.show_cavity, sh.cavity_type, sh.show_shadows, sh.show_object_outline) = keep
    bpy.data.objects.remove(cam)


def shift_d(o):
    """What Shift + D makes of `o` with Blender's default Duplicate Data, in its collections: a copy with its own data
    (mesh, curve...; an image empty keeps its image) and its own copy of each action on it, on its data and on their
    shape keys; the materials stay shared. Returns the copy."""
    c = o.copy()
    if o.data is not None and not isinstance(o.data, bpy.types.Image):
        c.data = o.data.copy()
    for holder in (c, c.data, getattr(c.data, "shape_keys", None)):
        ad = getattr(holder, "animation_data", None)
        if ad is not None and ad.action is not None:
            slot = ad.action_slot
            ad.action = ad.action.copy()
            if slot is not None and ad.action_slot is None:
                ad.action_slot = next((s for s in ad.action.slots if s.identifier == slot.identifier), None)
    for coll in o.users_collection:
        if c.name not in coll.objects:          # (a copy of a rigid body is already in the Rigid Body World's)
            coll.objects.link(c)
    return c


DATA = ("materials", "images", "worlds", "actions")      # the bpy.data stores of ours copied by step 7


def _base(name):
    """The name a datablock was made under: without the number Blender adds when the name is taken ("Wood.001")."""
    head, dot, tail = name.rpartition(".")
    return head if dot and tail.isdigit() else name


def _swap(holder, attr, d, c):
    """Put `c` in place of `d` where `holder.attr` is `d`; True when it was."""
    if getattr(holder, attr, None) != d:
        return False
    setattr(holder, attr, c)
    return True


def copy_data(stores=DATA):
    """A copy of every material, image, world and action of ours (in these bpy.data `stores`), as the duplicate button
    beside its name makes it, put in place of ours where ours is used: a material in every slot of our objects that
    holds ours, an image in every image node (Image Texture, Environment Texture) of the materials, worlds and node
    groups of ours and on every image empty of ours that holds ours, the scene's world, when ours, and an action on our
    objects, their data and its shape keys. (Only ours get them: one of yours keeps ours, as a copy of yours there
    would stay in use and hide a loss on ours. So images need a round of their own, before the materials are copied:
    your copy of one of our materials would hold them too.) Ours that are left unused then are removed, as saving and
    reopening the file would drop them. Returns [(store, the name ours was made under, the copy, whether the copy was
    put in use)]."""
    scene = bpy.context.scene
    out = []
    for attr in stores:
        store = getattr(bpy.data, attr)
        for d in [d for d in store if kit.mine(d)]:
            c = d.copy()
            used = False
            if attr == "materials":
                for o in [o for o in bpy.data.objects if kit.mine(o)]:
                    for slot in o.material_slots:
                        used |= _swap(slot, "material", d, c)
            if attr == "images":
                trees = [x.node_tree for x in (*bpy.data.materials, *bpy.data.worlds) if kit.mine(x)]
                trees += [g for g in bpy.data.node_groups if kit.mine(g)]
                for n in [n for t in trees if t is not None for n in t.nodes]:
                    used |= _swap(n, "image", d, c)
                for o in [o for o in bpy.data.objects if kit.mine(o) and o.type == "EMPTY"]:
                    used |= _swap(o, "data", d, c)
            if attr == "worlds" and scene.world == d:
                scene.world = c
                used = True
            for o in [o for o in bpy.data.objects if kit.mine(o)] if attr == "actions" else ():
                for holder in (o, o.data, getattr(o.data, "shape_keys", None)):
                    ad = getattr(holder, "animation_data", None)
                    if ad is not None and ad.action == d:
                        slot = getattr(ad, "action_slot", None)
                        ad.action = c
                        if slot is not None and getattr(ad, "action_slot", 1) is None:
                            ad.action_slot = next((s for s in c.slots if s.identifier == slot.identifier), None)
                        used = True
            out.append((store, _base(d.name), c, used))
            assert not kit.mine(c), f"your copy '{c.name}' of our '{d.name}' counts as ours"
            assert kit.ours(store, _base(d.name)) != c, f"ours('{_base(d.name)}') finds your copy '{c.name}'"
            if used and d.users == 0:
                store.remove(d)
    return out


def check_copies(copies):
    """The copies of copy_data are still there, yours, never found as ours, and still used or kept (a fake user)."""
    for store, base, c, used in copies:
        try:
            name = c.name
        except ReferenceError:
            raise AssertionError(f"your copy of our '{base}' was removed") from None
        assert name in store, f"your copy '{name}' was removed"
        assert not kit.mine(c), f"your copy '{name}' counts as ours"
        assert kit.ours(store, base) != c, f"ours('{base}') finds your copy '{name}'"
        assert not used or c.users > 0, f"your '{name}' was taken off and not kept (no fake user): saving loses it"


def check_tutorial(mod, out=None, per_page=False, fast=False, picture=render):
    """Every page in order (then mod.check()), each on its own, each twice in a row, final(), yours kept, copies of
    ours kept. out: a folder for <key>.png (and <key>_pNN.png per page with per_page); picture(path) draws them."""
    pages = [i for i, p in enumerate(mod.PAGES) if p.get("do")]
    t = time.time()
    # 1. in order, from Blender's startup scene
    fresh()
    for i in pages:
        run(mod, i)
        if out and per_page:
            picture(os.path.join(out, f"{mod.KEY}_p{i + 1:02d}.png"))
    tutorials.state.update(tutorial=mod.KEY)
    mod.check()
    if out:
        picture(os.path.join(out, f"{mod.KEY}.png"))
    made = sorted(o.name for o in bpy.data.objects if kit.mine(o))
    missing = [n for n in mod.OBJECTS if n not in made]
    assert not missing, f"OBJECTS not made: {missing}"
    print(f"  in order: {len(pages)} pages, {len(made)} objects ({time.time() - t:.1f}s)")
    if fast:
        return
    # 2. each page on its own, from the startup scene, as in a new Blender (nothing worked out by earlier runs)
    for i in pages:
        fresh(cold=True)
        run(mod, i)
    # 3. each page twice in a row: the same result
    fresh()
    for i in pages:
        run(mod, i)
        a = shape()
        run(mod, i)
        b = shape()
        assert a == b, f"page {i + 1} twice differs: {set(a.items()) ^ set(b.items())}"
    # 4. final() builds the finished pieces in a fresh scene, as in a new Blender (what other tutorials rely on)
    fresh(cold=True)
    got = mod.final()
    assert all(n in bpy.data.objects for n in mod.OBJECTS), "final() did not make every object in OBJECTS"
    assert got is not None
    # 5. your own object of the same name is kept
    if mod.OBJECTS and pages:
        fresh()
        me = bpy.data.meshes.new("yours")
        yours = bpy.data.objects.new(mod.OBJECTS[0], me)
        bpy.context.scene.collection.objects.link(yours)
        for i in pages:
            run(mod, i)
        assert yours.name in bpy.data.objects and yours.name != mod.OBJECTS[0], "your own object was not kept"
    # 6. a copy you make of one of ours (Shift + D) carries our tag, but is yours: the pages leave it alone
    if pages:
        fresh()
        for i in pages:
            run(mod, i)
        o = bpy.data.objects.get(mod.OBJECTS[0]) if mod.OBJECTS else None
        if o is not None and kit.mine(o):
            c = shift_d(o)
            assert c.name != o.name and not kit.mine(c), "a copy of one of ours counts as ours"
            run(mod, pages[-1])
            try:
                kept = c.name in bpy.data.objects
            except ReferenceError:
                kept = False
            assert kept, "your copy of one of ours was removed"
        # 7. so do copies of our images, materials, worlds and actions (see copy_data), all through the pages again. The
        # images go first, in a round of their own when one is in use, so that no copy of yours of one of our materials
        # holds them too; with none in use, they go through the next round with the others.
        copies = copy_data(("images",))
        if any(used for *_x, used in copies):
            for i in pages:
                run(mod, i)
            check_copies(copies)
            copies = []
        copies += copy_data(("materials", "worlds", "actions"))
        for i in pages:
            run(mod, i)
        check_copies(copies)
    print(f"  on its own, twice, final(), yours kept, your copies kept: OK ({time.time() - t:.1f}s)")
