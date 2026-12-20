"""Tutorial edge cases: what Do It for Me and the pages' buttons must get right besides the runs modelling_check makes.
One case per fix, each driven through the pages, their buttons and checks (see CASES; each case's docstring says what
it covers). No content library or Layfigure needed.

    blender -b --factory-startup --python-exit-code 1 --python tests/tutorial_edges_check.py [-- CASE ...]

CASE: a case's name, or the start of one (save_ runs every save case); none means all.
LAYFIGURE_TEST_OUT=dir   where the save buttons write their PNGs and the .blend files go (default: a temporary folder,
                      removed at the end)
"""
import contextlib
import hashlib
import os
import re
import shutil
import sys
import tempfile
import time
import tomllib
import traceback

import bmesh
import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import layfigure_tutorials  # noqa: E402

layfigure_tutorials.register()
from layfigure_tutorials import modelling, tutorials  # noqa: E402
from layfigure_tutorials.modelling import (char_cloth, char_paint, char_pose, char_props, char_rig,  # noqa
                                                char_sculpt as cs, char_skin, character as ch, kit, kitchen_vase,
                                                room_render)
import tutorial_pages as tp  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.environ.get("LAYFIGURE_TEST_OUT") or tempfile.mkdtemp(prefix="tutorial_edges_")
MODS = {m.KEY: m for m in modelling.MODULES}
GROUP = {m.KEY: g for g, _h, mods in modelling.GROUPS for m in mods}
COLLECTION = {"room": "Study Room", "basics": "Modelling Basics", "physics": "Physics", "kitchen": "Kitchen",
              "character": ch.COLL}


# -- running pages and buttons -------------------------------------------------------------------------------------
def fresh():
    """Blender's startup scene; the save buttons write into OUT."""
    tp.fresh()
    bpy.context.window_manager.layfigure_tut_out = OUT


def last(key):
    """The last page of tutorial `key` that has a Do It for Me (pages count from 1, as on screen)."""
    return max(i + 1 for i, p in enumerate(MODS[key].PAGES) if p.get("do"))


def as_button(fn, status):
    """fn() as a tutorial button runs it, the status line starting as `status`: returns the status line, which says
    'Could not do it: ...' when fn failed."""
    tutorials.state["status"] = status
    bpy.context.window_manager.layfigure_tut_out = OUT
    try:
        fn()
    except Exception as e:                      # noqa: BLE001 - as the button: the error goes on the status line
        return f"Could not do it: {e}".strip()
    return tutorials.state["status"]


def do(key, page):
    """Do It for Me on page `page` of tutorial `key`: returns the status line."""
    tutorials.state.update(tutorial=key, page=page - 1)
    st = as_button(MODS[key].PAGES[page - 1]["do"], "Working...")
    return "Done." if st.startswith("Working") else st


def works(status):
    return not status.startswith("Could not do it")


def done(key, page):
    """do(), which must work."""
    st = do(key, page)
    assert works(st), f"{key} page {page}: {st}"
    return st


def press(key, label):
    """The button `label` on a page of tutorial `key`, as the page shows it: returns the status line."""
    for i, page in enumerate(MODS[key].PAGES):
        for name, _icon, fn in page.get("actions", ()):
            if name == label:
                tutorials.state.update(tutorial=key, page=i)
                return as_button(fn, "")
    raise KeyError(f"{key} has no button '{label}'")


def reopen(name):
    """Save the file as OUT/<name>.blend and open it again. Returns its path."""
    path = os.path.join(OUT, f"{name}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, check_existing=False)
    load(path)
    return path


def load(path):
    """Open the file `path` (File > Open)."""
    bpy.ops.wm.open_mainfile(filepath=path)
    bpy.context.window_manager.layfigure_tut_out = OUT


# -- the Outliner's switches ---------------------------------------------------------------------------------------
def path_to(c, lc=None):
    """The view layer's entries from the scene's own collection down to collection `c` ([] when it is not there)."""
    lc = lc or bpy.context.view_layer.layer_collection
    if lc.collection == c:
        return [lc]
    for child in lc.children:
        below = path_to(c, child)
        if below:
            return [lc] + below
    return []


def layer(c):
    """The view layer's entry for collection `c`: its checkbox (exclude) and eye (hide_viewport)."""
    return path_to(c)[-1]


def on(c):
    """Is collection `c` in the view layer and shown: ticked, its eye open, not disabled in viewports, and so is
    every collection it is in?"""
    path = path_to(c)
    return bool(path) and not any(lc.exclude or lc.hide_viewport or lc.collection.hide_viewport for lc in path[1:])


def your_collection(name):
    """A collection of yours called `name`, in the scene."""
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c not in bpy.context.scene.collection.children_recursive:
        bpy.context.scene.collection.children.link(c)
    return c


def into_excluded(objs, name="Elsewhere"):
    """Move `objs` into a collection of yours, then exclude it (its checkbox in the Outliner)."""
    yours = your_collection(name)
    for o in objs:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        yours.objects.link(o)
    layer(yours).exclude = True
    bpy.context.view_layer.update()
    return yours


# -- kit.replace: a rebuild of the rig or the body that fails --------------------------------------------------------
class BuildFails(Exception):
    pass


@contextlib.contextmanager
def build_fails(module, name):
    """The builder module.name runs, then raises: a rebuild that fails once it has made something."""
    real = getattr(module, name)

    def failing(*a, **k):
        real(*a, **k)
        raise BuildFails("the build fails (test)")
    setattr(module, name, failing)
    try:
        yield
    finally:
        setattr(module, name, real)


@contextlib.contextmanager
def link_fails():
    """kit.link raises for an object made since: a build that fails as it puts its new object into a collection, as
    a collection overridden from a library refuses it."""
    real = kit.link
    known = {o.session_uid for o in bpy.data.objects}

    def failing(o, coll):
        if o.session_uid not in known:
            raise BuildFails("the link fails (test)")
        return real(o, coll)
    kit.link = failing
    try:
        yield
    finally:
        kit.link = real


def dressed_pip():
    """Pip bound to the rig with the hat, cup, table and scarf (char_props' last page) and the dress (char_cloth's)."""
    fresh()
    for key in ("char_props", "char_cloth"):
        done(key, last(key))


def snapshot():
    """Every object (its data, parent, what its modifiers and constraints point at, where it is, shown or not, ours
    or not, its action) and the names of the meshes and armatures."""
    bpy.context.view_layer.update()
    vl = bpy.context.view_layer
    n = lambda x: x.name if x is not None else None    # noqa: E731
    out = {}
    for o in bpy.data.objects:
        cons = [(c.type, n(getattr(c, "target", None)), getattr(c, "subtarget", None)) for c in o.constraints]
        if o.pose:
            cons += [(pb.name, c.type, n(getattr(c, "target", None)), n(getattr(c, "pole_target", None)))
                     for pb in o.pose.bones for c in pb.constraints]
        ad = o.animation_data
        out[o.name] = dict(
            type=o.type, data=n(o.data), parent=n(o.parent), ptype=o.parent_type, pbone=o.parent_bone,
            mods=[(m.type, n(getattr(m, "object", None))) for m in o.modifiers], cons=cons,
            at=tuple(round(c, 4) for c in o.matrix_world.translation),
            hidden=o.hide_get() if o.name in vl.objects else None, hide_render=o.hide_render, ours=kit.mine(o),
            held=o.get(kit.HELD) is not None, action=n(ad.action) if ad is not None else None,
            bones=len(o.data.bones) if o.type == "ARMATURE" else None)
    out["(meshes)"] = sorted(d.name for d in bpy.data.meshes)
    out["(armatures)"] = sorted(d.name for d in bpy.data.armatures)
    return out


def unchanged(before, where, back_in=False):
    """The scene is as the snapshot `before`. back_in: an object that was outside the view layer may be back in it,
    shown or hidden (its collection switched on again)."""
    after = snapshot()

    def same(k):
        a, b = before.get(k), after.get(k)
        if back_in and isinstance(a, dict) and isinstance(b, dict) and a["hidden"] is None:
            b = dict(b, hidden=None)
        return a == b
    diff = [f"{k}: {before.get(k)} -> {after.get(k)}" for k in sorted(set(before) | set(after)) if not same(k)]
    assert not diff, f"{where}: the scene is not as it was ({len(diff)} differ): " + " | ".join(diff[:3])


def on_head(o, rig):
    return o.parent is rig and o.parent_type == "BONE" and o.parent_bone == "head"


def attached(where, dress=True):
    """Pip, the hat, the scarf, the cup and the dress hang on our rig."""
    obs = bpy.data.objects
    rig, pip = obs.get(ch.RIG), obs.get(ch.BODY)
    assert rig is not None and pip is not None and pip.parent is rig, f"{where}: Pip is not parented to the rig"
    assert any(m.type == "ARMATURE" and m.object is rig for m in pip.modifiers), f"{where}: Pip's Armature modifier"
    hat, scarf, cup, gown = (obs.get(x) for x in (char_props.HAT, char_props.SCARF, char_props.CUP, "Pip Dress"))
    assert hat is None or on_head(hat, rig), f"{where}: the hat is not on the head bone"
    assert scarf is None or (scarf.parent is rig and any(m.type == "ARMATURE" and m.object is rig
                                                         for m in scarf.modifiers)), f"{where}: the scarf"
    assert cup is None or all(c.target is rig for c in cup.constraints if c.type == "CHILD_OF"), f"{where}: the cup"
    assert not dress or (gown is not None and gown.parent is rig and any(
        m.type == "ARMATURE" and m.object is rig for m in gown.modifiers)), f"{where}: the dress"


def replace_rig_all_or_nothing():
    """A rebuild of Pip's rig that fails once it has made the new rig (char_rig page 3) leaves the scene as it was:
    nothing detached, renamed or left over. The page's next Do It for Me puts everything on the new rig."""
    dressed_pip()
    attached("set up")
    before = snapshot()
    with build_fails(char_rig, "_rig"):
        st = do("char_rig", 3)
    assert "the build fails" in st, f"the error is not on the status line: {st!r}"
    unchanged(before, "after the failed rig build")
    done("char_rig", last("char_rig"))
    attached("after the last page")
    rigs = [o.name for o in bpy.data.objects if o.name.startswith(ch.RIG)]
    assert rigs == [ch.RIG] and kit.mine(bpy.data.objects[ch.RIG]), f"rigs after the last page: {rigs}"


def replace_body_all_or_nothing():
    """A rebuild of Pip's body that fails partway (char_skin's last page) leaves the scene as it was, the eyes still
    on the head bone; the page then works."""
    dressed_pip()
    rig = bpy.data.objects[ch.RIG]
    eyes = [bpy.data.objects.get(n) for n in ch.EYES]
    assert all(e is not None and on_head(e, rig) for e in eyes), "set up: the eyes are not on the head bone"
    before = snapshot()
    with build_fails(ch, "_mods"):
        st = do("char_skin", last("char_skin"))
    assert "the build fails" in st, f"the error is not on the status line: {st!r}"
    unchanged(before, "after the failed body build")
    done("char_skin", last("char_skin"))
    attached("after the page")
    assert kit.mine(bpy.data.objects[ch.BODY]), "Pip is not ours"
    assert all(on_head(bpy.data.objects[n], bpy.data.objects[ch.RIG]) for n in ch.EYES), "the eyes left the head"
    left = [o.name for o in bpy.data.objects if o.name.startswith(ch.BODY) and o.name.endswith(")")]
    assert not left, f"left over: {left}"


def replace_your_rig_all_or_nothing():
    """With a Pip Rig of your own and our Pip bound to it, a rebuild of the rig that fails leaves yours as it was:
    its name, shown, Pip on it. The next Do It for Me parks yours as 'Pip Rig (yours)' and binds Pip to ours."""
    fresh()
    done("char_body", last("char_body"))
    body = bpy.data.objects[ch.BODY]
    yours = bpy.data.objects.new(ch.RIG, bpy.data.armatures.new("Your Rig"))
    bpy.context.scene.collection.objects.link(yours)
    bpy.context.view_layer.objects.active = yours
    bpy.ops.object.mode_set(mode="EDIT")
    bone = yours.data.edit_bones.new("spine")
    bone.head, bone.tail = (0, 0, 0.5), (0, 0, 0.9)
    bpy.ops.object.mode_set(mode="OBJECT")
    body.parent = yours
    body.modifiers.new("Armature", "ARMATURE").object = yours
    before = snapshot()
    with build_fails(char_rig, "_rig"):
        st = do("char_rig", 3)
    assert "the build fails" in st, f"the error is not on the status line: {st!r}"
    unchanged(before, "after the failed rig build")
    obs = bpy.data.objects
    assert obs.get(ch.RIG) is yours and not yours.hide_get() and not kit.mine(yours), "your rig was not left alone"
    done("char_rig", last("char_rig"))
    assert yours.name == f"{ch.RIG} (yours)" and yours.hide_get(), f"yours is not parked: {yours.name}"
    assert kit.mine(obs.get(ch.RIG)) and body.parent is obs[ch.RIG], "Pip is not on our rig"


def one_rig(where):
    """One Pip Rig, ours: nothing '(replaced)' or '.001' left beside it."""
    rigs = [o.name for o in bpy.data.objects if o.name.startswith(ch.RIG)]
    assert rigs == [ch.RIG] and kit.mine(bpy.data.objects[ch.RIG]), f"{where}: rigs {rigs}"


def excluded_character():
    """Pip dressed (see dressed_pip), then the Character collection excluded (its checkbox in the Outliner)."""
    dressed_pip()
    coll = bpy.data.collections[ch.COLL]
    layer(coll).exclude = True
    bpy.context.view_layer.update()
    return coll


def replace_rig_with_character_excluded():
    """The rig rebuilt (char_rig page 3) while the Character collection is excluded: the page works, Character is
    ticked again, the status line says so, and everything is on the new rig."""
    coll = excluded_character()
    st = do("char_rig", 3)
    assert works(st), f"page 3: {st}"
    assert on(coll), "Character is still excluded"
    assert f"'{coll.name}'" in st, f"the status line does not say Character was switched on: {st!r}"
    attached("after page 3")
    one_rig("after page 3")


def replace_rig_fails_with_character_excluded():
    """A rebuild of the rig that fails (char_rig page 3) while the Character collection is excluded leaves the scene as
    it was, apart from what switching Character on changes (its objects back in the view layer), and the error goes on
    the status line."""
    excluded_character()
    before = snapshot()
    with build_fails(char_rig, "_rig"):
        st = do("char_rig", 3)
    assert "the build fails" in st, f"the error is not on the status line: {st!r}"
    unchanged(before, "after the failed rig build", back_in=True)


def in_tweak_mode(o, name, bone=None):
    """A new animation of yours called `name` on our object `o`, keyed on its bone `bone` (or on the object's
    location), pushed down to an NLA strip and opened in tweak mode (NLA editor: Push Down, then Tab), the animation
    `o` had put back on it first. Returns the names of the action assigned before tweak mode (None when there was
    none) and of yours, the strip's."""
    ad = o.animation_data_create()
    ours = ad.action
    yours = bpy.data.actions.new(name)
    ad.action = yours                           # (Action Editor: New)
    if bone is None:
        o.keyframe_insert("location", frame=1)
    else:
        pb = o.pose.bones[bone]
        pb.rotation_mode = "QUATERNION"
        pb.keyframe_insert("rotation_quaternion", frame=1)
    strip = ad.nla_tracks.new().strips.new(yours.name, 1, yours)    # (Push Down)
    ad.action = ours
    strip.select = True
    ad.use_tweak_mode = True                    # (Tab in the NLA editor: the strip's action is the one edited)
    assert ad.use_tweak_mode and ad.action == yours and ad.action_tweak_storage == ours, \
        f"set up: {o.name} is not in tweak mode"
    return (ours.name if ours is not None else None), yours.name


def replace_rig_in_tweak_mode():
    """An animation of yours on our rig ('My Wave', on a bone) opened in tweak mode, our own animation still on the rig
    (see in_tweak_mode): the rig rebuilt (char_rig's last page) leaves one Pip Rig of ours, nothing '(replaced)' left
    over, with Pip, the hat, the scarf, the cup and the dress on it. The new rig is out of tweak mode and carries our
    animation, the one assigned before tweak mode; yours, whose strip went with the old rig, is kept with a fake user
    and named on the status line (kit.replace)."""
    dressed_pip()
    ours, yours = in_tweak_mode(bpy.data.objects[ch.RIG], "My Wave", "upper_arm.L")
    assert ours is not None, "set up: our rig has no animation"
    st = do("char_rig", last("char_rig"))
    assert works(st), f"the last page in tweak mode: {st}"
    attached("after the last page")
    one_rig("after the last page")
    ad = bpy.data.objects[ch.RIG].animation_data
    now = ad.action.name if ad is not None and ad.action is not None else None
    assert now == ours, f"the new rig carries {now!r}, not our '{ours}'"
    assert not ad.use_tweak_mode, "the new rig is in tweak mode"
    a = bpy.data.actions.get(yours)
    assert a is not None and a.use_fake_user, f"your '{yours}' is not kept: saving loses it"
    assert f"'{yours}'" in st, f"the status line does not name your '{yours}': {st!r}"


def replace_fails_linking():
    """A rebuild of Pip's body (char_body's last page) that fails as it puts the new body into its collection (see
    link_fails): the old Pip gets its own name back (not 'Pip.001') and nothing of the build is left, so the scene is
    as it was. The page then works, leaving one Pip of ours."""
    fresh()
    done("char_body", last("char_body"))
    before = snapshot()
    with link_fails():
        st = do("char_body", last("char_body"))
    assert "the link fails" in st, f"the error is not on the status line: {st!r}"
    unchanged(before, "after the failed body build")
    done("char_body", last("char_body"))
    pips = [o.name for o in bpy.data.objects if o.name.startswith(ch.BODY) and o.name not in ch.EYES]
    assert pips == [ch.BODY] and kit.mine(bpy.data.objects[ch.BODY]), f"after the page: {pips}"


def replace_with_library_mesh():
    """Our Pip given a mesh linked from a library (File > Link, then the mesh picked in the Object Data tab), which
    cannot be renamed: a rebuild of the body that fails (char_body's last page) leaves the old Pip with its own name
    and nothing of the build, so the scene is as it was. The page then works, leaving one Pip of ours."""
    fresh()
    lib = os.path.join(OUT, "library_mesh.blend")
    me = bpy.data.meshes.new("Library Body")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=0.5)
    bm.to_mesh(me)
    bm.free()
    bpy.data.libraries.write(lib, {me}, fake_user=True)
    bpy.data.meshes.remove(me)
    done("char_body", last("char_body"))
    with bpy.data.libraries.load(lib, link=True) as (_src, dst):
        dst.meshes = ["Library Body"]
    bpy.data.objects[ch.BODY].data = dst.meshes[0]
    before = snapshot()
    with build_fails(ch, "_mods"):
        st = do("char_body", last("char_body"))
    assert "the build fails" in st, f"the error is not on the status line: {st!r}"
    unchanged(before, "after the failed body build")
    done("char_body", last("char_body"))
    pips = [o.name for o in bpy.data.objects if o.name.startswith(ch.BODY) and o.name not in ch.EYES]
    assert pips == [ch.BODY] and kit.mine(bpy.data.objects[ch.BODY]), f"after the page: {pips}"


