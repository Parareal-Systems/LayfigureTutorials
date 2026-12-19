"""Light a character: a portrait lit like a photo studio, one light at a time.

Teaches: a portrait camera (85 mm, a 4:5 picture); starting in the dark (a black world, other lights off); a
seamless backdrop (a plane, an extruded wall, a bevelled corner); area lights pointed with a Track To constraint
(DAZ's Point At) at the head bone; the key light, hard and soft (a light's size, not its power, makes shadows soft);
a fill light and the key-to-fill ratio; a rim light from behind; colour temperature (warm key, cool rim); a spot
light on the backdrop; Cycles render settings and F12.
"""
import math

import bmesh
import bpy
from mathutils import Vector

from ..modelling import kit
from . import figure as fig
from .studio_iray import GHOST

KEY = "studio_light"
TITLE = "Light a character"
KEYLIGHT, FILL, RIM, BACK = "Studio Key", "Studio Fill", "Studio Rim", "Studio Background Light"
BACKDROP = "Studio Backdrop"
OBJECTS = [KEYLIGHT, FILL, RIM, BACK, BACKDROP, fig.CAMERA]
WORLD = "Studio Dark"

# The pages (their numbers), and what each adds.
START, DARK, SWEEP, HARD, SOFT, FILLS, RIMS, COLOUR, BACKS, RENDER = range(1, 11)

# Where the lights are: (round from the camera's side in degrees, + to the camera's left; up, degrees; metres away)
KEY_AT, FILL_AT, RIM_AT = (45, 35, 1.6), (-50, 5, 2.2), (-150, 35, 1.5)
KEY_POWER, FILL_POWER, RIM_POWER, BACK_POWER = 60.0, 15.0, 100.0, 250.0
HARD_SIZE, SOFT_SIZE, FILL_SIZE, RIM_SIZE = 0.25, 1.2, 2.0, (0.25, 1.0)
KEY_K, FILL_K, RIM_K, BACK_K = 4800, 6500, 9000, 4000      # colour temperatures, kelvin
BACK_ANGLE, BACK_BLEND = 40, 1.0
BACK_FROM, BACK_TO = (0.35, 0.6, 0.25), (0.0, 3.0, 1.7)       # (in her frame: behind her, low, aimed at the wall)
# The backdrop, in her frame: a floor 8 m square to 3 m behind her, a wall 4 m high, the corner bent round 1 m.
SWEEP_W, SWEEP_BACK, SWEEP_H, SWEEP_R, SWEEP_SEG = 8.0, 3.0, 4.0, 1.0, 8
SWEEP_FRONT = SWEEP_BACK - SWEEP_W
GREY = (0.12, 0.12, 0.12)       # a dark grey: the background light makes it lighter behind her head
SAMPLES, NOISE = 128, 0.02
KAT_FACE = Vector((0.0, -0.052, 1.604))   # (where Kat's face is when she stands at the centre: the by-hand numbers)


def _at(spot, face=KAT_FACE):
    az, el, d = (math.radians(spot[0]), math.radians(spot[1]), spot[2])
    return face + d * Vector((-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))


def _xyz(v):
    return f"X {v.x:.2f}, Y {v.y:.2f}, Z {v.z:.2f}"


# -- the pieces -------------------------------------------------------------------------------------------------
def _other_light(o):
    """Is `o` a light that is not one of this tutorial's: yours, another tutorial's (the study room's Room Sun) or the
    Iray tutorial's ghost light, a glowing plane? (One of yours with one of this tutorial's names, made by hand on its
    page, is the one its later pages use.)"""
    return (o.type == "LIGHT" and o.name not in OBJECTS) or o.name == GHOST


def _hide_others():
    """Every other light in the view layer is hidden and left out of the render (Outliner: the eye and the camera
    icon). A page does it last, once its pieces are in place: a collection switched on for them (the Studio
    collection, ticked again or its camera icon switched on again) can hold another light, the ghost light too."""
    vl = bpy.context.view_layer
    vl.update()                                 # (right after objects are removed it can list a stale entry)
    others = [o for o in vl.objects if o is not None and _other_light(o) and (o.visible_get() or not o.hide_render)]
    for o in others:
        kit.hide(o)
        o.hide_render = True
    if others:
        kit.say("Other lights are switched off (Outliner: click their eye and camera icons to switch them on again): "
                + ", ".join(o.name for o in others) + ".")


