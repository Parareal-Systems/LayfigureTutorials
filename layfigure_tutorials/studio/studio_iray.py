"""From Iray to Cycles: a photoreal render of a character, in the words a DAZ Studio user knows.

Teaches: Cycles as Blender's Iray (Photoreal), EEVEE and the viewport's shading modes; the dome: a world with an HDRI,
its strength and rotation (Texture Coordinate and Mapping nodes); tone mapping: AgX, Look and Exposure for Iray's
exposure value, crush blacks and burn highlights; render quality: Max Samples, Noise Threshold, Time Limit, Denoise,
Light Paths (Iray's max samples, converged ratio, max time, post denoiser, max path length); skin: Principled
Subsurface (Iray's translucency and SSS); a ghost light (an emissive plane the camera does not see: Ray Visibility);
depth of field focused on an eye bone; rendering and saving.
"""
import math
import os

import bmesh
import bpy
from mathutils import Vector

from ..modelling import kit
from . import figure as fig

KEY = "studio_iray"
TITLE = "From Iray to Cycles: a photoreal render"
GHOST = "Studio Ghost Light"
OBJECTS = [fig.CAMERA, GHOST]
WORLD = "Studio Dome"

START, DOME, TONE, QUALITY, SKIN, GHOSTS, DOF, RENDER = range(1, 9)

DOME_FILE = "courtyard.exr"     # one of the skies that come with Blender (studiolights/world)
DOME_PATH = os.path.join(bpy.utils.system_resource("DATAFILES") or "", "studiolights", "world", DOME_FILE)
DOME_STRENGTH, DOME_TURN = 1.0, 200     # Iray's Environment Intensity, Dome Rotation (degrees)
LOOK, EXPOSURE = "AgX - Medium High Contrast", 0.0
SAMPLES, NOISE, PREVIEW = 256, 0.01, 32
BOUNCES = 12
SSS_WEIGHT, SSS_RADIUS, SSS_SCALE = 1.0, (1.0, 0.35, 0.2), 0.006
NOT_SKIN = ("nail", "eye", "mouth", "teeth", "tongue", "lash", "cornea", "sclera", "iris", "pupil", "moisture",
            "tear", "brow")
GHOST_SIZE, GHOST_STRENGTH, GHOST_AT = (1.2, 0.6), 2.5, (0.0, -1.1, 0.75)     # (above the camera, in front of her)
FSTOP = 2.8


# -- the pieces -------------------------------------------------------------------------------------------------
def _world():
    """The dome: Blender's courtyard sky lights her, turned so the sun is in front of her, to the camera's left."""
    w = fig.own_world(WORLD)
    nt = w.node_tree
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    mapping, coord = nt.nodes.new("ShaderNodeMapping"), nt.nodes.new("ShaderNodeTexCoord")
    coord.location, mapping.location, env.location, bg.location, out.location = \
        (-760, 0), (-560, 0), (-360, 0), (-60, 0), (160, 0)
    env.image = bpy.data.images.load(DOME_PATH, check_existing=True)
    mapping.inputs["Rotation"].default_value = (0, 0, math.radians(DOME_TURN))
    bg.inputs["Strength"].default_value = DOME_STRENGTH
    nt.links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], env.inputs["Vector"])
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    return w


def _tone():
    v = bpy.context.scene.view_settings
    v.view_transform, v.look, v.exposure, v.gamma = "AgX", LOOK, EXPOSURE, 1.0


def _quality():
    cy = bpy.context.scene.cycles
    cy.samples, cy.use_adaptive_sampling, cy.adaptive_threshold, cy.time_limit = SAMPLES, True, NOISE, 0.0
    cy.use_denoising, cy.denoiser = True, "OPENIMAGEDENOISE"
    cy.preview_samples = PREVIEW
    cy.max_bounces = BOUNCES


def skin_materials(a):
    """The skin's materials: the figure's own body's, except nails, eyes, mouth, lashes and brows."""
    out = []
    for slot in fig.body(a).material_slots:
        m = slot.material
        if m is None or m in out or not m.node_tree:
            continue
        name = (m.get("layfigure_group") or m.name).lower()
        if any(w in name for w in NOT_SKIN):
            continue
        if any(n.type == "BSDF_PRINCIPLED" for n in m.node_tree.nodes):
            out.append(m)
    return out


def _skin(a):
    for m in skin_materials(a):
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        b.subsurface_method = "RANDOM_WALK_SKIN"
        b.inputs["Subsurface Weight"].default_value = SSS_WEIGHT
        b.inputs["Subsurface Radius"].default_value = SSS_RADIUS
        b.inputs["Subsurface Scale"].default_value = SSS_SCALE