# -- binding Pip again -----------------------------------------------------------------------------------------------
def pip_bound(where):
    """Pip bound to our Pip Rig (its binding layer on, parented to it, an Armature modifier using it), with one vertex
    group per deforming bone."""
    obs = bpy.data.objects
    pip, rig = obs.get(ch.BODY), obs.get(ch.RIG)
    assert pip is not None and rig is not None and ch.is_bound(pip, rig), f"{where}: Pip is not bound to Pip Rig"
    deform = {b.name for b in rig.data.bones if b.use_deform}
    groups = {g.name for g in pip.vertex_groups}
    assert groups == deform, f"{where}: not one vertex group per deforming bone ({sorted(groups ^ deform)})"


def skin_pages_after_partial_rig():
    """Pip bound (char_skin's last page), then the rig as an early page of the bones tutorial leaves it (pages 2, 3
    and 5: no arms yet): the skin tutorial's pages 4, 7 and 11 each bind Pip again (see pip_bound)."""
    fresh()
    done("char_skin", last("char_skin"))
    path = reopen("bound")
    bad = []
    for rig_page in (2, 3, 5):
        for skin_page in (4, 7, 11):
            where = f"char_rig page {rig_page}, then char_skin page {skin_page}"
            load(path)
            done("char_rig", rig_page)
            st = do("char_skin", skin_page)
            try:
                assert works(st), f"{where}: {st}"
                pip_bound(where)
            except AssertionError as e:
                bad.append(str(e))
    assert not bad, f"{len(bad)} of 9: " + "; ".join(bad)


def full_rig(where):
    """Our Pip Rig has every bone of the finished rig (character.all_bones)."""
    rig = bpy.data.objects.get(ch.RIG)
    have = set(rig.data.bones.keys()) if rig is not None and rig.type == "ARMATURE" else set()
    missing = [n for n, *_r in ch.all_bones() if n not in have]
    assert kit.mine(rig) and not missing, f"{where}: the rig lacks {missing}"


def bound_pages_after_partial_rig():
    """The other pages that bind Pip, after an early page of the bones tutorial (a rig with no arms yet): with Pip bound
    before (char_skin's last page, then char_rig page 3), char_body's last page and char_paint page 6, the eyes back
    on the head bone; in a new file, after char_rig page 5, char_props page 4 and char_cloth page 2. Each works and
    binds Pip (see pip_bound) to the finished rig, built again (character.rig)."""
    fresh()
    done("char_skin", last("char_skin"))
    path = reopen("bound_before")
    bad = []
    for key, page, rig_page, start in (("char_body", last("char_body"), 3, path), (char_paint.KEY, 6, 3, path),
                                       (char_props.KEY, 4, 5, None), ("char_cloth", 2, 5, None)):
        where = f"char_rig page {rig_page}, then {key} page {page}"
        if start:
            load(start)
        else:
            fresh()
        done("char_rig", rig_page)
        st = do(key, page)
        try:
            assert works(st), f"{where}: {st}"
            pip_bound(where)
            full_rig(where)
            rig = bpy.data.objects[ch.RIG]
            assert not start or all(on_head(bpy.data.objects[n], rig) for n in ch.EYES), \
                f"{where}: the eyes are not on the head bone"
        except AssertionError as e:
            bad.append(str(e))
    assert not bad, f"{len(bad)} of 4: " + "; ".join(bad)


def our_rig_finished_in_edit_mode():
    """Our rig from the bones tutorial's page 2 (one bone, left in Edit Mode), finished by hand as its later pages say,
    with a bone of yours added, and still in Edit Mode: the skin tutorial's page 3 binds Pip to that same rig, your
    bone kept. It has every bone: they are read as they are in Edit Mode (character.bones), not as they were when Edit
    Mode began, so it is not built again as unfinished (character.rig)."""
    fresh()
    done("char_body", last("char_body"))
    done("char_rig", 2)
    rig = bpy.data.objects[ch.RIG]
    assert rig.mode == "EDIT" and len(rig.data.bones) == 1, f"set up: {rig.mode}, {len(rig.data.bones)} bones"
    rig["my_note"] = "finished by hand"
    eb = rig.data.edit_bones
    for name, head, tail, _parent, _connect, deform in ch.all_bones():
        b = eb.get(name) or eb.new(name)
        b.head, b.tail, b.use_deform = head, tail, deform
    for name, _head, _tail, parent, connect, _deform in ch.all_bones():
        if parent:
            eb[name].parent = eb[parent]
            eb[name].use_connect = connect
    mine = eb.new("my_tail")
    mine.head, mine.tail, mine.parent, mine.use_deform = (0, 0.1, 0.44), (0, 0.3, 0.3), eb["hips"], False
    done("char_skin", 3)
    rig = bpy.data.objects[ch.RIG]
    assert rig.get("my_note") == "finished by hand", "the rig you finished by hand was built again"
    assert "my_tail" in rig.data.bones, f"your bone is gone: {sorted(rig.data.bones.keys())}"
    assert [o.name for o in bpy.data.objects if o.type == "ARMATURE"] == [ch.RIG], "more than one rig"
    pip_bound("char_skin page 3")


def your_rig_by_hand():
    """A Pip Rig of yours with the bones tutorial's bones made by hand up to its Symmetrize page: the .L side only."""
    yours = bpy.data.objects.new(ch.RIG, bpy.data.armatures.new("Your Rig"))
    bpy.context.scene.collection.objects.link(yours)

    def bones(a):
        for name, head, tail, _parent, _connect, deform in ch.BONES:
            b = a.edit_bones.new(name)
            b.head, b.tail, b.use_deform = head, tail, deform
        for name, _head, _tail, parent, _connect, _deform in ch.BONES:
            if parent:
                a.edit_bones[name].parent = a.edit_bones[parent]
    ch.edit_rig(yours, bones)
    return yours


def binding_your_rig_without_bones():
    """Our Pip bound to a Pip Rig of yours that has only the .L side (see your_rig_by_hand; the skin tutorial's page
    3): page 7, whose fix needs thigh.R, says which bones it needs and changes nothing, as that is checked before Pip is
    taken apart (char_skin.ready)."""
    fresh()
    done("char_body", last("char_body"))
    yours = your_rig_by_hand()
    done("char_skin", 3)
    assert ch.is_bound(bpy.data.objects[ch.BODY], yours), "set up: Pip is not bound to your rig"
    before = snapshot()
    st = do("char_skin", 7)
    assert not works(st) and "thigh.R" in st, f"page 7: {st!r}"
    unchanged(before, "after page 7")


def your_rig_without_legs():
    """A Pip Rig of yours as your_rig_by_hand makes it, without thigh.L, shin.L and foot.L."""
    yours = your_rig_by_hand()

    def no_legs(a):
        for name in ("foot.L", "shin.L", "thigh.L"):
            a.edit_bones.remove(a.edit_bones[name])
    ch.edit_rig(yours, no_legs)
    return yours


def binding_your_rig_without_legs():
    """Our Pip bound to a Pip Rig of yours without legs (see your_rig_without_legs; the skin tutorial's page 3): page
    6, which shows thigh.L's weights, says your rig needs thigh.L and changes nothing, as that is checked before Pip is
    taken apart (char_skin.ready)."""
    fresh()
    done("char_body", last("char_body"))
    yours = your_rig_without_legs()
    done("char_skin", 3)
    assert ch.is_bound(bpy.data.objects[ch.BODY], yours), "set up: Pip is not bound to your rig"
    before = snapshot()
    st = do("char_skin", 6)
    assert not works(st) and yours.name in st and "thigh.L" in st, f"page 6: {st!r}"
    unchanged(before, "after page 6")


def your_rig_bones_added_in_edit_mode():
    """A Pip Rig of yours without legs (see your_rig_without_legs), its thighs then added in Edit Mode with Deform on,
    and still in Edit Mode: the skin tutorial's page 7, whose fix needs them, binds Pip to it. Bones added in Edit Mode
    reach the rig's bones only when it leaves Edit Mode, so they are read as they are now (character.bones)."""
    fresh()
    done("char_body", last("char_body"))
    yours = your_rig_without_legs()
    kit.show(yours, mode="EDIT")
    eb = yours.data.edit_bones
    for name, head, tail, parent, _connect, _deform in ch.all_bones(["thigh.L"]):
        b = eb.new(name)
        b.head, b.tail, b.parent, b.use_deform = head, tail, eb[parent], True
    assert yours.mode == "EDIT" and "thigh.R" not in yours.data.bones, "set up: the thighs are not edit bones alone"
    done("char_skin", 7)
    pip_bound("char_skin page 7")


def binding_says_why_nothing_bound():
    """When Ctrl + P > With Automatic Weights binds nothing (as when Pip cannot be selected; made so here), the skin
    tutorial's pages 3 and 11 say so on the status line, not 'Done.' or an empty 'Could not do it: '."""
    real = char_skin._auto_weights
    for page in (3, last("char_skin")):
        fresh()
        char_skin._auto_weights = lambda o, rig: None
        try:
            st = do("char_skin", page)
        finally:
            char_skin._auto_weights = real
        assert not works(st) and "could not be selected" in st, f"page {page}: {st!r}"


def binding_says_what_to_put_right():
    """A bone the skin tutorial's page 6 needs (thigh.L) with its Deform unticked, on our rig (char_skin's last page
    first) or on a Pip Rig of yours (see your_rig_by_hand, Pip bound to it on page 3): the page names the bone and says
    where Deform is ticked (the Properties editor's Bone tab), our rig is not called yours, and nothing changes
    (char_skin.ready). With our rig in Edit Mode, Deform unticked there, the steps fit Edit Mode (no Ctrl + Tab, which
    opens the mode pie there) and the rig stays in it."""
    for whose in ("ours", "yours", "ours in Edit Mode"):
        fresh()
        if whose == "yours":
            done("char_body", last("char_body"))
            rig = your_rig_by_hand()
            done("char_skin", 3)
        else:
            done("char_skin", last("char_skin"))
            rig = bpy.data.objects[ch.RIG]
        if whose == "ours in Edit Mode":
            vl = bpy.context.view_layer
            for o in vl.objects:
                o.select_set(False)
            rig.select_set(True)
            vl.objects.active = rig
            bpy.ops.object.mode_set(mode="EDIT")
            rig.data.edit_bones["thigh.L"].use_deform = False
        else:
            rig.data.bones["thigh.L"].use_deform = False
        before = snapshot()
        st = do("char_skin", 6)
        assert not works(st) and "thigh.L" in st and ch.RIG in st and "Bone tab" in st, f"{whose}: {st!r}"
        assert whose == "yours" or "your rig" not in st, f"our rig is called yours: {st!r}"
        assert whose != "ours in Edit Mode" or ("Edit Mode" in st and "Ctrl + Tab" not in st
                                                and rig.mode == "EDIT"), f"{whose}: {st!r}, the rig in {rig.mode}"
        unchanged(before, f"{whose}: after page 6")


# -- the bake: what it needs is checked first, and Outliner switches do not stop it ----------------------------------
def bake_without_cycles():
    """The paint tutorial's bake page with the Cycles add-on switched off (Edit > Preferences > Add-ons) and no bake
    kept from earlier in the session: the page says the bake needs Cycles and changes nothing, as that is checked before
    Pip is taken apart (char_paint.ready). With Cycles on again, it bakes and Pip is bound."""
    fresh()
    done("char_skin", last("char_skin"))
    tp.forget()                                 # (a bake kept for the session needs no Cycles)
    bpy.ops.preferences.addon_disable(module="cycles")
    try:
        before = snapshot()
        st = do(char_paint.KEY, char_paint.BAKE)
        assert not works(st) and "Cycles" in st, f"without Cycles: {st!r}"
        unchanged(before, "after the bake page without Cycles")
    finally:
        bpy.ops.preferences.addon_enable(module="cycles")
    done(char_paint.KEY, char_paint.BAKE)
    pip_bound("the bake page with Cycles on again")


