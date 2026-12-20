"""Studio tutorials (lighting, Iray to Cycles, Iray textures, shots by mood): every page's Do It for Me runs in order, on its own and twice in a row;
each tutorial's finished result passes its own check(); on a character of your own, the pages light yours and load no
other; with two characters in the study room (another tutorial's lights), the pages stay on the selected one and
switch the room's lights off, and selecting the other moves every piece to her: each sits round her where it sat round
the other. Then the edge cases: the dark page switches off every other light (the study room's, the Iray ghost light)
but not one of yours with a tutorial's name, and the Iray pages switch the ghost light on again, also from its own
screen icon; with the Studio collection unticked, the lighting tutorial's last page ticks it again and still switches
the ghost light in it off, and with its camera icon off, or that of a collection of yours a light was moved into, each
tutorial's last page switches that camera icon on again; the study room's last pages switch its sun and window light on
again; Kat deleted and a Genesis 9 loaded in her place, which gets her rig's name, is another character: every piece
goes round her; Kat's skin preset paints her body; your copy of the studio world is kept; with the output on Video,
every render page still sets PNG; what the textures and shots tutorials put beside her is put away by the others and
comes back on their own pages; a darkened Exposure or False Color the shots tutorial left is put back, yours is not; the
dim shot, rendered, is mostly dark with a bright part, the turned-down one is dark all over; the textures pages give the
same leather whichever page came before; the framing buttons move only the Shot Camera. Needs the content library with Genesis 9 Starter Essentials (prints SKIP without it).

    LAYFIGURE_LIBRARY=~/LayfigureLibrary blender -b --factory-startup --python-exit-code 1 \
        --python tests/studio_check.py [-- NAME ...]

NAME: a tutorial (studio_light, studio_iray, studio_textures, studio_shots), two_characters or an edge case (see EDGES);
none means all. To run parts at the same time, give each its own LAYFIGURE_CACHE folder: they would write the same one.
LAYFIGURE_TEST_OUT=dir   renders <key>.png of each finished tutorial through its camera (Cycles, small and quick)
LAYFIGURE_TEST_PAGES=1   also renders <key>_pNN.png after each page (with LAYFIGURE_TEST_OUT)
LAYFIGURE_TEST_FAST=1    only the in-order run
"""
import gzip
import json
import math
import os
import re
import shutil
import sys
import tempfile
import traceback

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.environ.get("LAYFIGURE_PATH") or os.path.join(os.path.dirname(ROOT), "Layfigure")]
sys.path.insert(0, os.path.join(ROOT, "tests"))
import layfigure  # noqa: E402
import layfigure_tutorials  # noqa: E402

layfigure.register()
layfigure_tutorials.register()
from layfigure.bl import common, duplicate  # noqa: E402
from layfigure_tutorials import studio, tutorials  # noqa: E402
from layfigure_tutorials.modelling import kit, room_render  # noqa: E402
from layfigure_tutorials.studio import figure as fig, studio_iray as si, studio_light as sl  # noqa: E402
from layfigure_tutorials.studio import studio_shots as ss, studio_textures as st  # noqa: E402
import tutorial_pages as tp  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.environ.get("LAYFIGURE_TEST_OUT")
PER_PAGE = bool(os.environ.get("LAYFIGURE_TEST_PAGES"))
FAST = bool(os.environ.get("LAYFIGURE_TEST_FAST"))
by_key = {m.KEY: m for m in studio.MODULES}
mods = [by_key[a] for a in args if a in by_key] if args else studio.MODULES

if common.get_library().resolve(f"{fig.LIB}/Genesis 9.duf") is None:
    print("STUDIO SKIP: Genesis 9 Starter Essentials is not in the content library (LAYFIGURE_LIBRARY)")
    sys.exit(0)


def picture(path):
    """What the studio camera sees, rendered small with the scene's own engine and lights."""
    scene = bpy.context.scene
    if scene.camera is None:
        return tp.render(path)
    r = scene.render
    keep = r.resolution_percentage, r.filepath, scene.cycles.samples
    r.resolution_percentage, r.filepath = 30, path
    scene.cycles.samples = min(scene.cycles.samples, 32)
    bpy.ops.render.render(write_still=True)
    r.resolution_percentage, r.filepath, scene.cycles.samples = keep