def _ghost(a):
    def build():
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
        bmesh.ops.scale(bm, vec=(GHOST_SIZE[0], GHOST_SIZE[1], 1), verts=bm.verts)
        bmesh.ops.reverse_faces(bm, faces=bm.faces)            # (it faces down its -Z, at her, like a light)
        at = fig.place(a, fig.face(a) + Vector(GHOST_AT))
        o = kit.mesh_object(GHOST, bm, fig.collection(), location=at,
                            rotation=fig.look_from(at, fig.place(a, fig.face(a))))
        m = kit.material("Studio Ghost Glow", colour=(0, 0, 0), roughness=1.0)
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Emission Color"].default_value = (1, 1, 1, 1)
        bsdf.inputs["Emission Strength"].default_value = GHOST_STRENGTH
        kit.paint(o, m)
        o.visible_camera = False                # the camera never sees it: only its light
        o.visible_shadow = False                # (and it casts no shadow of its own)
        return o
    return kit.put(GHOST, build)


def _rendered_look():
    fig.look_through()
    fig.rendered_view()


SHOWN = {GHOSTS: GHOST}


def page(stage):
    def do():
        a = fig.figure()
        cam = fig.camera(a, dof=stage >= DOF)
        fig.put_away(OBJECTS)
        fig.cycles(PREVIEW)
        if stage >= DOME:
            _world()
        if stage >= TONE:
            _tone()
        if stage >= QUALITY:
            _quality()
        if stage >= SKIN:
            _skin(a)
        if stage >= GHOSTS:
            fig.piece(a, GHOST, lambda: _ghost(a), again=stage == GHOSTS, kind="MESH")
        if stage >= RENDER:
            im = bpy.context.scene.render.image_settings
            im.media_type = "IMAGE"             # (Video, as the sample scene tutorial leaves it, has no PNG)
            im.file_format = "PNG"
        _rendered_look()
        shown = bpy.data.objects[SHOWN[stage]] if stage in SHOWN else (cam if stage == DOF else a)
        kit.show(shown, frame=False)
    return do


def final():
    page(RENDER)()
    return [bpy.data.objects[n] for n in OBJECTS]


def check():
    a = fig.find()
    assert a is not None
    scene = bpy.context.scene
    assert scene.render.engine == "CYCLES"
    w = scene.world
    assert kit.mine(w) and w.node_tree.nodes["Environment Texture"].image is not None
    assert abs(w.node_tree.nodes["Mapping"].inputs["Rotation"].default_value[2] - math.radians(DOME_TURN)) < 1e-4
    v = scene.view_settings
    assert (v.view_transform, v.look) == ("AgX", LOOK) and abs(v.exposure - EXPOSURE) < 1e-6
    cy = scene.cycles
    assert cy.samples == SAMPLES and cy.use_adaptive_sampling and abs(cy.adaptive_threshold - NOISE) < 1e-6 \
        and cy.use_denoising
    skins = skin_materials(a)
    assert skins, "the figure has skin materials"
    for m in skins:
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        assert b.inputs["Subsurface Weight"].default_value == SSS_WEIGHT and b.subsurface_method == "RANDOM_WALK_SKIN"
    assert not any(w in m.name.lower() for m in skins for w in ("nail", "eye", "lash")), [m.name for m in skins]
    g = bpy.data.objects[GHOST]
    assert g.visible_get() and fig.in_renders(g), \
        "the ghost light is hidden or left out of the render (its own camera icon or a collection's)"
    assert not g.visible_camera and g.material_slots[0].material.node_tree.nodes["Principled BSDF"].inputs[
        "Emission Strength"].default_value > 0
    beam = g.matrix_world.to_3x3() @ Vector((0, 0, -1))
    face = fig.place(a, fig.face(a))
    assert beam.angle(face - g.matrix_world.translation) < math.radians(2), "the ghost light faces her"
    normal = g.matrix_world.to_3x3() @ g.data.polygons[0].normal
    assert normal.dot(beam) > 0.99, "its lit side faces her"
    cam = bpy.data.objects[fig.CAMERA]
    d = cam.data.dof
    assert d.use_dof and d.focus_object is a and d.focus_subtarget in sum(fig.EYES, ())
    assert abs(d.aperture_fstop - FSTOP) < 1e-4