def bake_with_switches_off():
    """The bake page, no bake kept from earlier, with what it bakes from or onto switched off in the Outliner: the
    Character collection off for renders (Disable in Renders), Pip Sculpt unselectable (its own Disable Selection), or
    Pip Sculpt moved into a collection of yours whose eye is closed. It bakes all the same (character.at_hand), Pip is
    bound, and what you switched off stays off."""
    def renders():
        c = bpy.data.collections[ch.COLL]
        c.hide_render = True
        return lambda: c.hide_render

    def select():
        s = cs.final()[0]
        s.hide_select = True
        return lambda: s.hide_select

    def eye():
        s = cs.final()[0]
        yours = your_collection("My Sculpts")
        for c in list(s.users_collection):
            c.objects.unlink(s)
        yours.objects.link(s)
        layer(yours).hide_viewport = True
        return lambda: layer(yours).hide_viewport
    bad = []
    for what, switch in (("Character off for renders", renders), ("Pip Sculpt unselectable", select),
                         ("Pip Sculpt in a collection of yours, its eye closed", eye)):
        fresh()
        done("char_skin", last("char_skin"))
        tp.forget()
        still_off = switch()
        bpy.context.view_layer.update()
        st = do(char_paint.KEY, char_paint.BAKE)
        try:
            assert works(st), f"{what}: {st}"
            pip_bound(what)
            img = kit.ours(bpy.data.images, char_paint.NORMAL_IMAGE)
            assert img is not None and img.get("pip_bake") is not None, f"{what}: nothing was baked"
            assert still_off(), f"{what}: it was switched on again"
        except AssertionError as e:
            bad.append(str(e))
    assert not bad, f"{len(bad)} of 3: " + "; ".join(bad)


# -- saving images ---------------------------------------------------------------------------------------------------
def pixels(img):
    px = np.empty(len(img.pixels), np.float32)
    img.pixels.foreach_get(px)
    return px


def file_pixels(path):
    img = bpy.data.images.load(path)
    try:
        return pixels(img)
    finally:
        bpy.data.images.remove(img)


def same(a, b):
    return a is not None and b is not None and a.shape == b.shape and float(np.abs(a - b).max()) < 0.6 / 255


def image_state(img):
    pf = img.packed_file
    return dict(source=img.source, filepath=img.filepath_raw, format=img.file_format, dirty=img.is_dirty,
                packed=hashlib.md5(pf.data).hexdigest() if pf is not None else None,
                colour_space=img.colorspace_settings.name, size=tuple(img.size),
                pixels=hashlib.md5(pixels(img).tobytes()).hexdigest())


# (the paint page that leaves the image, its button, the image, packed then, painted again before saving)
PAINTED = [(char_paint.FACE, "Save the Painted Image", char_paint.COLOUR, False, False),
           (char_paint.SAVE, "Save the Painted Image", char_paint.COLOUR, True, True),
           (char_paint.BAKE, "Save the Normal Map", char_paint.NORMAL_IMAGE, True, False)]


def save_painted_images():
    """Save the Painted Image and Save the Normal Map work as Image > Save As: the PNG holds the pixels, the image
    reads from it from then on and is no longer unsaved, its colour space is kept, a packed one stays packed with
    the pixels as they are now. Saved and opened again, the file shows them."""
    for page, label, name, packed, again in PAINTED:
        where = f"{label} after page {page}"
        fresh()
        done(char_paint.KEY, page)
        kit.object_mode()
        img = kit.ours(bpy.data.images, name)
        space = img.colorspace_settings.name
        assert (img.packed_file is not None) == packed, f"{where}: set up packed {img.packed_file is not None}"
        if again:                               # (a stroke since the page: the image is unsaved again)
            px = pixels(img).reshape(img.size[1], img.size[0], 4)
            px[100:180, 100:400, :3] = (0.9, 0.1, 0.6)
            img.pixels.foreach_set(px.ravel())
            img.update()
        want = pixels(img)
        st = press(char_paint.KEY, label)
        assert works(st), f"{where}: {st}"
        png = os.path.normpath(os.path.join(OUT, "Pip", "pip_normal.png" if name == char_paint.NORMAL_IMAGE
                                            else "pip_colour.png"))
        assert os.path.isfile(png) and same(file_pixels(png), want), f"{where}: the PNG does not hold the pixels"
        assert img.source == "FILE" and os.path.normpath(bpy.path.abspath(img.filepath_raw)) == png, \
            f"{where}: the image does not read from the PNG (source {img.source}, path {img.filepath_raw!r})"
        assert not img.is_dirty, f"{where}: the image is still unsaved"
        assert (img.packed_file is not None) == packed, f"{where}: packed {img.packed_file is not None}"
        if packed:
            pp = os.path.join(OUT, "packed.png")
            with open(pp, "wb") as f:
                f.write(img.packed_file.data)
            assert same(file_pixels(pp), want), f"{where}: the packed data is not the pixels as they are now"
        assert img.colorspace_settings.name == space and same(pixels(img), want), f"{where}: the image changed"
        reopen("painted")
        img = bpy.data.images.get(name)
        assert img is not None and same(pixels(img), want), f"{where}: saved and opened again, the pixels are lost"
        assert img.colorspace_settings.name == space, f"{where}: opened again, {img.colorspace_settings.name}"


@contextlib.contextmanager
def watching_saves(seen):
    """Note the state of each image kit.save_image is given, before and after, and its pixels."""
    real = kit.save_image

    def watching(image, filename, *a, **k):
        before = image_state(image)
        path = real(image, filename, *a, **k)
        seen.append((image.name, before, image_state(image), path, pixels(image)))
        return path
    kit.save_image = watching
    try:
        yield
    finally:
        kit.save_image = real


# (tutorial, button): the drawings and the palette saved for you to load by hand
DRAWINGS = [("kitchen_oven", "Save the Reference Image"), ("kitchen_fridge", "Save the Reference Image"),
            ("kitchen_teapot", "Save the Reference Image"), ("kitchen_bowl", "Save the Reference Image"),
            ("kitchen_knife", "Save the Reference Image"), ("kitchen_succulent", "Save the Reference Image"),
            ("room_box", "Save the Palette Image")]


def save_drawings_as_copies():
    """The drawings and the palette saved for you to load by hand are written as copies: the image in Blender is left
    exactly as it was (source, file path, packed data, unsaved or not, pixels), the PNG holds its pixels, and saved and
    opened again the file still has the image as it was. An unsaved image of yours given to kit.save_image is left as
    it was too."""
    fresh()
    img = kit.new_data(bpy.data.images, "Hand Painted", 64, 32, alpha=True)
    px = np.random.default_rng(1).random(64 * 32 * 4).astype(np.float32)
    px[3::4] = 1.0
    img.pixels.foreach_set(px)
    img.update()
    before = image_state(img)
    path = kit.save_image(img, "hand_painted.png")
    after = image_state(img)
    assert before == after, f"an unsaved image: changed {[k for k in before if before[k] != after[k]]}"
    assert same(file_pixels(path), px), "an unsaved image: the PNG does not hold its pixels"
    for key, label in DRAWINGS:
        fresh()
        seen = []
        with watching_saves(seen):
            st = press(key, label)
        assert works(st) and seen, f"{key}, {label}: {st}"
        name, before, after, path, want = seen[0]
        assert before == after, f"{key}: the image changed: {[k for k in before if before[k] != after[k]]}"
        assert same(file_pixels(path), want), f"{key}: the PNG does not hold the image's pixels"
        bpy.data.images[name].use_fake_user = True      # (made only for the button: unused, it would not be saved)
        reopen("drawing")
        img = bpy.data.images[name]
        assert (img.source, img.packed_file is not None) == (before["source"], before["packed"] is not None) \
            and same(pixels(img), want), f"{key}: saved and opened again, the image is not as it was"


def paint_pages_after_png_deleted():
    """Save the Painted Image, then its PNG deleted while Blender is open (or the file's paths made relative): the
    later paint pages still pack the painted image, from the pixels it shows, and saved and opened again the file
    shows them (char_paint)."""
    for page, relative in ((char_paint.SAVE, False), (char_paint.LAST, False), (char_paint.SAVE, True)):
        where = f"page {page}" + (", paths relative" if relative else "")
        fresh()
        done(char_paint.KEY, char_paint.FACE)
        st = press(char_paint.KEY, "Save the Painted Image")
        assert works(st), st
        if relative:                            # (File > External Data > Make Paths Relative, the file saved)
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "relative.blend"), check_existing=False)
            bpy.ops.file.make_paths_relative()
        want = pixels(kit.ours(bpy.data.images, char_paint.COLOUR))
        png = os.path.join(OUT, "Pip", "pip_colour.png")
        if os.path.isfile(png):
            os.remove(png)
        st = do(char_paint.KEY, page)
        assert works(st), f"{where}, the PNG deleted: {st}"
        img = kit.ours(bpy.data.images, char_paint.COLOUR)
        assert img.packed_file is not None and same(pixels(img), want), f"{where}: not packed as painted"
        reopen("packed")
        img = kit.ours(bpy.data.images, char_paint.COLOUR)
        assert img is not None and img.size[0] and same(pixels(img), want), f"{where}: opened again, not as painted"


# -- collections switched off in the Outliner --------------------------------------------------------------------
# The pages the switched-off collections are tried on, each Do It for Me pressed after the page before it, as you
# would: one page of each kind of work in every group, so that each way a page can trip over a collection that is off
# is met. (tutorial, page): why that page.
SWEEP = [("room_sofa", 11),         # builds its pieces in its collection (Study Room)
         ("basics_bevel", 11),      # the same, in Modelling Basics
         ("kitchen_table", 8),      # the same, in Kitchen
         ("char_body", 2),          # Edit Mode on Pip, which must be active
         ("char_rig", 3),           # rebuilds the rig round what hangs on it (kit.replace), then Edit Mode
         ("char_skin", 4),          # binds Pip to the rig: both have to be selectable and evaluated
         ("char_props", 6),         # Pose Mode on a rig it only needs (kit.need)
         ("char_sculpt", 11)]       # after page 9's Sculpt Mode: Pip kept that mode when its collection went off


def switch_off(c, state):
    """Switch the tutorial's collection `c` off in the Outliner: exclude (its checkbox), eye, disable (Disable in
    Viewports), nested (it is put inside a collection of yours, then that is excluded) or moved (our objects in it are
    moved into a collection of yours, then that is excluded). Returns the collection switched off."""
    if state == "exclude":
        layer(c).exclude = True
    elif state == "eye":
        layer(c).hide_viewport = True
    elif state == "disable":
        c.hide_viewport = True
    elif state == "nested":
        yours = your_collection("Projects")
        scene = bpy.context.scene
        if c.name in scene.collection.children:
            scene.collection.children.unlink(c)
        yours.children.link(c)
        layer(yours).exclude = True
        c = yours
    elif state == "moved":
        c = into_excluded([o for o in c.objects if kit.mine(o)])
    bpy.context.view_layer.update()
    return c


def page_with_collection_off(key, page, state):
    """Do It for Me on `page`, after the page before it, with the tutorial's collection switched off (`state`). The
    page must work and end in its mode, its active object in the view layer and shown. Unless our objects were moved
    into a collection of yours (they stay where you put them), the collection the page works in must be switched on
    again, the status line must name what was switched, and a last page must pass the tutorial's check(). Returns the
    problems."""
    mod = MODS[key]
    fresh()
    done(key, max((i + 1 for i, p in enumerate(mod.PAGES[:page - 1]) if p.get("do")), default=page))
    coll = bpy.data.collections[COLLECTION[GROUP[key]]]
    off = switch_off(coll, state)
    st = do(key, page)
    if not works(st):
        return [st]
    problems = []
    want = mod.PAGES[page - 1].get("mode", "OBJECT")
    if not bpy.context.mode.startswith(want.split("_")[0]):
        problems.append(f"ends in {bpy.context.mode}, not {want}")
    vl = bpy.context.view_layer
    act = vl.objects.active
    if act is not None and not (act.name in vl.objects and act.visible_get()):
        problems.append(f"its active object {act.name} is not shown")
    if state == "moved":                        # (left where you put them: the tutorial's check() would object)
        return problems
    if not on(coll):
        problems.append(f"{coll.name} is still switched off")
    if f"'{off.name}'" not in st:
        problems.append(f"the status line does not say {off.name} was switched on ({st!r})")
    if page == last(key):
        tutorials.state.update(tutorial=key)
        try:
            mod.check()
        except Exception as e:                  # noqa: BLE001
            problems.append(f"check() {e!r}")
    return problems


def sweep(state):
    bad = [f"{key} page {page}: " + ", ".join(problems) for key, page in SWEEP
           for problems in [page_with_collection_off(key, page, state)] if problems]
    assert not bad, f"{len(bad)} of {len(SWEEP)} pages: " + "; ".join(bad)


def excluded_collection():
    """The tutorial's collection excluded from the view layer (its checkbox): see page_with_collection_off."""
    sweep("exclude")


def eye_hidden_collection():
    """The tutorial's collection hidden by its eye: see page_with_collection_off."""
    sweep("eye")


def disabled_collection():
    """The tutorial's collection disabled in viewports (its screen icon): see page_with_collection_off."""
    sweep("disable")


def nested_in_excluded_collection():
    """The tutorial's collection inside a collection of yours that is excluded: see page_with_collection_off."""
    sweep("nested")


def ours_moved_to_excluded_collection():
    """Our objects moved into a collection of yours that is excluded: the pages work, each ends in its mode with its
    active object shown (see page_with_collection_off)."""
    sweep("moved")


def pip_moved_to_excluded_collection():
    """Pip alone moved into a collection of yours that is excluded (the rig still in Character): the last pages of
    the props and cloth tutorials bring Pip back into the view layer, so the dress collides with it and each
    tutorial's check() passes (character.bound)."""
    for key in ("char_props", "char_cloth"):
        fresh()
        done(key, last(key))
        into_excluded([bpy.data.objects[ch.BODY]])
        done(key, last(key))
        assert ch.BODY in bpy.context.view_layer.objects, f"{key}: Pip is not in the view layer"
        tutorials.state.update(tutorial=key)
        MODS[key].check()


def unselectable_collection():
    """The Character collection made unselectable (Disable Selection: its arrow, which the funnel's Restriction
    Toggles show): binding Pip (char_skin page 4, after page 3) still binds it (see pip_bound), Character is selectable
    again, and the status line says so."""
    fresh()
    done("char_skin", 3)
    coll = bpy.data.collections[ch.COLL]
    coll.hide_select = True
    st = do("char_skin", 4)
    assert works(st), f"page 4: {st}"
    pip_bound("page 4")
    assert not coll.hide_select, "Character is still unselectable"
    assert f"'{coll.name}'" in st, f"the status line does not say Character was made selectable: {st!r}"


# -- an object left in Sculpt Mode or Edit Mode, then switched off ---------------------------------------------------
SCULPT_CALLS = ("object.mode_set", "object.multires_", "object.voxel_remesh", "sculpt.")


def not_evaluated_in_sculpt_mode():
    """Objects in Sculpt Mode that Blender does not evaluate now (looked up without evaluating anything)."""
    dg = bpy.context.view_layer.depsgraph
    return [o.name for o in bpy.data.objects if o.type == "MESH" and o.mode == "SCULPT" and o.evaluated_get(dg) == o]


class _GuardedOps:
    """bpy.ops, refusing a call that would harm Blender: refuse(name, o) says why operator `name` ('object.mode_set')
    must not run on the active object `o`, or returns None. Refused calls are listed in `refused`."""

    def __init__(self, real, refuse):
        self.real, self.refuse, self.refused = real, refuse, []

    def __getattr__(self, mod):
        guard = self

        class Sub:
            def __getattr__(self, func):
                op = getattr(getattr(guard.real, mod), func)
                name = f"{mod}.{func}"

                def call(*a, **k):
                    o = bpy.context.object
                    why = guard.refuse(name, o) if o is not None else None
                    if why:
                        guard.refused.append(f"bpy.ops.{name} on {o.name}")
                        raise RuntimeError(f"refused bpy.ops.{name}: {o.name} {why}")
                    return op(*a, **k)
                call.poll, call.idname = op.poll, op.idname
                return call
        return Sub()


