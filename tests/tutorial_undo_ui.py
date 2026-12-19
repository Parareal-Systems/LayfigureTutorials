"""Real window: Do It for Me, and a page's own button, are one undo step each, also when they stop with an error
partway: one Ctrl + Z takes back just what they did, never your own step before it. The buttons are pressed as a
click does (the operator invoked in the tutorial window, with an undo push); Ctrl + Z is Undo over the 3D view.

    BLENDER_USER_CONFIG=<scratch>/config BLENDER_USER_SCRIPTS=<scratch>/scripts \\
        blender --factory-startup --python tests/tutorial_undo_ui.py

Prints TUTORIAL UNDO UI OK, or FAILED with what differs.
"""
import os
import shutil
import sys
import tempfile
import traceback

import bpy

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import layfigure_tutorials  # noqa: E402

layfigure_tutorials.register()
from layfigure_tutorials import tutorials  # noqa: E402
from layfigure_tutorials.modelling import room_shell  # noqa: E402

MOD = room_shell
PAGE = next(i for i, p in enumerate(MOD.PAGES) if p.get("do"))     # (its first page that builds something)
REAL = MOD.PAGES[PAGE]["do"]
ctx = bpy.context
state = {"failed": [], "snaps": {}}


def snapshot():
    """What Undo should bring back: the names in each store, and each object's type, place, parent, collections and
    visibility; the scene's camera and world."""
    out = {store: tuple(sorted(d.name for d in getattr(bpy.data, store)))
           for store in ("objects", "meshes", "materials", "collections", "worlds", "images", "cameras", "lights")}
    vl = ctx.view_layer
    out["placed"] = tuple(sorted(
        (o.name, o.type, tuple(round(c, 4) for c in o.matrix_world.translation), o.parent.name if o.parent else None,
         tuple(sorted(c.name for c in o.users_collection)), o.hide_get() if o.name in vl.objects else None)
        for o in bpy.data.objects))
    out["scene"] = (ctx.scene.camera and ctx.scene.camera.name, ctx.scene.world and ctx.scene.world.name)
    return out


def differs(a, b):
    return {k: (sorted(set(a[k]) - set(b[k])), sorted(set(b[k]) - set(a[k]))) for k in a if a[k] != b[k]}


def expect(ok, what):
    print(("  ok    " if ok else "  FAIL  ") + what, flush=True)
    if not ok:
        state["failed"].append(what)


def window(tutorial):
    return next(w for w in ctx.window_manager.windows if bool(w.screen.get("layfigure_tutorial")) == tutorial)


def over(win, kind):
    area = next(a for a in win.screen.areas if a.type == kind)
    return ctx.temp_override(window=win, area=area, region=next(r for r in area.regions if r.type == "WINDOW"))


def click(op, **props):
    """A tutorial button, as a click presses it: invoked in the tutorial window, with an undo push."""
    try:
        with over(window(True), "PROPERTIES"):
            return op("INVOKE_DEFAULT", True, **props)
    except RuntimeError as e:                   # (its ERROR report reaches a script as an exception)
        return f"error: {e}"


def ctrl_z():
    with over(window(False), "VIEW_3D"):
        bpy.ops.ed.undo()


def your_cube(name):
    """A cube of yours (Shift + A > Mesh > Cube): a step of its own; the snapshot after it is kept as `name`."""
    with over(window(False), "VIEW_3D"):
        bpy.ops.mesh.primitive_cube_add("EXEC_DEFAULT", True, location=(4.0, 4.0, 0.0))
    state["snaps"][name] = snapshot()


def stops_partway():
    REAL()                                      # (the scene is changed: the room's first box, the startup cube gone)
    raise RuntimeError("stopped partway on purpose")


def button(fail):
    def fn():
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("Partway", None))
        bpy.data.materials.new("Partway Material")
        if fail:
            raise RuntimeError("the page button stopped partway on purpose")
    return fn


