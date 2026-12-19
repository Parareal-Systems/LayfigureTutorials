"""The tutorials: each is a list of pages, one step per page, shown in a window of their own.

A page says what the step is for, how to do it by hand, the keys to use, and has a "Do It for Me"
button for when you only want to see the result. Next and Back move between pages; the Layfigure
panels the pages talk about are in the main window's sidebar (the Layfigure tab; N shows or hides it).
Open a tutorial from the 3D view's sidebar, Tutorials tab.
"""
import math
import os
import sys
import textwrap

import bpy
from mathutils import Vector

from . import clothes, core, modelling, studio
from . import scene as mw

cloth, look, walk, common = core.lazy("cloth"), core.lazy("look"), core.lazy("walk"), core.lazy("common")
runtime = core.lazy("runtime")

LIB = "/People/Genesis 9"
KAT_ALL = f"{LIB}/Characters/Daz Originals/Kat G9/Materials/Kat G9 All MAT.duf"
# the courtyard sky that comes with Blender (the Light from the sky page)
COURTYARD = os.path.join(bpy.utils.system_resource("DATAFILES") or "", "studiolights", "world", "courtyard.exr")
ctx = core.context
state = {"tutorial": "weekend", "page": 0, "status": "", "arm": None, "cam": None, "walk_end": 0, "speak_at": 0, "done": set()}


# -- helpers ----------------------------------------------------------------------------------------------
def arm():
    a = bpy.data.objects.get(state["arm"]) if state["arm"] else None
    if a is None:
        a = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
        state["arm"] = a.name if a else None
    if a is None:
        raise RuntimeError("there is no character yet: do the 'Load the character' page first")
    return a


def piece(word):
    o = next((c for c in arm().children if c.type == "MESH" and word in c.name), None)
    if o is None:
        raise RuntimeError(f"she has no {word.lower()} yet: do the earlier page that adds it")
    return o


def activate(obj):
    for o in ctx.view_layer.objects:
        o.select_set(False)
    obj.select_set(True)
    ctx.view_layer.objects.active = obj


def views():
    for win in ctx.window_manager.windows:
        for area in win.screen.areas:
            if area.type == "VIEW_3D":
                yield area


def shading(kind):
    for area in views():
        area.spaces.active.shading.type = kind


def through_camera(on=True):
    for area in views():
        area.spaces.active.region_3d.view_perspective = "CAMERA" if on else "PERSP"


# -- what "Do It for Me" does on each page ------------------------------------------------------------------
def do_scan():
    bpy.ops.layfigure.scan()


def do_character():
    """The plain Genesis 9 figure, left untextured (grey) until she is dressed."""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    ctx.scene.render.fps = 24
    ui = ctx.window_manager.layfigure
    if not ui.content:
        bpy.ops.layfigure.scan()
    was = ui.auto_skin
    ui.auto_skin = False                   # (only matters while she loads: put back for the user after)
    try:
        bpy.ops.layfigure.load(path=f"{LIB}/Genesis 9.duf")
    finally:
        ui.auto_skin = was
    a = common.figure_of(ctx.active_object)
    a.location = mw.START
    state["arm"] = a.name
    activate(a)
    for area in views():
        with ctx.temp_override(area=area, region=next(r for r in area.regions if r.type == "WINDOW")):
            bpy.ops.view3d.view_selected()


def kat_dial(a):
    """The id of the 'Kat' slider (Kat's whole shape, a dial on the Genesis 9 figure)."""
    m = next((m for m in a.layfigure.morphs if m.label == "Kat"), None) or \
        next((m for m in a.layfigure.morphs if m.name == "Kat_figure_ctrl_Character"), None)
    if m is None:
        raise RuntimeError("no 'Kat' slider: Genesis 9 Starter Essentials is not in the library")
    return m.name


def do_shape():
    a = arm()
    activate(a)
    ctx.window_manager.layfigure.search = "Kat"
    runtime.set_values(a, {kat_dial(a): 1.0})


def do_anatomy():
    for p in ("Genesis 9 Eyes", "Genesis 9 Mouth", "Genesis 9 Eyelashes"):
        activate(arm())
        bpy.ops.layfigure.load(path=f"{LIB}/Anatomy/Daz Originals/Base Anatomy/{p}.duf")
    activate(arm())


def do_skin():
    """Kat's skin, eyes and lashes in one preset, once she is dressed; Material Preview to see them."""
    if ctx.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    activate(arm())
    ctx.window_manager.layfigure.texture_search = ""
    bpy.ops.layfigure.load(path=KAT_ALL)
    shading("MATERIAL")


def do_rig():
    a = arm()
    activate(a)
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="DESELECT")
    b, pb = a.data.bones.get("l_forearm"), a.pose.bones.get("l_forearm")
    if b is not None:
        if hasattr(pb, "select"):                   # Blender 5: selection lives on the pose bone
            pb.select = True
        else:
            b.select = True
        a.data.bones.active = b


def do_rig_done():
    if ctx.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    activate(arm())


BASE_CLOTHING = f"{LIB}/Clothing/Daz Originals/Base Clothing"    # all from Genesis 9 Starter Essentials
HAIR = f"{LIB}/Hair/Daz Originals/Base Hair"


def _wear(path):
    if ctx.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    activate(arm())
    bpy.ops.layfigure.load(path=path)
    activate(arm())


def _preset(word, path):
    activate(piece(word))
    bpy.ops.layfigure.load(path=path)
    activate(arm())


def do_shorts():
    _wear(f"{BASE_CLOTHING}/G9 Base Shorts.duf")


def do_clothes_colour():
    _preset("Shorts", f"{BASE_CLOTHING}/Materials/G9 Base Shorts Gray.duf")


def do_simple_shirt():
    activate(arm())
    clothes.make_shirt(ctx, arm(), colour=mw.SHIRT)
    activate(arm())


def do_simple_skirt():
    activate(arm())
    clothes.make_skirt(ctx, arm(), length=0.55, flare=0.45, colour=mw.SKIRT)
    activate(arm())


def do_hair():
    _wear(f"{HAIR}/G9 Base dForce Pixie Hair.duf")


def do_hair_colour():
    _preset("Pixie Cut", f"{HAIR}/Materials/G9 Base dForce Pixie Hair Auburn.duf")
    shading("MATERIAL")


def do_hair_curves():
    bpy.ops.layfigure.hair_convert(name=piece("Pixie Cut").name)
    activate(arm())


def do_camera():
    scene = ctx.scene
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.lens = 40
    cam.location = mw.CAMERA
    aim = Vector((0.0, mw.STOP.y, 1.12))
    cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 2.8
    focus = bpy.data.objects.new("Focus", None)
    scene.collection.objects.link(focus)
    c = focus.constraints.new("COPY_LOCATION")
    c.target, c.subtarget, c.head_tail = arm(), "head", 0.5
    cam.data.dof.focus_object = focus
    state["cam"] = cam.name
    through_camera()


