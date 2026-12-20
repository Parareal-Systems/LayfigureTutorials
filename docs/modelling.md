# Modelling tutorials

The **Layfigure Tutorials** add-on also teaches plain Blender modelling, from your first cube
to a whole kitchen and a character you rig, sculpt and paint. These tutorials need no content
library (and not Layfigure either): every piece is modelled from Blender's own shapes. They
are written for Blender 5.3, so the add-on needs Blender 5.3 or newer, and some use what is new
in it, such as the Quad Sphere the rolling pin starts from.

Open the 3D view's sidebar (**N**), **Tutorials** tab. The tutorials are in groups: click a
group's name to open or close it, then click a tutorial. It opens in a window of its own, one step
per page, like the [other tutorials](tutorials.md).

## Do It for Me

On a modelling page, **Do It for Me** jumps to the end of that page: it builds the tutorial's own
version of the piece as it is after the step. So you can start on any page, skip a step you
already know, or compare your model with the tutorial's.

- If you made an object with the same name yourself, yours is kept: it is renamed
  "*name* (yours)" and hidden (click its eye in the Outliner to show it again).
- The tutorial's own objects, materials, images, worlds, animations and collections are the ones
  that still have the name it gave them. A copy you make of one is yours: Shift + D or
  P > Selection for an object, the duplicate button beside the name in the Material or World tab
  or the Action Editor, or Copy and Paste in the Outliner. So is one you rename.
- Blender's startup cube, light and camera are removed only while they are exactly as a new file
  has them. A cube you have changed stays; a light or camera you have changed, on the pages that
  say to delete it, is kept as "Light (yours)" or "Camera (yours)", hidden and left out of renders.
- The tutorial never edits your own materials, images, worlds and animations. If one of yours has
  the name a tutorial uses (Wood, say), the tutorial makes its own beside it (Wood.001). In a file
  saved with an earlier version of the tutorials, the tutorial's own Wood.001 and the like now
  count as yours: they are left alone, and the tutorial makes its own beside them.
- In a file saved with the first version of the tutorials, a copy you make of one of the tutorial's
  objects (Shift + D, or Copy and Paste in the Outliner) is yours, as in a new file. An object of
  the tutorial's that you renamed in such a file, before a Do It for Me built it again, still
  counts as the tutorial's: it goes when a page builds again the object it hangs on. To keep it,
  make a copy of it with Shift + D, or clear its parent first (Alt + P > Clear and Keep
  Transformation).
- When a page builds one of the tutorial's objects again, repaints it or takes something off it,
  what of yours was on it is kept: a material in one of its slots, an animation on the object, its
  mesh or its shape keys (also one in NLA meta strips, or one that an Action constraint on it or
  on one of its bones uses), the image a reference image shows, and anything else of yours it
  used, such as a Geometry Nodes group, particle settings, a texture, a font, or a background
  image on the tutorial's camera. So is an image of yours in the Image Texture node of the
  tutorial's Palette, Photo Print or Pip Paint material when a page sets that node again, and a
  material of yours that **Colour the Room from the Palette** takes off. One that nothing else
  uses gets a fake user, so saving keeps it, and the status line names it and says where it comes
  back from (what held it comes first, as the rebuilt piece has none of your modifiers or particle
  systems):
  - a material: Properties editor > Material tab, the browse button left of the material's name;
  - a reference image: Properties editor > Object Data tab > Image, the browse button left of the
    image's name;
  - an image in a material's node: that Image Texture node's browse button, in the Shader Editor;
  - an animation that was on the object: Dope Sheet > Action Editor;
  - one on its mesh: Properties editor > Object Data tab > Animation;
  - one on its shape keys: the Shape Keys row of that same Animation panel, which shows once the
    object has those shape keys again;
  - one that an Action constraint used: Properties editor > Object Constraint tab (the Bone
    Constraint tab for a bone's), Add Object Constraint > Action (or Add Bone Constraint >
    Action), then pick it in the constraint's Action field;
  - a Geometry Nodes group: Properties editor > Modifier tab, Add Modifier > Geometry Nodes, then
    its browse button;
  - particle settings: Properties editor > Particle tab, the + right of the list, then the browse
    button left of the settings' name;
  - a texture a modifier used: Properties editor > Modifier tab, Add Modifier and that modifier
    again (Deform > Displace, say), then its texture's browse button;
  - a font: Properties editor > Object Data tab > Font, the browse button left of the font's name;
  - a camera's background image: Properties editor > Object Data tab > Background Images, Add
    Image, then the image's browse button (a movie clip: Add Image, Movie Clip, then the movie
    clip's browse button);
  - anything else: the field it was in.