def yours_lit(mod):
    """Your own character, selected: the pages work on it and load no Kat."""
    tp.fresh()
    kit.tidy_default_cube()
    ui = bpy.context.window_manager.layfigure
    if not ui.content:
        bpy.ops.layfigure.scan()
    ui.auto_skin = True
    assert bpy.ops.layfigure.load(path=f"{fig.LIB}/Genesis 9.duf") == {"FINISHED"}
    a = fig.find()
    assert a is not None and not kit.mine(a)
    for i, p in enumerate(mod.PAGES):
        if p.get("do"):
            tp.run(mod, i)
    figures = [o for o in bpy.data.objects if fig.is_figure(o)]
    assert figures == [a], f"the pages loaded another character: {[o.name for o in figures]}"
    mod.check()
    print("  on your own character: OK")


def select(a):
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    if a is not None:
        a.select_set(True)
    vl.objects.active = a


def lit_round(a, where):
    """Every studio piece of ours was made for `a`: the camera (focused on her), the lights pointing at her."""
    cam = bpy.context.scene.camera
    assert kit.mine(cam) and cam.name in (fig.CAMERA, ss.CAMERA) and fig.made_for(cam, a), \
        f"{where}: the camera was made for {cam.get(fig.MADE_FOR)}, not {a.name}"
    assert not cam.data.dof.use_dof or cam.data.dof.focus_object is a, f"{where}: the camera focuses on another"
    for o in fig.collection().objects:
        if kit.mine(o) and o is not cam:
            assert fig.made_for(o, a), f"{where}: {o.name} was made for {o.get(fig.MADE_FOR)}"
            assert all(c.target is a for c in o.constraints if c.type == "TRACK_TO"), f"{where}: {o.name} points away"


PIECES = [fig.CAMERA] + [n for m in studio.MODULES for n in m.OBJECTS if n != fig.CAMERA]


def placed(a):
    """Where each studio piece of ours (the camera too) is in her frame (fig.frame): {name: matrix}."""
    bpy.context.view_layer.update()
    inv = fig.frame(a).inverted()
    out = {}
    for n in PIECES:
        o = bpy.data.objects.get(n)
        if kit.mine(o):
            out[n] = inv @ o.matrix_world
    return out


def same_place(want, got, where):
    """Each piece sits in `got` where it sits in `want` (each in her own character's frame): to 1 cm, and turned the
    same way (to about a degree)."""
    assert sorted(got) == sorted(want), f"{where}: the pieces are {sorted(got)}, not {sorted(want)}"
    for n, m in want.items():
        off = (got[n].translation - m.translation).length
        turn = max(abs(x - y) for r, s in zip(got[n].to_3x3(), m.to_3x3()) for x, y in zip(r, s))
        assert off < 0.01 and turn < 0.02, f"{where}: {n} is {off:.2f} m from its place round her (turned {turn:.2f})"


def last(mod):
    """The index of the tutorial's last page that has a Do It for Me."""
    return max(i for i, p in enumerate(mod.PAGES) if p.get("do"))


def two_characters(mods):
    """Two characters of yours in the study room (its sun and window light on), the second selected: every page, in
    order, stays on the second (a page ends with the backdrop or a light selected, not her) and each tutorial's
    check() passes on it; then, the first selected, each tutorial's last page puts every piece round the first: each
    sits round her where it sat round the second (they are the same Genesis 9, standing apart and turned)."""
    tp.fresh()
    room_render.final()
    ui = bpy.context.window_manager.layfigure
    if not ui.content:
        bpy.ops.layfigure.scan()
    ui.auto_skin = True
    pair = []
    for x in (0.0, 2.0):
        select(None)                        # (a new character, standing apart and turned a little)
        assert bpy.ops.layfigure.load(path=f"{fig.LIB}/Genesis 9.duf") == {"FINISHED"}
        a = fig.find()
        a.location.x, a.rotation_euler.z = x, math.radians(15 * x)
        pair.append(a)
    first, second = pair
    assert first is not second and not kit.mine(first) and not kit.mine(second)
    bpy.context.view_layer.update()
    select(second)
    for mod in mods:
        for i, p in enumerate(mod.PAGES):
            if p.get("do"):
                tp.run(mod, i)
                lit_round(second, f"{mod.KEY} page {i + 1}")
        mod.check()
    round_second = placed(second)
    select(first)
    for mod in mods:
        tp.run(mod, last(mod))
    lit_round(first, "the first selected, each tutorial's last page")
    same_place(round_second, placed(first), "the first selected, each tutorial's last page")
    figures = [o for o in bpy.data.objects if fig.is_figure(o)]
    assert figures == [first, second], f"the pages loaded another character: {[o.name for o in figures]}"
    print("  two characters, the second selected, then the first: OK")