# -- the pages --------------------------------------------------------------------------------------------------------
PAGES = [
    dict(title="Iray and Cycles",
         goal="DAZ Studio renders with Iray; Blender's photoreal renderer is Cycles. Both follow light as it "
              "bounces, so a scene set up the same way looks much the same. This tutorial sets up a photoreal "
              "portrait, Iray's settings one by one.",
         steps=["Use a character of yours (Layfigure tab > Content panel), and click her. Or let Do It for Me load Kat, "
                "dressed, with the Studio Camera of the lighting tutorial (85 mm, head and shoulders).",
                "Properties editor (bottom right) > Render tab (the camera back): Render Engine Cycles. That is "
                "Iray's Photoreal mode. EEVEE is quicker and rougher, like Iray's Interactive mode.",
                "Device: GPU Compute if your graphics card is set up (Edit > Preferences > System > Cycles Render "
                "Devices), like Iray's GPU rendering; otherwise CPU.",
                "Hover over the 3D view and press Z (shading menu). Material Preview is like DAZ's Texture Shaded; "
                "Rendered is like the NVIDIA Iray draw style.",
                "Press Numpad 0 to look through the camera, then Home to fit its frame to the view.",
                "Did the lighting tutorial in this file? Its backdrop and lights stay: click each one and press H "
                "(hide) to see the dome alone later."],
         keys=[("Click", "select"), ("Z", "shading menu"), ("Numpad 0", "look through the camera"),
               ("Home", "(camera view) fit the frame to the view"), ("Ctrl + Z", "undo"), ("H", "hide the selected")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. It works on the "
              "character you selected, or loads Kat if there is none. An object of yours with the same name is kept "
              "(renamed and hidden). Ctrl + Z undoes a Do It for Me.",
         do=page(START), slow=True),
    dict(title="The dome: light from a sky photo",
         goal="Iray's Environment is a dome: an HDRI (a photo of everything round you, with its real brightness) "
              "that lights the scene. In Blender it is the World.",
         steps=["Switch Node Wrangler on, a node helper that comes with Blender: Edit > Preferences > Add-ons, "
                "search Node Wrangler and tick it.",
                "Click the Shading tab at the top of the window. In the node editor (bottom half), switch Object to "
                "World with the menu at its top left. If it shows nothing, click New.",
                "Click the Background node and press Ctrl + T: an Environment Texture, a Mapping and a Texture "
                "Coordinate node appear, all connected.",
                f"Click Copy Path below (Blender's own {DOME_FILE} sky), then Open on the Environment Texture. In the "
                "file browser, click the path field at the top, press Ctrl + A, Ctrl + V and Enter, then Open Image.",
                f"Background: Strength {DOME_STRENGTH:g} (Iray's Environment Intensity). Mapping: Rotation Z "
                f"{DOME_TURN} (Iray's Dome Rotation). Click the Layout tab to go back."],
         keys=[("Click", "select a node"), ("Ctrl + T", "(Node Wrangler) add a texture with mapping"),
               ("Ctrl + A", "(in a text field) select all"), ("Ctrl + V", "paste"), ("Enter", "confirm")],
         copy=("Copy Path", DOME_PATH),
         note="To hide the dome but keep its light (Iray's Draw Dome off): Render tab > Film > Transparent. The "
              "picture then has a see-through background you can put anything behind.",
         do=page(DOME)),
    dict(title="Tone mapping",
         goal="Iray's Tone Mapping turns the light into a picture, like a camera: exposure, contrast and colour. "
              "Blender's is Color Management, in the Render tab.",
         steps=["Render tab > Color Management: View Transform AgX. It rolls bright highlights off gently, like "
                "film (Iray's Burn Highlights).",
                f"Look: {LOOK.split(' - ')[-1]}: deeper shadows (Iray's Crush Blacks) and richer colour.",
                f"Exposure {EXPOSURE:g}. It is in stops: +1 is twice as bright, -1 half. Iray's Exposure Value, "
                "f/stop, shutter and ISO all come down to this one number.",
                "Gamma stays 1: the screen's gamma is already taken care of (Iray's Gamma 2.2).",
                "White Balance (tick it) is Iray's White Point: set Temperature to warm up or cool down the "
                "whole picture."],
         keys=[("Z", "shading menu: Rendered")],
         note="Blender lights are in watts and the dome is at strength 1, so Exposure 0 is about right: there is no "
              "need for Iray's EV 13 for daylight.",
         do=page(TONE)),
    dict(title="Render quality",
         goal="Iray renders until it reaches a sample count, a time or a converged ratio. Cycles has the same three "
              "limits, and a denoiser that clears the grain.",
         steps=[f"Render tab > Sampling > Render: Max Samples {SAMPLES} (Iray's Max Samples).",
                f"Noise Threshold {NOISE:g} (Iray's Rendering Converged Ratio): each part of the picture stops when "
                "it is that clean. Lower is cleaner and slower.",
                "Time Limit 0 (none), or seconds (Iray's Max Time).",
                "Denoise ticked, Denoiser OpenImageDenoise (Iray's Post Denoiser).",
                f"Sampling > Viewport: Max Samples {PREVIEW}, so Rendered view stays quick. Light Paths > Max Bounces "
                f"> Total {BOUNCES} (Iray's Max Path Length)."],
         keys=[("Z", "shading menu: Rendered")],
         note="Noisy hair or skin with denoising on looks smeared: raise Max Samples rather than the threshold.",
         do=page(QUALITY)),
    dict(title="Skin: subsurface scattering",
         goal="Light goes a little way into skin before it comes out, which makes it soft and warm. Iray's skin "
              "shaders call it Translucency and SSS. The add-on brings her skin colour, bumps and shine across, but "
              "not this: add it in Blender's Principled BSDF.",
         steps=["Click her skin. Material tab (the red sphere): pick a skin slot, e.g. Head or Body.",
                "At the top of the Principled BSDF's settings, set the second menu (Random Walk) to Random Walk "
                f"(Skin). Open Subsurface: Weight {SSS_WEIGHT:g}.",
                f"Radius {SSS_RADIUS[0]:g}, {SSS_RADIUS[1]:g}, {SSS_RADIUS[2]:g}: red light goes deepest, as in real "
                f"skin. Scale {SSS_SCALE} m: about how far it goes.",
                "Do the same for each skin slot: Head, Body, Arms and Legs, with whatever number follows the name "
                "(not the nails, eyes or mouth).",
                "Look closely in Rendered view: the ears and nostrils glow a little red against the light."],
         keys=[("Click", "select"), ("Z", "shading menu: Rendered")],
         note="Do It for Me changes the skin of the character it uses. Too waxy? Lower Scale. Iray's Transmitted "
              "Measurement Distance is the same idea as Scale.",
         do=page(SKIN)),
    dict(title="A ghost light",
         goal="In DAZ, a ghost light is a glowing plane the camera cannot see. In Cycles any mesh glows with an "
              "Emission, and Ray Visibility hides it from the camera.",
         steps=["Press Shift + A > Mesh > Plane, and set Size 1 m in the Add Plane panel (bottom left). F2: Studio "
                f"Ghost Light. Press S, X, type {GHOST_SIZE[0]:g}, Enter; then S, Y, type {GHOST_SIZE[1]:g}, Enter.",
                "Move it (G) above the camera, in front of her, and turn it to face her: R, or Shift + T and point "
                "at her face.",
                "Material tab > New. Principled BSDF: Base Color black, Emission Color white, Emission Strength "
                f"{GHOST_STRENGTH:g}.",
                "Object tab (the orange square) > Visibility > Ray Visibility: untick Camera and Shadow.",
                "In Rendered view the plane is gone, but its soft light is on her face, with a catchlight in her "
                "eyes."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("S", "scale"), ("X", "(while scaling) only across"),
               ("Y", "(while scaling) only front to back"), ("Enter", "confirm"), ("G", "move"), ("R", "rotate"),
               ("Shift + T", "point it at what is under the mouse")],
         note="An Area light does the same job, faster to render. An emitting mesh is for shapes a lamp cannot be: a "
              "ring light, a neon sign, a lit window.",
         do=page(GHOSTS)),
    dict(title="Depth of field",
         goal="A portrait lens keeps the eyes sharp and lets the background blur. Iray's camera has Depth of Field, "
              "Focal Distance and F/Stop; so does Blender's.",
         steps=["Click Studio Camera (in the Outliner).",
                "Object Data tab (the green camera) > Depth of Field: tick it.",
                "Focus on Object: her rig (Genesis 9 Rig for Kat), Focus on Bone: l_eye. The focus follows her eye "
                "wherever she moves.",
                f"Aperture > F-Stop {FSTOP:g}: smaller numbers blur more (as on a real lens).",
                "Look at Rendered view: her eyes sharp, the ears and background soft."],
         keys=[("Click", "select"), ("Z", "shading menu: Rendered")],
         note="Without a bone to focus on, type the Focus Distance instead, or use the eyedropper next to the field "
              "and click her eye.",
         do=page(DOF)),
    dict(title="Render and save",
         goal="Render the portrait and save it: the Iray look, in Cycles.",
         steps=["Save your scene first: Ctrl + S (File > Save).",
                "Press F12 (render). The picture sharpens until it reaches the samples or the noise threshold, then "
                "the denoiser cleans it. Esc stops a render.",
                "In the render window: Shift + Alt + S (Image > Save As), pick a folder and click Save As Image.",
                "F11 shows the last render again. Compare it with an Iray render of the same character."],
         keys=[("Z", "shading menu"), ("Numpad 0", "camera view"), ("Shift + A", "add menu"),
               ("Ctrl + T", "(Node Wrangler) texture with mapping"), ("F12", "render"), ("F11", "show the last render"),
               ("Shift + Alt + S", "(render window) save as"), ("Esc", "stop a render"), ("Ctrl + S", "save")],
         note="The lighting tutorial's key, fill and rim lights work together with the dome: Iray's Dome and Scene "
              "mode. Lower the dome's Strength when you add them.",
         do=page(RENDER)),
]