- Something of yours linked from a library file (File > Link), or Blender's own Smooth by Angle
  group that Object > Shade Auto Smooth adds, is neither kept nor named: it stays in its library
  file, and Blender does not save a linked datablock that nothing uses, so link it again (for
  Smooth by Angle, Object > Shade Auto Smooth again).
- Do It for Me also works while an animation is open in the NLA editor's tweak mode (Tab in the NLA
  editor). Where it takes an animation off, or builds again the piece it is on, it leaves tweak
  mode first, and so does the NLA editor, so you can add and change strips straight away. It
  presses Tab for you in an NLA editor that is open, or in another editor of the main window (the
  Timeline, say) switched to one for a moment, whatever its filters hide, and leaves your editors
  and their filters as they were. An animation of yours still in tweak mode, on another object or a
  material, stays so, and so does the NLA editor. Only when no window but the tutorial's own shows
  the scene (or its only editor is an Image Editor in Paint or Mask mode, which it leaves as it is)
  does the status line say the NLA editor is still in tweak mode. Then add an Empty in
  the 3D Viewport (Shift + A > Empty > Plain Axes) and press I, press Tab in an NLA editor, then
  Delete in the 3D Viewport.
- In **6. Camera, light and the render** (the study room), the tutorial's world (Study Room World)
  takes the place of yours: yours, or a copy you made of the tutorial's, is kept, unused (World
  tab, browse list). From its camera page on, Do It for Me also makes Room Camera the camera F12
  renders from (Properties editor > Scene tab > Camera); your own cameras are kept. From its
  Sunlight page on, the lights a page needs (Room Sun, and from the next page Room Window Light)
  end shown and in the render, even when something switched them off: their eye, their camera icon
  or their own screen icon in the Outliner, or the camera icon of the collection they are in
  (Study Room, a collection you moved them into, or a collection one of these is in), or the
  lighting tutorial's dark page. The page that makes a light builds it again; on the later pages
  the status line names each light it switched on again, and where to switch it. When a
  collection's camera icon kept a light out of the render, the page switches it on again, and the
  status line names the collection.
- Collections are shared by name: a page puts its pieces into your collection of the same name,
  as it would if you followed the page by hand. The exception is Utilities, for helpers such as
  boolean cutters: yours is used only if it is already left out of renders, otherwise the
  tutorial makes its own (Utilities.001). When a collection a page works in, or one it is in, is
  switched off in the Outliner (its checkbox, its eye, its screen icon: Disable in Viewports, or
  its arrow icon: Disable Selection), Do It for Me switches it on again, or makes it selectable
  again, and the status line says so. The screen and arrow icons show once you tick them in the
  Outliner's filter (the funnel), under Restriction Toggles.
- When Do It for Me takes an object out of its mode (Edit, Sculpt or Pose Mode, Weight Paint or
  Texture Paint) while the object's own screen icon is off, or its collection is disabled in
  viewports, it switches them on first. The status line says so, naming the object and the mode. An
  object you leave in its mode is no longer active once you exclude its collection (untick its
  checkbox), and it stays in its mode until a page works in that collection. Do It for Me then
  ticks the collection again and takes the object out of its mode; the status line names the
  collection, not the mode. If you tick the collection again yourself, the object stays in its
  mode, and a page that uses it as it is can leave it so. Only the character tutorials take Pip,
  Pip Rig and Pip Sculpt out of Edit Mode and Sculpt Mode first. So leave the mode before you
  untick the checkbox. The sculpt tutorial switches Pip Sculpt on in the same way before it works
  on it, and says so.