def do_world():
    world = bpy.data.worlds.new("Courtyard")
    ctx.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(os.path.join(bpy.utils.system_resource("DATAFILES"), "studiolights", "world",
                                                  "courtyard.exr"))
    mapping, coord = nt.nodes.new("ShaderNodeMapping"), nt.nodes.new("ShaderNodeTexCoord")
    mapping.inputs["Rotation"].default_value = (0, 0, math.radians(200))
    nt.links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs[0], env.inputs[0])
    bg = nt.nodes["Background"]
    bg.inputs["Strength"].default_value = 1.1
    nt.links.new(env.outputs[0], bg.inputs[0])
    shading("RENDERED")
    for area in views():
        area.spaces.active.shading.use_scene_world_render = True


def do_lights():
    for name, loc, energy, size in (("Key", (-2.2, -3.0, 3.0), 260.0, 2.5), ("Rim", (1.8, 3.0, 2.8), 180.0, 1.5)):
        light = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA"))
        light.data.energy, light.data.size = energy, size
        light.location = loc
        light.rotation_euler = (Vector((0, -0.5, 1.2)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        ctx.scene.collection.objects.link(light)


def do_floor():
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    floor = ctx.active_object
    floor.name = "Floor"
    floor.is_shadow_catcher = True
    ctx.scene.render.engine = "CYCLES"            # (a shadow catcher is a Cycles feature)
    activate(arm())
    shading("MATERIAL")


def do_walk():
    a = arm()
    m = a.layfigure_marionette
    m.walk_style = mw.WALK_STYLE
    m.walk_face_cursor = True
    scene = ctx.scene
    scene.frame_start, scene.frame_end = 1, 400
    scene.cursor.location = mw.STOP
    scene.frame_set(1)
    info = walk.walk_to(ctx, a, mw.STOP, goal_yaw=0.0, style=mw.WALK_STYLE, pace=m.walk_pace,
                        look_ahead=m.walk_look_ahead)
    state["walk_end"] = info["frame_end"]
    scene.frame_end = info["frame_end"] + 10
    scene.frame_set(info["frame_end"])
    state["status"] = (f"She walked {(mw.STOP - mw.START).length:.1f} m in {info['seconds']:.1f} s "
                       f"(frames 1 to {info['frame_end']}).")


def do_wave():
    if not state["walk_end"]:
        state["walk_end"] = ctx.scene.frame_end - 10
    state["speak_at"] = mw.wave(arm(), state["walk_end"] + 6)
    ctx.scene.frame_end = state["speak_at"] + 40
    ctx.scene.frame_set(state["walk_end"] + 20)


def do_speak():
    a = arm()
    activate(a)
    clip, why = mw.say_line(a, state["speak_at"] or ctx.scene.frame_end - 40)
    if clip is None:                              # the voice is optional: the other pages work without it
        state["status"] = f"She stays quiet: {why}. Click Next to go on, or start Parley and click again."
        return
    ctx.scene.frame_end = clip["start"] + clip["frames"] + 30
    state["status"] = f"The line is {clip['frames'] / 24:.1f} s long, starting at frame {clip['start']}."


def do_look():
    a = arm()
    cam = bpy.data.objects.get(state["cam"] or "Camera")
    if cam is None:
        raise RuntimeError("there is no camera yet: do the Camera page first")
    a.layfigure.look_head = 0.35
    look.enable(ctx, a)
    look.follow(a, cam)
    look.target_of(a).hide_render = True
    activate(a)


def do_life():
    activate(arm())
    assert bpy.ops.layfigure.life_apply() == {"FINISHED"}


def do_hair_settings():
    ctx.window_manager.layfigure.wear_active = piece("Pixie Cut").name


def do_bake():
    a = arm()
    for o in bpy.data.objects:                       # the marionette's helpers never show in the render
        if o.name.startswith(("MB ", "MJ ", "MS ", "MX ")):
            o.hide_render = True
    for c in a.layfigure_marionette.controllers:
        h = bpy.data.objects.get(c.handle)
        if h:
            h.hide_render = True
    done = cloth.bake(ctx, a)
    state["status"] = "Recorded: " + ", ".join(done)
    activate(a)


def do_render_settings():
    mw.render_settings()
    mw.scene.render.filepath = mw.out("weekend_tutorial.mp4")


def do_save():
    ctx.scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=mw.out("weekend_tutorial.blend"))
    state["status"] = f"Saved as {mw.out('weekend_tutorial.blend')}"


# -- the pages ---------------------------------------------------------------------------------------------
# title, goal, steps (by hand), keys [(key, what)], good to know, Do It for Me (or None), is it slow
WEEKEND = [
    dict(title="Welcome",
         goal="You will build a short scene: a dressed character walks up to the camera, waves and says "
              "a line. One step per page. Do each step by hand to learn it, or click Do It for Me to "
              "see it done.",
         steps=["This tutorial has its own window: keep it beside the main window (drag it by its title bar).",
                "The add-on's panels are in the main window's sidebar: click the Layfigure tab on its right edge.",
                "Move the mouse over the 3D view and try the keys below to look around."],
         keys=[("N", "show or hide the sidebar"), ("Middle mouse drag", "orbit around"),
               ("Shift + middle mouse", "pan"), ("Mouse wheel", "zoom"),
               ("Numpad .", "zoom to what is selected"), ("Ctrl + Z", "undo, any time")],
         note="If a step goes wrong, Ctrl + Z undoes it, or click Do It for Me to have it done properly."),
    dict(title="Find the content library",
         goal="The add-on reads DAZ content: characters, clothes, hair, poses. It needs to look through "
              "the library folder once.",
         steps=["Open the Layfigure tab in the sidebar.",
                "In the Content panel, the folder line shows your libraries.",
                "Click Scan Libraries (or the refresh arrow). The list fills with everything found."],
         keys=[],
         note="The buttons above the list (Characters, Clothes, Hair, Props, Environments, All) and the "
              "search box narrow the list. Skins and colours are in their own panel, Textures; shape presets "
              "and library poses are in Shaping and Poses.",
         do=do_scan),
    dict(title="Load the figure",
         goal="Load Genesis 9, the figure everything in Genesis 9 Starter Essentials is made for: a body and "
              "the skeleton (the rig) that moves it. She stays plain grey for now: her skin goes on once she "
              "is dressed.",
         steps=["Content panel: switch Default Skin off (it is blue when on), so no skin is added.",
                "Click Characters above the list and type Genesis 9 in the search box.",
                "Click 'Genesis 9' (the plain figure, not one of the named characters), then Load Character."],
         keys=[("Numpad .", "zoom in on her")],
         note="She is loaded in the 'A-pose', arms held out: the pose every DAZ figure is built in. "
              "The walk later lets her arms drop to her sides.",
         do=do_character, slow=True),
    dict(title="Her shape",
         goal="Give her Kat's face and body with one slider. Kat comes with Genesis 9 Starter Essentials: "
              "her shape is a dial on this same figure.",
         steps=["Click her in the 3D view to select her.",
                "Shaping panel: type Kat in its search box.",
                "Drag the slider named 'Kat' to 1 (or double-click it and type 1). 'Kat Head' and "
                "'Kat Body' are its two halves, if you want only one of them."],
         keys=[("Ctrl + Z", "undo a slider change")],
         note="Every slider works the same way: the buttons at the top of Shaping (Shapes, Pose, Hidden, All) and "
              "the search narrow the list. Clothes follow her shape, also the ones fitted later.",
         do=do_shape),
    dict(title="Eyes, mouth and eyelashes",
         goal="A DAZ figure comes as separate pieces. Add her eyes, the inside of her mouth "
              "(teeth and tongue, needed for talking) and her eyelashes.",
         steps=["Keep her selected.",
                "Content panel: click Props (eyes, mouth and lashes are add-on pieces), then search for "
                "'Genesis 9 Eyes'.",
                "Pick it and click Fit to Figure.",
                "Do the same for 'Genesis 9 Mouth' and 'Genesis 9 Eyelashes'."],
         keys=[],
         note="Each piece is fitted to her shape and joined to her rig, so it moves with her. They get "
              "their colours with her skin, later.",
         do=do_anatomy, slow=True),
    dict(title="The rig (her skeleton)",
         goal="Look at what moves her: an armature (a skeleton of bones). The mesh is 'skinned' to it: "
              "each bone pulls on the skin near it.",
         steps=["Select her rig: click 'Genesis 9 Rig' in the Outliner (top right).",
                "Press Ctrl + Tab to enter Pose Mode. Bones can now be picked.",
                "Click a bone, for example her left forearm (or use Do It for Me, which picks it).",
                "Press R, move the mouse, click: the arm turns and the skin follows.",
                "Press Alt + R to put it back. Then go to the next page, which returns to Object Mode."],
         keys=[("Ctrl + Tab", "Pose Mode on / off"), ("R", "rotate the selected bone"),
               ("G", "move it"), ("Alt + R / Alt + G", "clear rotation / position"),
               ("Right click or Esc", "cancel while rotating")],
         note="To see the skinning itself: select the body, switch the mode menu (top left) to Weight "
              "Paint, and pick a group in Object Data Properties (green triangle) > Vertex Groups. Red "
              "follows that bone fully, blue not at all.",
         do=do_rig),
    dict(title="Fit a piece of clothing",
         goal="Fit shorts from the content library. Clothes are 'rigged in' for you: they get her bones, "
              "skin weights and body shape, so they move with her.",
         steps=["Back to Object Mode: press Ctrl + Tab with the mouse over the 3D view.",
                "Select her.",
                "Content panel: click Clothes and search 'G9 Base Shorts'.",
                "Pick it, then click Fit to Figure."],
         keys=[("Ctrl + Tab", "leave Pose Mode")],
         note="Everything from the library in this tutorial comes with Genesis 9 Starter Essentials. "
              "The shorts now appear in the Wearables panel under 'Worn by': the eye icon hides them, the "
              "X takes them off.",
         do=lambda: (do_rig_done(), do_shorts()), slow=True),
    dict(title="Clothes colours",
         goal="Change the shorts' colour with a texture preset.",
         steps=["Select the shorts: click them in the 3D view, or their button at the top of the Textures "
                "panel.",
                "The Textures list now shows only what fits the shorts. Pick 'G9 Base Shorts Gray' and "
                "click Apply."],
         keys=[],
         note="A preset swaps the fabric's textures: colour, roughness and the weave's bumps (the normal "
              "map). The Textures list always follows what is selected: the body, a garment, the hair.",
         do=do_clothes_colour, slow=True),
    dict(title="A simple shirt",
         goal="Make a shirt from her own shape: no content needed. It fits her body and moves with her.",
         steps=["Select her.",
                "Click Make a Shirt below (it is also in the main window's sidebar, Tutorials tab).",
                "A box opens. Sleeves: how far down the upper arm they reach (0.1 a cap sleeve, 0.9 nearly "
                "to the elbow). Looseness: how far the shirt stands off the skin, in metres (0.008 m is a fitted shirt, "
                "0.02 m a loose one). Colour: click the swatch.",
                "Click OK. Not right? Click Make a Shirt again: the new shirt replaces the old one."],
         keys=[],
         note="Simple clothes are made from the body as it is now: if you change her shape later, make "
              "them again.",
         tools=[("SHIRT", "Make a Shirt")],
         do=do_simple_shirt),
    dict(title="A simple skirt",
         goal="Make a skirt the same way. It is real cloth: it swings as she walks and does not pass "
              "through her legs. The shirt tucks into it.",
         steps=["Click Make a Skirt below (or in the sidebar's Tutorials tab).",
                "Length: from her waist down. 0 is very short, 1 reaches the knee; 0.55 is mid-thigh.",
                "Flare: how much it widens towards the hem. 0 is a straight tube, 0.45 a gentle A-line, "
                "1 or more a full skirt.",
                "Pick a colour and click OK. Click Make a Skirt again to change it: the new skirt replaces "
                "the old one."],
         keys=[],
         note="This skirt is made by the tutorials add-on, so it is not in the Content list. Skirts from "
              "your library are fitted from Content > Clothes instead. The waistband is held to her hips; "
              "the rest hangs free (Wearables > Worn by: click the skirt's name for its cloth settings).",
         tools=[("SKIRT", "Make a Skirt")],
         do=do_simple_skirt),
    dict(title="Her skin",
         goal="Now that she is dressed, give her Kat's skin, eye colour and lashes. Textures are images "
              "wrapped around the body; materials say how light treats them (soft skin, shiny eyes).",
         steps=["Select her body: click her skin in the 3D view, or Body at the top of the Textures panel.",
                "Textures panel: with her Kat slider on, Kat's own textures come first in the list. Pick "
                "'Kat G9 All MAT' and click Apply. 'All MAT' presets do the skin, the eyes and the lashes in "
                "one go.",
                "Content panel: switch Default Skin back on if you like (it only matters when a character "
                "loads).",
                "Hover over the 3D view, press Z and pick Material Preview to see the textures.",
                "Optional: click the Shading tab at the very top of the window. The bottom half shows how a "
                "material is put together (its node tree). Click Layout to come back."],
         keys=[("Z", "shading menu: Solid, Material Preview, Rendered")],
         note="Kat G9 Skin MAT is the skin alone; 'G9 Feminine Skin 01' and the others are plain skins. "
              "Default Skin (Content panel) gives a character with no skin of its own a plain one as it "
              "loads; it was off so she stayed grey until she was dressed.",
         do=do_skin, slow=True),
    dict(title="Hair",
         goal="Load the Pixie Cut. It is strand hair (made for DAZ's dForce): every strand is a real hair "
              "line, not a flat card. It comes with a hair cap, a thin layer on the scalp under the strands.",
         steps=["Select her.",
                "Content panel: Hair, search 'Pixie', pick 'G9 Base dForce Pixie Hair' and click Fit "
                "to Figure."],
         keys=[],
         note="Strand hair shows as hair straight away, and turns with her head. On the next pages you "
              "colour it and let it move.",
         do=do_hair, slow=True),
    dict(title="Hair colour",
         goal="Give the hair a colour with its own presets.",
         steps=["Click the hair in the 3D view, or 'dForce Pixie Cut' at the top of the Textures panel.",
                "The Textures list now shows the Pixie Cut's colours. Pick 'G9 Base dForce Pixie Hair Auburn' "
                "and click Apply.",
                "Material Preview (Z) shows the colour; Rendered (Z) shows the real hair shading."],
         keys=[("Z", "shading menu")],
         note="Blonde, Black, Red, Silver and more come with it. If the list shows skins instead, the body "
              "is selected: click the hair itself. If it is empty, clear the Textures search box (the X at its "
              "right end).",
         do=do_hair_colour, slow=True),
    dict(title="Hair that moves",
         goal="Turn the strands into simulated hair: they sway with her head and settle, and do not "
              "pass through her skin.",
         steps=["Wearables panel, under 'Worn by': on the Pixie Cut's row, click To Hair.",
                "The hair's Sim button (on its row) is now on."],
         keys=[],
         note="A short cut barely moves; long hair swings more. The settings come up later.",
         do=do_hair_curves, slow=True),
    dict(title="The camera",
         goal="Add the camera that films the scene: at eye height, in front of where she will stop.",
         steps=["Add menu (Shift + A) > Camera.",
                "In the sidebar's Item tab, set Location X 0, Y -3.35, Z 1.42 and turn it to face her.",
                "Press Numpad 0 to look through it.",
                "Camera properties (the green camera icon): Lens 40 mm; tick Depth of Field and set "
                "F-Stop 2.8 for a soft background."],
         keys=[("Shift + A", "add menu"), ("Numpad 0", "look through the camera"),
               ("Ctrl + Alt + Numpad 0", "move the camera to the current view")],
         note="Do It for Me also makes the focus follow her face as she walks closer.",
         do=do_camera),
    dict(title="Light from the sky",
         goal="Light the whole scene with a photo of a courtyard (an HDRI: a picture of a whole sky, all "
              "around). It gives soft light, a background and real reflections in her eyes.",
         steps=["In the main window, find the Properties editor: the tall panel at the bottom right, under the "
                "Outliner. Its tabs are the column of small icons on its left edge.",
                "Click the World tab: the red globe, just below the Scene tab, in the upper part of that column "
                "(the red sphere further down is Material: not that one). If the tab is empty, click New.",
                "Under Surface, find Color. Click the small yellow dot just left of the colour swatch, and in "
                "the menu that opens pick Environment Texture.",
                "Click Copy Path below (it copies where Blender keeps its courtyard sky: "
                f"{COURTYARD}).",
                "Back under Color, an Open button has appeared. Click it; in the file browser, click the path "
                "field at the very top, press Ctrl + A, then Ctrl + V and Enter.",
                "Click Open Image. Set Strength to 1.1.",
                "Hover over the 3D view, press Z and pick Rendered: the courtyard is behind her and lights her."],
         keys=[("Z", "shading menu: Rendered"), ("Ctrl + V", "paste (in the file browser's path field)")],
         copy=("Copy Path", COURTYARD),
         note="Any .exr or .hdr sky works the same way (Poly Haven has free ones). Do It for Me also turns "
              "the sky so the sun lights her face: in the Shading workspace, set the node editor to World, add a "
              "Texture Coordinate node and a Mapping node, and link Texture Coordinate's Generated into "
              "Mapping's Vector and Mapping's Vector into the Environment Texture's Vector; then set Mapping's Z "
              "rotation to 200. Rendered view is slow on big scenes; Material Preview is enough while working.",
         do=do_world, slow=True),
    dict(title="Key and rim lights",
         goal="Two soft area lights: a key light from the camera's side, a rim light behind to separate "
              "her from the background.",
         steps=["Shift + A > Light > Area. Move it front left and above (G to move).",
                "Light properties: Power 260 W, Size 2.5 m.",
                "Add a second one behind her on the right, 180 W, for the rim."],
         keys=[("G", "move"), ("R", "rotate")],
         note="Bigger lights give softer shadows.",
         do=do_lights),
    dict(title="A floor for her shadow",
         goal="An invisible floor that only shows her shadow, so she stands on the ground of the courtyard.",
         steps=["Render properties (the camera-back icon in the Properties editor): set Render Engine to "
                "Cycles. The shadow catcher is a Cycles feature: with EEVEE its checkbox is not there.",
                "Hover over the 3D view: Shift + A > Mesh > Plane, then S, type 30, Enter to scale it up.",
                "Object properties (the orange square icon) > Visibility > Mask: tick Shadow Catcher."],
         keys=[("Shift + A", "add menu"), ("S", "scale")],
         note="The shadow catcher only shows in Cycles renders and Cycles' Rendered view, which is slow while "
              "working: Material Preview (Z) is enough until you render.",
         do=do_floor),
    dict(title="Walk to the camera",
         goal="She walks from the back up to the camera and stops facing it, her feet planted at every step.",
         steps=["Select her. Shift + right-click on the floor in front of the camera: the 3D cursor goes there.",
                "Move the playhead to frame 1 (Shift + Left Arrow).",
                "Marionette panel > Walk: Style Neutral, tick End Facing the Cursor's Direction.",
                "Click Walk to 3D Cursor. It takes a few seconds."],
         keys=[("Shift + right-click", "place the 3D cursor"), ("Shift + Left Arrow", "jump to the start"),
               ("Space", "play / stop")],
         note="Neutral is a real person's walk, from motion capture: heel first, rolling off the toes, "
              "arms swinging loosely. Her eyes and head lead the way into the turn (Look Where Going). "
              "Try the other styles too: Proud, Strutting, Hands In Pockets...",
         do=do_walk, slow=True),
    dict(title="Watch it, and see the keys",
         goal="Play the walk, then look at the keyframes it made.",
         steps=["Press Shift + Left Arrow, then Space to play. Space again stops.",
                "The diamonds in the timeline at the bottom are keyframes: the walk keys every bone on "
                "every frame.",
                "Drag the playhead (the blue frame number) to scrub through the walk."],
         keys=[("Space", "play / stop"), ("Left / Right Arrow", "one frame back / on"),
               ("Up / Down Arrow", "next / previous keyframe")],
         note="Change the bottom editor to the Dope Sheet (editor menu at its top left) to see the keys "
              "bone by bone."),
    dict(title="Wave",
         goal="Animate a wave by hand: key the arm down, up, a few waves, and down again.",
         steps=["Go a few frames past the end of the walk.",
                "Select the rig, Ctrl + Tab for Pose Mode. Press I over her right arm bones to key "
                "the arm as it is.",
                "10 frames on: turn the upper arm down and out, the forearm up (R), so the hand is "
                "beside her head with the elbow by her side. Press I.",
                "Every 5 frames: turn the forearm and hand a little left, then right (R), and press I.",
                "15 frames after the last wave, Alt + R the arm back down and press I."],
         keys=[("I", "insert keyframe"), ("R", "rotate"), ("R then R", "rotate freely like a trackball"),
               ("Alt + R", "back to the rest pose")],
         note="Marionette > Drag Pose moves a hand and lets the arm follow, which is quicker for big moves. "
              "Keep the elbow low: real elbows hang, they do not swing back.",
         do=do_wave),
    dict(title="Changing an animation smoothly",
         goal="When you change a pose in the middle of an animation (like the walk), the change should "
              "fade in and out, not jump.",
         steps=["Poses panel > Editing animation: Blend Edits is on.",
                "Change a pose on a frame of the walk (with Drag Pose: G in Pose Mode).",
                "The change fades over the frames around it: set how many with Frames, beside Blend Edits."],
         keys=[],
         note="With Blend Edits off, your change only affects the one frame."),
    dict(title="Say the line",
         goal="She says 'Hey buddy, why is it not the weekend yet?' with lip sync and a happy face.",
         steps=["Select her. Speech panel: click the refresh icon next to Voice to list the voices.",
                "Pick a voice (Gracie Wise here), type the line.",
                "Emotion: Happy, Strength 0.55, tick the voice option so she sounds happy too.",
                "Put the playhead where the wave ends, then click Speak."],
         keys=[],
         note="Optional: the voice comes from Parley, a voice server you run yourself. Without it, click Next: "
              "every other page works. The sound is added to the scene, and the mouth, jaw and face are keyed "
              "to it.",
         do=do_speak, slow=True),
    dict(title="Look at the camera",
         goal="Her eyes follow the camera, and her head turns a little with them.",
         steps=["Select her. Poses panel > Eyes: click Look At.",
                "In the Outliner (top right), click 'Camera', then Ctrl-click 'Genesis 9 Rig': both are selected "
                "and she is the active one (the Poses panel only shows while she is; the 3D view is looking through "
                "the camera, so it is not drawn there). Click Look At Selected.",
                "Head: 0.35 (how much the head follows the eyes)."],
         keys=[],
         note="The eyes stay on whatever they look at as she moves: the camera, a prop, another character.",
         do=do_look),
    dict(title="Blinking and breathing",
         goal="Natural blinks (more often while talking) and gentle breathing over the whole scene.",
         steps=["Speech panel > Blinking & Breathing: click Add Blinking & Breathing."],
         keys=[],
         note="It sits on its own animation layer. To see the layers: change the bottom editor to the "
              "Nonlinear Animation editor. 'Layfigure Life' is a strip under her main animation, set to "
              "Combine, so it adds to the walk and speech instead of replacing them.",
         do=do_life, slow=True),
    dict(title="Cloth settings",
         goal="Tune how the skirt moves.",
         steps=["Wearables > Worn by: click the skirt's name.",
                "Stiffness: how stiff the fabric is. Weight: how heavy. Air drag: how quickly it settles. "
                "Pin: how much is held to the body."],
         keys=[],
         note="Cloth is simulated frame by frame from the start. Until it is baked (two pages on), play "
              "from frame 1 rather than jumping around.",
         do=lambda: setattr(ctx.window_manager.layfigure, "wear_active", piece("Skirt").name)),
    dict(title="Hair settings",
         goal="Tune how the hair moves.",
         steps=["Wearables > Worn by: click the hair's name.",
                "Stiffness: how well it holds its style. Air drag: how quickly it settles. Weight: "
                "how heavy it feels.",
                "For calm hair keep Stiffness high and Air drag around 0.4 to 0.5."],
         keys=[],
         note="Too little drag makes hair bounce like a spring.",
         do=do_hair_settings),
    dict(title="Bake the simulations",
         goal="Record the skirt and hair motion once, so every frame shows them right, even when you jump "
              "around the timeline, and the render matches what you see.",
         steps=["Wearables > Worn by: click Bake Simulations.",
                "Bake again whenever you change the animation or the cloth or hair settings; the bin "
                "icon forgets the recording."],
         keys=[],
         note="Baking plays the whole scene once, so it takes a while: several minutes for this scene. "
              "Blender stays busy until it is done.",
         do=do_bake, slow=True),
    dict(title="Render settings",
         goal="High quality output: Cycles at 1080p, denoised, with motion blur, saved as an MP4 with sound.",
         steps=["Render properties (camera back icon): Render Engine Cycles, Device GPU.",
                "Sampling: 160 samples, Denoise on. Motion Blur on.",
                "Output properties (printer icon): Resolution 1920 x 1080. Under Output, set Media Type to "
                "Video first (only then is FFmpeg Video in the list), then File Format FFmpeg Video; under "
                "Encoding, Container MPEG-4 and Audio Codec AAC."],
         keys=[("F12", "render the current frame"), ("Ctrl + F12", "render the whole animation")],
         note="Try F12 on one frame first: it shows how long each frame takes.",
         do=do_render_settings),
    dict(title="Save and render",
         goal="Save your scene, then render the movie.",
         steps=["File > Save As (Ctrl + Shift + S).",
                "Press Ctrl + F12 to render the animation. It takes a while: about 10 seconds a frame "
                "on a fast GPU."],
         keys=[("Ctrl + S", "save"), ("Ctrl + F12", "render the animation"), ("Esc", "stop a render")],
         note="Well done: that is the whole pipeline, from loading a figure to a finished shot.",
         do=do_save),
]


# -- tutorial: make a simple shirt and skirt ------------------------------------------------------------------
def c_start():
    if not any(o.type == "ARMATURE" for o in bpy.data.objects):
        do_character()
        do_shape()
    activate(arm())


def c_shirt():
    clothes.make_shirt(ctx, arm(), colour=mw.SHIRT)
    activate(piece("Shirt"))


def c_show_pins(word):
    def show():
        o = piece(word)
        if ctx.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        activate(o)
        g = o.vertex_groups.get(cloth.PIN_GROUP)
        if g is not None:
            o.vertex_groups.active_index = g.index
        bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    return show


def c_skirt():
    if ctx.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    clothes.make_skirt(ctx, arm(), length=0.55, flare=0.45, colour=mw.SKIRT)
    activate(piece("Skirt"))


def c_try():
    if ctx.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    a = arm()
    activate(a)
    scene = ctx.scene
    scene.frame_start = 1
    scene.frame_set(1)
    from mathutils import Vector as V
    pos = a.matrix_world.translation
    m = a.layfigure_marionette
    info = walk.walk_to(ctx, a, V((pos.x, pos.y - 2.0, 0.0)), goal_yaw=0.0, style=m.walk_style,
                        pace=m.walk_pace, look_ahead=m.walk_look_ahead)
    scene.frame_end = info["frame_end"]
    cloth.bake(ctx, a)
    scene.frame_set(1)
    state["status"] = f"She walks 2 m in {info['seconds']:.1f} s; the skirt is baked. Press Space to play."


CLOTHES = [
    dict(title="What you will make",
         goal="A shirt and a skirt made from the character's own body, so they fit whatever her shape. "
              "The skirt is real cloth: it swings as she walks. The shirt tucks into it. On each page you "
              "can make it by hand in Blender, or click Do It for Me to see the add-on make it.",
         steps=["You need a character, left plain grey (no skin) while you make her clothes. Content panel: "
                "switch Default Skin off, click Characters, pick 'Genesis 9' (the plain figure) and click Load "
                "Character.",
                "For her shape: Shaping panel, search Kat, set the 'Kat' slider to 1.",
                "Or click Do It for Me, which does both."],
         keys=[("Tab", "Edit Mode on / off (with a mesh selected)"), ("1 / 2 / 3", "(Edit Mode) vertex / edge / face select"),
               ("Ctrl + Z", "undo")],
         note="Everything here works on any Genesis 9 figure. Clothes made this way do not follow later "
              "shape changes: make them again after reshaping.",
         do=c_start, slow=True),
    dict(title="Shirt: copy the torso",
         goal="A fitted shirt starts as a copy of the body's own skin from the hips to the neck, with "
              "short sleeves. Copying the skin means it already has the right shape and the right "
              "skinning (which bones move which part).",
         steps=["Click her body, press Tab for Edit Mode, then 3 for face select.",
                "Select the torso and the top of the upper arms: B for box select, or click one face and "
                "press Ctrl + L to grow the selection, Ctrl + numpad + / - to grow or shrink it.",
                "Press Shift + D to duplicate, then right-click so the copy stays in place.",
                "Press P > Selection: the copy becomes its own object, with the same skin weights and "
                "Armature modifier as the body.",
                "Tab back to Object Mode and rename it (F2) 'Shirt'."],
         keys=[("B", "box select"), ("Ctrl + L", "select linked"), ("Shift + D", "duplicate"),
               ("P", "separate"), ("F2", "rename")],
         note="Do It for Me makes the whole shirt at once (the next two pages too): cut, lifted, smoothed "
              "and skinned.",
         do=c_shirt, slow=True),
    dict(title="Shirt: lift it off the skin",
         goal="Fabric stands a little off the body and bridges the hollows instead of hugging every curve.",
         steps=["Select the shirt, Tab into Edit Mode, A to select everything.",
                "Press Alt + S and move the mouse (or type 0.012) to push it out about a centimetre.",
                "Right-click > Smooth Vertices, and raise Repeat to about 5 in the panel at the bottom "
                "left. This rounds off the detail of the body underneath.",
                "If the hem or the sleeve ends creep inwards, select only the inside (Ctrl + I inverts the "
                "selection of the border) before smoothing."],
         keys=[("Alt + S", "shrink / fatten along the normals"), ("A", "select all"), ("Ctrl + I", "invert selection")],
         note="The add-on does the same, then pushes any point that sank into the body back outside it.",
         do=None),
    dict(title="Shirt: where it is held",
         goal="Cloth needs to know which parts are held to the body and which hang free. That is a vertex "
              "group, painted like a heat map: red is held, blue is free.",
         steps=["Select the shirt, Object Data Properties (green triangle) > Vertex Groups > + and name it "
                "'layfigure_pin'.",
                "Switch the mode menu (top left) to Weight Paint.",
                "Paint red (Weight 1) over the shoulders and chest, and blue (Weight 0) along the bottom "
                "hand's width of the hem.",
                "Do It for Me shows the shirt's own pin group in Weight Paint."],
         keys=[("Ctrl + Tab", "mode menu (back to Object Mode)"), ("F", "brush size"), ("Shift + F", "brush strength")],
         note="A shirt tucked into a skirt is held all over: cloth does not collide with other cloth, so a "
              "free hem would poke through the skirt.",
         do=c_show_pins("Shirt")),
    dict(title="Skirt: a tube around the hips",
         goal="A skirt is a tube: rings from the waist down, each just outside the body, widening towards "
              "the hem.",
         steps=["Back to Object Mode (Ctrl + Tab). Shift + A > Mesh > Cylinder; in the panel at the bottom "
                "left set Vertices 64 and Cap Fill Type: Nothing.",
                "Scale it (S) to the hips, flatten it front to back (S, Y) and move it (G, Z) so the top "
                "sits at her waist and the bottom at mid-thigh.",
                "Tab into Edit Mode, Ctrl + R to add about 12 rings around it.",
                "Select the bottom ring (Alt + click) and scale it out (S) for an A-line."],
         keys=[("Shift + A", "add"), ("S, Y", "scale along Y only"), ("Ctrl + R", "loop cut"),
               ("Alt + click", "select a ring")],
         note="Do It for Me makes it from her measurements: the add-on measures the body at each height, "
              "leaving out the hands that hang beside the hips in her starting pose.",
         do=c_skirt, slow=True),
    dict(title="Skirt: rig it in",
         goal="Join the skirt to her skeleton so it moves with her hips.",
         steps=["Click the skirt in the Outliner, then Ctrl-click her rig (Genesis 9 Rig), so both are selected "
                "and the rig is active.",
                "Press Ctrl + P > With Empty Groups.",
                "Select the skirt, Object Data Properties > Vertex Groups: pick 'pelvis', Tab into Edit "
                "Mode, A, then Assign with Weight 1."],
         keys=[("Ctrl + P", "parent"), ("A", "select all")],
         note="Everything in the skirt follows the hips; the cloth simulation (next page) makes the rest "
              "swing.",
         do=None),
    dict(title="Skirt: hold the waistband, make it cloth",
         goal="Only the waistband is held; the skirt below it is free cloth.",
         steps=["Make a 'layfigure_pin' group on the skirt: Weight 1 on the top two rings, 0.4 on the third, "
                "nothing below (Weight Paint, or Assign in Edit Mode).",
                "Physics Properties (the orbit icon) > Cloth. Under Shape, Pin Group: layfigure_pin. Tick "
                "Collisions.",
                "Select her body > Physics Properties > Collision, so the skirt rests on her legs.",
                "(The skirt the add-on makes, Make a Skirt in the Tutorials tab, has all this done for it, and "
                "is listed in the Wearables panel under Worn by with a Sim button.)"],
         keys=[],
         note="Do It for Me shows the skirt's pin group in Weight Paint.",
         do=c_show_pins("Skirt")),
    dict(title="Try it: walk and bake",
         goal="Walk her two metres and watch the skirt swing.",
         steps=["Object Mode. Select her.",
                "Shift + right-click on the floor 2 m in front of her, playhead to frame 1, Marionette > "
                "Walk to 3D Cursor (any Style; Procedural needs Build Marionette first).",
                "Bake the cloth: for your hand-made skirt, Physics Properties > Cloth > Cache > Bake; for the "
                "add-on's skirt (Do It for Me), Wearables > Bake Simulations.",
                "Shift + Left Arrow, then Space to play."],
         keys=[("Space", "play / stop"), ("Shift + Left Arrow", "back to the start")],
         note="Bake again whenever you change the walk or the cloth settings.",
         do=c_try, slow=True),
]

TUTORIALS = [
    ("weekend", "Sample scene: walk, wave and talk", WEEKEND),
    ("clothes", "Make a simple shirt and skirt", CLOTHES),
] + [(m.KEY, m.TITLE, m.PAGES) for m in studio.MODULES]     # (lighting and rendering a character)

# The launcher's sections: (key, heading, [(tutorial key, title, pages)]). The modelling ones need no content
# library (and not Layfigure either): plain Blender modelling, from a study room to a kitchen.
SECTIONS = [("layfigure", "Layfigure", TUTORIALS)] + modelling.SECTIONS
ALL = {k: (t, p) for _s, _h, tuts in SECTIONS for k, t, p in tuts}
expanded = {"layfigure"}           # launcher sections shown open


def pages():
    return ALL[state["tutorial"]][1]


def title():
    return ALL[state["tutorial"]][0]


# -- operators and the panel --------------------------------------------------------------------------------
def redraw():
    for win in ctx.window_manager.windows:
        for area in win.screen.areas:
            area.tag_redraw()
    try:
        bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
    except RuntimeError:                            # (no window to draw, e.g. run without one: nothing to show)
        pass


class LAYFIGURE_TUT_OT_go(bpy.types.Operator):
    bl_idname = "layfigure_tut.go"
    bl_label = "Go to Page"
    bl_description = "Next or previous page"

    step: bpy.props.IntProperty(default=1)

    def execute(self, context):
        state["page"] = max(0, min(len(pages()) - 1, state["page"] + self.step))
        state["status"] = ""
        return {"FINISHED"}


class LAYFIGURE_TUT_OT_do(bpy.types.Operator):
    bl_idname = "layfigure_tut.do"
    bl_label = "Do It for Me"
    bl_description = "Do this page's step for you (Ctrl + Z takes it back)"
    bl_options = {"UNDO"}

    def execute(self, context):
        page = pages()[state["page"]]
        state["status"] = "Working..." + (" this one takes a while" if page.get("slow") else "")
        redraw()                                    # show the message before the window waits
        try:
            page["do"]()
        except Exception as e:                      # noqa: BLE001 - shown to the person following along
            state["status"] = f"Could not do it: {e}"
            self.report({"ERROR"}, state["status"])
            # (still FINISHED, so what it changed before it stopped is an undo step of its own: one Ctrl + Z
            # takes back just that, not the step before it too)
            return {"FINISHED"}
        if state["status"].startswith("Working"):
            state["status"] = "Done."
        state["done"].add(state["page"])
        return {"FINISHED"}


class LAYFIGURE_TUT_OT_simple_wear(bpy.types.Operator):
    bl_idname = "layfigure_tut.simple_wear"
    bl_label = "Simple Clothes"
    bl_description = ("Make a simple shirt or skirt from the selected figure's own shape, skinned and simulating as "
                      "cloth. Needs no content library. Making it again replaces the old one")
    bl_options = {"REGISTER", "UNDO"}

    kind: bpy.props.EnumProperty(items=[("SHIRT", "Shirt", ""), ("SKIRT", "Skirt", "")])
    length: bpy.props.FloatProperty(name="Length", default=0.55, min=0.0, max=1.0,
                                    description="From the waist down: 0 is very short, 1 reaches the knee")
    flare: bpy.props.FloatProperty(name="Flare", default=0.45, min=0.0, max=1.5,
                                   description="How much it widens towards the hem: 0 is a straight tube")
    sleeve: bpy.props.FloatProperty(name="Sleeves", default=0.45, min=0.1, max=0.9,
                                    description="How far down the upper arm the sleeves reach")
    ease: bpy.props.FloatProperty(name="Looseness", default=0.012, min=0.003, max=0.03, unit="LENGTH",
                                  description="How far the shirt stands off the skin")
    colour: bpy.props.FloatVectorProperty(name="Colour", subtype="COLOR", size=3, min=0.0, max=1.0,
                                          default=(0.5, 0.5, 0.5), options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return any(o.type == "ARMATURE" for o in bpy.data.objects)

    def _figure(self, context):
        a = common.figure_of(context.active_object) if context.active_object else None
        return a if a is not None else arm()

    def invoke(self, context, event):
        if tuple(self.colour) == (0.5, 0.5, 0.5):
            self.colour = mw.SHIRT if self.kind == "SHIRT" else mw.SKIRT
        return context.window_manager.invoke_props_dialog(self, title=f"Make a {self.kind.title()}")

    def draw(self, context):
        col = self.layout.column()
        if self.kind == "SKIRT":
            col.prop(self, "length")
            col.label(text="0 very short, 0.55 mid-thigh, 1 to the knee")
            col.prop(self, "flare")
            col.label(text="0 straight, 0.45 A-line, 1+ full")
        else:
            col.prop(self, "sleeve")
            col.label(text="0.1 cap sleeve, 0.9 nearly to the elbow")
            col.prop(self, "ease")
            col.label(text="0.008 m fitted, 0.02 m loose")
        col.prop(self, "colour")

    def execute(self, context):
        try:
            a = self._figure(context)
        except RuntimeError as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        if context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        colour = tuple(self.colour)
        if colour == (0.5, 0.5, 0.5):
            colour = mw.SHIRT if self.kind == "SHIRT" else mw.SKIRT
        try:
            if self.kind == "SKIRT":
                obj = clothes.make_skirt(context, a, length=self.length, flare=self.flare, colour=colour)
            else:
                obj = clothes.make_shirt(context, a, sleeve=self.sleeve, ease=self.ease, colour=colour)
        except RuntimeError as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        context.window_manager.layfigure.wear_active = obj.name
        activate(a)
        return {"FINISHED"}


class LAYFIGURE_TUT_OT_copy(bpy.types.Operator):
    bl_idname = "layfigure_tut.copy"
    bl_label = "Copy"
    bl_description = "Copy this to the clipboard, to paste with Ctrl + V"

    text: bpy.props.StringProperty()

    def execute(self, context):
        context.window_manager.clipboard = self.text
        state["status"] = f"Copied: {self.text}"
        return {"FINISHED"}


class LAYFIGURE_TUT_OT_action(bpy.types.Operator):
    bl_idname = "layfigure_tut.action"
    bl_label = "Page Button"
    bl_description = "A helper for this page: what it does is written on the button"
    bl_options = {"UNDO"}

    index: bpy.props.IntProperty()

    def execute(self, context):
        _label, _icon, fn = pages()[state["page"]]["actions"][self.index]
        state["status"] = ""
        try:
            fn()
        except Exception as e:                      # noqa: BLE001 - shown to the person following along
            state["status"] = f"Could not do it: {e}"
            self.report({"ERROR"}, state["status"])
        return {"FINISHED"}                         # (also after an error: an undo step of its own, like Do It for Me)


class LAYFIGURE_TUT_OT_section(bpy.types.Operator):
    bl_idname = "layfigure_tut.section"
    bl_label = "Show or Hide"
    bl_description = "Show or hide this group of tutorials"
    bl_options = {"INTERNAL"}

    key: bpy.props.StringProperty()

    def execute(self, context):
        expanded.symmetric_difference_update({self.key})
        return {"FINISHED"}


class LAYFIGURE_TUT_OT_play(bpy.types.Operator):
    bl_idname = "layfigure_tut.play"
    bl_label = "Play from the Start"
    bl_description = "Back to the first frame and play (Space stops)"

    def execute(self, context):
        context.scene.frame_set(context.scene.frame_start)
        if not context.screen.is_animation_playing:
            bpy.ops.screen.animation_play()
        return {"FINISHED"}


def paragraph(layout, text, chars, icon="NONE"):
    col = layout.column(align=True)
    lines = textwrap.wrap(text, chars) or [""]
    for j, line in enumerate(lines):
        col.label(text=line, icon=icon if j == 0 else ("BLANK1" if icon != "NONE" else "NONE"))


class LAYFIGURE_TUT_PT_page(bpy.types.Panel):
    bl_label = "Tutorial"
    bl_idname = "LAYFIGURE_TUT_PT_page"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"
    bl_order = -1000
    bl_options = {"HIDE_HEADER"}

    @classmethod
    def poll(cls, context):
        return bool(context.screen and context.screen.get("layfigure_tutorial"))

    def draw(self, context):
        layout = self.layout
        scale = context.preferences.system.ui_scale
        chars = max(24, min(80, int((context.region.width / scale - 40) / 6.3)))   # readable line length
        i = state["page"]
        page = pages()[i]

        top = layout.row()
        top.label(text=f"{title()}: page {i + 1} of {len(pages())}")
        if i in state["done"]:
            top.label(text="done", icon="CHECKMARK")
        arrows = top.row(align=True)    # (Back and Next up here too: a long page needs no scrolling to turn)
        back = arrows.row(align=True)
        back.enabled = i > 0
        back.operator("layfigure_tut.go", text="", icon="TRIA_LEFT").step = -1
        nxt = arrows.row(align=True)
        nxt.enabled = i < len(pages()) - 1
        nxt.operator("layfigure_tut.go", text="", icon="TRIA_RIGHT").step = 1
        heading = layout.row()          # (not "title": that is the tutorial's title() above)
        heading.scale_y = 1.4
        heading.label(text=page["title"], icon="BOOKMARKS")
        layout.separator()

        paragraph(layout.box(), page["goal"], chars - 2, icon="INFO")
        layout.separator()

        layout.label(text="Do it yourself", icon="HAND")
        box = layout.box()
        for n, step in enumerate(page["steps"], 1):
            paragraph(box, f"{n}.  {step}", chars - 4)
            if n < len(page["steps"]):
                box.separator(factor=0.6)
        if page.get("copy"):
            row = box.row()
            row.scale_y = 1.3
            label, text = page["copy"]
            row.operator("layfigure_tut.copy", text=label, icon="COPYDOWN").text = text
        for kind, label in page.get("tools", ()):
            row = box.row()
            row.scale_y = 1.3
            row.operator_context = "INVOKE_DEFAULT"
            row.operator("layfigure_tut.simple_wear", text=label, icon="MOD_CLOTH").kind = kind
        for n, (label, icon, _fn) in enumerate(page.get("actions", ())):
            row = box.row()
            row.scale_y = 1.3
            row.operator("layfigure_tut.action", text=label, icon=icon).index = n

        if page["keys"]:
            layout.separator()
            layout.label(text="Keys", icon="EVENT_K")
            box = layout.box()
            wide = context.region.width / scale >= 860      # (two columns fit the longest key and description)
            grid = box.grid_flow(row_major=False, columns=2 if wide else 1, even_columns=True, even_rows=False)
            for key, what in page["keys"]:
                split = grid.split(factor=0.42)
                split.label(text=key)
                split.label(text=what)

        if page.get("note"):
            layout.separator()
            paragraph(layout.box(), "Good to know: " + page["note"], chars - 2, icon="LIGHT")

        layout.separator(factor=1.5)
        if state["status"]:
            bad = state["status"].startswith("Could not")
            paragraph(layout.box(), state["status"], chars - 2,
                      icon="ERROR" if bad else ("TIME" if state["status"].startswith("Working") else "CHECKMARK"))
        if page.get("do"):
            row = layout.row()
            row.scale_y = 1.5
            row.operator("layfigure_tut.do", icon="PLAY")
        nav = layout.row(align=True)
        nav.scale_y = 1.3
        back = nav.row(align=True)
        back.enabled = i > 0
        back.operator("layfigure_tut.go", text="Back", icon="TRIA_LEFT").step = -1
        nxt = nav.row(align=True)
        nxt.enabled = i < len(pages()) - 1
        nxt.operator("layfigure_tut.go", text="Next", icon="TRIA_RIGHT").step = 1
        if page.get("play") or any(o.type == "ARMATURE" for o in bpy.data.objects):
            layout.operator("layfigure_tut.play", icon="PLAY")


class LAYFIGURE_TUT_OT_open(bpy.types.Operator):
    bl_idname = "layfigure_tut.open"
    bl_label = "Open Tutorial"
    bl_description = "Open this tutorial in a window of its own, next to the main one"

    tutorial: bpy.props.StringProperty()

    def execute(self, context):
        state.update(tutorial=self.tutorial, page=0, status="", done=set())
        for win in context.window_manager.windows:           # one tutorial window is enough
            if win.screen.get("layfigure_tutorial"):
                for area in win.screen.areas:
                    area.tag_redraw()
                return {"FINISHED"}
        main = context.window_manager.windows[0]
        for area in main.screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.show_region_ui = True
        area = next((a for a in main.screen.areas if a.type == "VIEW_3D"), main.screen.areas[0])
        with context.temp_override(window=main, area=area):
            bpy.ops.wm.window_new()
        win = context.window_manager.windows[-1]
        win.screen["layfigure_tutorial"] = True
        a = win.screen.areas[0]
        a.type = "PROPERTIES"
        a.spaces.active.context = "SCENE"
        return {"FINISHED"}


class LAYFIGURE_TUT_OT_build_scene(bpy.types.Operator):
    bl_idname = "layfigure_tut.build_scene"
    bl_label = "Build Sample Scene"
    bl_description = ("Replace this scene with the finished sample scene (walk, wave, spoken line, baked cloth and "
                      "hair) and save it in the output folder. Takes several minutes; without a Parley voice "
                      "server she stays quiet")

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        out = context.window_manager.layfigure_tut_out
        if out:
            mw.OUT = bpy.path.abspath(out)
        try:
            mw.build()
        except Exception as e:                      # noqa: BLE001 - shown to the person
            self.report({"ERROR"}, f"could not build the scene: {e}")
            return {"CANCELLED"}
        self.report({"INFO"}, f"saved {mw.out('weekend.blend')}")
        return {"FINISHED"}


class LAYFIGURE_TUT_PT_launcher(bpy.types.Panel):
    bl_label = "Tutorials"
    bl_idname = "LAYFIGURE_TUT_PT_launcher"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Tutorials"

    def draw(self, context):
        layout = self.layout
        layout.label(text="Step by step, one page at a time:")
        for skey, heading, tuts in SECTIONS:
            shown = skey in expanded
            box = layout.box()
            row = box.row()
            row.alignment = "LEFT"
            row.operator("layfigure_tut.section", text=heading, emboss=False,
                         icon="DOWNARROW_HLT" if shown else "RIGHTARROW").key = skey
            if not shown:
                continue
            col = box.column(align=True)
            for key, name, _p in tuts:
                col.operator("layfigure_tut.open", text=name, icon="HELP").tutorial = key
            if skey != "layfigure":
                continue
            sub = box.box()
            sub.label(text="Simple clothes (from the figure's shape)", icon="MOD_CLOTH")
            row = sub.row(align=True)
            row.operator("layfigure_tut.simple_wear", text="Make a Shirt").kind = "SHIRT"
            row.operator("layfigure_tut.simple_wear", text="Make a Skirt").kind = "SKIRT"
            sub = box.box()
            sub.label(text="The finished sample scene", icon="SCENE_DATA")
            sub.operator("layfigure_tut.build_scene", icon="PLAY")
        # (outside the groups: the sample scene, renders and the modelling reference images all go here)
        layout.prop(context.window_manager, "layfigure_tut_out", text="Save in")


CLASSES = (LAYFIGURE_TUT_OT_go, LAYFIGURE_TUT_OT_do, LAYFIGURE_TUT_OT_simple_wear, LAYFIGURE_TUT_OT_copy, LAYFIGURE_TUT_OT_action,
           LAYFIGURE_TUT_OT_section, LAYFIGURE_TUT_OT_play, LAYFIGURE_TUT_OT_open, LAYFIGURE_TUT_OT_build_scene,
           LAYFIGURE_TUT_PT_page, LAYFIGURE_TUT_PT_launcher)