def freed_levels(name, o):
    """An operator that works on sculpt data (SCULPT_CALLS) on an object in Sculpt Mode that Blender does not evaluate:
    Blender has freed its Multires levels, and the call would read them (see sculpt_mode_with_collection_off)."""
    if name.startswith(SCULPT_CALLS) and o.name in not_evaluated_in_sculpt_mode():
        return "is in Sculpt Mode and not evaluated"
    return None


@contextlib.contextmanager
def guarded_ops(refuse=freed_levels):
    real = bpy.ops
    bpy.ops = _GuardedOps(real, refuse)
    try:
        yield bpy.ops
    finally:
        bpy.ops = real


def evaluated_again():
    """After a case: every object left in Sculpt Mode and not evaluated is linked into the scene's own collection
    (never off) and switched on, evaluated, and taken out of Sculpt Mode with the real operator, so that nothing reads
    its freed levels later (the next fresh(), or quitting)."""
    vl = bpy.context.view_layer
    left = [bpy.data.objects[n] for n in not_evaluated_in_sculpt_mode()]
    for o in left:
        if o.name not in bpy.context.scene.collection.objects:
            bpy.context.scene.collection.objects.link(o)
        o.hide_viewport = False
    vl.update()
    for o in left:
        vl.objects.active = o
        bpy.ops.object.mode_set(mode="OBJECT")


def move_to_yours(o, name="Mine"):
    """Move object `o` into a collection of yours called `name`."""
    yours = your_collection(name)
    for c in list(o.users_collection):
        c.objects.unlink(o)
    yours.objects.link(o)
    return yours


def nest_character(name="Projects"):
    """Put Character inside a collection of yours."""
    c, yours, scene = bpy.data.collections[ch.COLL], your_collection(name), bpy.context.scene
    if c.name in scene.collection.children:
        scene.collection.children.unlink(c)
    yours.children.link(c)
    return yours


def sculpt_mode_with_collection_off():
    """Pip Sculpt left in Sculpt Mode (char_sculpt page 9), then switched off so that Blender stops evaluating it and
    frees its Multires levels; then a page. Taking it out of Sculpt Mode, or reshaping it, then read the freed levels:
    Blender grew to many GB and crashed. Each page must get it evaluated first (kit.object_mode, kit.evaluated,
    char_sculpt.sculpt), work, say on the status line what it switched on, leave nothing in Sculpt Mode that Blender
    does not evaluate, and pass the tutorial's check() on its last page. While the page runs, those calls are refused
    on an object Blender does not evaluate (see guarded_ops), so a broken tree fails here instead of growing Blender."""
    sculpt = lambda: bpy.data.objects[cs.NAME]        # noqa: E731
    character = lambda: bpy.data.collections[ch.COLL]    # noqa: E731
    cases = [  # (what is switched off, tutorial, page, what the status line names)
        ("Character disabled in viewports; another tutorial's page",
         lambda: setattr(character(), "hide_viewport", True), "room_sofa", 11, "'Character'"),
        ("Character inside a collection of yours that is disabled; a character page",
         lambda: setattr(nest_character(), "hide_viewport", True), "char_body", 2, "'Projects'"),
        ("Pip Sculpt alone in a collection of yours that is disabled",
         lambda: setattr(move_to_yours(sculpt()), "hide_viewport", True), "char_sculpt", 11, "'Mine'"),
        ("Pip in a collection of yours, Character disabled",
         lambda: (move_to_yours(bpy.data.objects[ch.BODY]), setattr(character(), "hide_viewport", True)),
         "char_sculpt", 11, "'Character'"),
        ("Pip Sculpt alone in a collection of yours that is excluded",
         lambda: setattr(layer(move_to_yours(sculpt())), "exclude", True), "char_sculpt", 11, "'Mine'"),
        ("Pip Sculpt disabled in viewports itself",
         lambda: setattr(sculpt(), "hide_viewport", True), "char_sculpt", 11, f"'{cs.NAME}'"),
    ]
    bad = []
    for what, switch, key, page, named in cases:
        fresh()
        done("char_sculpt", 9)
        switch()
        bpy.context.view_layer.update()
        assert not_evaluated_in_sculpt_mode() == [cs.NAME], f"{what}: {not_evaluated_in_sculpt_mode()}"
        with guarded_ops() as ops:
            st = do(key, page)
        problems = list(ops.refused)
        if not works(st):
            problems.append(st)
        elif named not in st:
            problems.append(f"the status line does not name {named}: {st!r}")
        if not_evaluated_in_sculpt_mode():
            problems.append(f"left in Sculpt Mode, not evaluated: {not_evaluated_in_sculpt_mode()}")
        o = sculpt()
        if o.mode != "OBJECT" or not o.evaluated_get(bpy.context.evaluated_depsgraph_get()).is_evaluated:
            problems.append(f"{cs.NAME} ends in {o.mode}, evaluated: "
                            f"{o.evaluated_get(bpy.context.evaluated_depsgraph_get()).is_evaluated}")
        if not problems and page == last(key):
            try:
                MODS[key].check()
            except Exception as e:              # noqa: BLE001
                problems.append(f"check() {e!r}")
        if problems:
            bad.append(f"{what} ({key} page {page}): " + "; ".join(problems))
        evaluated_again()
    assert not bad, f"{len(bad)} of {len(cases)}: " + " | ".join(bad)


def mode_named_when_switched_on():
    """Pip left in Edit Mode (char_body page 2), then switched off so that Blender stops evaluating it (Character
    disabled in viewports, or Pip's own Disable in Viewports): a page of another tutorial, which only takes Pip out of
    Edit Mode, switches it on again, and the status line names what it switched on and the mode it took Pip out of."""
    for what, switch, key, page, named in (
            ("Character disabled", lambda: setattr(bpy.data.collections[ch.COLL], "hide_viewport", True),
             "room_sofa", 2, f"'{ch.COLL}'"),
            ("Pip disabled", lambda: setattr(bpy.data.objects[ch.BODY], "hide_viewport", True),
             "kitchen_table", 2, f"'{ch.BODY}'")):
        fresh()
        done("char_body", 2)
        assert bpy.data.objects[ch.BODY].mode == "EDIT", f"{what}: set up: Pip is not in Edit Mode"
        switch()
        bpy.context.view_layer.update()
        st = done(key, page)
        assert bpy.data.objects[ch.BODY].mode == "OBJECT", f"{what}, {key} page {page}: Pip is still in Edit Mode"
        assert named in st and "Edit Mode" in st, \
            f"{what}, {key} page {page}: the status line does not name {named} and Edit Mode: {st!r}"


def pip_named_with_mode_when_switched_on():
    """Pip left in Edit Mode (char_body page 2), then its own Disable in Viewports switched on and the Character
    collection excluded (its checkbox): a page that ticks Character again (char_rig page 2), and one that builds Pip
    again (char_body page 5, while the old Pip is renamed out of the way), switch Pip on and take it out of Edit Mode,
    and the status line names Pip, as you know it, and Edit Mode (kit._object_mode_again, kit.evaluated(leave=True))."""
    for key, page in (("char_rig", 2), ("char_body", 5)):
        fresh()
        done("char_body", 2)
        pip = bpy.data.objects[ch.BODY]
        assert pip.mode == "EDIT", f"{key} page {page}: set up: Pip is not in Edit Mode"
        pip.hide_viewport = True
        layer(bpy.data.collections[ch.COLL]).exclude = True
        bpy.context.view_layer.update()
        st = done(key, page)
        pip = bpy.data.objects[ch.BODY]
        assert pip.mode == "OBJECT" and not pip.hide_viewport, \
            f"{key} page {page}: Pip ends in {pip.mode}, disabled in viewports: {pip.hide_viewport}"
        assert f"'{ch.BODY}'" in st and "Edit Mode" in st, \
            f"{key} page {page}: the status line does not name '{ch.BODY}' and Edit Mode: {st!r}"


def paint_mode_with_screen_icon_off():
    """Pip left in Weight Paint (char_skin page 6) or Texture Paint (char_paint page 6), then Pip's own Disable in
    Viewports switched on: Blender still evaluates Pip (its eyes, parented to it, need it), but takes it out of no mode
    but Edit Mode while it is disabled. A page of another tutorial (kitchen_table page 2) switches Pip on, takes it out
    of its mode, and the status line names Pip and the mode (kit.object_mode)."""
    for key, page, mode in ((char_skin.KEY, char_skin.LOOK, "Weight Paint"),
                            (char_paint.KEY, char_paint.IMAGE, "Texture Paint")):
        fresh()
        done(key, page)
        pip = bpy.data.objects[ch.BODY]
        assert bpy.context.object == pip and pip.mode != "OBJECT", f"{key} page {page}: set up: Pip in {pip.mode}"
        pip.hide_viewport = True
        bpy.context.view_layer.update()
        st = do("kitchen_table", 2)
        assert works(st), f"{mode}, Pip disabled in viewports: {st}"
        pip = bpy.data.objects[ch.BODY]
        assert pip.mode == "OBJECT" and not pip.hide_viewport, \
            f"{mode}: Pip ends in {pip.mode}, disabled in viewports: {pip.hide_viewport}"
        assert f"'{ch.BODY}'" in st and mode in st, \
            f"{mode}: the status line does not name '{ch.BODY}' and {mode}: {st!r}"


# -- an object left in Edit Mode or Sculpt Mode, no longer active ----------------------------------------------------
def off_and_on(c):
    """Untick collection `c`'s checkbox in the Outliner, then tick it again: what was in Edit Mode or Sculpt Mode in it
    stays so, but is no longer the active object."""
    layer(c).exclude = True
    bpy.context.view_layer.update()
    layer(c).exclude = False
    bpy.context.view_layer.update()


def reach_keys():
    """The reach action's keys on Pip Rig: {(data path, index, frame): value}."""
    act = bpy.data.objects[ch.RIG].animation_data.action
    return {(fc.data_path, fc.array_index, round(k.co.x)): round(k.co.y, 4)
            for layer_ in act.layers for strip in layer_.strips for bag in strip.channelbags for fc in bag.fcurves
            for k in fc.keyframe_points}


def rig_left_in_edit_mode():
    """Blender evaluates no pose while a rig is in Edit Mode, and kit.object_mode takes only the active object out of
    its mode, so character.rig hands the rig back out of Edit Mode:
    - our rig from the bones tutorial's page 2, finished by hand in Edit Mode, then Character unticked and ticked again
      (the rig still in Edit Mode, not active): the skin tutorial's last page binds Pip to it, the eyes on its head
      bone where they were on the face;
    - our finished rig (char_props' last page) in Edit Mode, active or not: the props tutorial's page 6 keys the same
      reach as with the rig in Object Mode."""
    fresh()
    done("char_body", last("char_body"))
    done("char_rig", 2)
    rig = bpy.data.objects[ch.RIG]
    eb = rig.data.edit_bones
    for name, head, tail, _parent, _connect, deform in ch.all_bones():
        b = eb.get(name) or eb.new(name)
        b.head, b.tail, b.use_deform = head, tail, deform
    for name, _head, _tail, parent, connect, _deform in ch.all_bones():
        if parent:
            eb[name].parent = eb[parent]
            eb[name].use_connect = connect
    eyes = {n: bpy.data.objects[n].matrix_world.translation.copy() for n in ch.EYES}
    off_and_on(bpy.data.collections[ch.COLL])
    assert rig.mode == "EDIT" and bpy.context.view_layer.objects.active is not rig, "set up: not in Edit Mode alone"
    done("char_skin", last("char_skin"))
    assert rig.mode == "OBJECT", f"the rig is still in {rig.mode}"
    pip_bound("char_skin's last page")
    for n, at in eyes.items():
        e = bpy.data.objects[n]
        assert on_head(e, rig), f"{n} is not on the head bone"
        assert (e.matrix_world.translation - at).length < 1e-3, f"{n} moved from {tuple(at)}"
    keys = {}
    for how in ("object", "edit", "edit, not active"):
        fresh()
        done(char_props.KEY, last(char_props.KEY))
        rig = bpy.data.objects[ch.RIG]
        if how != "object":
            kit.show(rig, mode="EDIT", frame=False)
        if how == "edit, not active":
            off_and_on(bpy.data.collections[ch.COLL])
        done(char_props.KEY, char_props.REACH)
        keys[how] = reach_keys()
    for how in ("edit", "edit, not active"):
        diff = sorted(k for k in set(keys["object"]) | set(keys[how]) if keys["object"].get(k) != keys[how].get(k))
        assert not diff, f"rig in {how} mode: {len(diff)} keys of the reach differ, e.g. {diff[:2]}"


def pip_and_sculpt_left_in_a_mode():
    """Pip or Pip Sculpt left in Edit Mode while not active (put in it, then Character unticked and ticked again):
    - Pip, bound (the props tutorial's last page): that page, done again, takes it out of Edit Mode, so that it is
      posed with the rig, and its check() passes (character.bound);
    - Pip Sculpt (the sculpt tutorial's last page; then the paint tutorial's page 9): the bake page bakes the same
      normal map as with Pip Sculpt in Object Mode, its Multires levels included (char_paint._source)."""
    fresh()
    done(char_props.KEY, last(char_props.KEY))
    pip = bpy.data.objects[ch.BODY]
    kit.show(pip, mode="EDIT", frame=False)
    off_and_on(bpy.data.collections[ch.COLL])
    assert pip.mode == "EDIT" and bpy.context.view_layer.objects.active is not pip, "set up: Pip not in Edit Mode alone"
    done(char_props.KEY, last(char_props.KEY))
    assert pip.mode == "OBJECT", f"Pip is still in {pip.mode}"
    tutorials.state.update(tutorial=char_props.KEY)
    char_props.check()
    baked = {}
    for how in ("object", "edit, not active"):
        fresh()
        done("char_sculpt", last("char_sculpt"))
        done(char_paint.KEY, char_paint.BAKE - 1)
        sculpt = bpy.data.objects[cs.NAME]
        if how != "object":
            kit.show(sculpt, mode="EDIT", frame=False)
            off_and_on(bpy.data.collections[ch.COLL])
            assert sculpt.mode == "EDIT" and bpy.context.view_layer.objects.active is not sculpt, "set up"
        done(char_paint.KEY, char_paint.BAKE)
        assert sculpt.mode == "OBJECT", f"{how}: Pip Sculpt is still in {sculpt.mode}"
        baked[how] = pixels(kit.ours(bpy.data.images, char_paint.NORMAL_IMAGE))
    diff = float(np.abs(baked["object"] - baked["edit, not active"]).max())
    assert diff < 0.01, f"the normal map baked from Pip Sculpt left in Edit Mode differs (by {diff:.3f})"


def reshape_in_edit_mode(name, o):
    """Multires > Reshape on an object in Edit Mode: it crashes Blender there (see guarded_ops)."""
    if name == "object.multires_reshape" and o.mode == "EDIT":
        return "is in Edit Mode"
    return None