def character():
    """A plain Genesis 9 of yours (no skin, for speed), selected."""
    ui = bpy.context.window_manager.layfigure
    if not ui.content:
        bpy.ops.layfigure.scan()
    ui.auto_skin = False
    select(None)
    assert bpy.ops.layfigure.load(path=f"{fig.LIB}/Genesis 9.duf") == {"FINISHED"}
    a = fig.find()
    select(a)
    return a


def said(mod, page):
    """Do It for Me on `page` (from 1, as on screen): returns the status line."""
    tp.run(mod, page - 1)
    return tutorials.state["status"]


def lights(o):
    """Is `o` shown and in the render (its own camera icon on, and its collections')?"""
    return o.visible_get() and fig.in_renders(o)


ROOM_LIGHTS = ("Room Sun", "Room Window Light")


def other_lights_off():
    """From the lighting tutorial's dark page on, every light that is not one of its own is off: the study room's sun
    and window light, named on the status line, and the Iray tutorial's ghost light, a glowing plane (the Iray pages
    light the render with it again, also after its own screen icon is switched off, and name it). A light of yours
    with one of the tutorial's names, made by hand on its page, is the one its later pages use, and stays on."""
    tp.fresh()
    room_render.final()
    character()
    for page in (i + 1 for i, p in enumerate(sl.PAGES) if p.get("do")):
        st = said(sl, page)
        assert page != sl.DARK or all(n in st for n in ROOM_LIGHTS), f"the dark page does not name them: {st!r}"
        on = [n for n in ROOM_LIGHTS if page >= sl.DARK and lights(bpy.data.objects[n])]
        assert not on, f"page {page}: still lighting her: {on}"
    said(si, si.GHOSTS)
    ghost = bpy.data.objects[si.GHOST]
    assert lights(ghost), "the Iray ghost light page: the ghost light is off"
    st = said(sl, sl.DARK)
    assert not ghost.visible_get() and ghost.hide_render and si.GHOST in st, f"the dark page left it on: {st!r}"
    st = said(si, si.DOF)
    assert lights(ghost), "the Iray depth-of-field page does not light the render with the ghost light again"
    assert si.GHOST in st, f"the Iray depth-of-field page does not name the ghost light as switched on: {st!r}"
    ghost.hide_viewport = True                  # (its own screen icon: Disable in Viewports)
    st = said(si, si.RENDER)
    assert lights(ghost) and not ghost.hide_viewport, "the Iray render page leaves the ghost light's screen icon off"
    assert si.GHOST in st, f"the Iray render page does not name the ghost light as switched on: {st!r}"
    tp.fresh()
    a = character()
    for page in range(1, sl.FILLS):
        if sl.PAGES[page - 1].get("do"):
            said(sl, page)
    yours = bpy.data.objects.new(sl.FILL, bpy.data.lights.new(sl.FILL, "AREA"))
    bpy.context.scene.collection.objects.link(yours)
    yours.location = (1.0, -1.0, 1.6)
    select(a)
    st = said(sl, sl.RIMS)
    assert bpy.data.objects.get(sl.FILL) is yours and lights(yours), "your Studio Fill was not used as it is, lit"
    assert sl.FILL not in st, f"your Studio Fill was named as switched off: {st!r}"