- **Set up the scene for modelling** sets the switches of its five collections (Kitchen,
  References, Utilities, Backups and Trash) as its page does, on yours of those names too. When
  one of yours holds objects, the status line says what was switched and how to switch it back.
  Its later pages leave the switches as you left them, except that they switch Kitchen on to
  build in it. The startup scene's empty Collection is renamed Kitchen, as on the page.
- **Ctrl + Z** takes a Do It for Me back, also one that stopped with an error partway: one
  Ctrl + Z takes back just what it did, not your own step before it. The same goes for a page's
  own buttons, such as **Save the Reference Image** or **Colour the Room from the Palette**.
  **Copy Path**, **Play from the Start**, **Back** and **Next** are not undo steps: Ctrl + Z after
  them takes back your own last step, as usual in Blender. Switching an add-on on is not undone:
  untick it in Preferences > Add-ons.

Every piece goes to its own place, so the pieces of a group make one scene: do all the kitchen
tutorials in one file and you have a furnished kitchen.

## A cosy study room (start here)

A small room seen from above at an angle (an isometric view), built in six parts. Part 1 also
introduces Blender itself: the windows, moving around, selecting and the three transforms.

| Tutorial | What you learn |
| --- | --- |
| **1. The room, walls and a window** | The Blender window; orbit, pan, zoom; select, move, rotate, scale; Edit Mode; Solidify, Bevel and a Boolean window with a four-pane frame |
| **2. A sofa, a rug and a coffee table** | Subdivision Surface with support loops; Bevel before Subdivision; parenting; Mirror and where the origin must be |
| **3. Mug, lamp, drawers and shelves** | Edge loops, inset and extrude, a handle with Bridge Edge Loops; Solidify on an open cone; drawer fronts; books and picture frames from duplicates |
| **4. A photo frame and flowers** | Inset and extrude; the Screw modifier on a drawn outline, Solidify and Subdivision; curve stems; petals spun round a pivot |
| **5. A storage box, palette colours** | Axis-locked moves and scales; Extrude Faces Along Normals; a mirrored Boolean cutter for handles; colouring with one palette image and UVs |
| **6. Camera, light and the render** | An orthographic isometric camera; sun and area lights; a plain world, then a sky photo; rendering with Cycles and saving the picture |

## Modelling basics

| Tutorial | What you learn |
| --- | --- |
| **Three ways to model** | Polygons (extrude, inset), subdivision surfaces (a cage) and NURBS (control points), side by side |
| **Bevels** | Edge and vertex bevels by hand; the Bevel modifier's Amount, Segments, limit methods (angle, weight, vertex group), profiles and presets, Clamp Overlap, Harden Normals; the unapplied-scale trap |
| **Subdivision surfaces** | Levels, Catmull-Clark or Simple, the cage; holding edges with support loops, creases and bevels; poles, triangles and n-gons; knife cuts; applying |

## Physics and cloth (after the basics)

| Tutorial | What you learn |
| --- | --- |
| **1. Things that fall and bump (rigid bodies)** | Active and Passive; collision shapes; mass, friction, bounciness, damping; a pile that waits; a gate you animate; substeps and iterations; baking to keyframes |
| **2. Cloth in depth** | How many points; silk, denim and leather; pins that move (a curtain); wind and turbulence (a flag); sewing and pressure (a pillow); a detailed banner carried by a simple one (Surface Deform); curing common faults; baking |

Do the kitchen's tablecloth first if cloth is new to you. The second tutorial's pages each build one experiment.

## A kitchen, piece by piece

Each tutorial makes one piece and stands on its own.