def undone(what, want):
    """One Ctrl + Z after `what`: the scene is as in snapshot `want`."""
    ctrl_z()
    now = snapshot()
    expect(now == state["snaps"][want], f"one Ctrl + Z after {what}: as {want} (differences: "
                                        f"{differs(state['snaps'][want], now)})")


def s_open():
    ctx.window_manager.layfigure_tut_out = tempfile.mkdtemp(prefix="tutorial_undo_ui_")
    with ctx.temp_override(window=window(False)):
        bpy.ops.layfigure_tut.open(tutorial=MOD.KEY)
    tutorials.state.update(page=PAGE, status="")
    state["snaps"]["the start"] = snapshot()
    your_cube("after your cube")


def s_failed_do():
    MOD.PAGES[PAGE]["do"] = stops_partway
    try:
        r = click(bpy.ops.layfigure_tut.do)
    finally:
        MOD.PAGES[PAGE]["do"] = REAL
    print(f"failed Do It for Me: {r}; status {tutorials.state['status']!r}", flush=True)
    expect(snapshot() != state["snaps"]["after your cube"], "the failed Do It for Me changed the scene")
    expect(tutorials.state["status"].startswith("Could not do it"), "its status line says it could not")


def s_undo_failed_do():
    undone("a failed Do It for Me", "after your cube")


def s_undo_cube():
    undone("that (your cube's own step)", "the start")
    with over(window(False), "VIEW_3D"):
        bpy.ops.ed.redo()
    expect(snapshot() == state["snaps"]["after your cube"], "Redo brings your cube back")


def s_good_do():
    state["snaps"]["before Do It for Me"] = snapshot()
    r = click(bpy.ops.layfigure_tut.do)
    print(f"good Do It for Me: {r}; status {tutorials.state['status']!r}", flush=True)
    expect(r == {"FINISHED"} and snapshot() != state["snaps"]["before Do It for Me"], "Do It for Me did its page")


def s_undo_good_do():
    undone("a good Do It for Me", "before Do It for Me")


def s_failed_button():
    your_cube("after your second cube")
    page = MOD.PAGES[PAGE]
    state["actions"] = page.get("actions")
    page["actions"] = [("Test Button", "NONE", button(fail=True))]
    r = click(bpy.ops.layfigure_tut.action, index=0)
    print(f"failed page button: {r}; status {tutorials.state['status']!r}", flush=True)
    expect(snapshot() != state["snaps"]["after your second cube"], "the failed page button changed the scene")


def s_undo_failed_button():
    undone("a failed page button", "after your second cube")


def s_good_button():
    state["snaps"]["before the page button"] = snapshot()
    MOD.PAGES[PAGE]["actions"] = [("Test Button", "NONE", button(fail=False))]
    click(bpy.ops.layfigure_tut.action, index=0)
    expect(snapshot() != state["snaps"]["before the page button"], "the page button did its work")


def s_undo_good_button():
    undone("a good page button", "before the page button")
    if state["actions"] is None:
        MOD.PAGES[PAGE].pop("actions", None)
    else:
        MOD.PAGES[PAGE]["actions"] = state["actions"]


STEPS = [s_open, s_failed_do, s_undo_failed_do, s_undo_cube, s_good_do, s_undo_good_do, s_failed_button,
         s_undo_failed_button, s_good_button, s_undo_good_button]


def tick():
    """One step at a time, with the window drawn in between, as when you click."""
    if not STEPS:
        print("TUTORIAL UNDO UI " + ("OK" if not state["failed"] else f"FAILED ({len(state['failed'])}): "
                                     + "; ".join(state["failed"])), flush=True)
        shutil.rmtree(ctx.window_manager.layfigure_tut_out, ignore_errors=True)
        bpy.ops.wm.quit_blender()
        return None
    step = STEPS.pop(0)
    try:
        step()
    except Exception:                           # noqa: BLE001 - listed at the end
        traceback.print_exc()
        state["failed"].append(f"{step.__name__} raised")
    for win in ctx.window_manager.windows:
        for area in win.screen.areas:
            area.tag_redraw()
    return 0.75


bpy.app.timers.register(tick, first_interval=1.5)
