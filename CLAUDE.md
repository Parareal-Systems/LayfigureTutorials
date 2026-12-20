# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Layfigure Tutorials is a Blender 5.3 extension with step-by-step tutorials: some use the Layfigure add-on (its own
repository, expected beside this one at `../Layfigure`, or where `LAYFIGURE_PATH` points), the others are plain Blender
modelling. `README.md` is the technical design doc. Read the matching bullet in its "How things work, briefly" before
changing a tutorial; "Known limits" lists what is deliberately missing. `docs/` holds the guide pages.

## Commands

```sh
./build.sh                      # build + validate dist/layfigure_tutorials-<ver>.zip, then open Blender with it and Layfigure in a throwaway profile
./build.sh --no-launch          # build + validate only
L=~/LayfigureLibrary:~/LayfigureLibrary/dependencies
# Modelling tutorials (no library needed); keys or groups (room, basics, physics, kitchen, character), renders with LAYFIGURE_TEST_OUT
LAYFIGURE_TEST_OUT=/tmp/x LAYFIGURE_TEST_PAGES=1 blender -b --factory-startup --python-exit-code 1 --python tests/modelling_check.py -- kitchen_tiles
# Tutorial edge cases, one case per fix (no library needed); case names or their start (replace_, save_), none for all
blender -b --factory-startup --python-exit-code 1 --python tests/tutorial_edges_check.py -- replace_
# Studio tutorials (need Genesis 9 Starter Essentials); studio_light, studio_iray, studio_textures, studio_shots, or a case.
# Parts run at the same time need a LAYFIGURE_CACHE folder each
LAYFIGURE_LIBRARY=$L blender -b --factory-startup --python-exit-code 1 --python tests/studio_check.py -- studio_light
# The sample scene, without a voice server and with a stand-in for Parley
LAYFIGURE_LIBRARY=$L blender -b --factory-startup --python-exit-code 1 --python tests/sample_scene_check.py -- quiet
# The sample scene itself -> samples/
LAYFIGURE_LIBRARY=$L blender -b --factory-startup --python layfigure_tutorials/cli.py -- build [--out DIR]
LAYFIGURE_LIBRARY=$L blender -b samples/weekend.blend --python layfigure_tutorials/cli.py -- preview|render
```

- Tests are standalone scripts: no runner, no pytest. Each ends by printing `<NAME> OK`. Without
  `--python-exit-code 1`, a failed assert in `blender -b` still exits 0.
- `tutorial_undo_ui.py` needs a real window. Run it without `-b`, with `BLENDER_USER_CONFIG` / `BLENDER_USER_SCRIPTS`
  pointed at a throwaway folder. Never run Blender against the user's own profile.
- A check that presses a tutorial's save button sets `window_manager.layfigure_tut_out` to a scratch folder first;
  otherwise the PNGs go to `~/LayfigureTutorials` (`tutorial_edges_check` uses `LAYFIGURE_TEST_OUT` or a temporary folder).

## Architecture

- `layfigure_tutorials/` must not import `layfigure` directly. Installed, Layfigure lives at
  `bl_ext.<repo>.layfigure`, and the add-ons can load in either order.
- Use `core.mod("walk")` or `core.lazy("walk")` instead. `core.scene` / `core.context` resolve `bpy.context` at use
  time.
