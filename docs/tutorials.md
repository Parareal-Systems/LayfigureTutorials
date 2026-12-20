# Tutorials and the sample scene

**Layfigure Tutorials** is a second add-on that teaches the tools step by step. Install it
the same way as Layfigure (Preferences › Get Extensions › Install from Disk). It needs
Blender 5.3 or newer: the steps follow Blender 5.3's menus and keys, and an older Blender will
not install it. The tutorials in the Layfigure group need Layfigure installed too.

Open the 3D view's sidebar (**N**) and click the **Tutorials** tab.

The tutorials are in groups: **Layfigure** (below) and five groups of plain Blender
tutorials that need no content library, from a study room to a kitchen and a rigged, painted
character (see
[Modelling tutorials](modelling.md)). Click a group's name to open or close it.

## Following a tutorial

Click a tutorial's name. It opens in a window of its own: drag it next to the main window so
you can follow along. Each page is one step:

- what the step is for,
- how to do it yourself, with the buttons and keys to use,
- **Keys**: every key and mouse action the page uses, with what it does (the last page of a
  tutorial sums up the most useful ones),
- **Do It for Me**, when you only want to see the result (**Ctrl + Z** takes it back, also when
  it stops with an error partway),
- **Back** and **Next** to move between pages (also the arrows at the top of the page).

The panels the pages talk about are in the main window's sidebar, **Layfigure** tab.

| Tutorial | What you learn |
| --- | --- |
| **Sample scene: walk, wave and talk** | Loading the Genesis 9 figure, shaping her with a slider, the rig, fitting clothes, making a simple shirt and skirt, her skin and eyes, hair and its colour, camera and lights, walking (a motion-captured style), keyframing a wave, speech, eyes, blinking, cloth, baking and rendering |
| **Make a simple shirt and skirt** | Making clothes from the character's own body by hand: copying the skin, lifting it off, painting where it is held, a skirt from a cylinder, rigging it in and making it cloth |
| **Light a character** | A portrait camera (85 mm); starting in the dark; a seamless backdrop; key, fill and rim lights pointed at the head with Track To (DAZ's Point At); soft and hard light; the key-to-fill ratio; colour temperature; a spot light on the background; rendering |
| **From Iray to Cycles: a photoreal render** | Iray's settings in Blender: Cycles and EEVEE; the dome (an HDRI world, its strength and rotation); tone mapping (AgX, Look, Exposure, White Balance); render quality (samples, noise threshold, time limit, denoising); subsurface scattering for skin; a ghost light; depth of field focused on an eye; rendering and saving |
| **Iray textures and the light that shows them** | Which Iray maps come across and which you add by hand; colour and Non-Color maps; roughness and glossiness; bump and normal maps; raking light; metal and reflections; top coat and dual lobe; cutout opacity |
| **Shots and moods: dim but not too dark** | Why turning the exposure down fails; low key lighting; measuring with False Color; a lamp in the picture; moonlight; a silhouette; high key; golden hour; close-up to full length; rendering a dark picture |

Everything the tutorials load comes with **Genesis 9 Starter Essentials**, free from DAZ: you need
no other content. Only the sample scene's spoken line needs something more, a
Parley voice server (see *Speech and lip sync* in Layfigure's guide), and it is optional. In the sample scene
the character stays plain grey (no skin) until she is dressed: her skin is one of the later steps.

## Lighting and Iray to Cycles

The two studio tutorials work on the character you clicked last, even after you deselect her.
When what you clicked last is not part of a character (a page ends with the backdrop, a light or
the camera selected), they keep to the character they last worked on, else any character in the
scene. With no character in the scene, Do It for Me loads Kat (Genesis 9 with Kat's shape and
skin, the base shirt and shorts and the Pixie Cut). As in the [modelling tutorials](modelling.md),
**Do It for Me jumps to the end of its page**, so you can start on any page:

- the camera, lights and backdrop go round the character, wherever she stands and whichever way
  she faces. Click another character, and the next Do It for Me moves the page's camera, lights
  and backdrop to her, also one you loaded in place of a character you deleted, which Blender
  gives the same name. An object of yours with the same name is kept, renamed "*name* (yours)"
  and hidden;
- from the lighting tutorial's dark page on, every other light is switched off: yours, other
  tutorials' (the study room's sun and window light) and the Iray tutorial's ghost light (their
  eye and camera icons in the Outliner switch them back on), also a light in a collection the page
  switches back on for its lights or backdrop (the Studio collection, if you unticked its checkbox
  or switched off its camera icon). From its ghost light page on, the Iray tutorial switches its
  ghost light back on, and the study room's render tutorial switches its sun and window light back
  on by itself, on every page that uses them. A light or the backdrop that a page needs is shown
  again, and put back in the render, if it was switched off (its eye, its camera icon or its own
  screen icon in the Outliner, or the camera icon of the collection it is in: Studio, or one of
  yours you moved it into), and the status line names what it switched on. The page that makes a
  light or the backdrop simply builds it again, and names only a collection it had to switch on;
- your world, or a copy you made of one of the tutorial's, is kept, unused (World tab, browse
  list);
- the character itself is never changed, except by the Iray tutorial from its skin page on: Do It
  for Me on that page or a later one gives her skin subsurface scattering (Ctrl + Z takes it
  back).

Blender has no Iray: Cycles is its photoreal renderer. The Iray tutorial names the DAZ setting
each Blender setting stands in for (Environment Intensity and Dome Rotation, Burn Highlights and
Crush Blacks, Max Samples and Rendering Converged Ratio, Post Denoiser, ghost lights).

## Textures, and shots by mood

These two follow the same rules. **Iray textures** holds four test swatches beside the character and never changes the
character; **Save the Maps** writes their images into a *Swatches* folder in the output folder. **Shots and moods** sets
every light on each page, so you can jump between moods to compare them; the framing page's buttons move its own camera
only. The other studio tutorials hide the swatches and the lamp, and put Exposure and View Transform back after the shots
tutorial has changed them (not when you changed them yourself).

## Simple shirt and skirt

The tutorials add-on can make a simple shirt and skirt from the character's own shape (no
content needed); they simulate as cloth. Select the character and click **Make a Shirt** or
**Make a Skirt**, on the tutorial page or under **Simple clothes** in the Tutorials tab. A box
opens with the settings:

| Setting | What it does |
| --- | --- |
| **Length** (skirt) | From the waist down: 0 is very short, 0.55 mid-thigh, 1 reaches the knee |
| **Flare** (skirt) | How much it widens towards the hem: 0 straight, 0.45 an A-line, 1 or more a full skirt |
| **Sleeves** (shirt) | How far down the upper arm: 0.1 a cap sleeve, 0.9 nearly to the elbow |
| **Looseness** (shirt) | How far it stands off the skin |
| **Colour** | Click the swatch to pick one |

To change one, make it again: the new one replaces the old. They are made from the body as it
is, so make them again after reshaping the character.

## The finished sample scene

Under **The finished sample scene**, pick a folder and click **Build Sample Scene**: the
character walks up to the camera, waves and says "Hey buddy, why is it not the weekend yet?".
It replaces the open scene and takes several minutes. Without a
Parley voice server she walks up and waves, and stays quiet.
