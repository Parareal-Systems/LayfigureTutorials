# Layfigure Tutorials

A Blender 5.3 extension with step-by-step tutorials, each in a window of its own with the steps, the keys and a
**Do It for Me** button:

- **Layfigure**: the sample scene (walk, wave and talk), a simple shirt and skirt, lighting a character, a
  photoreal render for people coming from Iray, Iray textures, and shots by mood (dim but not too dark, and others).
  These need the [Layfigure](https://github.com/Parareal-Systems/Layfigure) add-on and Genesis 9 Starter Essentials (free from DAZ), nothing else. The sample scene's
  spoken line also needs a [Parley](https://github.com/Parareal-Systems/Parley) voice server; without one she stays quiet.
- **Plain Blender modelling**: a study room, modelling basics, physics and cloth, a kitchen piece by piece, and a
  character to rig, sculpt and paint. These need no content library, and not Layfigure either.

For the people following them: [Tutorials and the sample scene](docs/tutorials.md) and
[Modelling tutorials](docs/modelling.md). This README covers the technical side.

## Build and install

```
./build.sh              # validates and writes dist/layfigure_tutorials-<version>.zip
./build.sh --no-launch  # only builds
```

Keep this repository beside **Layfigure**'s, in one folder: the scripts and tests that use Layfigure look for it at
`../Layfigure` (`LAYFIGURE_PATH` points them elsewhere). After building, the script opens Blender with both add-ons
installed and enabled in a throwaway profile, with `LAYFIGURE_LIBRARY` set to `~/LayfigureLibrary/` (and
`~/LayfigureLibrary/dependencies/` if present); Layfigure is built first when its `dist/` has no zip. Your own Blender
profile is not touched, and the throwaway one is deleted when Blender closes. `tools/try_in_blender.sh <zip>...` opens
a session for zips you already have.

The repository's Releases have the zip ready-built. A change to the add-on that reaches `main` is released by itself:
if the version in `layfigure_tutorials/blender_manifest.toml` is already out, the pipeline commits the next patch version
(`tools/next_version.sh`; 0.2.0 becomes 0.2.1) and publishes that, so pull before you go on working on `main`. For a
bigger step, set `version` in the pull request. Changes to tests and docs alone release nothing.

Install the zip from Blender: Preferences > Get Extensions > Install from Disk. It needs Blender 5.3 or newer (see
Known limits).

## Layout

```
layfigure_tutorials/      the add-on: tutorials and the sample scene
  core.py        finds Layfigure (source tree or bl_ext.<repo>.layfigure) and its modules
  tutorials.py   page lists per tutorial, the tutorial window and launcher panel
  scene.py       builds / previews / renders the sample scene
  clothes.py     simple shirt and skirt generated from the figure's rest-pose body
  cli.py         headless entry: blender -b --python layfigure_tutorials/cli.py -- build|preview|render
  modelling/     plain Blender modelling tutorials (no content library): a study room, modelling basics,
                 a kitchen piece by piece, a character; kit.py (shared helpers), layout.py (where each piece
                 goes), character.py (Pip), one module per tutorial
  studio/        lighting a Layfigure character and rendering it Iray-style in Cycles; figure.py (the
                 character, her frame, the portrait camera, the pieces placed round her), one module per
                 tutorial
tests/         headless Blender checks (and one that needs a window)
docs/          the guide pages for the tutorials
```

## How things work, briefly

Names such as `layfigure_uid` and `size.factor` are Layfigure's: its README explains them.

- **Simple clothes.** Shirt: body faces by skin-weight groups above the hip
  joints, short sleeves cut on upper-arm skin only, offset along normals, Laplacian-smoothed
  with the rim held, pushed back outside the body with a BVH, body weights copied. Skirt:
  rings from the waist, per-angle maximum radius of non-arm body vertices, monotonic,
  flared; waistband pinned. A shirt with a skirt is fully pinned and the skirt eased outside it.
- **Modelling tutorials.** Plain Blender, no content library or Layfigure needed: `modelling/`
  holds one module per tutorial (KEY, TITLE, PAGES in the same page format, OBJECTS, `final()`, `check()`). Do It for Me
  jumps to the end of its page: each page builds the tutorial's own version of what exists at that point from scratch (a
  builder per piece taking the page as its stage; `kit.put` rebuilds what the page changes, `kit.need` builds missing
  earlier pieces), so any page works on its own, in any order, and twice gives the same result. Do It for Me is one undo
  step, also when it stops with an error partway (and so is a page's own button: both still return FINISHED), so one
  Ctrl + Z takes back just what it did and nothing before it. Copy Path, Play from the Start, Back and Next push no undo
  step. Helpers (boolean cutters, empties, profiles) are parented to their piece; cutters live in a Utilities collection
  hidden from renders (the person's own Utilities is used only if it is already off in renders). `layout.py` places
  every piece, so the tutorials of a group build one scene (the room's render tutorial calls the other parts' `final()`;
  from its camera page on, it ends every Do It for Me with Room Camera as the scene camera, and the person's cameras are
  kept, unused; from its Sunlight page on, the lights a page needs, Room Sun and from the next page Room Window Light,
  end shown and in renders, whatever switched them off (H, their own screen icon (Disable in Viewports) or camera icon
  (Disable in Renders), the camera icon of a collection a light is in or of one of that collection's parents, or the
  lighting tutorial's dark page): the page that makes a light builds it again, and the later ones switch it on again and
  name it on the status line with its Outliner icons, the screen icon too when that was off. When no ticked way down the
  view layer to a light it needs renders it, a page switches on the camera icon of every collection on the first such
  way and names each collection once, with the lights it kept out, also when it builds the light again
  (`room_render._switch_on`); its render settings page sets the output's Media Type to Image before File Format PNG, as
  a Video output, which the sample scene tutorial's render settings leave, has no PNG). Colours come from one shared
  palette (`kit.PALETTE`); reference images are drawn in metres (`kit.Canvas`), shown as image empties and can be saved
  as PNGs for the by-hand route: `kit.save_image` writes a copy, through a temporary image, and leaves the image in the
  scene exactly as it was. The paint tutorial's Save the Painted Image and Save the Normal Map work as Image > Save As
  instead (`copy=False`): the image's path becomes the PNG and it is no longer unsaved. With no image of ours yet, each
  says which page's Do It for Me makes ours (page 6 for the painted image, the bake page for the normal map) and that
  Image > Save As (Shift + Alt + S) in the image editor saves one of the person's. An unpacked one reads from the PNG
  from then on; a packed one (as Do It for Me leaves them from page 9 on) stays packed (Save As would unpack it) and
  keeps using its packed copy, which holds the pixels as they are now. If that PNG is deleted while Blender is open, a
  later Do It for Me still packs the image, from the pixels it shows (`char_paint._pack`), because Blender packs an
  unchanged image from its file.
- **Ours and theirs.** Everything a tutorial makes (objects, materials, images, worlds, actions,
  collections; the pose asset too) carries a `tut_made` tag holding the name it got (`kit.tag`; `kit.new_data` makes a
  datablock and tags it under the name Blender gave it), and `kit.mine` counts it as ours while it keeps that name. A
  copy the person makes of one (Shift + D, P > Selection, a browse menu's duplicate button, the Outliner's Copy and
  Paste) carries the tag under another name, so it is theirs, and so is one of ours they rename. A datablock an earlier
  version made as "<name>.001", because one of the person's had the name, was tagged "<name>", so it counts as theirs
  now: it is never removed, and ours is made beside it. Objects saved by the first release carry `tut_made = True`, not
  a name: `kit.mine` counts such an object as ours only while its name has no number of the kind Blender gives a copy
  (".001"), so a copy the person makes of one is theirs, and is kept when a page builds again the piece it hangs on. A
  page that looks a piece up by its name (`kit.named`, which `kit.put`, `kit.need` and `kit.replace` use) tags such an
  object with that name, so the release's own numbered pieces (the vase's Kitchen Flower.001 to .004) are ours again and
  built again, and a copy made after that is the person's under any name. One the person renamed before a page looked it
  up cannot be told from ours, so it counts as ours, as it did then: one that hangs on a piece of ours goes when a page
  builds that piece again, and one on its own is never touched. An object of the same name that the person made is
  renamed "<name> (yours)" and hidden, never deleted. Blender's startup cube, light and camera are removed only while
  they match a new file exactly (`kit.startup`); changed ones stay or are parked. `kit.ours` finds a material, image,
  world or action of ours by the name it was made under: that name, or Blender's "<name>.001" when one of the person's
  had it first, never a copy. So the person's are left alone, and one of theirs that a page takes out of use is kept
  with a fake user and named on the status line, which says where it comes back. That is a world that a page's own world
  replaces (a copy of ours included; Blender's untouched startup World is not kept), back from the World tab's browse
  list. It is an animation on one of our objects that a page takes off, or that is on one a page removes or rebuilds
  (`kit.keep_animation`): as Blender 5.3 has it, one that was on the object comes back from Dope Sheet > Action Editor,
  one on its data from Properties editor > Object Data tab > Animation, one on its shape keys from that panel's Shape
  Keys row, once the piece has those shape keys again, and one an Action constraint used from Properties editor > Object
  Constraint tab: Add Object Constraint > Action, then its Action field (for a bone's: Bone Constraint tab, Add Bone
  Constraint > Action). And it is any other datablock (`kit.keep_unused`): a material in a slot of one of our objects,
  linked to the object or to its data, when a page removes, rebuilds or repaints that object (`kit.paint`, so also
  Colour the Room from the Palette), back from the Material tab's browse button; an image on a reference image of ours
  that a page builds again, back from Object Data tab > Image; an image in the Image Texture node of our Palette, Photo
  Print or Pip Paint material when a page sets that node again, back from the node's browse button in the Shader Editor.
  Where each kind comes back is in `kit.WHERE`, from Blender 5.3's own UI. The rebuilt piece has none of the person's
  modifiers or particle systems, so the step that adds one comes first: a node group comes back from the Modifier tab:
  Add Modifier > Geometry Nodes, then its browse button; particle settings from the Particle tab: + right of the list,
  then the browse button left of the settings' name. A text's font comes back from Object Data tab > Font, and any other
  kind from "the field it was in". `kit._where` sends a modifier's texture to that modifier added again: Add Modifier >
  Deform > Displace, Warp or Wave, or Add Modifier > Edit > a Vertex Weight modifier, then its texture's browse button
  (the submenus are in `kit.TEXTURED`); any other texture goes to "the field it was in". A camera's background image
  comes back from Object Data tab > Background Images: Add Image, then the image's browse button (a movie clip: Add
  Image, Movie Clip, then the movie clip's browse button). Any other image, or a node group that the object's data used
  rather than a modifier, goes to "the field it was in". `kit.remove_tree` keeps them for everything it removes: the
  object's own action (also the one NLA tweak mode put aside), its NLA strips' actions (inside meta strips too, which
  can nest) and the action of an Action constraint on the object or one of its bones; its data's and shape keys' actions
  when that data goes too; and every other datablock of the person's that the removed objects or their data used
  directly and that nothing uses now, found with `bpy.data.user_map` before anything is removed (`kit._used`): the
  materials in its slots and its data's, a reference empty's image, a node group, particle settings and so on. Shape
  keys go with their mesh and actions through `kit.keep_animation`, and Blender's own font (`<builtin>`, which our
  fridge's logo uses) is never kept or named. Nor is anything linked from a library file (`ID.library`: File > Link, and
  Blender's own Essentials, such as the Smooth by Angle group that Object > Shade Auto Smooth links). A fake user does
  not keep linked data: saving drops an unused linked datablock and its library. So `kit._used`, `kit.keep_unused` and
  `kit.keep_animation` give it none and say nothing. A library override is local data and is kept. A kept material keeps
  its images in use; ours are not kept (their page makes them again), and one still in use (an NLA strip's, say) needs
  nothing. Animations come off through `kit.take_off_animation`, which first takes the holder out of NLA tweak mode,
  where its action cannot be changed (`AnimData.use_tweak_mode`), then clears the action and its slot. That alone leaves
  the scene flagged as in tweak mode (`scene.is_nla_tweakmode`, read-only, cleared only by the NLA editor's Tab), and
  the NLA editor refuses to add or change strips. So once nothing in the scene is in tweak mode, `kit._tweak_mode_off`
  runs `nla.tweakmode_exit`, which takes every animation the editor lists out of tweak mode. The scene is checked with
  `kit._holders(scene)`: every datablock but the other scenes and the objects not in this one (Tab here does not reach
  them), and the node tree inside a material, world, light, texture or line style. An animation of the person's still
  in tweak mode is left so, and the scene with it. The call runs through `temp_override`
  in an NLA editor of a window that shows the scene, other than a temporary one (Preferences, a render) or the
  tutorial's own: one that is open, else another area switched to one for the call, a Dope Sheet or Timeline first and a
  3D Viewport last (`kit._nla_editor`), never an Image Editor in Paint or Mask mode (switched back, Blender brings it
  back in View mode). The operator acts only on the animations the editor lists, and refuses when it
  lists none ("No AnimData blocks in tweak mode to exit from"), so for the call the editor's filters are set as a new
  NLA editor has them, with Show Hidden on, and the scene gets an empty AnimData when it has none (cleared again
  afterwards). Afterwards, also when the call fails, the area is the editor it was, with every filter as it was.
  `take_off_animation` does this while the holder is still there. `kit._remove` (so `kit.remove_tree`) does it before it
  removes anything, once it has taken what goes out of tweak mode (not data another object still uses). Blender run in
  the background (-b) still has the startup file's window, so it works there too. Only when no window but the tutorial's
  own (or a temporary one) shows the scene is the flag left, and the status line says how to leave it: add an Empty in
  the 3D Viewport (Shift + A > Empty > Plain Axes) and press I, press Tab in an NLA editor, then Delete in the 3D
  Viewport. The action `kit.replace` carries over moves to the rebuilt body or rig instead, when that has none of its
  own: the one assigned before tweak mode, as the tweaked one belongs to an NLA strip, and the old one's strips go with
  it (one of the person's is kept and named).
- **Switched off in the Outliner.** Collections are shared by name (`kit.collection`): the pieces go
  into the person's collection of that name, as following the page by hand would. One that is off in the view layer
  (excluded, hidden by its eye, disabled in viewports, or unselectable: Disable Selection, the arrow icon; itself or a
  parent) is switched on again, or made selectable again, and the status line says so (`kit.switch_on`, which
  `kit.collection` and `kit.utilities` call: References and Utilities too, when a page uses them). `kit.need`, and
  `character.bound` for a Pip it uses as it is, do the same for the collection of the object they return
  (`kit.bring_in`), while the object's own eye, screen icon and arrow stay as they are (a page hides some pieces on
  purpose, and a reference image is unselectable on purpose); `create=False` only looks a collection up. Before a page
  takes the active object out of its mode, `kit.object_mode` makes sure Blender evaluates it (`kit.evaluated`). Blender
  stops evaluating an object whose collections are excluded or disabled in viewports, or that is disabled in viewports
  itself, and frees what it evaluated; one left in Sculpt Mode with a Multires modifier still points at those freed
  levels, and taking it out of Sculpt Mode reads them: Blender grew to many GB and crashed. So its collection is
  switched on and its own Disable in Viewports switched off, and the status line says so and why: the mode the page
  takes it out of, by Blender's name for it (Edit Mode, Sculpt Mode, Pose Mode, Weight Paint, Texture Paint...), for the
  collection switched on for it as for its own screen icon (`kit.evaluated(o, leave=True)`; `kit.bring_in` and
  `kit.switch_on` take the reason). With leave, the object's own Disable in Viewports is switched off even while Blender
  still evaluates it, as it does one that another object needs (Pip, whose eyes are its children, in Weight Paint or
  Texture Paint): Blender takes an object disabled in viewports out of no mode but Edit Mode ("Cannot edit hidden
  object"), and its eye never stops that. The status line calls the object by the name the person knows: while
  `kit.replace` builds, the old one is renamed "<name> (replaced)" (`kit._build_aside`), and `kit._known` gives the name
  it had. An object left in a mode in a collection that was then excluded keeps that mode but is no longer active: when
  a page ticks the collection again, `kit._object_mode_again` takes it out of its mode, and the status line names the
  collection, with the page's reason, not the mode (the object and the mode too only when its own Disable in Viewports
  was on as well, through `kit.evaluated(o, leave=True)`). When the person ticks the collection again by hand,
  `kit.object_mode` leaves the object in its mode, as it is no longer active (see Known limits). `char_sculpt.sculpt`
  gets Pip Sculpt evaluated the same way (`kit.evaluated`, without leave) before it measures, reshapes or rebuilds it
  (unevaluated, it measures as its base mesh only), saying the page works on it. The kitchen set-up page sets its five
  collections' switches as the page says, the person's too (saying so when one of theirs holds objects), and renames the
  startup scene's empty "Collection" to "Kitchen"; its later pages keep the switches (`keep_switches`), except that they
  switch on Kitchen, which they build in.
- **The character tutorials.** They share one character, Pip (`character.py`: its cage built ring by
  ring with bmesh, its bones, and the binding helpers). Its body is rebuilt from layers kept on it as custom properties
  (the body tutorial's page, the skin tutorial's binding, the paint tutorial's surface, the cloth tutorial's Collision),
  so one tutorial's Do It for Me keeps the others' work; `kit.replace` rebuilds the body or the rig keeping what hangs
  on it (children, bone parents, modifier and constraint targets, the action). While the new one is built, the old one
  is only renamed aside ("<name> (replaced)"), and so is its data when nothing else uses it (data linked from a library
  keeps its name: it cannot be renamed). It is taken apart only once the build has worked, so a build that fails leaves
  the scene as it was: every object the build made is removed, tagged or not (also one that failed as it was put into
  its collection, as an overridden collection refuses it), and the old one gets back exactly the names it gave up, so it
  is still ours. What can still fail after the build (taking the old one's action off, `kit.take_off_animation`) is done
  before anything is taken off it. The body's eyes and its paint, binding and Collision layers go on after that build
  (`character.pip`), so what they need is checked before the old body is taken apart, and a page that cannot do them
  fails with Pip as it was: a normal map still to bake while the Cycles add-on is switched off (`char_paint.ready`; the
  paint tutorial's page checks it before it even makes Pip Sculpt, and a bake kept for the session still works without
  Cycles), or a rig of the person's without the bones the skin tutorial's page needs, or any rig with Deform unticked on
  one of them: a deforming thigh.L from page 6 on (that page shows its weights), deforming hips and thigh.R from page 7
  on (the belly's fix), and a head bone from page 10 on (the eyes; `char_skin.ready`). The bake and Ctrl + P > With
  Automatic Weights run inside `character.at_hand`: for the operator, the objects are linked into the scene's own
  collection, which is never off, and their own Disable in Viewports, Disable Selection, Disable in Renders and H are
  switched off; all of it is put back afterwards. So what the person switched off on Pip, Pip Sculpt, the rig or a
  collection they are in does not stop them (switching a collection on is `kit.switch_on`'s), and if Ctrl + P still
  binds nothing, the page says Pip could not be selected. Any other failure in those later steps (none is known) leaves
  Pip rebuilt but off its rig, with its layers set: Ctrl + Z, or the next Do It for Me once the cause is fixed, puts it
  back. A rig of ours that lacks a bone of `character.all_bones()` (the bones tutorial's pages 2 to 8 make one) counts
  as missing wherever a page uses the rig as it is (`character.rig()` with no build, so `character.bound()`, every
  binding and `character.pip` for a bound Pip): it is built again finished first, through `kit.replace`, with the IK
  tutorial's controls when it still has them (`pip_pose`). The bones are read as they are now (`character.bones`, which
  `character.unfinished` and `char_skin.ready` use). A bone added, renamed or changed in Edit Mode reaches the rig's
  bones only when the rig leaves Edit Mode, and the bones tutorial's pages 2 to 10 end in Edit Mode, so a rig still in
  Edit Mode has its edit bones written to its bones first (`Object.update_from_editmode`). The check gets the rig as it
  is (`character.rig(as_is=True)`), so a page that fails leaves it in Edit Mode, with nothing moved. What then uses the
  rig (binding Pip, the eyes or the hat on a bone, a keyed pose) gets it from `character.rig()`, which takes it out of
  Edit Mode first: Blender evaluates no pose in Edit Mode, and `kit.object_mode` takes only the active object out of its
  mode, while a rig can be in Edit Mode without being the active object (unticking its collection's checkbox in the
  Outliner and ticking it again leaves it so). `character.out_of_mode` makes it the active object, goes to Object Mode
  and puts the active object back. `character.body()` and `character.bound()` hand Pip back out of Edit Mode and Sculpt
  Mode the same way. `char_sculpt.sculpt` takes our old Pip Sculpt out of them before it reshapes it (Multires > Reshape
  on it in Edit Mode crashes Blender), and the paint tutorial before it checks, rebuilds or bakes from it, as in Edit
  Mode Blender leaves out its Multires levels. The error of `char_skin.ready` says whose rig it is: it names missing
  bones first (add them, or rename a rig of the person's; on ours, Do It for Me on tutorial 2's last page builds the rig
  again), else the bones with Deform off and where Deform is ticked (Properties editor > Bone tab > the checkbox in the
  Deform panel's header). A rig of ours finished by hand without leaving Edit Mode is used as it is, with the person's
  own bones and properties on it. A rig of the person's is used as it is, and a bone added or deleted on it in Edit Mode
  counts at once.
- **Studio tutorials.** `studio/` lights and renders a Layfigure character, in the modelling
  tutorials' module format (Do It for Me jumps to the end of its page; `kit.put` / `kit.need`, and `figure.piece` for
  what is placed round her). They work on the figure the active object is part of (the one clicked last), even after it
  is deselected (`figure.find`); when the active object is not part of a figure (a page ends with the backdrop, a light
  or the camera selected), on the figure the studio was made for (the Studio Camera's, else the target of a Track To on
  one of its lights); else on any figure in the scene; else they load Kat (Genesis 9, the Kat dial, eyes, mouth and
  lashes, the base shirt and shorts, the Pixie Cut, and Kat's skin preset, applied with her body active: `figure.body`,
  as a plain material preset paints the active mesh), tagged as ours. Camera, lights and backdrop are placed in the
  figure's frame (the floor under her, turned the way her rig faces); the key, fill and rim lights point at the head
  bone with a Track To constraint. Each piece, and the camera, remembers the figure it was made for by her name
  (`studio_figure`) and her id (`studio_figure_id`): Layfigure's `layfigure_uid` (see Copies of a figure), which
  Layfigure gives a figure once the step that loaded her is done, or until then (Kat loaded by the same Do It for
  Me, or Blender run without a window) Blender's session id for her rig (`ID.session_uid`: never given to another object
  in the session, the same across renames and undo, new when the file is opened again). `figure.made_for` needs both to
  match (the session id she had before her `layfigure_uid` still does, in that session), so a figure who gets a deleted
  one's name (Kat deleted and Genesis 9 loaded: Blender names her rig Genesis 9 Rig again) is another figure; a piece
  marked with a name alone, by an older version, counts as another figure's. A page builds a piece of ours again when it
  was made for another figure, even one the page only needs, or when it is a light whose Track To points at another
  figure or at nothing (its figure was deleted), so once another figure is clicked, the next Do It for Me moves the
  page's camera, lights and backdrop to her; a piece a page needs ends shown and in renders, whatever switched it off
  (H, its own screen icon or its camera icon, the camera icon of a collection it is in or of a parent of it (Studio's,
  or that of a collection of the person's it was moved into), or the lighting tutorial's dark page): one the page builds
  again is new, and one it does not is switched on again and named on the status line; a collection's camera icon is
  switched on again and named either way (`figure.piece`). From its dark page on, the lighting tutorial hides every
  light that is not one of its own, by name (the person's, other tutorials' such as the study room's sun and window
  light, and the Iray tutorial's ghost light, an emissive plane), and leaves them out of renders. It does so last, once
  its pieces are in place, as a collection it switched on for them (Studio ticked again, or its camera icon switched on
  again) can hold another light, such as the ghost light; the Iray tutorial shows its ghost light again, in renders too,
  from its ghost light page on (the pages after it name it on the status line when it was off), and the study room's
  render tutorial its sun and window light on every page that needs them. A world of the person's, including a copy of
  one of ours, is kept with a fake user. `room_render.check()`, `studio_light.check()` and `studio_iray.check()` read a
  light's or a piece's render visibility through its collections (`room_render._in_renders`, `figure.in_renders`), not
  only its own camera icon. Both tutorials' render pages set the output's Media Type to Image before File Format PNG, as
  the study room's does. From its skin page on, every Iray page sets Principled subsurface scattering (Random Walk
  (Skin)) on the figure's own body materials except nails, eyes, mouth, lashes and brows: nothing else changes the
  figure.

- **Iray textures and shots by mood.** `studio_textures` puts test swatches beside her (`figure.SWATCHES`; leather,
  metal, lacquer, lace), their maps drawn with numpy and saved by its Save the Maps button. A swatch or light of ours
  remembers the page it was built for (`swatch_stage`), so going back or ahead builds it again as that page has it.
  `studio_shots` is one table, `SHOTS`: each mood is a row of numbers for the same lights, every page builds them all
  and switches off those the mood does not use, and the pages' text takes its numbers from the table. It has its own
  camera (Shot Camera, framed from `FRAMES`). What stands in the picture (swatches, Shot Lamp) is hidden by the other
  studio tutorials (`figure.put_away`), and `figure.hide_others` switches off every light not the tutorial's own. The
  shots tutorial marks the scene (`studio_view`) when it changes Color Management; `figure.camera` then puts AgX and
  Exposure 0 back for the others, and leaves settings the person made alone.
- **Physics tutorials.** `physics_bodies` uses the scene's Rigid Body World (the person's, if there is one: its cache
  and its Substeps and Iterations are only ever raised) and plays from frame 1. Its keyframe page builds all its
  bodies again in one order, as the solver's result depends on it, and keys them itself: Blender's Bake to Keyframes
  needs a window. In `physics_cloth` each page builds and plays only its own experiment; the flag's force fields have
  a Max Distance, and `check()` makes sure they reach no other cloth of the tutorial.

## Tests

```
blender -b --factory-startup --python-exit-code 1 --python tests/modelling_check.py [-- KEY ...]
blender -b --factory-startup --python-exit-code 1 --python tests/tutorial_edges_check.py [-- CASE ...]
LAYFIGURE_LIBRARY=... blender -b --factory-startup --python-exit-code 1 --python tests/studio_check.py [-- KEY ...]
LAYFIGURE_LIBRARY=... blender -b --factory-startup --python-exit-code 1 --python tests/sample_scene_check.py [-- quiet|voice]
BLENDER_USER_CONFIG=... BLENDER_USER_SCRIPTS=... blender --factory-startup --python tests/tutorial_undo_ui.py
```

`sample_scene_check` builds the sample scene from Genesis 9 Starter Essentials alone, without a voice server and with a
stand-in for one (the cloth and hair are not baked).

`modelling_check` needs no library: for each modelling tutorial (or the ones named, by tutorial key or group: `room`,
`basics`, `physics`, `kitchen`, `character`) it runs every page's Do It for Me in order and the tutorial's `check()`
on that result, then each page on its own and each twice in a row (the same result), then `final()` in a fresh scene.
The on-its-own runs and `final()` start as in a new Blender session: the tutorial modules' `*_cache` dicts are cleared
(`tutorial_pages.forget`). It checks that a person's own object of the same name is kept, and that a copy of one of
ours made as Shift + D makes it (its own data and its own copies of its actions, the materials shared: Blender's
default Duplicate Data) is the person's and stays when the last page runs again. Then copies of our images are put in
place of ours, only in the Image Texture and Environment Texture nodes of the tutorial's own materials, worlds and
node groups and on its reference empties, wherever they hold ours; when one is in use, every page runs again as a
round of its own (a copy of one of our materials would hold them too and hide a loss). Then come copies of every
material, world and action of ours: a material copy in every slot of the tutorial's objects that holds ours, the world
copy as the scene's world, an action copy on our objects, their data and their shape keys. Only the tutorial's own get
copies: a copy on one of the person's would stay in use and hide a loss. Ours left unused are removed, as saving and
reopening would, and every page runs again: each copy must stay the person's (never found by `kit.ours`, never
removed) and still be in use or kept with a fake user. With `LAYFIGURE_TEST_OUT=dir` it renders each finished tutorial
(Workbench), with `LAYFIGURE_TEST_PAGES=1` also after every page; `LAYFIGURE_TEST_FAST=1` only runs the pages in order
and `check()`.

`tutorial_edges_check` needs no library either. It has one case for each fix to Do It for Me and the pages' buttons,
driven through the pages, their buttons and checks (`-- CASE` runs the cases whose names start with it):
- a rebuild of Pip's rig or body that fails partway leaves the scene as it was (`kit.replace`): nothing detached or
  left over, the old one with its exact name. That holds with a rig of the person's own, with the Character collection
  excluded (apart from its objects coming back into the view layer as it is switched on), when the build fails as it
  puts the new object into its collection (as an overridden collection refuses it), and with Pip's mesh linked from a
  library (which cannot be renamed). With Character excluded, the rig page works, ticks Character again and says so;
  rebuilt while an animation of the person's on it is open in NLA tweak mode, the rig keeps everything on it: the new
  rig is out of tweak mode and carries our own animation, the one assigned before tweak mode, and the person's, whose
  strip went with the old rig, is kept with a fake user and named on the status line;
- after an early page of the bones tutorial (a rig with no arms yet), the pages that bind Pip (the skin tutorial's,
  the body and paint tutorials' on a bound Pip, the props and cloth tutorials') bind it again, to the finished rig
  built again; our rig from its page 2, finished by hand in Edit Mode with a bone of the person's and still in Edit
  Mode, is bound by the skin tutorial's page 3 as it is, that bone kept;
- what Pip's later layers need is checked before the old Pip is taken apart: a binding page with a Pip Rig of the
  person's that lacks a bone it needs (page 7 without thigh.R; page 6, which shows thigh.L's weights, with no legs), and
  the bake page with the Cycles add-on switched off, each fail with the scene as it was and say why (with Cycles on
  again, it bakes). So does page 6 with Deform unticked on thigh.L, of our rig or of a Pip Rig of the person's: the
  status line names the bone and the Bone tab, and does not call our rig the person's. A Pip Rig of the person's whose
  thighs were just added in Edit Mode, still in Edit Mode, is bound by page 7. The bake works with the Character
  collection off in renders, Pip Sculpt unselectable, or Pip Sculpt in a collection of the person's with its eye closed,
  and what was switched off stays off. When Ctrl + P binds nothing, the skin tutorial's pages say so;
- Save the Painted Image and Save the Normal Map work as Image > Save As, the drawings and the palette are saved as
  copies, and a paint page still packs its image after the saved PNG is deleted; each is saved and opened again;
- a collection a page works in, switched off in the Outliner (excluded, hidden by its eye, disabled in viewports,
  inside an excluded collection of the person's, or with our objects moved into one), is switched on again. It tries
  eight pages (`SWEEP`): a page that builds pieces in each of the room, basics and kitchen groups, and the character
  pages that enter Edit Mode, rebuild the rig, bind Pip, enter Pose Mode on a rig they only need, and follow Sculpt
  Mode. Pip alone moved into an excluded collection is brought back by the props and cloth tutorials. The Character
  collection made unselectable (Disable Selection) is made selectable again, and the status line says so, when the
  skin tutorial binds Pip;
- Pip Sculpt left in Sculpt Mode, then switched off so that Blender stops evaluating it (Character, or a collection of
  the person's round it, disabled in viewports; Pip Sculpt alone in a collection of the person's that is disabled or
  excluded; Pip Sculpt itself disabled in viewports): another tutorial's page and the sculpt tutorial's pages switch it
  on again, and say so, before they take it out of Sculpt Mode or reshape it. While the page runs, those operators are
  refused on an object Blender does not evaluate, so a broken tree fails the case instead of growing Blender. Pip left
  in Edit Mode, with Character disabled in viewports or its own Disable in Viewports on: a page of another tutorial that
  only takes it out of Edit Mode names on the status line what it switched on and the mode. With its own Disable in
  Viewports on and Character excluded, the rig page that ticks Character again, and a body page that builds Pip again,
  name Pip as the person knows it (not "Pip (replaced)") and Edit Mode. Pip left in Weight Paint or Texture Paint with
  its own Disable in Viewports on, which Blender still evaluates: another tutorial's page takes it out of that mode,
  naming Pip and the mode;
- an object left in Edit Mode or Sculpt Mode, also while it is not the active object (put in that mode, then its
  collection's checkbox unticked and ticked again): our rig from the bones tutorial's page 2, finished by hand in Edit
  Mode and no longer active, is bound by the skin tutorial's last page, with the eyes on its head bone where they were;
  our finished rig in Edit Mode, active or not, keys the same reach on the props tutorial's page 6 as in Object Mode;
  Pip in Edit Mode, not active, is taken out of it by the props tutorial's last page, which passes its check; from Pip
  Sculpt in Edit Mode, not active, the bake page bakes the same normal map as from Pip Sculpt in Object Mode; with Pip
  Sculpt in Edit Mode or Sculpt Mode, not active, the sculpt tutorial's pages 7 and 11 take it out of that mode before
  they reshape it (Multires > Reshape is refused on it in Edit Mode while the case runs, as Blender crashes there) and
  end in their own mode, and page 11 passes `check()`;
- `kit.collection(create=False)` only looks, and Colour the Room from the Palette colours only what is in the view
  layer;
- the kitchen's set-up page says what it switches on the person's own Trash and Backups;
- copies of our worlds and animations are the person's: a page that takes one off keeps it with a fake user and names it
  on the status line. So does a page that builds one of our pieces again with an animation or a material of the person's
  on it (a copy of ours from the duplicate button, in its slot linked to the mesh, or a new one, in a slot linked to the
  object: tried on the sofa, the dining table and Pip's hat), with animations of theirs in NLA meta strips (one inside
  another) on the dining table, or used by Action constraints on Pip Rig's head bone and on Pip Hat (each named once;
  the rig's goes back into a new Action constraint's Action field), or with a Geometry Nodes group, particle settings
  and a modifier's texture of theirs on the dining table, or a background image of theirs on Room Camera (Blender's own
  font on the fridge's logo is neither kept nor named). So do a page that sets the image of our Palette, Photo Print or
  Pip Paint material again over one of the person's, and Colour the Room from the Palette on a piece with materials of
  the person's (linked to its mesh and to the object). A node group and a material linked from a library file of the
  person's, and Blender's own Smooth by Angle group from Object > Shade Auto Smooth, on the dining table get no fake
  user and are not named. The pose asset page makes its own beside an action of the person's with its name;
- with an animation of the person's open in NLA tweak mode on our rig or cup, the pages that take an animation off it or
  put their own on still work: the cloth tutorial's twirl page and the page before it, the props tutorial's reach page,
  and its page before the reach with the rig or the cup in tweak mode. Each leaves tweak mode with the right action of
  ours on (the twirl, none, the reach, none); what comes off is the action assigned before tweak mode (the reach page
  keeps the twirl with a fake user), and the person's stays in its strip or, when the page builds the cup again, is kept
  and named. With the person's opened by the NLA editor's own Tab, the pose tutorial's page 5, which takes the rig's
  animation off, also leaves the scene's tweak mode, so the NLA editor's Track > Add works again: with an NLA editor
  open (on its default filters, with Only Show Selected on, or with Show Hidden off and the rig hidden; its filters are
  as they were afterwards) and with none open, and nothing is said of the NLA editor. So does kitchen_table page 8,
  which builds the dining table again with the person's animation on it in tweak mode and nothing else animated, in the
  same four ways, without giving the scene animation data. An animation of the person's on a material's node tree, still
  in tweak mode, stays so, and so does the scene, with an NLA editor open;
- in a file saved by the first release of the tutorials (every tag True), a Shift + D copy of one of our pieces is the
  person's: the page keeps it and still builds ours again. The release's own numbered pieces (the vase's Kitchen
  Flower.001 to .004) are ours: the vase's last page builds them again in place, on the bouquet, parks nothing as
  "(yours)" and names nothing on the status line;
- the render tutorial's camera is the scene camera from its camera page on, and its last page puts its world in place of
  another tutorial's. After the lighting tutorial's dark page, the render tutorial's pages that need the room's sun and
  window light (5 to 9, and its `final()`) light the room with them again and name the ones they switched on again
  (pages 5 and 6 build their own light again), also when a light's own screen icon is off (page 7 and `final()`), or
  when a collection's camera icon keeps a light out of renders (Study Room's, that of a collection of the person's Study
  Room was put in, or of one Room Sun was moved into; page 9 and `final()`): the page switches that camera icon on again
  and names the collection, and `room_render.check()` passes; a page whose lights are on says nothing of them. With the
  output on Video, its render settings page still sets PNG;
- the tutorials add-on's manifest asks for at least the first Blender with every recent API its code uses, and
  Blender refuses it on older releases.

Its save buttons write into `LAYFIGURE_TEST_OUT` (by default a temporary folder, removed at the end), never
`~/LayfigureTutorials`.

`studio_check` does the same as `modelling_check` for the studio tutorials (`studio_light`, `studio_iray`,
`studio_textures`, `studio_shots`; it needs Genesis 9 Starter Essentials in the library and prints SKIP without it),
then runs each on a character of the person's own and checks that no other one is loaded. Then, with two characters in
the study room (whose lights the lighting tutorial must switch off), it runs every tutorial on the second one
selected, checking after each page that every piece was made for her and the lights point at her, then selects the
first: each tutorial's last page moves every piece to her, each piece and the camera sitting in her frame where they
sat in the second's (to 1 cm, turned the same way). Last come the edge cases (name tutorials, `two_characters` or
cases after `--` to run only those; to run parts at the same time, give each its own `LAYFIGURE_CACHE` folder): from
the dark page on, every other light is off (the study room's sun and window light, the Iray tutorial's ghost light),
but a light of the person's with one of the tutorial's names stays on, and the Iray tutorial's depth-of-field and
render pages switch the ghost light on again and name it, the render page after its own screen icon was switched off;
with the Studio collection unticked after both tutorials, the lighting tutorial's last page ticks it again and still
switches the ghost light in it off, naming both, and with Studio's camera icon off, each tutorial's last page switches
it on again and names it, as the lighting tutorial's does for a collection of the person's that its key light was
moved into, each `check()` passing; the study room's pages 6 to 9 and its `final()` light the room with its sun and
window light again after the dark page, and name the ones they switched on again (page 6 builds its window light
again); Kat, loaded by Do It for Me, deleted, and a Genesis 9 loaded in her place, which gets her rig's name, moved,
turned and selected: each tutorial's last page puts every piece round her where a build from scratch puts it, and the
lights point at her (ids are given by hand, as Layfigure gives them in a window); Kat's skin preset paints her body,
not her biggest mesh (shown with a plain preset in a library folder of its own); a copy the person made of the studio
world is kept; and with the output on Video (FFmpeg, as the sample scene tutorial's render settings leave it), each
tutorial's render page still works and sets Media Type Image and File Format PNG. The newer cases: swatches and the
lamp are put away and come back; the shots tutorial's view settings are put back; the dim shots, rendered, are mostly
dark with a bright part and the turned-down one is not; the textures pages are the same whichever came before; the
framing buttons. Its renders are small Cycles pictures through the studio camera. Both share
`tests/tutorial_pages.py`.

`tutorial_undo_ui` opens a real window and checks that Do It for Me, and a page's own button, are one undo step each,
also when they stop with an error partway: one Ctrl + Z takes back just what they did. It needs a real window: run it
with `BLENDER_USER_CONFIG` / `BLENDER_USER_SCRIPTS` pointed at a throwaway folder so your own Blender profile is not
touched.

`LAYFIGURE_LIBRARY` may hold several folders separated by `:`.

## Known limits

- The tutorials add-on needs Blender 5.3 or newer (`blender_version_min` 5.3.0), and an older
  Blender refuses to install it: its pages follow Blender 5.3's menus and keys, and the rolling
  pin starts from the Quad Sphere that is new in 5.3 (`bmesh.ops.create_quadsphere`).
- Tutorials: an image of the person's put into the Environment Texture node of a tutorial's world (Study Room World, the
  studio's worlds) is left with no user when a page builds that world again, so saving drops it (the tutorial's own sky
  photo there is loaded untagged, so keeping theirs would keep it too). More generally, a datablock of the person's that
  only one of the tutorial's own datablocks uses (an image they put in a node of one of our materials that no page sets
  again, say) is not kept when ours falls out of use: `kit._used` looks only at what the removed objects and their data
  use. With no window but the tutorial's own (or a temporary one) showing the scene, or none with an area other than an
  Image Editor in Paint or Mask mode (that editor maximized with Ctrl + Space, say), a page that takes an animation out
  of NLA tweak mode leaves the scene flagged as in tweak mode, and the status line gives the steps to leave it (see Ours
  and theirs). Only the scene the page works in leaves tweak mode: another scene that shows the same piece (a Linked
  Copy), where Tab was pressed too, stays flagged. An area switched to the NLA editor for that moment keeps an NLA
  editor, unseen, among its editors, as switching it by hand does. A collection's camera icon is switched on again only
  for the lights and pieces a page needs: with both room lights moved out of Study Room and Study Room's camera icon
  off, F12 renders the lights without the room, and nothing says so. A light or piece in a collection the person
  unlinked from the scene (Outliner: Unlink) is not brought back, as `kit.need` switches on only collections that are
  in the scene: the render pages say "Done." without it, and `room_render.check()` fails. An object of ours left in a
  mode (Edit Mode, say) while it is not the active object, as
  unticking its collection's checkbox in the Outliner and ticking it again leaves it, can stay in that mode through a
  page that uses it without building it again: `kit.object_mode` takes only the active object out of its mode, and only
  the character tutorials take Pip, Pip Rig and Pip Sculpt out of Edit Mode and Sculpt Mode whatever is active
  (`character.out_of_mode`). The study room's walls tutorial's last page then leaves the Room in Edit Mode, where its
  Boolean window cut is not shown, and says "Done." (`room_shell.check()` fails). A first-release object the person
  renamed counts as the tutorial's (see Ours and theirs). The studio camera, or a piece round her, made by the Do It for
  Me that loaded Kat is marked with her session id, which changes when the file is opened again: unless a later Do It
  for Me used it before the file was saved, the first page that uses it after the file is opened again builds it again,
  once, in the same place round her.
- Blender itself reads freed memory when an object in Sculpt Mode with a Multires modifier is switched off so that
  Blender stops evaluating it (its collection excluded or disabled in viewports, or the object disabled in
  viewports): saving then, or leaving Sculpt Mode by hand, can grow Blender to many GB and crash it, and so can
  Blender's autosave, which writes the sculpt's Multires levels into the file first, as saving does. Not every time:
  it depends on what the freed memory holds. The modelling and studio tutorials' Do It for Me switches such an object
  on first (`kit.evaluated`); the sample scene and shirt-and-skirt tutorials' pages, Make a Shirt and Make a Skirt,
  and Blender's own save do not. The sculpt tutorial's pages 3 to 9 end in Sculpt Mode: leave it (Ctrl + Tab > Object
  Mode) before switching the Character collection off.