def studio_collection_off():
    """The Studio collection switched off in the Outliner after both tutorials, the Iray ghost light on in it. Its
    checkbox unticked: the lighting tutorial's last page ticks it again for its pieces and still switches the ghost
    light off, naming both. Its camera icon off (Disable in Renders): each tutorial's last page switches it on again
    and names it, as for a collection of yours its key light was moved into; each tutorial's check() passes."""
    tp.fresh()
    character()
    for mod in (sl, si):
        for page in (i + 1 for i, p in enumerate(mod.PAGES) if p.get("do")):
            said(mod, page)
    studio, ghost = kit.collection(fig.COLL, create=False), bpy.data.objects[si.GHOST]
    assert lights(ghost), "the ghost light is off after the Iray pages"
    kit.layer(studio).exclude = True
    st = said(sl, sl.RENDER)
    assert not kit.layer(studio).exclude and f"'{fig.COLL}'" in st, f"Studio unticked: not ticked again, said: {st!r}"
    assert not lights(ghost) and si.GHOST in st, f"Studio unticked: the ghost light lights her ({st!r})"
    sl.check()
    for mod in (si, sl):
        studio.hide_render = True
        st = said(mod, mod.RENDER)
        assert not studio.hide_render and f"'{fig.COLL}'" in st, \
            f"Studio's camera icon off: {mod.KEY}'s last page left it off, or said nothing: {st!r}"
        mod.check()
    key, yours = bpy.data.objects[sl.KEYLIGHT], bpy.data.collections.new("My Lights")
    bpy.context.scene.collection.children.link(yours)
    for c in list(key.users_collection):
        c.objects.unlink(key)
    yours.objects.link(key)
    yours.hide_render = True
    st = said(sl, sl.RENDER)
    assert bpy.data.objects[sl.KEYLIGHT] is key and lights(key), "Studio Key in your collection: not used, or off"
    assert not yours.hide_render and "'My Lights'" in st, f"your collection's camera icon: not switched on: {st!r}"
    sl.check()


def room_lights_back():
    """The study room's last pages, after the lighting tutorial's dark page has switched its sun and window light off:
    each of its pages 6 to 9, and its final(), lights the room with both again (shown and in renders), and the status
    line names the ones it switched on again (page 6 builds its own window light again)."""
    tp.fresh()
    room_render.final()
    character()
    for page in (6, 7, 8, 9, None):
        said(sl, sl.DARK)
        assert not any(lights(bpy.data.objects[n]) for n in ROOM_LIGHTS), "the dark page left a room light on"
        if page:
            st = said(room_render, page)
        else:
            tutorials.state.update(status="Working...")
            room_render.final()
            st = tutorials.state["status"]
        off = [n for n in ROOM_LIGHTS if not lights(bpy.data.objects[n])]
        what = f"page {page}" if page else "final()"
        assert not off, f"the study room's {what} leaves {off} switched off"
        named = ROOM_LIGHTS[:1] if page == 6 else ROOM_LIGHTS
        assert all(n in st for n in named), f"the study room's {what} does not name {named} as switched on: {st!r}"


def her_name_again():
    """Kat, loaded by Do It for Me, deleted (her rig and meshes), and a Genesis 9 of yours loaded in her place: Blender
    gives her rig the name Kat's had. Standing aside and turned, and selected, she is another character: the lighting
    tutorial's last page, then the Iray tutorial's, put every piece round her, where it sits when built round her from
    scratch, and the lights point at her. (In a window, Layfigure gives a figure its id once the step that loaded
    her is done; here that is done by hand. Kat had none yet when her pieces were made: the Iray page still keeps her
    camera.)"""
    tp.fresh()
    tp.run(sl, last(sl))                # (no character in the scene: Do It for Me loads Kat)
    kat = fig.find()
    assert kat is not None and kit.mine(kat), "the lighting tutorial's last page did not load Kat"
    duplicate.give_ids()
    cam = bpy.data.objects[fig.CAMERA].session_uid
    tp.run(si, last(si))
    assert bpy.data.objects[fig.CAMERA].session_uid == cam, "Kat's camera was built again for Kat"
    lit_round(kat, "Kat")
    name, pieces = kat.name, [kat] + list(kat.children_recursive)
    select(None)
    with bpy.context.temp_override(selected_objects=pieces, active_object=kat, object=kat):
        assert bpy.ops.object.delete(use_global=False) == {"FINISHED"}      # (X > Delete)
    del kat, pieces
    assert name not in bpy.data.objects, f"Kat's rig {name} is still there"
    b = character()
    duplicate.give_ids()
    assert b.name == name, f"the Genesis 9 loaded in her place is called {b.name}, not {name}"
    b.location.x, b.rotation_euler.z = 1.0, math.radians(20)
    bpy.context.view_layer.update()
    select(b)
    tp.run(sl, last(sl))
    sl.check()                          # (its lights point at her; the Iray tutorial's ghost light is off)
    for mod in studio.MODULES[1:]:
        tp.run(mod, last(mod))
        mod.check()
    lit_round(b, "each tutorial's last page")
    got = placed(b)
    for n in PIECES:                    # (and every piece built round her from scratch)
        kit.remove_tree(bpy.data.objects[n])
    for mod in studio.MODULES:
        tp.run(mod, last(mod))
    same_place(placed(b), got, "Kat deleted, a Genesis 9 in her place")
    figures = [o for o in bpy.data.objects if fig.is_figure(o)]
    assert figures == [b], f"the pages loaded another character: {[o.name for o in figures]}"