| Tutorial | What you learn |
| --- | --- |
| **Add-ons that help** | The Add-ons list; turning on Node Wrangler; Get Extensions for LoopTools, Bool Tool and Edit Mesh Tools; installing from disk; switching add-ons off |
| **Set up the scene for modelling** | A clean start, metric units, collections for references, helpers, backups and trash; a blockout of the walls and worktop |
| **Floor tiles** | Array modifiers, material slots, Solidify then Bevel: the modifier stack's order |
| **A retro refrigerator** | A reference drawing, a blockout, rounded shoulders with support loops, doors on their hinges, bent chrome handles, a text logo |
| **An oven** | Half a model and a Mirror, bevel weights, an Array of knobs, a handle from a curve, a hob with four burners |
| **A round dining table** | The Screw modifier for turned shapes; faces turned the right way (Face Orientation, Flip) |
| **A tablecloth (cloth simulation)** | Cloth physics and collisions, baking, keeping the draped shape as a shape key, thickness and soft folds |
| **Dining chairs** | A non-destructive chair (Mirror, Solidify, Bevel, Subdivision), a bent backrest with a heart cut-out, spindles, linked duplicates round the table |
| **A bread box** | Planks from a cube, a roll top spun round the cursor, slats with rounded edges, a knob |
| **Cookie tins** | Cylinders and boxes with lids that fit, a label band, support loops, which way faces point |
| **Chopping boards** | A filled circle, a Boolean hole, half a board and a Mirror, a handle with a hole |
| **A rolling pin** | Clean all-quad topology from a Quad Sphere, a Mirror, crisp joins, exact size |
| **A kitchen knife** | Tracing a reference point by point, quads from one face, a sharp edge, separating the handle, rivets |
| **An egg basket** | Slats with a Mirror, a rim, a handle bent with Simple Deform, eggs shaped with proportional editing |
| **A ceramic bowl** | A Screw profile, one slice shaped into a flute and a radial array round an empty |
| **A teapot** | A body, lid, handle and spout: Screw profiles, Solidify, curves converted to meshes |
| **Teacups and saucers** | A Screw cup, a round handle from a path curve, a saucer, a second set |
| **Flowers in a vase (linked copies)** | A Screw vase, a petal spun into a flower, linked duplicates, an empty that holds the bouquet, Make Single User |
| **A succulent in a pot** | A leaf traced from a reference, an Array through a turned empty (the golden angle), a terracotta pot |

## A character: model, rig, sculpt, paint

One character, Pip (1.2 m tall, arms out in a T-pose), runs through eight tutorials. Each one
builds on the others, and each still works alone: Do It for Me brings Pip, its rig or its binding
when they are missing. Do It for Me on the finished pieces keeps the other tutorials' work:
painting Pip keeps it bound to its bones with the dress resting on it, rebuilding the bones keeps
the IK controls, the hat, the dress and the animation. The early pages of the body and bones
tutorials go back to before that work, as Pip was on those pages: binding Pip again (tutorial 3),
the last page of tutorial 4 or the last page of tutorial 8 puts it back. While the rig does not
have all its bones yet (after an early page of the bones tutorial), the next Do It for Me that
binds Pip, or builds a bound Pip again, first builds the finished rig again. Bones you add in Edit
Mode count straight away: a rig you finished by hand is used as it is, even before you leave Edit
Mode, with any bones of your own. A Pip Rig of your own is used as it is. Before Do It for Me binds
Pip or poses the rig, it takes the rig out of Edit Mode, as Tab does (Blender does not pose bones
in Edit Mode). It does this even when the rig is not the active object, as after you untick the
Character collection's checkbox in the Outliner and tick it again. Pip and Pip Sculpt are taken out
of Edit Mode and Sculpt Mode the same way before a page uses them.

Do It for Me builds Pip's new body or bones before it takes the old ones apart: if building them
fails, Pip and its rig stay as they were, with everything still on them. The eyes, the paint with
its bake, the binding and Collision go on after that, so what they need is checked first, and Pip
stays as it was when something is missing:

- with the Cycles add-on switched off, a page that has to bake the normal map says so (tick
  Cycles Render Engine in Edit > Preferences > Add-ons);
- with a Pip Rig of your own that lacks a bone the page needs (thigh.L from the skin tutorial's
  page 6 on, the hips and thigh.R from page 7 on, head from page 10 on), the status line names it:
  add it (named as in tutorial 2; you can stay in Edit Mode, and the rig stays in it), or rename
  your rig so that Do It for Me makes its own. If the hips or a thigh is there but has Deform off,
  on your rig or ours, it says so: click the bone (in Pose Mode, or in Edit Mode when the rig is
  in it), then tick the checkbox in the Deform panel's header (Properties editor > Bone tab).

What you switch off in the Outliner on Pip, Pip Sculpt, Pip Rig or their collections (the eye,
Disable in Viewports, Disable Selection, Disable in Renders) does not stop the bake or the binding.
If one of these later steps fails another way, Pip is left rebuilt but off its rig: press Ctrl + Z,
or Do It for Me again once the problem is fixed.