- The exception is `cli.py`, which runs from the source tree and is excluded from the zip in its manifest.
- A tutorial is a list of page dicts (`tutorials.py`); the launcher shows `tutorials.SECTIONS`. The plain
  Blender modelling tutorials live in `layfigure_tutorials/modelling/`, one module per tutorial, registered in
  `modelling/__init__.py` `GROUPS`. Their Do It for Me must "jump to the end of the page": rebuild the tutorial's own
  pieces from scratch for that page via `kit.put` / `kit.need`, so pages work alone, in any order, and twice.
  - Ours is what `kit.mine` says: tagged with the name it got (`kit.tag`, `kit.new_data`) and still called that. A
    copy carries the tag under another name and is the person's, so never test the tag alone. Objects from the
    first release are tagged True: `kit.mine` counts one as ours only while its name has no Blender number, and
    `kit.named` (used by `put`, `need` and `replace`) tags it with its name when a page looks it up, so look a piece
    up with `kit.named`, not `bpy.data.objects.get`, where its ownership decides what happens to it. Never delete
    what is not ours: `put` parks it as "<name> (yours)"; only `kit.clear_startup` deletes one, and only an
    untouched startup cube, light or camera.
  - Look up materials, images, worlds and actions of ours with `kit.ours` / make them with `kit.new_data`, never by
    exact name. Collections are shared by name: get them with `kit.collection` / `kit.utilities`, which switch them back
    on in the view layer (checkbox, eye, Disable in Viewports, Disable Selection; `keep_switches` only where a page
    switches one off on purpose, as `kitchen_setup` does). An object a page needs but gets without `kit.need` goes
    through `kit.bring_in`. Hide objects with `kit.hide`. A piece another tutorial switches off on purpose, and that the
    page's result depends on, is shown and put back in renders, whatever switched it off (its eye, screen icon or camera
    icon, or the camera icon of a collection it is in or of a parent of that collection), and the status line says so
    (`figure.piece` for the studio's pieces, `room_render._switch_on` for the room's lights). A page that switches off
    what is not its own (the lighting tutorial's other lights, `studio_light._hide_others`) does so last, after every
    collection it switched on for its pieces.
  - Never take an object out of its mode, or run a Multires or sculpt operator on it, while Blender does not evaluate it
    (its collection excluded or disabled in viewports, or its own Disable in Viewports): Blender has freed its evaluated
    data, and an object in Sculpt Mode with Multires reads it and grows Blender to many GB. `kit.object_mode` and
    `kit.evaluated` switch it on first. A page that only takes an object out of its mode goes through `kit.object_mode`
    (`kit.evaluated(o, leave=True)`), so the status line names the mode; one that works on the object calls
    `kit.evaluated(o)`. With leave, one disabled in viewports itself is switched on even while Blender still evaluates
    it: Blender refuses to take it out of any mode but Edit Mode. Name objects on the status line with `kit._known(o)`,
    not `o.name`: during a `kit.replace` build the old one is called "<name> (replaced)".
  - An animation of the person's that a page takes off one of ours, or that sits on one it removes (also inside NLA meta
    strips, or used by an Action constraint on it or one of its bones), is kept with a fake user and named on the status
    line (`kit.keep_animation`; `kit.remove_tree` does it for what it removes). So is any other datablock of the
    person's that a page takes out of use (`kit.keep_unused`; `kit.remove_tree` keeps every one its objects and their
    data used directly, found with `bpy.data.user_map`; `kit.paint` keeps the materials it takes off). A new kind needs
    a hint in `kit.WHERE`, from Blender 5.3's own UI, with the step that adds its holder first when the rebuilt piece
    has none (Add Modifier > Geometry Nodes, then its browse button). Data linked from a library (`ID.library`) is left
    alone: a fake user does not keep it. Take an animation off with `kit.take_off_animation`, never by setting the
    action to None: it leaves NLA tweak mode first (the scene's too: `kit._tweak_mode_off` presses Tab in an NLA editor,
    an open one or an area switched to one for the call, with its filters showing everything, and puts the layout back;
    `kit._remove` does it before it removes a tweaked piece), clears the slot too and keeps the person's.
  - The character group (`char_*`) shares Pip from `character.py`: rebuild the body with
    `ch.pip(stage=/bound=/surface=)` and the rig with `ch.rig(build=...)`, never with a bare `kit.put`, or the other
    tutorials' layers are lost. Both go through `kit.replace`, which leaves the scene as it was when the build fails
    (every object the build made is removed and the old one gets its names back; data linked from a library is never
    renamed). `ch.rig()` with no build rebuilds a rig of ours that lacks bones (the bones tutorial's early pages) before
    anything uses it. Read a rig's bones with `ch.bones(o)`, not `o.data.bones`: pages and people leave the rig in Edit
    Mode, where `data.bones` still holds the bones from when Edit Mode began. Use the rig and Pip through `ch.rig()`,
    `ch.body()` and `ch.bound()` before you use a pose or run an operator on them: they hand them back out of Edit Mode
    (Pip out of Sculpt Mode too), even when they are not the active object, because `kit.object_mode` takes only the
    active object out of its mode (`ch.out_of_mode`; call it on Pip Sculpt before working on it). A check that must
    change nothing when it fails reads the rig with `ch.rig(as_is=True)`. What `ch.pip`'s layers after the build need is
    checked before the old Pip is taken apart (`char_paint.ready`, `char_skin.ready`), so a new layer with a natural way
    to fail gets such a check; an operator that needs Pip, the rig or the sculpt selected or rendered (Ctrl + P, a bake)
    runs inside `ch.at_hand`.
  - The studio tutorials (`studio/`, in the Layfigure section) use the same module format and kit, on a
    Layfigure figure (`studio/figure.py`: the one clicked last, the active object even when deselected, else
    the one the studio's pieces were made for, else any in the scene, else Kat loaded); pieces placed round her go
    through `figure.piece`. `figure.piece` and `figure.camera` know her by name and id (`figure.made_for`:
    Layfigure's `layfigure_uid`, else Blender's session id), never by name alone. They never change the figure,
    except for the skin the Iray tutorial sets on every page from its skin page on.
  - `tests/modelling_check.py` (and `tests/studio_check.py` for the studio tutorials) enforces this; look at its
    renders, since a passing check does not mean the model looks right. Text style: plain British English, exact
    Blender 5.3 menu paths and keys.
  - The tutorials add-on's manifest minimum is Blender 5.3: the pages follow 5.3's menus, and the rolling pin starts
    from the Quad Sphere that is new in 5.3. A tutorial that needs something newer raises it.

## Conventions

- Open work is in `TODO.md`: tick or remove an item in the commit that settles it.
- The tutorials must work with Genesis 9 Starter Essentials alone, and without a voice server.
- A change in behaviour ships with its docs in the same commit: the matching README bullet and the page in `docs/`.
- A fix to Do It for Me gets a case in `tests/tutorial_edges_check.py`.
- The pipeline raises the patch version on `main` by itself. Set `version` in `blender_manifest.toml` only for a
  bigger step, such as new tutorials (0.2.0).
- Commit subjects are plain descriptions of user-visible behaviour, with several changes joined by commas or
  semicolons. Do not use conventional-commit prefixes.