def _world():
    w = fig.own_world(WORLD)
    nt = w.node_tree
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.location, out.location = (0, 0), (220, 0)
    bg.inputs["Color"].default_value = (0, 0, 0, 1)
    bg.inputs["Strength"].default_value = 0.0
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    w.color = (0, 0, 0)
    return w


def _sweep_mesh():
    """The backdrop: a floor, a quarter circle and a wall, as a plane with its back edge extruded up and the corner
    bevelled (in her frame: y away from the camera)."""
    bm = bmesh.new()
    prof = [(SWEEP_FRONT, 0.0)]
    for i in range(SWEEP_SEG + 1):
        t = math.radians(90 * i / SWEEP_SEG)
        prof.append((SWEEP_BACK - SWEEP_R + SWEEP_R * math.sin(t), SWEEP_R - SWEEP_R * math.cos(t)))
    prof.append((SWEEP_BACK, SWEEP_H))
    half = SWEEP_W / 2
    rows = [[bm.verts.new((x, y, z)) for y, z in prof] for x in (-half, half)]
    for i in range(len(prof) - 1):
        bm.faces.new((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:                          # (facing up and towards her)
        if f.normal.z < -0.1 or f.normal.y > 0.1:
            f.normal_flip()
    return bm


def _backdrop(a):
    def build():
        f = fig.frame(a)
        o = kit.mesh_object(BACKDROP, _sweep_mesh(), fig.collection(), smooth=30)
        o.matrix_world = f
        return kit.paint(o, kit.material("Studio Grey", colour=GREY, roughness=0.8))
    return kit.put(BACKDROP, build)


def _light(name, kind, a, at, power, size=None, temperature=None):
    def build():
        light = bpy.data.lights.new(name, kind)
        light.energy = power
        if kind == "AREA":
            if isinstance(size, tuple):
                light.shape, light.size, light.size_y = "RECTANGLE", size[0], size[1]
            else:
                light.shape, light.size = "SQUARE", size
        if temperature:
            light.use_temperature, light.temperature = True, temperature
        o = kit.new_object(name, light, fig.collection(), location=at)
        fig.point_at(o, a)
        return o
    return kit.put(name, build)


def _key(a, stage):
    return _light(KEYLIGHT, "AREA", a, fig.around(a, *KEY_AT), KEY_POWER, HARD_SIZE if stage < SOFT else SOFT_SIZE,
                  KEY_K if stage >= COLOUR else None)


def _fill(a, stage):
    return _light(FILL, "AREA", a, fig.around(a, *FILL_AT), FILL_POWER, FILL_SIZE, FILL_K if stage >= COLOUR else None)


def _rim(a, stage):
    return _light(RIM, "AREA", a, fig.around(a, *RIM_AT), RIM_POWER, RIM_SIZE, RIM_K if stage >= COLOUR else None)


def _back(a):
    def build():
        light = bpy.data.lights.new(BACK, "SPOT")
        light.energy, light.spot_size, light.spot_blend = BACK_POWER, math.radians(BACK_ANGLE), BACK_BLEND
        light.use_temperature, light.temperature = True, BACK_K
        at = fig.place(a, BACK_FROM)
        o = kit.new_object(BACK, light, fig.collection(), location=at,
                           rotation=fig.look_from(at, fig.place(a, BACK_TO)))
        return o
    return kit.put(BACK, build)



def _render_settings():
    scene = bpy.context.scene
    cy = scene.cycles
    cy.samples, cy.use_adaptive_sampling, cy.adaptive_threshold = SAMPLES, True, NOISE
    cy.use_denoising = True
    scene.view_settings.view_transform, scene.view_settings.look = "AgX", "None"
    scene.view_settings.exposure = 0.0
    scene.render.image_settings.media_type = "IMAGE"    # (Video, as the sample scene tutorial leaves it, has no PNG)
    scene.render.image_settings.file_format = "PNG"


SHOWN = {SWEEP: BACKDROP, HARD: KEYLIGHT, SOFT: KEYLIGHT, FILLS: FILL, RIMS: RIM, COLOUR: KEYLIGHT, BACKS: BACK}


def page(stage):
    def do():
        a = fig.figure()
        fig.camera(a)
        if stage >= DARK:
            fig.cycles()
            _world()
        if stage >= SWEEP:
            fig.piece(a, BACKDROP, lambda: _backdrop(a), again=stage == SWEEP)
        for first, name, build in ((HARD, KEYLIGHT, _key), (FILLS, FILL, _fill), (RIMS, RIM, _rim)):
            if stage >= first:
                again = stage in (first, COLOUR) or (name == KEYLIGHT and stage == SOFT)
                fig.piece(a, name, lambda b=build: b(a, stage), again)
        if stage >= BACKS:
            fig.piece(a, BACK, lambda: _back(a), again=stage == BACKS)
        if stage >= DARK:
            _hide_others()                      # (last: see there)
        if stage >= RENDER:
            _render_settings()
        fig.look_through()
        if stage >= DARK:
            fig.rendered_view()
        kit.show(bpy.data.objects[SHOWN[stage]] if stage in SHOWN else a, frame=False)
    return do


def final():
    page(RENDER)()
    return [bpy.data.objects[n] for n in OBJECTS]


def check():
    a = fig.find()
    assert a is not None and fig.is_figure(a)
    scene = bpy.context.scene
    cam = bpy.data.objects[fig.CAMERA]
    assert scene.camera is cam and cam.data.lens == fig.LENS
    assert (scene.render.resolution_x, scene.render.resolution_y) == (fig.WIDTH, fig.HEIGHT)
    assert kit.mine(scene.world) and scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value == 0
    bpy.context.view_layer.update()
    on = [o.name for o in bpy.context.view_layer.objects
          if o is not None and _other_light(o) and (o.visible_get() or not o.hide_render)]
    assert not on, f"other lights still light her: {on}"
    hidden = [n for n in (BACKDROP, KEYLIGHT, FILL, RIM, BACK)
              if not (bpy.data.objects[n].visible_get() and fig.in_renders(bpy.data.objects[n]))]
    assert not hidden, f"hidden or left out of the render (its own camera icon or a collection's): {hidden}"
    inv = fig.frame(a).inverted()
    face = fig.face(a)
    key, fill, rim, back = (bpy.data.objects[n] for n in (KEYLIGHT, FILL, RIM, BACK))
    for o in (key, fill, rim):
        c = o.constraints.get("Track To")
        assert c and c.target is a and c.subtarget == "head", o.name
        beam = o.matrix_world.to_3x3() @ Vector((0, 0, -1))         # (it shines at her head)
        head = a.matrix_world @ a.pose.bones["head"].tail
        assert beam.angle(head - o.matrix_world.translation) < math.radians(2), o.name
    k, f, r = (inv @ o.matrix_world.translation - face for o in (key, fill, rim))
    assert k.x < 0 < f.x and r.y > 0 and k.z > 0.5 and r.z > 0.3, "key on the camera's left, fill right, rim behind"
    assert key.data.energy / fill.data.energy >= 3 and key.data.size >= 1.0 and fill.data.size > key.data.size
    assert rim.data.shape == "RECTANGLE" and rim.data.size_y > rim.data.size
    assert key.data.use_temperature and key.data.temperature < 5500 < 8000 < rim.data.temperature
    lo, hi = kit.bounds([bpy.data.objects[BACKDROP]])
    wall = inv @ Vector(((lo.x + hi.x) / 2, hi.y, hi.z))
    assert hi.z - lo.z > 3.5 and wall.y > face.y + 1.5, "the backdrop's wall stands behind her"
    spot = back.matrix_world.to_3x3() @ Vector((0, 0, -1))
    assert (fig.frame(a).to_3x3().inverted() @ spot).y > 0.5, "the background light shines at the wall"
    assert scene.render.engine == "CYCLES" and scene.cycles.samples == SAMPLES and scene.cycles.use_denoising
    # her face is in the top half of the picture, the camera level with her eyes
    from bpy_extras.object_utils import world_to_camera_view
    p = world_to_camera_view(scene, cam, fig.place(a, face))
    assert 0.35 < p.x < 0.65 and 0.55 < p.y < 0.8 and p.z > 1.0, f"the face is at {tuple(p)} in the picture"


# -- the pages --------------------------------------------------------------------------------------------------------
CAM_AT = KAT_FACE + Vector((0, -fig.DISTANCE, -0.02))
CAM_TILT = math.degrees(math.atan2(0.11, fig.DISTANCE))       # (it looks 13 cm below her eyes: down a little)

PAGES = [
    dict(title="What you will make",
         goal="A portrait lit like a photo studio: a soft key light, a fill, a rim light from behind and a pool of "
              "light on a grey backdrop. You add one light at a time and see what each one does.",
         steps=["Use a character of yours: load one from the Layfigure tab's Content panel and click her. Or let Do It "
                "for Me load Kat (Genesis 9 with Kat's shape and skin, dressed), from Genesis 9 Starter Essentials.",
                "Add a camera for a portrait: press Shift + A (add menu) > Camera, then F2 (rename) and type "
                "Studio Camera.",
                f"Press N (the sidebar), Item tab: Location {_xyz(CAM_AT)}; Rotation X {90 - CAM_TILT:.1f}, Y 0, Z 0. "
                f"That is {fig.DISTANCE:g} m in front of Kat's face when she stands at the centre.",
                f"Properties editor (bottom right) > Object Data tab (the green camera): Focal Length {fig.LENS} mm. "
                f"Output tab (the printer): Resolution X {fig.WIDTH}, Y {fig.HEIGHT}.",
                "Press Numpad 0 to look through the camera, then Home to fit its frame to the view. Her head and "
                "shoulders fill the picture."],
         keys=[("Click", "select"), ("Shift + A", "add menu"), ("F2", "rename"), ("N", "sidebar"),
               ("Numpad 0", "look through the camera"), ("Home", "(camera view) fit the frame to the view"),
               ("Ctrl + Alt + Numpad 0", "move the camera to the view"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. It lights the "
              "character you selected, or loads Kat if there is none. An object of yours with the same name is kept "
              "(renamed and hidden). Ctrl + Z undoes a Do It for Me.",
         do=page(START), slow=True),
    dict(title="Start in the dark",
         goal="Switch every other light off, so you see exactly what each new light does. A black world gives no "
              "light at all.",
         steps=["Properties editor > World tab (the red globe). If it is empty, click New.",
                "Under Surface: set Color to black and Strength to 0.",
                "In the Outliner (top right), find every other light: yours, and those other tutorials made. The "
                "study room has Room Sun and Room Window Light; the Iray tutorial has Studio Ghost Light, a glowing "
                "plane.",
                "Click each one's eye (hides it in the view) and its camera icon (leaves it out of the render). If "
                "the camera icon is not shown, click the funnel at the Outliner's top right and tick it.",
                "Properties editor > Render tab (the camera back): Render Engine Cycles.",
                "Hover over the 3D view, press Z and pick Rendered. The picture is black: nothing lights her yet."],
         keys=[("Z", "shading menu"), ("Click", "(eye, camera icon) hide, leave out of renders")],
         note="Cycles follows light as it bounces, like a photo. While you work, Rendered view shows a quick, rough "
              "version that sharpens when you stop moving.",
         do=page(DARK)),
    dict(title="A backdrop",
         goal="A photo studio's paper backdrop: a floor that bends up into a wall with no corner, so the background "
              "is one smooth grey.",
         steps=[f"Press Shift + A > Mesh > Plane. In the Add Plane panel (bottom left) set Size {SWEEP_W:g} m. Press "
                f"G, Y, type {SWEEP_BACK - SWEEP_W / 2:g}, Enter: its back edge is now {SWEEP_BACK:g} m behind her.",
                "Press Tab (Edit Mode on and off), then 2 (edge select). Click the back edge, the one behind her.",
                f"Press E (extrude), Z, type {SWEEP_H:g}, Enter: a wall {SWEEP_H:g} m high.",
                "Click the corner edge where the floor meets the wall. Press Ctrl + B (bevel), move the mouse and "
                f"roll the mouse wheel; then in the Bevel panel set Width {SWEEP_R:g} m and Segments {SWEEP_SEG}.",
                "Press Tab. Object > Shade Auto Smooth. F2: Studio Backdrop. Material tab (the red sphere) > New, "
                "and click Base Color: Hex 606060, a dark grey."],
         keys=[("Shift + A", "add menu"), ("G", "move"), ("Y", "(while moving) only front to back"),
               ("Tab", "Edit Mode on and off"), ("2", "edge select"), ("E", "extrude"),
               ("Z", "(while extruding) only up"), ("Ctrl + B", "bevel"), ("Mouse wheel", "(bevelling) segments"),
               ("F2", "rename")],
         note="In the black world the backdrop is black too, until a light reaches it. Its curve is what makes the "
              "floor and wall melt together in the picture.",
         do=page(SWEEP)),
    dict(title="The key light",
         goal="The key light is the main light: it shapes the face. It comes from in front of her, to one side and "
              "a little above, like a window. Start with a small one.",
         steps=["Press Shift + A > Light > Area. F2: Studio Key.",
                f"Sidebar (N) > Item tab: Location {_xyz(_at(KEY_AT))}: to the camera's left, in front of her and "
                "above her eyes.",
                "Properties editor > Object Constraint tab (just above the green bulb) > Add Object Constraint > "
                "Track To (in the Tracking column). Target: her rig (Genesis 9 Rig for Kat), Bone: head, Head/Tail "
                "1. The light now always points at her head.",
                f"Object Data tab (the green bulb): Power {KEY_POWER:g} W, Shape Square, Size {HARD_SIZE:g} m.",
                "Look at Rendered view: one side of the face lit, the other in shadow, with crisp shadow edges under "
                "the nose and chin."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("N", "sidebar"), ("Z", "shading menu"),
               ("Shift + T", "point a light at what is under the mouse")],
         note="Track To is DAZ's Point At. Without it, select a light, press Shift + T and move the mouse over her "
              "face: the light turns to point at what is under the mouse. Click to keep it.",
         do=page(HARD)),
    dict(title="Soft or hard",
         goal="A light's size, not its power, makes shadows soft: a big light wraps round the face. Make the key "
              "light bigger.",
         steps=["Click Studio Key (in the Outliner or the 3D view).",
                f"Object Data tab (the green bulb): drag Size from {HARD_SIZE:g} m up to {SOFT_SIZE:g} m and watch "
                "the shadow under the nose: its edge goes soft.",
                "Leave Power as it is. The face hardly gets brighter, because the same light is spread over a "
                "bigger panel.",
                "Bringing a light closer makes it softer too, because it looks bigger from her face."],
         keys=[("Click", "select"), ("Drag", "(on a field) change the value")],
         note="DAZ's area lights work the same way (their Width and Height). A softbox in a real studio is a big "
              "light for exactly this reason.",
         do=page(SOFT)),
    dict(title="The fill light",
         goal="The fill light lifts the shadow side of the face so it is not black. It is big and much weaker "
              "than the key: the difference between the two is what makes the face look round.",
         steps=["Press Shift + A > Light > Area. F2: Studio Fill.",
                f"Sidebar > Item tab: Location {_xyz(_at(FILL_AT))}: on the camera's right, at face height.",
                "Object Constraint tab > Add Object Constraint > Track To: Target her rig, Bone head, Head/Tail 1.",
                f"Object Data tab: Power {FILL_POWER:g} W, Size {FILL_SIZE:g} m.",
                f"That is about a quarter of the key ({KEY_POWER:g} W): a 4 to 1 ratio, the usual for a portrait."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("N", "sidebar"), ("H", "hide the selected"),
               ("Alt + H", "show everything hidden")],
         note="A fill as strong as the key makes the face flat. To see one light alone, hide the others with H "
              "(hide) and Alt + H (show them all again).",
         do=page(FILLS)),
    dict(title="The rim light",
         goal="A rim light from behind draws a bright edge along her hair and shoulder, which lifts her off the "
              "background.",
         steps=["Press Shift + A > Light > Area. F2: Studio Rim.",
                f"Sidebar > Item tab: Location {_xyz(_at(RIM_AT))}: behind her, on the camera's right, above her head.",
                "Object Constraint tab > Track To: Target her rig, Bone head, Head/Tail 1.",
                f"Object Data tab: Power {RIM_POWER:g} W, Shape Rectangle, Size X {RIM_SIZE[0]:g} m, Y "
                f"{RIM_SIZE[1]:g} m: a tall strip.",
                "Orbit round her (middle mouse drag) to see where it is, then press Numpad 0 to look through the "
                "camera again."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Middle mouse drag", "orbit the view"),
               ("Numpad 0", "camera view")],
         note="If the rim light shines into the camera's lens it washes the picture out: move it further behind "
              "her, or lower its Power.",
         do=page(RIMS)),
    dict(title="Warm and cool",
         goal="Real lights have colours, measured as a temperature in kelvin: low is warm (candle, sunset), high is "
              "cool (shade, sky). A warm key and a cool rim look natural together.",
         steps=["Click Studio Key. Object Data tab: tick Temperature and set it to "
                f"{KEY_K} K: a warm white.",
                f"Click Studio Fill: Temperature ticked, {FILL_K} K (daylight white).",
                f"Click Studio Rim: Temperature ticked, {RIM_K} K: a cool blue edge.",
                "The Color field (now called Tint) stays white: it tints on top of the temperature."],
         keys=[("Click", "select")],
         note="Keep the key and fill close in colour, or the face looks patchy. Strong colours work best on the rim "
              "and the background.",
         do=page(COLOUR)),
    dict(title="Light the background",
         goal="A spot light on the backdrop makes a soft pool of light behind her head, so her face stands out "
              "against it.",
         steps=["Press Shift + A > Light > Spot. F2: Studio Background Light.",
                "Put it behind her, low, near her feet, and turn it to the wall behind her head: R (rotate), or "
                "Shift + T and point at the wall.",
                f"Object Data tab: Power {BACK_POWER:g} W, Temperature {BACK_K} K, Beam Shape: Angle {BACK_ANGLE}°, "
                f"Blend {BACK_BLEND:g} (the softest edge).",
                "In camera view (Numpad 0) the pool sits round her head. Move it with G until it does."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("R", "rotate"), ("Shift + T", "point a light"),
               ("G", "move"), ("Numpad 0", "camera view")],
         note="Lights are not seen by the camera, only what they light: you can put one right behind her.",
         do=page(BACKS)),
    dict(title="Render it",
         goal="Render the portrait at full quality and save it.",
         steps=[f"Render tab: Sampling > Render: Max Samples {SAMPLES}, Noise Threshold {NOISE}, Denoise ticked.",
                "Color Management (lower in the Render tab): View Transform AgX, Look None.",
                "Press F12 (render). The picture sharpens, then the denoiser cleans it. Esc stops a render.",
                "In the render window: Shift + Alt + S (Image > Save As), pick a folder and click Save As Image.",
                "Try a light at a time: change its Power, or its Exposure (each +1 doubles it), and press F12 again."],
         keys=[("Shift + A", "add menu"), ("Shift + T", "point a light"), ("H", "hide"), ("Alt + H", "show all"),
               ("Z", "shading menu: Rendered"), ("Numpad 0", "camera view"), ("F12", "render"),
               ("F11", "show the last render"), ("Shift + Alt + S", "(render window) save as"),
               ("Esc", "stop a render")],
         note="The same four lights work for any character: Do It for Me puts them round whoever is selected. Next, "
              "the Iray tutorial lights her with a sky photo and sets up a photoreal render.",
         do=page(RENDER)),
]