| Tutorial | What you learn |
| --- | --- |
| **1. Model Pip, a simple character** | A box cut into a grid, half deleted and mirrored with Clipping; Subdivision Surface over a low cage; legs, arms, hands and a head extruded ring by ring, with rings where joints bend; separate eyes; applying the Mirror before rigging |
| **2. Bones: build Pip's rig** | An armature, bones typed into place, chains extruded from tails, parents with Keep Offset, .L/.R names and Auto-Name, Symmetrize, a root bone with Deform off, bone collections and roll, Pose Mode |
| **3. Bind the skin to the bones** | Ctrl + P With Automatic Weights, a test pose, the Armature modifier before Subdivision, Weight Paint mode, painting a fix with X symmetry, Smooth, Normalize All and Clean, eyes parented to the head bone |
| **4. IK controls and poses** | Turning bones one by one (FK) and with IK; foot and hand controls that do not deform; knee and elbow pole targets and their Pole Angle; a Controls bone collection with its own colour; a pose saved to the pose library and applied flipped; a keyed wave |
| **5. A hat, a cup and a scarf** | A hat modelled from a cylinder and parented to the head bone; a cup picked up with a Child Of constraint and a keyed Influence; a scarf fitted with Shrinkwrap, given Pip's weights with Data Transfer and bent by an Armature modifier; when to use a bone parent and when to deform |
| **6. Sculpt a detailed Pip** | A copy of Pip to sculpt; Sculpt Mode, the brush asset shelf and brush keys, radius, strength, invert and smooth, X symmetry; Voxel Remesh for even detail; big shapes first, then Multiresolution levels; a face, a collar, hems, cuffs, buttons, a pocket and folds; when to use Dyntopo |
| **7. UVs, painting and a normal map**<br>(**Save the Painted Image** and **Save the Normal Map** save the images as PNGs in a *Pip* folder in the output folder, much as Image > Save As does: each image's file path becomes its PNG and it is no longer unsaved. One that is not packed reads from its PNG from then on; one packed into the .blend file, as Do It for Me leaves them from page 9 on, stays packed and keeps using its packed copy, which has the pixels as they are now) | Seams round the joins and down the back, Unwrap, checking stretch with a grid; a paint image and Texture Paint: clothes with face masking, a face and buttons; saving the painted image (it is lost otherwise); baking the sculpt's detail onto Pip as a normal map with Cycles (Selected to Active) and using it in the material |
| **8. A dress that moves (cloth)** | A dress copied from Pip's own body (the copy keeps the skin weights), lifted off the skin, a skirt extruded from its hem, enough points to bend; a Pin group; Cloth with a fabric preset, self collisions and the modifier order; Collision on Pip; a twirl keyed on the rig; baking; Pressure for a cushion that puffs itself up, kept by applying the Cloth |

::: warning Leave Sculpt Mode first
Pages 3 to 9 of the sculpt tutorial leave Pip Sculpt in Sculpt Mode. Leave it (Ctrl + Tab >
Object Mode) before you switch off the Character collection's checkbox or screen icon in the
Outliner, or Pip Sculpt's own screen icon. Switched off like that while it is in Sculpt Mode, the
sculpt can make Blender grow to many GB and crash when the file is saved (also by Blender's
autosave) or when you leave Sculpt Mode later. Do It for Me switches it on again first; saving does
not.
:::

## Reference images

Several tutorials model from a reference: a drawing on 1 cm or 10 cm squares. Do It for Me puts
it beside or behind the model. To follow along by hand:

- the fridge, oven, knife, bowl, teapot and succulent pages have **Save the Reference Image**:
  a copy of the drawing is saved as a PNG in a *References* folder in the output folder (the
  Tutorials tab's **Save in**, or *LayfigureTutorials* in your home folder), the drawing in your
  scene is left as it is, and the PNG's path is copied, ready to paste into
  **Add > Image > Reference**;
- the table and the chair's heart have a **Show the ... Drawing** button, and the study room's
  vase a **Show the Vase Outline** button, that puts the drawing straight into your scene.