def sculpt_pages_with_sculpt_left_in_a_mode():
    """Our Pip Sculpt left in Edit Mode or Sculpt Mode while not active (put in it after the page before, then
    Character unticked and ticked again): the sculpt tutorial's pages 7 and 11 take it out first (char_sculpt.sculpt).
    Each works without reshaping it in Edit Mode (see reshape_in_edit_mode), ends in its own mode with Pip Sculpt
    active, and page 11 passes the tutorial's check()."""
    bad = []
    for mode in ("EDIT", "SCULPT"):
        for page in (7, last("char_sculpt")):
            fresh()
            done("char_sculpt", last("char_sculpt"))
            done("char_sculpt", max(p + 1 for p, pg in enumerate(MODS["char_sculpt"].PAGES[:page - 1]) if pg.get("do")))
            sculpt = bpy.data.objects[cs.NAME]
            kit.object_mode()
            kit.show(sculpt, mode=mode, frame=False)
            off_and_on(bpy.data.collections[ch.COLL])
            assert sculpt.mode == mode and bpy.context.view_layer.objects.active is not sculpt, f"set up: {mode}"
            with guarded_ops(reshape_in_edit_mode) as ops:
                st = do("char_sculpt", page)
            want = MODS["char_sculpt"].PAGES[page - 1].get("mode", "OBJECT")
            sculpt = bpy.data.objects[cs.NAME]
            problems = list(ops.refused)
            if not works(st):
                problems.append(st)
            elif sculpt.mode != want or bpy.context.view_layer.objects.active is not sculpt:
                problems.append(f"ends with {cs.NAME} in {sculpt.mode}, not {want}")
            elif page == last("char_sculpt"):
                try:
                    cs.check()
                except AssertionError as e:
                    problems.append(f"check() {e!r}")
            if problems:
                bad.append(f"{mode}, page {page}: " + "; ".join(problems))
    assert not bad, f"{len(bad)} of 4: " + " | ".join(bad)


# -- looking collections up ------------------------------------------------------------------------------------------
ROOM = room_render.ROOM


def lookup_changes_nothing():
    """kit.collection(name, create=False) only looks a collection up: a Study Room you unlinked from the scene stays
    unlinked, also when the render tutorial's check() looks for the room's parts; with none there, none is made."""
    fresh()
    done("room_shell", last("room_shell"))
    scene = bpy.context.scene
    room = bpy.data.collections[ROOM]
    scene.collection.children.unlink(room)
    bpy.context.view_layer.update()
    assert kit.collection(ROOM, create=False) == room, "the unlinked Study Room is not found"
    assert room not in scene.collection.children_recursive, "looking the Study Room up linked it into the scene"
    assert room_render.room_parts() == [], "the parts of a room outside the scene count as in the picture"
    assert room not in scene.collection.children_recursive, "room_parts() linked the Study Room into the scene"
    fresh()
    assert kit.collection(ROOM, create=False) is None and ROOM not in bpy.data.collections, "a lookup made one"


def study_room():
    fresh()
    tutorials.state.update(tutorial="room_box", status="Working...")
    for part in room_render.PARTS:
        part.final()
    return bpy.data.collections[ROOM]


def materials(room):
    return {o.name: [s.material.name if s.material else None for s in o.material_slots] for o in room.all_objects}


def colour_room_in_view_layer_only():
    """Colour the Room from the Palette colours the room's plain pieces once (pressed again, it has nothing to take
    back with Ctrl + Z). With the Study Room unlinked or excluded, or with no room, it changes and names nothing, makes
    no Palette material, and says there is nothing to colour (room_box)."""
    button = "Colour the Room from the Palette"
    room = study_room()
    was = materials(room)
    st = press("room_box", button)
    now = materials(room)
    assert st.startswith("Coloured from the palette:") and was != now, f"nothing coloured: {st!r}"
    st = press("room_box", button)
    assert st.startswith("Coloured from the palette: nothing.") and "Ctrl + Z" not in st, f"pressed again: {st!r}"
    for how in ("unlinked", "excluded"):
        room = study_room()
        if how == "unlinked":
            bpy.context.scene.collection.children.unlink(room)
        else:
            layer(room).exclude = True
        bpy.context.view_layer.update()         # (as the Outliner leaves it)
        was = materials(room)
        st = press("room_box", button)
        assert materials(room) == was, f"the room {how}: its pieces were coloured"
        named = [n for n in was if re.search(rf"(?:: |, ){re.escape(n)}(?:,|\.)", st)]
        assert not named and "Nothing to colour" in st, f"the room {how}: {st[:160]!r}"
        assert (room not in bpy.context.scene.collection.children_recursive if how == "unlinked"
                else layer(room).exclude), f"the room is no longer {how}"
    fresh()
    st = press("room_box", button)
    assert "Nothing to colour" in st and kit.ours(bpy.data.materials, "Palette") is None, f"no room: {st!r}"


# -- the kitchen's set-up page -------------------------------------------------------------------------------------
def kitchen_setup_says_what_it_switches():
    """Set up the scene for modelling (page 4) switches your own Trash and Backups as its page says, keeps what is in
    them, and the status line says what was switched and how to switch it back; nothing is said of its own."""
    for name, how in (("Trash", "checkbox"), ("Backups", "eye")):
        fresh()
        c = your_collection(name)
        thing = bpy.data.objects.new(f"My {name} Thing", bpy.data.meshes.new("my thing"))
        c.objects.link(thing)
        st = done("kitchen_setup", 4)
        assert thing.name in bpy.data.objects, f"your {name}: what was in it is gone"
        assert (layer(c).exclude if name == "Trash" else layer(c).hide_viewport and c.hide_render), \
            f"your {name}: not switched as on the page"
        assert f"'{name}'" in st and how in st, f"your {name}: the status line does not say so: {st!r}"
    fresh()
    st = done("kitchen_setup", 4)
    assert "Your own collection" not in st, f"said for its own collections: {st!r}"


# -- copies of our worlds and animations, and animations and materials of yours on our pieces --------------------------
def room_world_copy_kept():
    """A copy you make of the study room's world (World tab: the duplicate button beside its name), renamed and in
    use, is yours: when a later page of the render tutorial puts the room's world back, yours is kept with a fake
    user and the status line says so; saved and opened again, it is there. Nothing is said of the room's own world."""
    for first, then in ((7, 8), (8, 9), (7, 9)):
        fresh()
        done("room_render", first)
        copy = bpy.context.scene.world.copy()
        copy.name = "My Evening Sky"
        bpy.context.scene.world = copy
        st = done("room_render", then)
        where = f"page {first}, your copy in use, page {then}"
        assert "'My Evening Sky' is kept" in st and copy.use_fake_user, f"{where}: not kept ({st!r})"
        w = bpy.context.scene.world
        assert w is not copy and w.name == room_render.WORLD and kit.mine(w), f"{where}: the world is {w.name}"
    reopen("world")
    assert "My Evening Sky" in bpy.data.worlds, "saved and opened again, your world is gone"
    fresh()
    done("room_render", 8)
    st = done("room_render", 8)
    assert "Your world" not in st, f"page 8 twice: said of the room's own world: {st!r}"


def room_world_replaces_another_tutorials():
    """With another tutorial's world in use (the lighting tutorial's Studio Dark), the render tutorial's last page
    puts the study room's world in place."""
    fresh()
    done("room_render", 8)
    bpy.context.scene.world = kit.new_data(bpy.data.worlds, "Studio Dark")
    done("room_render", 9)
    w = bpy.context.scene.world
    assert w is not None and w.name == room_render.WORLD and kit.mine(w), f"the world is {w and w.name}"


def room_lights_on_again():
    """The lighting tutorial's dark page switches off every light but its own, the study room's sun and window light
    too (studio_light._hide_others, which needs no character). The render tutorial's pages that need them (5 to 9,
    and final()) end with them shown and in renders, the status line naming the ones they switched on again; a page
    whose lights are on says nothing of them. With the output on Video (as the sample scene tutorial leaves it), its
    render settings page still sets PNG."""
    from layfigure_tutorials.studio import studio_light as sl
    lights = ("Room Sun", "Room Window Light")

    def lit(n):
        bpy.context.view_layer.update()
        o = bpy.data.objects[n]
        return o.visible_get() and not o.hide_render
    fresh()
    room_render.final()
    for page in (5, 6, 7, 8, 9, None):
        sl._hide_others()
        st = as_button(room_render.final, "Working...") if page is None else done("room_render", page)
        need = lights[:1] if page == 5 else lights
        named = {5: (), 6: lights[:1]}.get(page, lights)        # (pages 5 and 6 build their own light again)
        where = f"page {page}" if page else "final()"
        assert all(lit(n) for n in need), f"{where}: off {[n for n in need if not lit(n)]}"
        assert all(n in st for n in named), f"{where}: not named as switched on again: {st!r}"
    st = done("room_render", 9)
    assert "switched on again" not in st, f"page 9 with its lights on: {st!r}"
    fresh()
    im = bpy.context.scene.render.image_settings
    im.media_type, im.file_format = "VIDEO", "FFMPEG"
    done("room_render", 9)
    assert (im.media_type, im.file_format) == ("IMAGE", "PNG"), (im.media_type, im.file_format)


def room_lights_screen_icon_off():
    """A room light's own screen icon switched off (Disable in Viewports: Object tab > Visibility > Show In >
    Viewports, or the Outliner's screen icon, which the funnel's Restriction Toggles show): the render tutorial's pages
    that light the room with it (7 here, and final()) end with it shown and in renders, the status line naming it."""
    fresh()
    room_render.final()
    for name in ("Room Sun", "Room Window Light"):
        for page in (7, None):
            bpy.data.objects[name].hide_viewport = True
            st = as_button(room_render.final, "Working...") if page is None else done("room_render", page)
            bpy.context.view_layer.update()
            o = bpy.data.objects[name]
            where = f"{name}'s screen icon off, then {f'page {page}' if page else 'final()'}"
            assert o.visible_get() and not o.hide_viewport and not o.hide_render, f"{where}: still switched off"
            assert name in st, f"{where}: not named as switched on again: {st!r}"


def room_lights_collection_camera_off():
    """A collection's camera icon switched off (Disable in Renders) leaves the room's lights out of F12 renders: Study
    Room's, that of a collection of yours Study Room was put in, or that of one of yours Room Sun was moved into. The
    render tutorial's pages that light the room with them (9 here, and final()) switch that camera icon on again, keep
    the light as it is and name the collection on the status line; room_render.check() passes."""
    fresh()
    for page in range(2, 10):                   # (pages 3 and 5 delete the startup camera and light, as check() wants)
        done("room_render", page)
    sun = bpy.data.objects["Room Sun"]
    room = kit.collection(room_render.ROOM, create=False)
    house, mine = your_collection("My House"), your_collection("My Lights")
    for c in (room, house, mine):
        if c is house:                          # (Study Room put in a collection of yours)
            house.children.link(room)
            bpy.context.scene.collection.children.unlink(room)
        elif c is mine:                         # (Room Sun moved into a collection of yours)
            for u in list(sun.users_collection):
                u.objects.unlink(sun)
            mine.objects.link(sun)
        for page in (9, None):
            c.hide_render = True
            st = as_button(room_render.final, "Working...") if page is None else done("room_render", page)
            where = f"{c.name}'s camera icon off, then {f'page {page}' if page else 'final()'}"
            assert not c.hide_render and f"'{c.name}'" in st, f"{where}: not switched on again, or not named: {st!r}"
            assert bpy.data.objects["Room Sun"] is sun and not sun.hide_render, f"{where}: Room Sun built again, or off"
            room_render.check()


def wave_copy_kept():
    """A copy you make of the wave (Action Editor: the duplicate button) in place of ours on the rig: saved and opened
    again (ours, unused, is gone), the wave page never takes yours for ours, and keeps it with a fake user when it
    puts its own wave on the rig."""
    fresh()
    done(char_pose.KEY, char_pose.WAVE)
    rig = bpy.data.objects[ch.RIG]
    ours = rig.animation_data.action
    assert ours.name == char_pose.WAVE_ACTION and kit.mine(ours), ours.name
    copy = ours.copy()
    rig.animation_data.action = copy
    name = copy.name
    ours.use_fake_user = False
    reopen("wave")
    copy = bpy.data.actions[name]
    assert kit.ours(bpy.data.actions, char_pose.WAVE_ACTION) != copy, f"your '{name}' is found as ours"
    st = done(char_pose.KEY, char_pose.WAVE)
    assert name in bpy.data.actions and bpy.data.actions[name].use_fake_user, f"your '{name}' is not kept"
    assert f"'{name}'" in st, f"the status line does not say so: {st!r}"


def pose_asset_beside_yours():
    """With an action of yours called 'Pip Stride', the pose asset page makes its own beside it ('Pip Stride.001'),
    finds it again, and replaces only its own the next time; yours is left as it is. A copy you make of the page's
    asset (the duplicate button) is yours: once you have deleted the page's own, the page makes it again and keeps
    your copy."""
    fresh()
    yours = bpy.data.actions.new(char_pose.STRIDE)
    yours.use_fake_user = True
    done(char_pose.KEY, char_pose.ASSET)
    ours = kit.ours(bpy.data.actions, char_pose.STRIDE)
    assert ours is not None and ours != yours and ours.asset_data is not None, \
        f"its own asset is not found: {[(a.name, a.get(kit.TAG)) for a in bpy.data.actions]}"
    done(char_pose.KEY, char_pose.ASSET)
    assets = [a.name for a in bpy.data.actions if a.asset_data is not None and kit.mine(a)]
    assert len(assets) == 1, f"twice in a row: pose assets of ours {assets}"
    assert yours.name == char_pose.STRIDE and not kit.mine(yours) and yours.asset_data is None, "yours was changed"
    fresh()
    done(char_pose.KEY, char_pose.ASSET)
    ours = kit.ours(bpy.data.actions, char_pose.STRIDE)
    copy = ours.copy()
    copy.use_fake_user = True
    name = copy.name
    bpy.data.actions.remove(ours)
    done(char_pose.KEY, char_pose.ASSET)
    assert name in bpy.data.actions, f"your copy '{name}' was removed"
    assert not kit.mine(bpy.data.actions[name]), f"your copy '{name}' counts as ours"
    ours = kit.ours(bpy.data.actions, char_pose.STRIDE)
    assert ours is not None and ours.name != name and ours.asset_data is not None, "the page did not make its own"


def cup_animation_copy_kept():
    """Your copy of the cup's pick-up animation, on our cup in place of ours (the duplicate button), is kept with a
    fake user, and the status line names it, when a page takes the animation off (page 2: the cup lets go) or builds
    the cup again (pages 6 and 7)."""
    for page in (char_props.HAT_SHAPE, char_props.REACH, char_props.PICK_UP):
        fresh()
        done(char_props.KEY, char_props.PICK_UP)
        cup = bpy.data.objects[char_props.CUP]
        ours = cup.animation_data.action
        assert kit.mine(ours) and ours.name == char_props.CUP_ACTION, ours.name
        yours = ours.copy()
        cup.animation_data.action = yours
        bpy.data.actions.remove(ours)
        name = yours.name
        st = done(char_props.KEY, page)
        a = bpy.data.actions.get(name)
        assert a is not None and a.users > 0, f"page {page}: your '{name}' is not kept: saving loses it"
        assert f"'{name}'" in st, f"page {page}: the status line does not say so: {st!r}"


def kept_once(name, st):
    """Animation `name` is kept with a fake user, and the status line says so once."""
    a = bpy.data.actions.get(name)
    assert a is not None and a.users > 0 and a.use_fake_user, f"'{name}' is not kept: saving loses it"
    said = st.count(f"'{name}' is kept")
    assert said == 1, f"the status line names '{name}' {said} times: {st!r}"


