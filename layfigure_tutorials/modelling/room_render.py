"""6. Camera, light and the render: the finished study room, framed by an isometric camera, lit and rendered.

Teaches: an orthographic camera at isometric angles, Orthographic Scale, a square resolution, looking through the
camera (Numpad 0) and Lock Camera to View; a Sun and an Area light; the World as a plain colour, then a sky photo
(an HDRI) that lights the room while the camera still sees the plain colour (Light Path > Is Camera Ray); Cycles
and how EEVEE differs, samples and denoising; F12 and Image > Save As. Do It for Me never renders.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Vector

from . import kit, room_box, room_mug, room_shell, room_sofa, room_vase

KEY = "room_render"
TITLE = "6. Camera, light and the render"
OBJECTS = ["Room Camera", "Room Sun", "Room Window Light"]
ROOM = "Study Room"
PARTS = [room_shell, room_sofa, room_mug, room_vase, room_box]

# -- the camera: true isometric angles, looking at the back left corner from the front right -----------------------
ISO = (math.degrees(math.atan(math.sqrt(2))), 0.0, 45.0)       # (54.7356..., 0, 45): every axis equally foreshortened
CAMERA_AT = (6.0, -6.0, 7.3)           # 10.4 m back along the view from (0, 0, 1.3), the middle of the room's picture
ORTHO_SCALE = 5.2                      # metres of the scene across the picture (the room is about 4.8 m tall in it)
RESOLUTION = 1080

# -- the lights ----------------------------------------------------------------------------------------------------
SUN_ROTATION = (40.0, 0.0, 60.0)       # degrees: sunlight from the front right, high
SUN_STRENGTH, SUN_ANGLE, SUN_COLOUR = 1.5, 3.0, (1.0, 0.93, 0.82)
# the window, from part 1 (if it is not made yet, the same numbers)
WIN_X, WIN_Z = getattr(room_shell, "WIN_X", -0.4), getattr(room_shell, "WIN_Z", 1.5)
WIN_W, WIN_H = getattr(room_shell, "WIN_W", 0.9), getattr(room_shell, "WIN_H", 1.2)
WINDOW_LIGHT_Y = 1.44                  # just inside the room, in front of the window frame
WINDOW_POWER, WINDOW_COLOUR = 80.0, (0.85, 0.92, 1.0)

# -- the world -----------------------------------------------------------------------------------------------------
WORLD = "Study Room World"
BACKGROUND, BACKGROUND_HEX, BACKGROUND_STRENGTH = (0.60, 0.66, 0.74), "CBD4DF", 1.0
SKY = os.path.join(bpy.utils.system_resource("DATAFILES") or "", "studiolights", "world", "courtyard.exr")
SKY_STRENGTH = 0.3
SAMPLES = 128
LOOK = "AgX - Medium High Contrast"


# -- the room ------------------------------------------------------------------------------------------------------
def assemble():
    """Every study room piece: yours where you made them, the tutorials' own where you did not."""
    out = []
    for part in PARTS:
        out += [o for o in (part.final() or []) if o is not None]
    return out


def room_parts():
    """What the camera has to show: the visible, rendering geometry of the study room."""
    room = kit.collection(ROOM, create=False)
    return [o for o in (room.all_objects if room else ()) if o.type in ("MESH", "CURVE", "FONT", "SURFACE")
            and o.visible_get() and not o.hide_render]


def _views():
    for _w, area, _r in kit.views():
        yield area.spaces.active


# -- the camera ----------------------------------------------------------------------------------------------------
def _camera(stage):
    """The camera at the end of page `stage`: 3 orthographic at isometric angles, 4 its Orthographic Scale set to
    frame the room."""
    def build():
        cam = bpy.data.cameras.new("Room Camera")
        cam.type = "ORTHO"
        cam.ortho_scale = ORTHO_SCALE if stage >= 4 else 6.0
        cam.clip_start, cam.clip_end = 0.1, 100.0
        o = kit.new_object("Room Camera", cam, kit.collection(ROOM), location=CAMERA_AT,
                           rotation=tuple(math.radians(a) for a in ISO))
        return o
    return kit.put("Room Camera", build)