SKIN = ("Head", "Body", "Arms", "Legs")


def surfaces(o):
    return {(s.material.get("layfigure_group") or s.material.name): s.material for s in o.material_slots if s.material}


def textures(m):
    return {n.image.name for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image} if m.node_tree else set()


def kat_skin_on_her_body():
    """With no character in the scene the pages load Kat, and her skin preset paints her body, not the biggest of her
    meshes (the Pixie Cut). Shown with a plain preset (one that does not name its meshes, so it paints the selected
    mesh): Kat's own, its mesh names taken out, in a library folder of its own."""
    real = common.get_library().resolve(fig.KAT_SKIN)
    with open(real, "rb") as f:
        raw = f.read()
    preset = json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
    maps = {m.rsplit("/", 1)[-1] for m in re.findall(r'"([^"]+\.(?:jpg|png|tif))"', json.dumps(preset))}
    preset["asset_info"]["type"] = "preset_material"
    for m in preset["scene"]["materials"]:
        m.pop("geometry", None)
    root, plain = tempfile.mkdtemp(prefix="plain_preset_"), "/Test/Kat Plain MAT.duf"
    os.makedirs(os.path.dirname(root + plain))
    with open(root + plain, "w") as f:
        json.dump(preset, f)
    keep, before = (os.environ.get("LAYFIGURE_LIBRARY", ""), fig.KAT_SKIN, fig._load), {}

    def loading(path, onto):                    # (her body's surfaces just before the preset)
        if path == plain:
            before.update(surfaces(fig.body(fig._figure_of(onto))))
        return keep[2](path, onto)
    os.environ["LAYFIGURE_LIBRARY"] = root + os.pathsep + keep[0]
    fig.KAT_SKIN, fig._load = plain, loading
    try:
        tp.fresh()
        a = fig.load_kat()
    finally:
        os.environ["LAYFIGURE_LIBRARY"], fig.KAT_SKIN, fig._load = keep
        shutil.rmtree(root, ignore_errors=True)
    after = surfaces(fig.body(a))
    painted = [g for g in SKIN if g in after and after[g] != before.get(g) and textures(after[g]) & maps]
    assert painted == list(SKIN), f"her skin surfaces painted by the preset: {painted}"