def hat_animation_kept():
    """An animation you keyed on our hat (on the object, its mesh or its shape keys; active or in NLA strips) is kept
    with a fake user, and named once on the status line, when the next page builds the hat again; saved and opened
    again, it is there. Our own cup animation is not kept, and a hat of your own keeps its animation on it."""
    hat_page, rebuild = char_props.HAT_SHAPE, char_props.HAT_LOOK

    def key_object(hat):
        hat.keyframe_insert("location", frame=1)
        return hat.animation_data.action

    def key_mesh(hat):
        hat.data.keyframe_insert("vertices[0].co", frame=1)
        return hat.data.animation_data.action

    def key_shape(hat):
        hat.shape_key_add(name="Basis")
        k = hat.shape_key_add(name="Squash")
        k.value = 0.5
        k.keyframe_insert("value", frame=1)
        return hat.data.shape_keys.animation_data.action

    for keys in ([key_object], [key_mesh], [key_shape], [key_object, key_mesh, key_shape]):
        fresh()
        done(char_props.KEY, hat_page)
        hat = bpy.data.objects[char_props.HAT]
        names = sorted({k(hat).name for k in keys})
        st = done(char_props.KEY, rebuild)
        for n in names:
            kept_once(n, st)
    fresh()
    done(char_props.KEY, hat_page)
    hat = bpy.data.objects[char_props.HAT]
    hat.keyframe_insert("location", frame=1)
    hat.animation_data.action.name = "Your Bounce"
    spin = bpy.data.actions.new("Your Spin")
    spin.slots.new(id_type="OBJECT", name=hat.name)
    hat.animation_data.nla_tracks.new().strips.new("Bounce", 1, hat.animation_data.action)
    hat.animation_data.nla_tracks.new().strips.new("Spin", 20, spin)
    st = done(char_props.KEY, rebuild)
    kept_once("Your Bounce", st)
    kept_once("Your Spin", st)
    reopen("hat")
    assert "Your Bounce" in bpy.data.actions and "Your Spin" in bpy.data.actions, "opened again: your animations gone"
    fresh()
    done(char_props.KEY, char_props.PICK_UP)
    st = done(char_props.KEY, char_props.PICK_UP)
    assert "is kept" not in st, f"our own cup animation named: {st!r}"
    assert not any(a.use_fake_user for a in bpy.data.actions if kit.mine(a) and a.name.startswith(char_props.CUP)), \
        "our own cup animation kept with a fake user"
    fresh()
    done(char_props.KEY, hat_page)
    bpy.data.objects[char_props.HAT].name = "Spare"
    yours = bpy.data.objects.new(char_props.HAT, bpy.data.meshes.new("your hat"))
    bpy.context.scene.collection.objects.link(yours)
    yours.keyframe_insert("location", frame=1)
    action = yours.animation_data.action
    st = done(char_props.KEY, rebuild)
    assert yours.name == f"{char_props.HAT} (yours)" and yours.animation_data.action == action, \
        "your own hat was not parked with its animation"
    assert "is kept, off" not in st, f"your own hat's animation named: {st!r}"


def pip_animation_kept():
    """A shape-key animation of yours on Pip's mesh is kept, and named, when char_body's last page builds Pip again;
    an animation of yours on our rig moves to the rebuilt rig, with nothing said and no fake user (kit.replace)."""
    fresh()
    done("char_body", last("char_body"))
    pip = bpy.data.objects[ch.BODY]
    pip.shape_key_add(name="Basis")
    pip.shape_key_add(name="Smile").keyframe_insert("value", frame=1)
    name = pip.data.shape_keys.animation_data.action.name
    st = done("char_body", last("char_body"))
    kept_once(name, st)
    fresh()
    done("char_rig", last("char_rig"))
    pb = bpy.data.objects[ch.RIG].pose.bones["head"]
    pb.rotation_mode = "QUATERNION"
    pb.keyframe_insert("rotation_quaternion", frame=1)
    name = bpy.data.objects[ch.RIG].animation_data.action.name
    st = done("char_rig", last("char_rig"))
    ad = bpy.data.objects[ch.RIG].animation_data
    assert ad is not None and ad.action is not None and ad.action.name == name, "the rig's animation did not move"
    assert not ad.action.use_fake_user and "is kept" not in st, f"the rig's animation named as taken off: {st!r}"


def pages_in_tweak_mode():
    """The pages that take the animation off our rig or cup, or put their own on, with an animation of yours on it
    opened in tweak mode (see in_tweak_mode), each from a new set-up: after dressed_pip(), the cloth tutorial's twirl
    page and the page before it, and the props tutorial's reach page; after the props tutorial's last page, its page
    before the reach, with the rig or the cup in tweak mode. Each page works and leaves tweak mode, with the right
    action of ours on (the twirl, none, the reach, none, none). What comes off is the action assigned before tweak
    mode: the reach page keeps the twirl, with a fake user. Yours stays in its strip or, when the page builds the cup
    again, is kept with a fake user and named on the status line (kit.take_off_animation)."""
    def props():                                # (the reach on the rig, the pick-up on the cup)
        fresh()
        done(char_props.KEY, last(char_props.KEY))
    yours_on = {ch.RIG: ("My Wave", "upper_arm.L"), char_props.CUP: ("My Wobble", None)}
    # (set-up, our object in tweak mode, tutorial, page, the action of ours on it after the page (None: none), whether
    # the page keeps the action assigned before tweak mode, which it takes off, with a fake user)
    cases = [
        (dressed_pip, ch.RIG, char_cloth.KEY, char_cloth.TWIRL, char_cloth.TWIRL_ACTION, False),
        (dressed_pip, ch.RIG, char_cloth.KEY, char_cloth.COLLIDE, None, False),
        (dressed_pip, ch.RIG, char_props.KEY, char_props.REACH, char_props.ACTION, True),
        (props, ch.RIG, char_props.KEY, char_props.CUP_MADE, None, False),
        (props, char_props.CUP, char_props.KEY, char_props.CUP_MADE, None, False),
    ]
    bad = []
    for setup, name, key, page, carries, keeps in cases:
        where = f"{key} page {page}, {name} in tweak mode"
        setup()
        was, yours = in_tweak_mode(bpy.data.objects[name], *yours_on[name])
        st = do(key, page)
        try:
            assert works(st), f"{where}: {st}"
            ad = bpy.data.objects[name].animation_data
            assert ad is None or not ad.use_tweak_mode, f"{where}: still in tweak mode"
            now = ad.action if ad is not None else None
            assert now == (kit.ours(bpy.data.actions, carries) if carries else None), \
                f"{where}: it carries {now and now.name}, not {carries}"
            w = bpy.data.actions.get(was) if was else None
            assert not keeps or (w is not None and w.use_fake_user), f"{where}: our '{was}', taken off, is not kept"
            a = bpy.data.actions.get(yours)
            strips = [s.action for t in ad.nla_tracks for s in t.strips] if ad is not None else []
            assert a is not None and (a in strips or a.use_fake_user and f"'{yours}'" in st), \
                f"{where}: your '{yours}' is neither in its strip nor kept with a fake user and named ({st!r})"
        except AssertionError as e:
            bad.append(str(e))
    assert not bad, f"{len(bad)} of {len(cases)}: " + "; ".join(bad)


@contextlib.contextmanager
def nla_editor():
    """The main window's Timeline switched to an NLA editor for the moment (its Editor Type: Nonlinear Animation), and
    back afterwards: yields (window, area, region) for temp_override."""
    win = next(w for w in bpy.context.window_manager.windows if not w.screen.get("layfigure_tutorial"))
    area = next(a for a in win.screen.areas if a.type == "DOPESHEET_EDITOR")
    was = area.ui_type
    area.ui_type = "NLA_EDITOR"
    try:
        yield win, area, next(r for r in area.regions if r.type == "WINDOW")
    finally:
        area.ui_type = was


def animations_in_meta_strips_kept():
    """Animations of yours on our dining table, in NLA strips grouped into meta strips (NLA editor: Strip > Make Meta;
    one meta strip inside another): when kitchen_table page 8 builds the table again, each is kept with a fake user and
    named once on the status line; saved and opened again twice, they are there."""
    fresh()
    done("kitchen_table", 8)
    table = bpy.data.objects["Dining Table"]
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    table.select_set(True)
    vl.objects.active = table
    ad = table.animation_data_create()
    track = ad.nla_tracks.new()
    names = []
    for k, n in enumerate(("My Nod", "My Bob", "My Sway")):
        ad.action = None
        table.keyframe_insert("location", frame=1)              # (I: a new action of yours)
        ad.action.name = n
        names.append(ad.action.name)
        track.strips.new(n, 1 + 30 * k, ad.action)              # (Push Down)
    ad.action = None
    with nla_editor() as (win, area, region), bpy.context.temp_override(window=win, area=area, region=region):
        for s in track.strips:
            s.select = s.name != "My Sway"
        bpy.ops.nla.meta_add()                                  # (My Nod and My Bob in a meta strip)
        for s in track.strips:
            s.select = True
        bpy.ops.nla.meta_add()                                  # (that and My Sway in another)
    metas = [s for s in track.strips if s.type == "META"]
    assert len(track.strips) == 1 and metas and any(s.type == "META" for s in metas[0].strips), \
        f"set up: no meta strip inside a meta strip: {[(s.name, s.type) for s in track.strips]}"
    st = done("kitchen_table", 8)
    for n in names:
        kept_once(n, st)
    reopen("meta_strips")
    reopen("meta_strips")                       # (twice: the first save keeps what a forgotten user still holds)
    gone = [n for n in names if n not in bpy.data.actions]
    assert not gone, f"saved and opened again, your {gone} are gone"


def action_constraints_kept():
    """Animations of yours used only by Action constraints on our pieces: one on Pip Rig's head bone (Properties
    editor > Bone Constraint tab), when char_rig's last page builds the rig again, and one on Pip Hat (Object
    Constraint tab), when char_props page 3 builds the hat again. Each is kept with a fake user and named once on the
    status line, and an Action constraint on the new rig's head bone takes it again in its Action field; saved and
    opened again twice, they are there."""
    fresh()
    done(char_props.KEY, char_props.PICK_UP)
    rig, hat = bpy.data.objects[ch.RIG], bpy.data.objects[char_props.HAT]
    made = {}
    for o, path, n in ((rig, 'pose.bones["head"].rotation_euler', "My Curl"), (hat, "rotation_euler", "My Tilt")):
        ad = o.animation_data_create()
        was = ad.action
        ad.action = None
        o.keyframe_insert(path, frame=1)                       # (I over the field: a new action of yours)
        made[n] = ad.action
        ad.action.name = n
        ad.action = was
    c = rig.pose.bones["head"].constraints.new("ACTION")        # (Bone Constraint tab: Add Bone Constraint > Action)
    c.target, c.subtarget, c.action = rig, "chest", made["My Curl"]
    c = hat.constraints.new("ACTION")                          # (Object Constraint tab: Add Object Constraint > Action)
    c.target, c.action = rig, made["My Tilt"]
    names = [a.name for a in made.values()]
    st = done("char_rig", last("char_rig"))
    kept_once(names[0], st)
    st = done(char_props.KEY, char_props.HAT_LOOK)
    kept_once(names[1], st)
    curl = bpy.data.actions[names[0]]
    c = bpy.data.objects[ch.RIG].pose.bones["head"].constraints.new("ACTION")
    c.action = curl                                             # (its Action field)
    assert c.action == curl and curl.users > 1, f"your '{names[0]}' does not go back into an Action constraint"
    reopen("action_constraints")
    reopen("action_constraints")
    gone = [n for n in names if n not in bpy.data.actions]
    assert not gone, f"saved and opened again, your {gone} are gone"


def nla_tweak_mode_left():
    """An animation of yours on our rig, in an NLA strip opened in tweak mode (NLA editor: Tab): when the pose
    tutorial's page 5 takes the rig's animation off, the scene leaves tweak mode as well, so that the NLA editor's other
    operators (Track > Add...) work again: in the NLA editor that is open, also with Only Show Selected on (the rig not
    selected) or with Show Hidden off (the rig hidden), its filters then as you left them; with none open, in the main
    window's Timeline switched to one for the moment, as Blender run without a window of its own (-b) has it. The status
    line names your animation, kept, and says nothing of the NLA editor (kit.take_off_animation)."""
    for case in ("open", "only selected", "hidden", "none open"):
        fresh()
        done(char_props.KEY, last(char_props.KEY))
        rig = bpy.data.objects[ch.RIG]
        vl = bpy.context.view_layer
        for o in vl.objects:
            o.select_set(False)
        rig.select_set(True)
        vl.objects.active = rig
        ad = rig.animation_data
        ad.action = None
        rig.keyframe_insert('pose.bones["head"].rotation_euler', frame=1)
        ad.action.name = "My Nod"
        ad.nla_tracks.new().strips.new("Nod", 1, ad.action).select = True
        ad.action = None
        with nla_editor() as (win, area, region):
            with bpy.context.temp_override(window=win, area=area, region=region):
                bpy.ops.nla.tweakmode_enter()                   # (Tab)
            assert bpy.context.scene.is_nla_tweakmode and ad.use_tweak_mode, f"{case}: set up: not in tweak mode"
            ds = area.spaces.active.dopesheet
            if case == "only selected":
                ds.show_only_selected = True
                rig.select_set(False)
            elif case == "hidden":
                ds.show_hidden = False
                rig.hide_set(True)
            filters = [(p.identifier, getattr(ds, p.identifier)) for p in ds.bl_rna.properties if not p.is_readonly]
            if case != "none open":
                st = done(char_pose.KEY, 5)
                assert [(k, getattr(ds, k)) for k, _v in filters] == filters, \
                    f"{case}: the NLA editor's filters changed"
        if case == "none open":
            st = done(char_pose.KEY, 5)
        assert not bpy.context.scene.is_nla_tweakmode, f"{case}: the scene is still in tweak mode ({st!r})"
        with nla_editor() as (win, area, region), bpy.context.temp_override(window=win, area=area, region=region):
            assert bpy.ops.nla.tracks_add.poll(), f"{case}: the NLA editor still refuses Track > Add"
        assert not any(o.animation_data and o.animation_data.use_tweak_mode for o in bpy.data.objects), \
            f"{case}: an animation left in tweak mode"
        assert "NLA editor" not in st, f"{case}: the status line asks for the NLA editor: {st!r}"
        kept_once("My Nod", st)


def nla_tweak_mode_left_with_piece_rebuilt():
    """An animation of yours on our dining table, in an NLA strip opened in tweak mode (NLA editor: Tab), with nothing
    else animated in the scene: when kitchen_table page 8 builds the table again, the scene leaves tweak mode too,
    before the old table goes, so that the NLA editor adds and changes strips again (Track > Add): in the NLA editor
    that is open, also with Only Show Selected on (the table not selected) or Show Hidden off (the table hidden), its
    filters then as you left them, with the table's collection excluded (its checkbox), where the editor lists nothing
    and only the empty animation data the scene is lent for the moment lets Tab work, and with none open (as in
    nla_tweak_mode_left). The status line names your animation, kept, and says nothing of the NLA editor; the scene is
    given no animation data (kit._remove)."""
    for case in ("open", "only selected", "hidden", "excluded", "none open"):
        fresh()
        done("kitchen_table", 8)
        table = bpy.data.objects["Dining Table"]
        vl = bpy.context.view_layer
        for o in vl.objects:
            o.select_set(False)
        table.select_set(True)
        vl.objects.active = table
        ad = table.animation_data_create()
        table.keyframe_insert("location", frame=1)              # (I: a new action of yours)
        ad.action.name = "My Slide"
        ad.nla_tracks.new().strips.new("Slide", 1, ad.action).select = True     # (Push Down)
        ad.action = None
        assert [o.name for o in bpy.data.objects if o.animation_data] == [table.name] and \
            bpy.context.scene.animation_data is None, "set up: something else is animated"
        with nla_editor() as (win, area, region):
            with bpy.context.temp_override(window=win, area=area, region=region):
                bpy.ops.nla.tweakmode_enter()                   # (Tab)
            assert bpy.context.scene.is_nla_tweakmode and ad.use_tweak_mode, f"{case}: set up: not in tweak mode"
            ds = area.spaces.active.dopesheet
            if case == "only selected":
                ds.show_only_selected = True
                table.select_set(False)
            elif case == "hidden":
                ds.show_hidden = False
                table.hide_set(True)
            elif case == "excluded":
                layer(table.users_collection[0]).exclude = True
                vl.update()
            filters = [(p.identifier, getattr(ds, p.identifier)) for p in ds.bl_rna.properties if not p.is_readonly]
            if case != "none open":
                st = done("kitchen_table", 8)
                assert [(k, getattr(ds, k)) for k, _v in filters] == filters, \
                    f"{case}: the NLA editor's filters changed"
        if case == "none open":
            st = done("kitchen_table", 8)
        assert not bpy.context.scene.is_nla_tweakmode, f"{case}: the scene is still in tweak mode ({st!r})"
        with nla_editor() as (win, area, region), bpy.context.temp_override(window=win, area=area, region=region):
            assert bpy.ops.nla.tracks_add.poll(), f"{case}: the NLA editor still refuses Track > Add"
        assert bpy.context.scene.animation_data is None, f"{case}: the scene was given animation data"
        assert "NLA editor" not in st, f"{case}: the status line asks for the NLA editor: {st!r}"
        kept_once("My Slide", st)