def _frame_shot():
    scene = bpy.context.scene
    scene.render.resolution_x = scene.render.resolution_y = RESOLUTION
    scene.render.resolution_percentage = 100
    for sp in _views():
        sp.region_3d.view_perspective = "CAMERA"
        sp.lock_camera = False


# -- the lights ----------------------------------------------------------------------------------------------------
def _sun():
    def build():
        light = bpy.data.lights.new("Room Sun", "SUN")
        light.energy, light.angle, light.color = SUN_STRENGTH, math.radians(SUN_ANGLE), SUN_COLOUR
        return kit.new_object("Room Sun", light, kit.collection(ROOM), location=(1.0, -1.0, 4.0),
                              rotation=tuple(math.radians(a) for a in SUN_ROTATION))
    return kit.put("Room Sun", build)


def _window_spot():
    """Where the window light goes: in front of the window's glass (part 1's, or yours), facing into the room."""
    glass = bpy.data.objects.get("Room Window Glass")
    if glass is not None and glass.type == "MESH":
        lo, hi = kit.bounds([glass])
        return Vector(((lo.x + hi.x) / 2, WINDOW_LIGHT_Y, (lo.z + hi.z) / 2)), hi.x - lo.x, hi.z - lo.z
    return Vector((WIN_X, WINDOW_LIGHT_Y, WIN_Z)), WIN_W, WIN_H


def _window_light():
    def build():
        at, w, h = _window_spot()
        light = bpy.data.lights.new("Room Window Light", "AREA")
        light.shape, light.size, light.size_y = "RECTANGLE", w, h
        light.energy, light.color = WINDOW_POWER, WINDOW_COLOUR
        o = kit.new_object("Room Window Light", light, kit.collection(ROOM), location=at,
                           rotation=(math.radians(-90), 0, 0))      # (an area light shines along its -Z: here -Y)
        o.visible_camera = False
        return o
    return kit.put("Room Window Light", build)


def _ways(o, lc=None, above=()):
    """Each way down the view layer to object `o` whose collections are all ticked (the Outliner's checkboxes): the
    collections on it, the scene's own left out."""
    lc = lc or bpy.context.view_layer.layer_collection
    if lc.collection in o.users_collection:
        yield above
    for child in lc.children:
        if not child.exclude:
            yield from _ways(o, child, above + (child.collection,))


def _in_renders(o):
    """Is `o` in F12 renders: its own camera icon (Disable in Renders) on, and every collection's on some way down to
    it (see _ways)?"""
    return not o.hide_render and any(not any(c.hide_render for c in way) for way in _ways(o))


def _switch_on(lights):
    """The lights a page needs end shown and in the render, whatever switched them off: H (the Outliner's eye), their
    own screen icon (Disable in Viewports), their camera icon (Disable in Renders), the camera icon of a collection
    they are in or of one of its parents, or the lighting tutorial's dark page, which switches off every light but its
    own. The status line names the lights and the collections that were off."""
    off = [o for o in lights if o.hide_get() or o.hide_viewport or o.hide_render]
    screen = any(o.hide_viewport for o in off)
    for o in off:
        o.hide_viewport = o.hide_render = False
        kit.hide(o, False)
    if off:
        one = len(off) == 1
        its = "its" if one else "their"
        where = f"{its} eye and camera icons"
        if screen:
            where += f", and {its} screen icon{'' if one else 's'}, which the funnel's Restriction Toggles show"
        kit.say(f"{' and '.join(o.name for o in off)} {'was' if one else 'were'} switched off: this page lights the "
                f"room with {'it' if one else 'them'}, so {'it is' if one else 'they are'} switched on again "
                f"(Outliner: {where}).")
    held = {}                                   # (a collection whose camera icon is off: the lights it keeps out)
    for o in lights:
        ways = list(_ways(o))
        if ways and all(any(c.hide_render for c in way) for way in ways):
            for c in ways[0]:
                if c.hide_render:
                    held.setdefault(c, []).append(o.name)
    for c, names in held.items():
        c.hide_render = False
        kit.say(f"The collection '{c.name}' was disabled in renders: this page lights the room with "
                f"{' and '.join(names)}, so it is switched on again (Outliner: its camera icon).")