def studio_world_copy_kept():
    """A copy you make of the lighting tutorial's world, renamed, changed and in use, is yours: the next page puts
    Studio Dark back and keeps yours as you left it, with a fake user, and the status line says so; saved and opened
    again, it is there."""
    tp.fresh()
    character()
    said(sl, sl.DARK)
    ours = bpy.context.scene.world
    assert ours.name == sl.WORLD and kit.mine(ours), f"the dark page's world is {ours.name}"
    yours = ours.copy()
    yours.name = "My Dark"
    yours.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.25
    bpy.context.scene.world = yours
    st = said(sl, sl.SWEEP)
    w = bpy.context.scene.world
    assert w is not yours and w.name == sl.WORLD, f"the next page's world is {w.name}"
    assert yours.use_fake_user and "'My Dark'" in st, f"yours is not kept, or not said: {st!r}"
    assert abs(yours.node_tree.nodes["Background"].inputs["Strength"].default_value - 0.25) < 1e-6, "yours changed"
    folder = OUT or tempfile.mkdtemp(prefix="studio_check_")
    path = os.path.join(folder, "studio_world_copy.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, check_existing=False)
    bpy.ops.wm.open_mainfile(filepath=path)
    if not OUT:
        shutil.rmtree(folder, ignore_errors=True)
    assert "My Dark" in bpy.data.worlds, "saved and opened again, yours is gone"


def render_pages_on_video():
    """With the output on Video, FFmpeg (Output tab > Output: Media Type and File Format, as the sample scene
    tutorial's render settings leave them), each tutorial's render page works and sets Media Type Image, File Format
    PNG (Video has no PNG)."""
    tp.fresh()
    character()
    im = bpy.context.scene.render.image_settings
    for mod in studio.MODULES:
        im.media_type, im.file_format = "VIDEO", "FFMPEG"
        said(mod, mod.RENDER)                   # (tp.run: a page that fails fails the case)
        got = (im.media_type, im.file_format)
        assert got == ("IMAGE", "PNG"), f"{mod.KEY}'s render page leaves the output on {got}"


def put_away_and_back():
    """The textures tutorial's swatches and the shots tutorial's lamp stand in the picture beside her: the other studio
    tutorials hide them, in renders too, and name them; their own tutorial's last page shows them again. One of yours
    with such a name is left alone. The shots' lights go off on the lighting tutorial's dark page."""
    tp.fresh()
    character()
    said(st, st.RENDER)
    for mod in (sl, si, ss):
        said(st, st.RENDER)
        assert all(lights(bpy.data.objects[n]) for n in fig.SWATCHES), f"not back before {mod.KEY}"
        line = said(mod, mod.START)
        left = [n for n in fig.SWATCHES if lights(bpy.data.objects[n])]
        assert not left and all(n in line for n in fig.SWATCHES), f"{mod.KEY} leaves {left}, or does not say: {line!r}"
    st.page(st.RENDER)()
    st.check()
    for mod in (sl, si, st):
        said(ss, ss.PRACTICAL)
        assert lights(bpy.data.objects[ss.LAMP]), "the lamp is off on its own page"
        said(mod, mod.START)
        assert not lights(bpy.data.objects[ss.LAMP]), f"{mod.KEY} leaves the shots' lamp in its picture"
    said(ss, ss.RENDER)
    said(sl, sl.DARK)
    assert not any(lights(bpy.data.objects[n]) for n in ss.LIGHTS), "the dark page leaves a shots light on"
    kit.remove_tree(bpy.data.objects[ss.LAMP])
    yours = bpy.data.objects.new(ss.LAMP, bpy.data.meshes.new("yours"))
    bpy.context.scene.collection.objects.link(yours)
    said(si, si.START)
    assert yours.name == ss.LAMP and lights(yours), "your own Shot Lamp was put away"


def view_put_back():
    """The shots tutorial darkens the Exposure (page 2) and shows False Color (page 4). Every other studio tutorial's
    pages start from AgX and Exposure 0 again; an Exposure of yours is left alone."""
    tp.fresh()
    character()
    v = bpy.context.scene.view_settings
    for mod in (sl, si, st):
        for p, is_off in ((ss.MUDDY, lambda: v.exposure < -3), (ss.MEASURE, lambda: v.view_transform == "False Color")):
            said(ss, p)
            assert is_off(), f"the shots tutorial's page {p} does not change the view"
            said(mod, mod.START)
            assert (v.view_transform, v.exposure) == ("AgX", 0.0), f"{mod.KEY}: {v.view_transform}, {v.exposure}"
    v.exposure = 1.5
    said(sl, sl.START)
    assert v.exposure == 1.5, "your own Exposure was changed"


def dim_not_dark():
    """What the shots tutorial is about, measured on small renders (display brightness, 0 to 1): the low key and lamp
    shots are dark over most of the picture and still have a bright part; the ordinary portrait with its Exposure turned
    down has none; high key is bright over most of it."""
    tp.fresh()
    figure = fig.figure()                       # (Kat, with her skin)
    folder = OUT or tempfile.mkdtemp(prefix="studio_check_")
    got = {}
    for p in (ss.MUDDY, ss.LOW, ss.PRACTICAL, ss.HIGH):
        tp.run(ss, p - 1)
        if p == ss.PRACTICAL:                   # (her face has to do it, not the lamp)
            bpy.data.objects[ss.LAMP].visible_camera = False
        path = os.path.join(folder, f"dim_{p:02d}.png")
        picture(path)
        img = bpy.data.images.load(path)
        px = np.empty(len(img.pixels), np.float32)
        img.pixels.foreach_get(px)
        bpy.data.images.remove(img)
        y = np.sort(px.reshape(-1, 4)[:, :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32))
        got[p] = float(y[len(y) // 2]), float(y[int(len(y) * 0.98)])
    if not OUT:
        shutil.rmtree(folder, ignore_errors=True)
    print("  brightness (middle, brightest 2%):", {p: tuple(round(x, 2) for x in g) for p, g in got.items()})
    assert fig.find() is figure
    for p in (ss.LOW, ss.PRACTICAL):
        assert got[p][0] < 0.3 and got[p][1] > 0.5, f"page {p} is not dim with a bright part: {got[p]}"
    assert got[ss.MUDDY][1] < 0.3, f"the turned-down portrait has a bright part: {got[ss.MUDDY]}"
    assert got[ss.HIGH][0] > 0.5, f"high key is not bright: {got[ss.HIGH]}"


def textures_back_and_forth():
    """The leather and the light are as the page has them, whichever page came before: back on the Base Color page the
    leather has no bump and the light is in front; the last page straight after that has all of it."""
    tp.fresh()
    character()

    def state():
        kinds = {n.type for n in bpy.data.objects[st.LEATHER].material_slots[0].material.node_tree.nodes}
        a = fig.find()
        bpy.context.view_layer.update()
        x = (fig.frame(a).inverted() @ bpy.data.objects[st.LIGHT].matrix_world.translation).x
        return "BUMP" in kinds, abs(x) > 1
    for p, want in ((st.COLOUR, (False, False)), (st.RENDER, (True, True)), (st.COLOUR, (False, False)),
                    (st.BUMP, (True, False)), (st.METALS, (True, True))):
        said(st, p)
        assert state() == want, f"page {p}: bump and light at the side are {state()}, not {want}"


def framing_buttons():
    """The framing page's buttons frame the Shot Camera from as far away, and with the lens, as they say; the lights
    and the Studio Camera stay as they are. With no character in the scene, they say so."""
    tp.fresh()
    buttons = ss.PAGES[ss.FRAMING - 1]["actions"]
    try:
        buttons[0][2]()
    except RuntimeError as e:
        assert "no character" in str(e), e
    else:
        raise AssertionError("with no character, the button does nothing and says nothing")
    a = character()
    said(sl, sl.START)
    said(ss, ss.FRAMING)
    bpy.context.view_layer.update()
    others = {n: bpy.data.objects[n].matrix_world.copy() for n in (*ss.LIGHTS, fig.CAMERA)}
    for (label, _icon, press), frame in zip(buttons, ("close", "portrait", "medium", "full")):
        press()
        bpy.context.view_layer.update()
        cam = bpy.context.scene.camera
        lens, distance, *_r = ss.FRAMES[frame]
        at = fig.frame(a).inverted() @ cam.matrix_world.translation - fig.face(a)
        assert cam.name == ss.CAMERA and cam.data.lens == lens and abs(-at.y - distance) < 0.01, (label, at)
    moved = [n for n, m in others.items() if (bpy.data.objects[n].matrix_world.translation - m.translation).length > 1e-4]
    assert not moved, f"the buttons moved {moved}"


EDGES = [other_lights_off, studio_collection_off, room_lights_back, her_name_again, kat_skin_on_her_body,
         studio_world_copy_kept, render_pages_on_video, put_away_and_back, view_put_back, dim_not_dark,
         textures_back_and_forth, framing_buttons]
names = [*by_key, two_characters.__name__, *(c.__name__ for c in EDGES)]
unknown = [a for a in args if a not in names]
assert not unknown, f"nothing called {unknown}: {names}"

fails = []
for mod in mods:
    print(f"== {mod.KEY}: {mod.TITLE} ({len(mod.PAGES)} pages)")
    try:
        tp.check_tutorial(mod, out=OUT, per_page=PER_PAGE, fast=FAST, picture=picture)
        if not FAST:
            yours_lit(mod)
    except Exception as e:                  # noqa: BLE001 - every tutorial is checked, failures listed at the end
        traceback.print_exc()
        fails.append(f"{mod.KEY}: {e}")
if not FAST and (not args or two_characters.__name__ in args):
    print(f"== two characters: {', '.join(m.KEY for m in studio.MODULES)}")
    try:
        two_characters(studio.MODULES)
    except Exception as e:                  # noqa: BLE001
        traceback.print_exc()
        fails.append(f"two characters: {e}")
for case in [c for c in EDGES if not args or c.__name__ in args] if not FAST else ():
    print(f"== {case.__name__}")
    try:
        case()
        print("  OK")
    except Exception as e:                  # noqa: BLE001
        traceback.print_exc()
        fails.append(f"{case.__name__}: {e}")

print("STUDIO " + ("OK" if not fails else f"FAILED ({len(fails)}): " + "; ".join(fails)))
sys.exit(1 if fails else 0)