def nla_tweak_mode_yours_left():
    """An animation of yours on a material's node tree (My Glow, on a ball of yours) in tweak mode with ours on the rig
    (one Tab in the NLA editor, both selected): when the pose tutorial's page 5 takes the rig's animation off, yours
    stays in tweak mode, and so does the scene, also with the NLA editor open, and the status line says nothing of the
    NLA editor (kit._tweak_mode_off looks at the node trees inside materials too)."""
    fresh()
    done(char_props.KEY, last(char_props.KEY))
    rig = bpy.data.objects[ch.RIG]
    ad = rig.animation_data
    ad.action = None
    rig.keyframe_insert('pose.bones["head"].rotation_euler', frame=1)
    ad.action.name = "My Nod"
    ad.nla_tracks.new().strips.new("Nod", 1, ad.action).select = True
    ad.action = None
    glow = bpy.data.materials.new("My Glow")
    tree = glow.node_tree
    tree.keyframe_insert('nodes["Principled BSDF"].inputs[0].default_value', frame=1)
    glow_ad = tree.animation_data
    glow_ad.nla_tracks.new().strips.new("Glow", 1, glow_ad.action).select = True
    glow_ad.action = None
    ball = bpy.data.objects.new("My Ball", bpy.data.meshes.new("My Ball"))
    ball.data.materials.append(glow)
    bpy.context.scene.collection.objects.link(ball)
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    for o in (rig, ball):
        o.select_set(True)
    vl.objects.active = rig
    with nla_editor() as (win, area, region):
        with bpy.context.temp_override(window=win, area=area, region=region):
            bpy.ops.nla.tweakmode_enter()                       # (Tab)
        assert ad.use_tweak_mode and glow_ad.use_tweak_mode, "set up: the rig and My Glow are not both in tweak mode"
        st = done(char_pose.KEY, 5)
    assert glow_ad.use_tweak_mode, "your My Glow was taken out of tweak mode"
    assert bpy.context.scene.is_nla_tweakmode, "the scene left tweak mode while your My Glow is in it"
    assert "NLA editor" not in st, f"the status line asks for the NLA editor: {st!r}"
    kept_once("My Nod", st)


def tweaked_table():
    """kitchen_table's page 8, then an animation of yours (My Slide) on our dining table in an NLA strip opened in
    tweak mode (I, Push Down, Tab in the NLA editor), with nothing else animated. Returns the table's AnimData."""
    fresh()
    done("kitchen_table", 8)
    table = bpy.data.objects["Dining Table"]
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    table.select_set(True)
    vl.objects.active = table
    ad = table.animation_data_create()
    table.keyframe_insert("location", frame=1)
    ad.action.name = "My Slide"
    ad.nla_tracks.new().strips.new("Slide", 1, ad.action).select = True
    ad.action = None
    with nla_editor() as (win, area, region):
        with bpy.context.temp_override(window=win, area=area, region=region):
            bpy.ops.nla.tweakmode_enter()                       # (Tab)
    assert bpy.context.scene.is_nla_tweakmode and ad.use_tweak_mode, "set up: not in tweak mode"
    return ad


def nla_tweak_mode_image_editor_kept():
    """As nla_tweak_mode_left_with_piece_rebuilt, with no NLA editor, Dope Sheet or Timeline in the main window and an
    Image Editor in Paint mode, then in Mask mode, as its first area (the Texture Paint workspace with its other
    editors joined away, say): the scene leaves tweak mode through another area, and the Image Editor stays in its
    mode (switched to an NLA editor and back, Blender would bring it back in View mode)."""
    for mode in ("PAINT", "MASK"):
        tweaked_table()
        win = next(w for w in bpy.context.window_manager.windows if not w.screen.get("layfigure_tutorial"))
        first, *others = win.screen.areas
        first.ui_type = "IMAGE_EDITOR"
        first.spaces.active.ui_mode = mode
        for a in others:
            if a.type == "DOPESHEET_EDITOR":
                a.ui_type = "OUTLINER"
        st = done("kitchen_table", 8)
        assert first.type == "IMAGE_EDITOR" and first.spaces.active.mode == mode, \
            f"{mode}: the Image Editor came back in {first.type} {first.spaces.active.mode}"
        assert not bpy.context.scene.is_nla_tweakmode, f"{mode}: the scene is still in tweak mode ({st!r})"
        assert "NLA editor" not in st, f"{mode}: the status line asks for the NLA editor: {st!r}"
        kept_once("My Slide", st)


def nla_tweak_mode_other_scene_left():
    """An animation of yours in tweak mode in another scene (Tab in its NLA editor), and My Slide on our dining table
    in tweak mode here (see tweaked_table): when kitchen_table page 8 builds the table again, this scene leaves tweak
    mode, as nothing in it is in tweak mode any more, and the other scene's animation and flag stay as they were (Tab
    here does not reach that scene; kit._holders(scene))."""
    fresh()
    scene = bpy.context.scene
    other = bpy.data.scenes.new("Other Scene")
    box = bpy.data.objects.new("My Box", bpy.data.meshes.new("My Box"))
    other.collection.objects.link(box)
    bob = box.animation_data_create()
    box.keyframe_insert("location", frame=1)
    bob.action.name = "My Bob"
    bob.nla_tracks.new().strips.new("Bob", 1, bob.action).select = True
    bob.action = None
    win = next(w for w in bpy.context.window_manager.windows if not w.screen.get("layfigure_tutorial"))
    win.scene = other
    try:
        with nla_editor() as (w, area, region), bpy.context.temp_override(window=w, area=area, region=region):
            bpy.ops.nla.tweakmode_enter()                       # (Tab, in the other scene)
    finally:
        win.scene = scene
    assert other.is_nla_tweakmode and bob.use_tweak_mode, "set up: the other scene is not in tweak mode"
    done("kitchen_table", 8)
    table = bpy.data.objects["Dining Table"]
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    table.select_set(True)
    vl.objects.active = table
    ad = table.animation_data_create()
    table.keyframe_insert("location", frame=1)
    ad.action.name = "My Slide"
    ad.nla_tracks.new().strips.new("Slide", 1, ad.action).select = True
    ad.action = None
    with nla_editor() as (w, area, region), bpy.context.temp_override(window=w, area=area, region=region):
        bpy.ops.nla.tweakmode_enter()                           # (Tab, here)
    assert scene.is_nla_tweakmode and ad.use_tweak_mode, "set up: this scene is not in tweak mode"
    st = done("kitchen_table", 8)
    assert not scene.is_nla_tweakmode, f"this scene is still in tweak mode ({st!r})"
    assert other.is_nla_tweakmode and bob.use_tweak_mode, "the other scene's animation was taken out of tweak mode"
    assert "NLA editor" not in st, f"the status line asks for the NLA editor: {st!r}"
    kept_once("My Slide", st)


# group: (tutorial, the page that leaves the pieces, the next page that builds them again, the piece your copy of its
# first material goes on (in that slot, linked to the mesh), the piece a new material of yours goes on (in its last
# slot, which you link to the object first), that material's name)
YOUR_MATERIALS = {"room": ("room_sofa", 5, 6, "Sofa", "Sofa Arms", "My Velvet"),
                  "kitchen": ("kitchen_table", 8, 8, "Dining Table", "Dining Table Column", "My Oak"),
                  "character": (char_props.KEY, char_props.HAT_LOOK, char_props.HAT_BONE, char_props.HAT,
                                char_props.HAT, "My Felt")}


def materials_kept(group):
    """A copy you make of one of our materials on our piece (Material tab: the duplicate button beside its name puts
    the copy in the slot, which is linked to the mesh), and a new material of yours on our piece, in a slot you linked
    to the object first (the Link menu right of the material's name: Object): when a page builds the pieces again,
    both are kept, in use or with a fake user, and named on the status line; saved and opened again, they are
    there."""
    key, first, then, copy_on, new_on, new_name = YOUR_MATERIALS[group]
    fresh()
    done(key, first)
    obs = bpy.data.objects
    slot = obs[copy_on].material_slots[0]
    assert kit.mine(slot.material) and slot.link == "DATA", \
        f"set up: {copy_on}'s first material is not ours, in a slot linked to the mesh"
    slot.material = slot.material.copy()
    assert not kit.mine(slot.material), f"your copy '{slot.material.name}' counts as ours"
    new = obs[new_on].material_slots[-1]
    new.link = "OBJECT"                         # (the Link menu right of the material's name: Object)
    new.material = bpy.data.materials.new(new_name)
    names = [slot.material.name, new.material.name]
    st = done(key, then)
    for n in names:
        m = bpy.data.materials.get(n)
        assert m is not None and m.users > 0, f"page {then}: your '{n}' is not kept: saving loses it"
        assert n in st, f"page {then}: the status line does not name your '{n}': {st!r}"
    reopen(f"materials_{group}")
    gone = [n for n in names if n not in bpy.data.materials]
    assert not gone, f"saved and opened again, your {gone} are gone"


def materials_kept_room():
    """See materials_kept: on the sofa and its arms, which room_sofa page 6 builds again."""
    materials_kept("room")


def materials_kept_kitchen():
    """See materials_kept: on the dining table and its column, which kitchen_table page 8 builds again."""
    materials_kept("kitchen")


def materials_kept_hat():
    """See materials_kept: on the hat (its crown and its band), which char_props page 4 builds again."""
    materials_kept("character")


# (tutorial, a page that sets the image of one of our materials again, the material, its Image Texture node)
YOUR_IMAGES = [("room_box", 7, "Palette", "Palette"), ("room_vase", 4, "Photo Print", "Photo"),
               (char_paint.KEY, char_paint.IMAGE, char_paint.MATERIAL, char_paint.COLOUR)]


def images_kept_in_our_materials():
    """An image of yours put in the Image Texture node of one of our materials (the storage box's palette, the
    picture frame's photo print, Pip's paint): when a page sets that node's image again, yours is kept with a fake
    user and named on the status line; saved and opened again, it is there."""
    for key, page, material, node in YOUR_IMAGES:
        where = f"{key} page {page}"
        fresh()
        done(key, page)
        img = bpy.data.images.new(f"My {material} Picture", 8, 8)
        name = img.name
        kit.ours(bpy.data.materials, material).node_tree.nodes[node].image = img
        st = done(key, page)
        img = bpy.data.images.get(name)
        assert img is not None and img.use_fake_user, f"{where}: your '{name}' is not kept: saving loses it"
        assert f"'{name}'" in st, f"{where}: the status line does not name your '{name}': {st!r}"
        reopen("images")
        assert name in bpy.data.images, f"{where}: saved and opened again, your '{name}' is gone"


def other_data_kept():
    """Other datablocks of yours on our pieces: a Geometry Nodes group (Modifier tab: a Geometry Nodes modifier's
    New), particle settings (Particle tab: +) and a Displace modifier's texture on the dining table, when
    kitchen_table page 8 builds it again, and a background image on Room Camera (Object Data tab > Background Images),
    when room_render page 4 builds it again. Each is kept with a fake user and named on the status line; saved and
    opened again twice, they are there. Blender's own font, which our fridge's logo uses, is neither kept nor named
    when kitchen_fridge's last page builds the fridge again."""
    fresh()
    done("kitchen_table", 8)
    table = bpy.data.objects["Dining Table"]
    with bpy.context.temp_override(object=table, active_object=table, selected_objects=[table]):
        bpy.ops.object.modifier_add(type="NODES")
        bpy.ops.node.new_geometry_node_group_assign()           # (the modifier's New button)
        bpy.ops.object.particle_system_add()
    group = next(m.node_group for m in table.modifiers if m.type == "NODES")
    settings = table.particle_systems[-1].settings
    group.name, settings.name = "My Scatter", "My Hair"
    table.modifiers.new("Displace", "DISPLACE").texture = bpy.data.textures.new("My Noise", "CLOUDS")
    yours = [("node_groups", group.name), ("particles", settings.name), ("textures", "My Noise")]
    st = done("kitchen_table", 8)
    for store, n in yours:
        d = getattr(bpy.data, store).get(n)
        assert d is not None and d.users > 0 and d.use_fake_user, f"kitchen_table page 8: your '{n}' is not kept"
        assert f"'{n}'" in st, f"kitchen_table page 8: the status line does not name your '{n}': {st!r}"
    reopen("other_data")
    reopen("other_data")
    gone = [n for store, n in yours if n not in getattr(bpy.data, store)]       # (looked up again: a new file)
    assert not gone, f"saved and opened again, your {gone} are gone"
    fresh()
    done(room_render.KEY, 4)
    img = bpy.data.images.new("My Backplate", 8, 8)
    name = img.name
    bpy.data.objects["Room Camera"].data.background_images.new().image = img     # (Background Images: Add Image)
    st = done(room_render.KEY, 4)
    img = bpy.data.images.get(name)
    assert img is not None and img.use_fake_user, f"room_render page 4: your '{name}' is not kept"
    assert f"'{name}'" in st, f"room_render page 4: the status line does not name your '{name}': {st!r}"
    reopen("camera_image")
    reopen("camera_image")
    assert name in bpy.data.images, f"saved and opened again, your '{name}' is gone"
    fresh()
    done("kitchen_fridge", last("kitchen_fridge"))
    st = done("kitchen_fridge", last("kitchen_fridge"))
    named = [f.name for f in bpy.data.fonts if f"'{f.name}'" in st or f.use_fake_user]
    assert not named, f"Blender's own font kept or named as yours: {named} ({st!r})"


def colour_room_keeps_yours():
    """Materials of yours on a plain piece of the study room, one in a slot linked to the mesh and one in a slot
    linked to the object: Colour the Room from the Palette gives the piece the Palette material, keeps both with a
    fake user and names them on the status line (kit.paint); saved and opened again, they are there."""
    study_room()
    sofa = bpy.data.objects["Sofa"]
    sofa.material_slots[0].material = bpy.data.materials.new("My Red")
    arms = bpy.data.objects["Sofa Arms"]
    arms.material_slots[0].link = "OBJECT"
    arms.material_slots[0].material = bpy.data.materials.new("My Blue")
    names = [sofa.material_slots[0].material.name, arms.material_slots[0].material.name]
    st = press("room_box", "Colour the Room from the Palette")
    palette = kit.ours(bpy.data.materials, "Palette")
    assert all(s.material == palette for o in (sofa, arms) for s in o.material_slots), "the sofa was not coloured"
    for n in names:
        m = bpy.data.materials.get(n)
        assert m is not None and m.use_fake_user, f"your '{n}' is not kept: saving loses it"
        assert f"'{n}'" in st, f"the status line does not name your '{n}': {st!r}"
    reopen("coloured")
    reopen("coloured")                          # (twice: a user Blender forgot to let go of is dropped by then)
    gone = [n for n in names if n not in bpy.data.materials]
    assert not gone, f"saved and opened again, your {gone} are gone"