# -- the world -----------------------------------------------------------------------------------------------------
def _untouched_default(w):
    """Blender's startup world, never changed: nothing of yours to keep."""
    nt = w.node_tree
    if w.name != "World" or nt is None or len(nt.nodes) != 2:
        return False
    bg = nt.nodes.get("Background")
    return bg is not None and abs(bg.inputs["Strength"].default_value - 1) < 1e-6 and \
        all(abs(c - 0.0509) < 1e-3 for c in bg.inputs["Color"].default_value[:3])


def _world(stage):
    """The world at the end of page `stage`: 7 a plain colour; 8 the sky photo lights the room, the camera sees the
    plain colour."""
    scene = bpy.context.scene
    old = scene.world
    w = kit.ours(bpy.data.worlds, WORLD) or kit.new_data(bpy.data.worlds, WORLD)
    if old is not None and old != w and not kit.mine(old) and not _untouched_default(old):
        old.use_fake_user = True
        kit.say(f"Your world '{old.name}' is kept (World tab, browse list), but no longer used.")
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (300, 0)
    plain = nt.nodes.new("ShaderNodeBackground")
    plain.name = plain.label = "Background"
    plain.inputs["Color"].default_value = (*BACKGROUND, 1.0)
    plain.inputs["Strength"].default_value = BACKGROUND_STRENGTH
    w.color = BACKGROUND
    if stage < 8:
        plain.location = (60, 0)
        nt.links.new(plain.outputs[0], out.inputs["Surface"])
        return w
    plain.location = (-100, -160)
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.location = (-560, 120)
    env.image = bpy.data.images.load(SKY, check_existing=True)
    sky = nt.nodes.new("ShaderNodeBackground")
    sky.name = sky.label = "Sky Light"
    sky.location = (-100, 60)
    sky.inputs["Strength"].default_value = SKY_STRENGTH
    path = nt.nodes.new("ShaderNodeLightPath")
    path.location = (-100, 380)
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.location = (110, 60)
    nt.links.new(env.outputs["Color"], sky.inputs["Color"])
    nt.links.new(path.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(sky.outputs[0], mix.inputs[1])            # (Fac 0, every other ray: the sky photo's light)
    nt.links.new(plain.outputs[0], mix.inputs[2])          # (Fac 1, the camera: the plain colour)
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return w


def _render_settings():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    cy = scene.cycles
    cy.samples, cy.use_adaptive_sampling, cy.adaptive_threshold = SAMPLES, True, 0.01
    cy.use_denoising = True
    cy.preview_samples = 64
    scene.view_settings.view_transform, scene.view_settings.look = "AgX", LOOK
    scene.render.image_settings.media_type = "IMAGE"    # (Video, as the sample scene tutorial leaves it, has no PNG)
    scene.render.image_settings.file_format = "PNG"


def _rendered_view():
    if not bpy.app.background:
        kit.shading("RENDERED")


def page(stage):
    def do():
        assemble()
        if stage == 3:                  # (only the pages that say to delete them do)
            kit.clear_startup("Camera", keep_changed=False)
        if stage == 5:
            kit.clear_startup("Light", keep_changed=False)
        if stage >= 3:
            cam = kit.need("Room Camera", lambda: _camera(4), kind="CAMERA") if stage >= 5 else _camera(stage)
            bpy.context.scene.camera = cam      # (F12 renders from it, also when a camera of yours was the scene's)
        if stage >= 4:
            _frame_shot()
        lights = []
        if stage >= 5:
            lights.append(_sun() if stage == 5 else kit.need("Room Sun", _sun))
        if stage >= 6:
            lights.append(_window_light() if stage == 6 else kit.need("Room Window Light", _window_light))
        _switch_on(lights)
        if stage in (7, 8):
            _world(stage)
        elif stage > 8 and (bpy.context.scene.world is None
                            or bpy.context.scene.world != kit.ours(bpy.data.worlds, WORLD)):
            _world(8)                   # (ours is missing, or yours, or another tutorial's, is in its place)
        if stage >= 9:
            _render_settings()
        shown = {3: "Room Camera", 4: "Room Camera", 5: "Room Sun", 6: "Room Window Light"}.get(stage)
        if stage >= 5:
            _rendered_view()
        if shown:
            kit.show(bpy.data.objects[shown], frame=stage != 4)
        else:
            room = bpy.data.objects.get("Room")
            kit.show(room, frame=stage == 2)
    return do


def final():
    page(9)()
    return [bpy.data.objects[n] for n in OBJECTS]


# -- the check: the camera, lights and world, and every room part in the picture -----------------------------------
def _world_points(o):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    ev.to_mesh_clear()
    co = co.reshape(-1, 3)
    m = np.array(o.matrix_world)
    return co @ m[:3, :3].T + m[:3, 3]


def in_view(cam, points):
    """(fraction of the picture's width and height the points use, are they all inside it): for an orthographic
    camera with a square picture."""
    inv = np.array(cam.matrix_world.inverted())
    local = points @ inv[:3, :3].T + inv[:3, 3]
    half = cam.data.ortho_scale / 2
    inside = (np.abs(local[:, :2]) <= half).all() and (-local[:, 2] > cam.data.clip_start).all() and \
        (-local[:, 2] < cam.data.clip_end).all()
    return (local[:, :2].max(0) - local[:, :2].min(0)) / (2 * half), inside


def check():
    scene = bpy.context.scene
    obs = bpy.data.objects
    cam = obs["Room Camera"]
    assert scene.camera == cam and cam.data.type == "ORTHO" and abs(cam.data.ortho_scale - ORTHO_SCALE) < 1e-6
    assert all(abs(math.degrees(a) - b) < 0.01 for a, b in zip(cam.rotation_euler, ISO)), cam.rotation_euler[:]
    # (tests/modelling_check.py's page pictures switch the engine to Workbench and the size to 900 x 700 after
    # every page, so with LAYFIGURE_TEST_PAGES those two are the test's, not ours)
    pictures = bool(os.environ.get("LAYFIGURE_TEST_OUT") and os.environ.get("LAYFIGURE_TEST_PAGES"))
    if not pictures:
        assert (scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage) == \
            (RESOLUTION, RESOLUTION, 100)
        assert scene.render.engine == "CYCLES"
    assert "Camera" not in obs and "Light" not in obs, "the startup camera and light were to be deleted"
    sun, window = obs["Room Sun"], obs["Room Window Light"]
    bpy.context.view_layer.update()
    off = [o.name for o in (sun, window) if not o.visible_get() or not _in_renders(o)]
    assert not off, f"hidden or left out of the render (its own camera icon or a collection's): {off}"
    assert sun.type == "LIGHT" and sun.data.type == "SUN" and abs(sun.data.energy - SUN_STRENGTH) < 1e-6
    sun_dir = sun.matrix_world.to_3x3() @ Vector((0, 0, -1))
    assert sun_dir.z < -0.5 and sun_dir.x < 0 and sun_dir.y > 0, sun_dir           # from the front right, above
    assert window.data.type == "AREA" and window.data.shape == "RECTANGLE" and window.data.energy == WINDOW_POWER
    facing = window.matrix_world.to_3x3() @ Vector((0, 0, -1))
    assert facing.y < -0.99, facing                                                   # into the room
    at, w, h = _window_spot()
    assert (window.location - at).length < 1e-4
    assert abs(window.data.size - w) < 1e-4 and abs(window.data.size_y - h) < 1e-4
    glass = obs.get("Room Window Glass")
    if glass is not None:
        frame = obs.get("Room Window Frame")
        inner = kit.bounds([frame])[0].y if frame else glass.location.y
        assert window.location.y < inner and glass.location.y - window.location.y < 0.2   # just inside the window
    # the world: the sky photo bundled with Blender lights the room, the camera sees the plain colour
    world = scene.world
    assert world is not None and world == kit.ours(bpy.data.worlds, WORLD), world
    nt = world.node_tree
    env = next(n for n in nt.nodes if n.type == "TEX_ENVIRONMENT")
    assert env.image and os.path.samefile(bpy.path.abspath(env.image.filepath), SKY), env.image.filepath
    mix = next(n for n in nt.nodes if n.type == "MIX_SHADER")
    out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    assert out.inputs["Surface"].links[0].from_node == mix
    assert mix.inputs["Fac"].links[0].from_socket.name == "Is Camera Ray"
    assert mix.inputs[1].links[0].from_node.inputs["Color"].links[0].from_node == env
    plain = mix.inputs[2].links[0].from_node
    assert plain.type == "BACKGROUND" and not plain.inputs["Color"].links
    assert tuple(round(c, 3) for c in plain.inputs["Color"].default_value[:3]) == BACKGROUND
    # Cycles, denoised
    assert scene.cycles.samples == SAMPLES and scene.cycles.use_denoising and scene.cycles.use_adaptive_sampling
    assert scene.view_settings.view_transform == "AgX" and scene.view_settings.look == LOOK
    # every room part in the picture; and together they fill most of it
    parts = room_parts()
    if parts:
        points = np.concatenate([_world_points(o) for o in parts])
        used, inside = in_view(cam, points)
        outside = [o.name for o in parts if not in_view(cam, _world_points(o))[1]]
        assert inside and not outside, f"outside the camera's view: {outside}"
        if "Room" in obs:
            assert used.max() > 0.85, used                                             # framed, not lost in space
    assert not bpy.app.is_job_running("RENDER")                                         # Do It for Me never renders


PAGES = [
    dict(title="What you will make",
         goal="The last part: the finished study room as a picture. An isometric camera (seen from a corner, with no "
              "perspective), sunlight, window light and a sky light the room, and Cycles renders it.",
         steps=["Open your study room file if you made parts 1 to 5. Press Ctrl + O (File > Open), or Ctrl + Shift + "
                "O (File > Open Recent).",
                "Or start a new file (Ctrl + N > General): the next page builds the tutorials' own version of each "
                "piece for you.",
                "In the Outliner (top right) the room's pieces are in the Study Room collection. Boolean cutters (the "
                "shapes that cut holes) are in Utilities, and reference images in References: both stay out of the "
                "render.",
                "Look around as in part 1: middle mouse drag orbits, Shift + middle mouse drag pans, the mouse wheel "
                "zooms and Home shows everything."],
         keys=[("Ctrl + O", "open a file"), ("Ctrl + Shift + O", "open a recent file"), ("Ctrl + N", "new file"),
               ("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom"), ("Home", "show everything"), ("Ctrl + Z", "undo"), ("F12", "render")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. It builds any "
              "missing room piece; an object of yours with the same name is kept (renamed and hidden). Ctrl + Z "
              "undoes a Do It for Me, and it never renders: that is always your F12."),
    dict(title="The whole room",
         goal="Gather every piece of the study room in one file: the walls and window, the furniture, the photo frame "
              "and vase, and the storage box.",
         steps=["If you made the pieces in separate files, bring them in: File > Append, then pick the .blend file "
                "and open its Object folder.",
                "Select the pieces (click, and Shift + click to add more) and click Append.",
                "Or click Do It for Me: it builds every piece that is missing, from parts 1 to 5, and leaves the ones "
                "you made alone.",
                "Hover over the 3D view and press Home to see it all. Check the Outliner: everything is in Study "
                "Room."],
         keys=[("Click", "select"), ("Shift + click", "add to the selection"), ("Home", "show everything")],
         note="Append copies the objects into this file. File > Link would refer to the other file instead, so "
              "changes made there show up here.",
         do=page(2), slow=True),
    dict(title="An isometric camera",
         goal="An isometric view looks down at the room from a corner, with no perspective: parallel lines stay "
              "parallel, like a technical drawing. That is an orthographic (flat) camera, turned 45 degrees and "
              "tilted 54.7 degrees.",
         steps=["Delete Blender's starting camera if your file still has it ('Camera' in the Outliner): click it, "
                "press X and pick Delete.",
                "Press Shift + A > Camera. Name it Room Camera (F2).",
                "In the sidebar's Item tab (N): Location X 6, Y -6, Z 7.3; Rotation X 54.736, Y 0, Z 45.",
                "Properties editor > Object Data tab (the green camera): Type Orthographic.",
                "Press Numpad 0 to look through it. In the Scene tab (the cone and spheres), check that Camera says "
                "Room Camera: that is the camera F12 renders from."],
         keys=[("Click", "select"), ("X", "delete"), ("Shift + A", "add menu"), ("F2", "rename"), ("N", "sidebar"),
               ("Numpad 0", "look through the camera"), ("F12", "render")],
         note="54.736 degrees is the angle at which the three axes look equally long. Many 'isometric' game views use "
              "60 instead: try it, and the floor gets a little deeper.",
         do=page(3)),
    dict(title="Frame the shot",
         goal="A square picture suits an isometric room. Orthographic Scale is how many metres of the scene fit "
              "across the picture: set it so the room fills the frame with a little space round it.",
         steps=["Properties editor > Output tab (the printer): Resolution X 1080, Y 1080, 100%.",
                "Object Data tab (the green camera): Orthographic Scale 5.2. The whole room, walls and all, fits in "
                "the frame.",
                "To nudge the framing by eye: in camera view (Numpad 0), open the sidebar (N), View tab > View Lock, "
                "and tick Camera to View. Now Shift + middle mouse drag slides the camera itself.",
                "Do not orbit (middle mouse drag) while it is ticked: that turns the camera off its isometric angles. "
                "If it happens, type them in again.",
                "Untick Camera to View when you are happy. To make the room bigger or smaller in the frame, drag the "
                "Orthographic Scale field left or right."],
         keys=[("Numpad 0", "camera view"), ("N", "sidebar"),
               ("Shift + middle mouse drag", "(locked) slide the camera"), ("Middle mouse drag", "orbit the view"),
               ("Drag", "(on a field) change the value")],
         note="The darker area outside the camera frame is not rendered. If parts of the room are cut off at the "
              "frame's edge, raise Orthographic Scale; if there is too much empty space, lower it.",
         do=page(4)),
    dict(title="Sunlight",
         goal="A Sun lamp is light from very far away: every ray parallel, the same strength everywhere, so only its "
              "angle matters. Here it comes from the front right and casts the furniture's shadows towards the walls.",
         steps=["Delete Blender's starting light if it is still there ('Light' in the Outliner): click it, press X "
                "and pick Delete.",
                "Press Shift + A > Light > Sun. Name it Room Sun (F2).",
                "Item tab: Rotation X 40, Y 0, Z 60. The yellow line in the 3D view shows the way it shines.",
                f"Object Data tab (the green bulb): Strength {SUN_STRENGTH:g}, Angle {SUN_ANGLE:g} degrees (softer "
                "shadow edges), and a warm white Color.",
                "Press Z > Rendered to see the light (Z > Solid to go back)."],
         keys=[("Click", "select"), ("X", "delete"), ("Shift + A", "add menu"), ("F2", "rename"),
               ("Z", "shading menu")],
         note="A Sun's Strength is light per square metre: 1 to 5 is daylight, and this one is low because the sky "
              "adds its own light later. Point, Spot and Area lights use Watts instead, and get dimmer with distance.",
         do=page(5)),
    dict(title="Light at the window",
         goal="A rectangle of light the size of the window, just inside it, adds soft daylight from the back of the "
              "room.",
         steps=["Press Shift + A > Light > Area. Name it Room Window Light (F2).",
                f"Item tab: Location X {WIN_X:g}, Y {WINDOW_LIGHT_Y:g}, Z {WIN_Z:g}; Rotation X -90. An area light "
                "shines out of its front, along the yellow line: now into the room.",
                f"Object Data tab: Shape Rectangle, Size X {WIN_W:g} m and Y {WIN_H:g} m (the window's size), Power "
                f"{WINDOW_POWER:g} W, a cool white Color.",
                "Object tab (orange square) > Visibility > Ray Visibility: untick Camera, so the light itself never "
                "shows as a white panel in the picture.",
                "Press Z > Rendered to see it."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Z", "shading menu")],
         note="The light sits inside the room, not behind the glass. In Cycles, glass blocks most of a lamp's light, "
              "because following light through glass is very slow to render.",
         do=page(6)),
    dict(title="The world: a plain colour",
         goal="The World is everything behind the scene: the background the camera sees, and soft light from all "
              "round. Start with a plain colour.",
         steps=["Properties editor > World tab (the red globe, below the Scene tab). If it is empty, click New.",
                f"Under Surface, click the Color swatch and type Hex {BACKGROUND_HEX}: a light blue-grey. Set Strength "
                f"{BACKGROUND_STRENGTH:g}.",
                "Press Z > Rendered: the background is that colour, and the shadows are tinted with it."],
         keys=[("Z", "shading menu")],
         note="A plain world lights everything equally from every side, so it looks flat. The next page lights the "
              "room with a sky photo instead, and keeps this colour as the background.",
         do=page(7)),
    dict(title="The world: light from a sky photo",
         goal="An HDRI is a photo of a whole sky, all round, with its real brightness: it lights the room naturally. "
              "With one more node, the camera still sees your plain colour behind the room.",
         steps=[f"Click Copy Path below (Blender's own courtyard sky: {SKY}). Click the Shading tab at the top, and in "
                "the node editor (bottom half) switch Object to World with the menu at its top left.",
                "Hover over the node editor and press Shift + A > Texture > Environment Texture; click to place it. "
                "Click its Open button.",
                "In the file browser, click the path field at the top. Press Ctrl + A, Ctrl + V and Enter, then click "
                "Open Image.",
                f"Press Shift + A > Shader > Background and set its Strength to {SKY_STRENGTH:g}. Drag from the "
                "Environment Texture's yellow Color dot to the new Background's Color dot.",
                "Press Shift + A > Shader > Mix Shader. Drag the new Background to its upper Shader dot, your plain "
                "one to the lower dot, and the Mix Shader's output to World Output's Surface.",
                "Press Shift + A > Input > Light Path, and drag its Is Camera Ray dot to the Mix Shader's Fac. Click "
                "the Layout tab to go back."],
         keys=[("Click", "press a button"), ("Shift + A", "(node editor) add a node"),
               ("Ctrl + A", "(in a text field) select all"), ("Ctrl + V", "paste"), ("Enter", "confirm"),
               ("Drag", "connect two dots")],
         copy=("Copy Path", SKY),
         note="Is Camera Ray is 1 for what the camera sees directly and 0 for everything else. So the Mix Shader "
              "shows the plain colour behind the room and uses the sky for all the light.",
         do=page(8)),
    dict(title="Render settings",
         goal="Cycles follows rays of light as they bounce round the room: soft shadows in the corners, colour "
              "bleeding from the rug onto the floor. A denoiser cleans up the grain, so fewer samples are enough.",
         steps=["Properties editor > Render tab (the camera back): Render Engine Cycles.",
                "Device: GPU Compute if your graphics card is set up (Edit > Preferences > System), otherwise CPU.",
                f"Sampling > Render: Max Samples {SAMPLES}, Noise Threshold 0.01, and Denoise ticked.",
                "Sampling > Viewport: Max Samples 64, so the Rendered view stays quick.",
                "Color Management (near the bottom of the Render tab): View Transform AgX, Look "
                f"{LOOK.split(' - ')[-1]}: a little more contrast and colour.",
                "Output tab (the printer) > Output: Media Type Image, File Format PNG. Press Z > Rendered to see the "
                "room in Cycles."],
         keys=[("Z", "shading menu")],
         note="EEVEE, the other engine, is much quicker: a few seconds instead of a minute. Bounced light, soft "
              "corner shadows, glass and reflections are rougher in it, so it is best for checking a scene.",
         do=page(9)),
    dict(title="Render and save",
         goal="Render the picture and save it. That finishes the study room.",
         steps=["Save your scene first: press Ctrl + S (File > Save).",
                "Press F12 (render). A render window opens; the picture sharpens as the samples add up, then the "
                "denoiser smooths it. Esc stops a render.",
                "In the render window, press Shift + Alt + S (Image > Save As). Pick a folder and a name, and click "
                "Save As Image.",
                "Close the render window, or press F11 later to see the last render again."],
         keys=[("Numpad 0", "camera view"), ("Shift + A", "add menu"), ("N", "sidebar"), ("Z", "shading menu"),
               ("Ctrl + S", "save"), ("F12", "render"), ("Esc", "stop a render"),
               ("Shift + Alt + S", "(render window) save the image"), ("F11", "show the last render")],
         note="To try next: a sunset. Change the world's sky to sunset.exr (same folder), turn the Sun low (Rotation "
              "X 75) and give it an orange colour."),
]