def linked_data_left_alone():
    """A node group and a material linked from a library file of yours (File > Link) on our dining table (a Geometry
    Nodes modifier's group, a material in a slot linked to the object), and Blender's own Smooth by Angle group, which
    Object > Shade Auto Smooth links from its Essentials, on our table's column, and two actions linked from that
    library, the table's own animation and an Action constraint's on its column: when kitchen_table page 8 builds the
    table again, none of them gets a fake user (which would not keep linked data in the file) or is named on the
    status line as kept (kit._used, kit.keep_unused, kit.keep_animation)."""
    fresh()
    group = bpy.data.node_groups.new("Lib Scatter", "GeometryNodeTree")
    paint = bpy.data.materials.new("Lib Paint")
    acts = []
    for name in ("Lib Nod", "Lib Tilt"):
        o = bpy.data.objects.new(name, None)
        o.keyframe_insert("location", frame=1)
        o.animation_data.action.name = name
        acts.append(o.animation_data.action)
    lib = os.path.join(OUT, "linked_library.blend")
    bpy.data.libraries.write(lib, {group, paint, *acts}, fake_user=True)
    fresh()
    done("kitchen_table", 8)
    with bpy.data.libraries.load(lib, link=True) as (_src, dst):
        dst.node_groups, dst.materials, dst.actions = ["Lib Scatter"], ["Lib Paint"], ["Lib Nod", "Lib Tilt"]
    group, paint = bpy.data.node_groups["Lib Scatter"], bpy.data.materials["Lib Paint"]
    nod, tilt = bpy.data.actions["Lib Nod"], bpy.data.actions["Lib Tilt"]
    assert all(d.library is not None for d in (group, paint, nod, tilt)), "set up: not linked"
    table, column = bpy.data.objects["Dining Table"], bpy.data.objects["Dining Table Column"]
    table.modifiers.new("Scatter", "NODES").node_group = group
    slot = table.material_slots[0]
    slot.link = "OBJECT"
    slot.material = paint
    table.animation_data_create().action = nod
    column.constraints.new("ACTION").action = tilt              # (Object Constraint tab: Add > Action)
    with bpy.context.temp_override(object=column, active_object=column, selected_objects=[column],
                                   selected_editable_objects=[column]):
        bpy.ops.object.shade_auto_smooth()                     # (Object > Shade Auto Smooth)
    smooth = next((m.node_group for m in column.modifiers if m.type == "NODES"), None)
    assert smooth is not None and smooth.library is not None, "set up: Shade Auto Smooth linked no group"
    linked = [group, paint, smooth, nod, tilt]
    names = [d.name for d in linked]
    st = done("kitchen_table", 8)
    faked = [d.name for d in linked if d.use_fake_user]
    assert not faked, f"linked {faked} given a fake user"
    said = [n for n in names if f"'{n}'" in st]
    assert not said, f"the status line names linked {said} as kept: {st!r}"


# -- files saved by the first release of the tutorials ---------------------------------------------------------------
def as_first_release(name):
    """The scene as the first release would have saved it, which tagged what it made with True (not yet with its
    name): saved as OUT/<name>.blend and opened again."""
    for store in (getattr(bpy.data, a) for a in dir(bpy.data)):
        if isinstance(store, bpy.types.bpy_prop_collection):
            for d in store:
                if d.get(kit.TAG) is not None:
                    d[kit.TAG] = True
    reopen(name)


def legacy_tags_copy_kept():
    """A file saved by the first release (see as_first_release): a copy you make of one of our pieces there (Shift +
    D) is yours, so the page that built the piece keeps your copy, and still builds ours again, nothing of ours parked
    as yours (kitchen_setup page 7, whose pieces have no number in their names)."""
    fresh()
    done("kitchen_setup", 7)
    as_first_release("legacy")
    vl = bpy.context.view_layer
    piece = bpy.data.objects["Kitchen Worktop"]
    for o in vl.objects:
        o.select_set(False)
    piece.select_set(True)
    vl.objects.active = piece
    bpy.ops.object.duplicate()                  # (Shift + D, then right-click: the copy stays where it is)
    copy = vl.objects.active
    name = copy.name
    assert copy != piece, "set up: no copy made"
    piece["edges_old"] = True                   # (a mark on ours as it is now: built again, it has none)
    done("kitchen_setup", 7)
    assert name in bpy.data.objects, f"your copy '{name}' was deleted"
    assert not kit.mine(bpy.data.objects[name]), f"your copy '{name}' counts as ours"
    o = bpy.data.objects.get("Kitchen Worktop")
    assert o is not None and kit.mine(o) and o.get("edges_old") is None, "our Kitchen Worktop was not built again"
    parked = [x.name for x in bpy.data.objects if x.name.endswith("(yours)")]
    assert not parked, f"pieces of ours parked as yours: {parked}"


def legacy_tags_numbered_pieces_ours():
    """A file saved by the first release (see as_first_release) holding the vase tutorial's flowers, among them the
    release's own copies, Kitchen Flower.001 to .004 (the names Alt + D gave them): they are ours, so the vase's last
    page builds them again in place, under their names and on the bouquet where they were. Nothing is parked as
    yours, and the status line names nothing (kit.named)."""
    fresh()
    done(kitchen_vase.KEY, last(kitchen_vase.KEY))
    as_first_release("legacy_vase")
    obs = bpy.data.objects
    flowers = ["Kitchen Flower", *kitchen_vase.COPIES]
    at = {n: obs[n].matrix_world.translation.copy() for n in flowers}
    for n in flowers:
        obs[n]["edges_old"] = True              # (a mark on ours as it is now: built again, it has none)
    names = [o.name for o in obs]
    st = done(kitchen_vase.KEY, last(kitchen_vase.KEY))
    parked = [o.name for o in obs if o.name.endswith("(yours)")]
    assert not parked, f"pieces of ours parked as yours: {parked}"
    said = [n for n in names if f"'{n}'" in st]
    assert not said, f"the status line names {said}: {st!r}"
    now = sorted(o.name for o in obs if o.name.startswith("Kitchen Flower"))
    assert now == sorted(flowers), f"the flowers after the page: {now}"
    for n in flowers:
        o = obs[n]
        assert kit.mine(o) and o.get("edges_old") is None, f"our '{n}' was not built again"
        assert o.parent is obs["Kitchen Bouquet"] and (o.matrix_world.translation - at[n]).length < 1e-4, \
            f"our '{n}' is not where it was, on the bouquet"


# -- the room's camera -------------------------------------------------------------------------------------------
def is_room_camera():
    c = bpy.context.scene.camera
    return c is not None and c.name == "Room Camera" and kit.mine(c) and c.type == "CAMERA" and c.data.type == "ORTHO"


def your_camera():
    """A camera of yours, made the scene camera (Ctrl + Numpad 0 with it selected)."""
    cam = bpy.data.objects.new("My Camera", bpy.data.cameras.new("My Camera"))
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    return cam


def room_camera_is_scene_camera():
    """From the render tutorial's camera page on, every Do It for Me ends with Room Camera as the scene camera (F12
    renders from it), also when a camera of yours was the scene's, which is kept. An empty of yours called Room
    Camera is parked, and a camera of ours made."""
    rr = room_render.KEY
    for setup, n in [(3, n) for n in range(4, 10)] + [(None, n) for n in (3, 4, 5, 9)]:
        fresh()
        if setup:
            done(rr, setup)
        your_camera()
        done(rr, n)
        c = bpy.context.scene.camera
        assert is_room_camera(), f"{'page 3, ' if setup else ''}your camera the scene's, page {n}: it is {c and c.name}"
        assert "My Camera" in bpy.data.objects, f"page {n}: your camera is gone"
    for n in (5, 9):
        fresh()
        e = bpy.data.objects.new("Room Camera", None)
        bpy.context.scene.collection.objects.link(e)
        done(rr, n)
        assert is_room_camera() and e.name in bpy.data.objects and e.name != "Room Camera", \
            f"your empty called Room Camera, page {n}: the scene camera is {bpy.context.scene.camera.name}"


# -- the tutorials add-on's manifest ---------------------------------------------------------------------------------
# What its code uses that is recent: (what, the first Blender with it, how the tutorials use it (a pattern in their
# source), whether this Blender has it). Its manifest's blender_version_min must be at least the newest one used.
NEW_APIS = [
    ("PoseBone.select", (5, 0, 0), r"\bpb\.select\s*=", lambda: "select" in bpy.types.PoseBone.bl_rna.properties),
    ("poselib.create_pose_asset(asset_library_reference=)", (4, 4, 0),
     r"create_pose_asset\([^)]*asset_library_reference",
     lambda: "asset_library_reference" in bpy.ops.poselib.create_pose_asset.get_rna_type().properties),
    ("Light.temperature", (4, 5, 0), r"\.use_temperature\b",
     lambda: "temperature" in bpy.types.Light.bl_rna.properties),
    ("Action.layers and slots", (4, 4, 0), r"\.layers\s+for\s+\w+\s+in\s+\w+\.strips",
     lambda: "layers" in bpy.types.Action.bl_rna.properties),
    ("Mesh.set_sharp_from_angle", (4, 1, 0), r"\.set_sharp_from_angle\(",
     lambda: "set_sharp_from_angle" in bpy.types.Mesh.bl_rna.functions),
    ("Armature.collections_all", (4, 1, 0), r"\.collections_all\b",
     lambda: "collections_all" in bpy.types.Armature.bl_rna.properties),
    ("bmesh.ops.create_quadsphere (Add > Mesh > Quad Sphere)", (5, 3, 0), r"bmesh\.ops\.create_quadsphere\(",
     lambda: hasattr(bmesh.ops, "create_quadsphere")),
    ("ImageFormatSettings.media_type (Output > Media Type)", (5, 0, 0), r"\.media_type\s*=",
     lambda: "media_type" in bpy.types.ImageFormatSettings.bl_rna.properties),
]


def tutorials_manifest_minimum():
    """The tutorials add-on's manifest asks for at least the first Blender with every recent API its code uses
    (NEW_APIS), and Blender's own extension check refuses the add-on on every older release."""
    src = os.path.join(ROOT, "layfigure_tutorials")
    code = []
    for d, _dirs, files in os.walk(src):
        for f in files:
            if f.endswith(".py"):
                with open(os.path.join(d, f), encoding="utf-8") as fh:
                    code.append(fh.read())
    need = (0, 0, 0)
    for what, first, pattern, present in NEW_APIS:
        if any(re.search(pattern, s) for s in code):
            assert present(), f"{what} is used but this Blender has none"
            need = max(need, first)
    with open(os.path.join(src, "blender_manifest.toml"), "rb") as f:
        manifest = tomllib.load(f)
    low = tuple(int(x) for x in manifest["blender_version_min"].split("."))
    assert low >= need, f"blender_version_min {low} is older than {need}, the first Blender with all it uses"
    sys.path.insert(0, os.path.join(bpy.utils.system_resource("SCRIPTS"), "addons_core", "bl_pkg", "cli"))
    import blender_ext

    def refused(version):
        return blender_ext.repository_filter_skip(manifest, filter_blender_version=tuple(version),
                                                  filter_platform="linux-x64", filter_python_version=(0, 0, 0),
                                                  skip_message_fn=lambda _m: None, error_fn=lambda _e: None)
    for older in [(4, 2, 0), (4, 5, 0), (5, 0, 0), (5, 1, 0), (5, 2, 0)]:
        assert older >= need or refused(older), f"Blender {older} would install it"
    assert not refused(bpy.app.version), f"this Blender {bpy.app.version} refuses it"


def your_rigid_bodies_kept():
    """Rigid bodies of yours in the scene, with a longer cache and more careful settings: the rigid body tutorial's pages
    use your Rigid Body World, never make it shorter or rougher, and its Bake to Keyframes page turns only its own into
    keyframes."""
    fresh()
    bpy.ops.mesh.primitive_cube_add(size=0.3, location=(0, 1.6, 1))
    yours = bpy.context.object
    yours.name = "My Crate"
    bpy.ops.rigidbody.object_add(type="ACTIVE")
    w = bpy.context.scene.rigidbody_world
    w.point_cache.frame_end, w.substeps_per_frame, w.solver_iterations = 400, 60, 50
    for page in (2, 5, 7, 8):
        done("physics_bodies", page)
        w = bpy.context.scene.rigidbody_world
        got = w.point_cache.frame_end, w.substeps_per_frame, w.solver_iterations
        assert got == (400, 60, 50), f"page {page} changed your world: {got}"
        assert yours.rigid_body is not None and yours.animation_data is None, f"page {page} changed your crate"


CASES = [replace_rig_all_or_nothing, replace_body_all_or_nothing, replace_your_rig_all_or_nothing,
         replace_rig_with_character_excluded, replace_rig_fails_with_character_excluded, replace_rig_in_tweak_mode,
         replace_fails_linking, replace_with_library_mesh,
         skin_pages_after_partial_rig, bound_pages_after_partial_rig, our_rig_finished_in_edit_mode,
         binding_your_rig_without_bones, binding_your_rig_without_legs, your_rig_bones_added_in_edit_mode,
         binding_says_why_nothing_bound, binding_says_what_to_put_right, bake_without_cycles, bake_with_switches_off,
         save_painted_images, save_drawings_as_copies, paint_pages_after_png_deleted,
         excluded_collection, eye_hidden_collection, disabled_collection, nested_in_excluded_collection,
         ours_moved_to_excluded_collection, pip_moved_to_excluded_collection, unselectable_collection,
         sculpt_mode_with_collection_off, mode_named_when_switched_on, pip_named_with_mode_when_switched_on,
         paint_mode_with_screen_icon_off,
         rig_left_in_edit_mode, pip_and_sculpt_left_in_a_mode, sculpt_pages_with_sculpt_left_in_a_mode,
         lookup_changes_nothing, colour_room_in_view_layer_only,
         kitchen_setup_says_what_it_switches,
         room_world_copy_kept, room_world_replaces_another_tutorials, room_lights_on_again,
         room_lights_screen_icon_off, room_lights_collection_camera_off, wave_copy_kept,
         pose_asset_beside_yours,
         cup_animation_copy_kept, hat_animation_kept, pip_animation_kept, pages_in_tweak_mode,
         animations_in_meta_strips_kept, action_constraints_kept, nla_tweak_mode_left,
         nla_tweak_mode_left_with_piece_rebuilt, nla_tweak_mode_yours_left, nla_tweak_mode_image_editor_kept,
         nla_tweak_mode_other_scene_left,
         materials_kept_room, materials_kept_kitchen, materials_kept_hat, images_kept_in_our_materials,
         other_data_kept, colour_room_keeps_yours, linked_data_left_alone,
         legacy_tags_copy_kept, legacy_tags_numbered_pieces_ours,
         room_camera_is_scene_camera, your_rigid_bodies_kept,
         tutorials_manifest_minimum]
chosen = [c for c in CASES if not args or any(c.__name__.startswith(a) for a in args)]
assert chosen, f"no case called {args}: {[c.__name__ for c in CASES]}"
fails = []
t0 = time.time()
for case in chosen:
    t = time.time()
    print(f"== {case.__name__}", flush=True)
    try:
        case()
        print(f"  OK ({time.time() - t:.1f}s)", flush=True)
    except Exception as e:                      # noqa: BLE001 - every case is run, failures listed at the end
        traceback.print_exc()
        fails.append(f"{case.__name__}: {e}")
        print(f"  FAILED ({time.time() - t:.1f}s): {e}", flush=True)
print(f"{len(chosen)} cases in {time.time() - t0:.0f}s")
print("TUTORIAL EDGES " + ("OK" if not fails else f"FAILED ({len(fails)}): " + "; ".join(fails)), flush=True)
if not os.environ.get("LAYFIGURE_TEST_OUT"):
    shutil.rmtree(OUT, ignore_errors=True)
sys.exit(1 if fails else 0)
