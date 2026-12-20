"""Shots and moods: dim but not too dark, and six other ways to light the same character.

Teaches: why turning the exposure down makes a picture muddy, not moody; low key lighting (a bright small part, a dark
rest: the key from the side, little fill, a rim, a dark background with one pool of light); reading brightness with
False Color; a lamp in the picture that explains the light; moonlight (cool and hard, and lit, not black); a backlit
silhouette; high key (bright and soft); golden hour; framing (close-up, medium, full length: distance first, then the
lens); rendering and grading the dim one.

Every mood is one row of SHOTS: the same lights (Shot Key, Fill, Rim, Background and Lamp) with other numbers. Each page
builds them all again round her and switches off the ones its mood does not use.
"""
import math

import bmesh
import bpy
from mathutils import Vector

from ..modelling import kit
from . import figure as fig, studio_light as sl

KEY = "studio_shots"
TITLE = "Shots and moods: dim but not too dark"
CAMERA = "Shot Camera"
KEYLIGHT, FILL, RIM, BACK, LAMP = "Shot Key", "Shot Fill", "Shot Rim", "Shot Background Light", "Shot Lamp"
LIGHTS = (KEYLIGHT, FILL, RIM, BACK, LAMP)
OBJECTS = [*LIGHTS, CAMERA]
WORLD = "Shot World"

START, MUDDY, LOW, MEASURE, PRACTICAL, NIGHT, BACKLIT, HIGH, GOLDEN, FRAMING, RENDER = range(1, 12)

# Each light: (round from the camera's side in degrees, + to the camera's left; up, degrees; metres from her face), W,
# size in m, K. The background light: W, K, its Angle. The lamp: its glow. The world: colour, strength.
LOW_KEY = {
    KEYLIGHT: ((-65, 25, 1.4), 60, 0.7, 4300), FILL: ((45, 0, 2.2), 2.0, 2.0, 6500), RIM: ((145, 35, 1.5), 35, 0.4, 7500),
    BACK: (25, 4500, 55), "world": ((0.5, 0.6, 1.0), 0.01)}
SHOTS = {
    "portrait": {KEYLIGHT: ((40, 30, 1.6), 60, 1.2, 5500), FILL: ((-50, 5, 2.2), 20, 2.0, 5500),
                 RIM: ((-150, 35, 1.5), 60, 0.5, 5500), BACK: (250, 5500, 75), "world": ((1, 1, 1), 0.05)},
    "low": LOW_KEY,
    "lamp": {**LOW_KEY, KEYLIGHT: ((-70, 8, 1.3), 50, 0.5, 2900), LAMP: 2.0, BACK: (15, 3200, 55)},
    "night": {KEYLIGHT: ((-105, 45, 1.6), 130, 0.25, 12000), FILL: ((40, 10, 2.2), 4, 2.0, 10000),
              RIM: ((150, 40, 1.5), 40, 0.3, 12000), BACK: (25, 12000, 75), "world": ((0.15, 0.3, 1.0), 0.03)},
    "backlit": {FILL: ((-30, 5, 2.2), 1.5, 2.0, 6500), RIM: ((160, 30, 1.5), 45, 0.5, 5500), BACK: (4500, 5500, 120),
                "world": ((1, 1, 1), 0.01)},
    "high": {KEYLIGHT: ((25, 35, 1.8), 70, 2.0, 5800), FILL: ((-35, 5, 2.0), 45, 2.5, 5800), BACK: (5000, 5800, 120),
             "world": ((1, 1, 1), 0.5)},
    "golden": {KEYLIGHT: ((140, 14, 1.8), 300, 0.2, 2600), FILL: ((-25, 15, 2.0), 22, 2.5, 7500),
               RIM: ((-160, 15, 1.6), 60, 0.4, 2800), BACK: (700, 2600, 100), "world": ((1.0, 0.75, 0.5), 0.12)},
}
DARKENED = -3.5                                  # page 2: an ordinary portrait with its Exposure turned down
PAGE = {START: "portrait", MUDDY: "portrait", LOW: "low", MEASURE: "low", PRACTICAL: "lamp", NIGHT: "night",
        BACKLIT: "backlit", HIGH: "high", GOLDEN: "golden", FRAMING: "low", RENDER: "lamp"}
# Framing: (lens in mm, metres from her face, the camera's height and where it looks, both from her face)
FRAMES = {"close": (85, 1.1, 0.0, -0.02), "portrait": (85, 1.7, -0.02, -0.13), "medium": (50, 1.45, -0.08, -0.26),
          "full": (50, 3.6, -0.6, -0.78)}
BACK_FROM, BACK_TO = (0.0, 0.6, 0.3), (0.0, 3.0, 1.75)
LAMP_AT, LAMP_R, LAMP_COLOUR = (0.21, 0.12, 0.02), 0.055, (1.0, 0.42, 0.12)      # (from her face, in her frame)
SAMPLES, NOISE = 256, 0.01
LOOK = "AgX - Medium High Contrast"


# -- the pieces ------------------------------------------------------------------------------------------------------
def _world(colour, strength):
    w = fig.own_world(WORLD)
    nt = w.node_tree
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.location, out.location = (0, 0), (220, 0)
    bg.inputs["Color"].default_value = (*colour, 1)
    bg.inputs["Strength"].default_value = strength
    nt.links.new(bg.outputs[0], out.inputs["Surface"])


def _area(a, name, spot, power, size, kelvin):
    return sl._light(name, "AREA", a, fig.around(a, *spot), power, float(size), kelvin)


def _back(a, power, kelvin, angle):
    def build():
        light = bpy.data.lights.new(BACK, "SPOT")
        light.energy, light.spot_size, light.spot_blend = power, math.radians(angle), 1.0
        light.use_temperature, light.temperature = True, kelvin
        at = fig.place(a, BACK_FROM)
        return kit.new_object(BACK, light, fig.collection(), location=at,
                              rotation=fig.look_from(at, fig.place(a, BACK_TO)))
    return kit.put(BACK, build)


def _lamp(a, glow):
    """A small round paper lamp beside her: a ball that glows, so it lights her and is seen in the picture."""
    def build():
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=LAMP_R)
        o = kit.mesh_object(LAMP, bm, fig.collection(), location=fig.place(a, fig.face(a) + Vector(LAMP_AT)),
                            rotation=fig.frame(a).to_euler(), smooth=True)
        m = kit.material("Shot Lamp Glow", colour=(0.8, 0.6, 0.4), roughness=0.9)
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        b.inputs["Emission Color"].default_value = (*LAMP_COLOUR, 1)
        b.inputs["Emission Strength"].default_value = glow
        return kit.paint(o, m)
    return kit.put(LAMP, build)


def _light_her(a, shot):
    """Every light of this tutorial round her, set for the mood `shot`; those it has no numbers for are off."""
    s = SHOTS[shot]
    _world(*s["world"])
    for name in (KEYLIGHT, FILL, RIM):
        numbers = s.get(name) or SHOTS["portrait"][name]
        fig.piece(a, name, lambda n=name, x=numbers: _area(a, n, *x), again=True)
    fig.piece(a, BACK, lambda: _back(a, *(s.get(BACK) or SHOTS["portrait"][BACK])), again=True)
    fig.piece(a, LAMP, lambda: _lamp(a, s.get(LAMP) or SHOTS["lamp"][LAMP]), again=True)
    for name in LIGHTS:
        if name not in s:
            kit.hide(bpy.data.objects[name])
            bpy.data.objects[name].hide_render = True


def _view(transform="AgX", look="None", exposure=0.0):
    scene = bpy.context.scene
    v = scene.view_settings
    v.view_transform = transform
    v.look, v.exposure = look, exposure
    scene[fig.VIEW] = True                       # (the other studio tutorials put it back: figure.plain_view)


def _frame(a, frame):
    lens, distance, up, aim = FRAMES[frame]
    return fig.camera(a, name=CAMERA, lens=lens, distance=distance, up=up, aim=aim, again=True)


def frame_button(frame):
    """A button on the framing page: the Shot Camera framed that way, nothing else changed."""
    def press():
        a = fig.find()
        if a is None:
            raise RuntimeError("there is no character in the scene: press Do It for Me first")
        v = bpy.context.scene.view_settings
        was = (v.view_transform, v.look, v.exposure, bpy.context.scene.get(fig.VIEW))
        _frame(a, frame)
        if was[3]:                              # (how the picture is shown stays as the page left it)
            _view(*was[:3])
        fig.look_through()
        lens, distance, *_r = FRAMES[frame]
        kit.say(f"{lens} mm, {distance:g} m from her face.")
    return press


def page(stage):
    def do():
        a = fig.figure()
        _frame(a, "medium" if stage == FRAMING else "portrait")
        fig.cycles()
        fig.piece(a, sl.BACKDROP, lambda: sl._backdrop(a))
        _light_her(a, PAGE[stage])
        fig.hide_others(OBJECTS)                 # (last: see there)
        if stage == MUDDY:
            _view(exposure=DARKENED)
        elif stage == MEASURE:
            _view("False Color")
        else:
            _view(look=LOOK if stage == RENDER else "None")
        if stage == RENDER:
            sl._render_settings()                # (it sets its own samples and view: ours follow)
            cy = bpy.context.scene.cycles
            cy.samples, cy.adaptive_threshold = SAMPLES, NOISE
            _view(look=LOOK)
        fig.look_through()
        fig.rendered_view()
        kit.show(a, frame=False)
    return do


def final():
    page(RENDER)()
    return [bpy.data.objects[n] for n in OBJECTS]


def check():
    a = fig.find()
    scene, obj = bpy.context.scene, bpy.data.objects
    cam = obj[CAMERA]
    assert scene.camera is cam and fig.made_for(cam, a) and cam.data.lens == FRAMES["portrait"][0]
    v = scene.view_settings
    assert (v.view_transform, v.look) == ("AgX", LOOK) and v.exposure == 0, "dim by light, not by exposure"
    assert kit.mine(scene.world) and scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value <= 0.02
    off = [n for n in (*LIGHTS, sl.BACKDROP) if not (obj[n].visible_get() and fig.in_renders(obj[n]))]
    assert not off, f"hidden or left out of the render: {off}"
    bpy.context.view_layer.update()
    on = [o.name for o in bpy.context.view_layer.objects if o is not None and fig.other_light(o, OBJECTS)
          and (o.visible_get() or not o.hide_render)]
    assert not on, f"other lights still light her: {on}"
    key, fill = obj[KEYLIGHT].data, obj[FILL].data
    assert key.energy >= 10 * fill.energy, "low key: the fill is a tenth of the key or less"
    inv, face = fig.frame(a).inverted(), fig.face(a)
    k, r, lamp = (inv @ obj[n].matrix_world.translation - face for n in (KEYLIGHT, RIM, LAMP))
    assert k.x > 1 and abs(k.y) < 0.6 and lamp.x > 0, "the key comes from the side, the lamp's side"
    assert r.x < 0 and r.y > 0, "the rim from behind, on the other side"
    from bpy_extras.object_utils import world_to_camera_view
    p = world_to_camera_view(scene, cam, obj[LAMP].matrix_world.translation)
    assert 0.6 < p.x < 0.95 and 0.1 < p.y < 0.95, f"the lamp is in the picture, at {tuple(p)}"
    assert scene.render.engine == "CYCLES" and scene.cycles.samples == SAMPLES and scene.cycles.use_denoising


# -- the pages (their numbers come from SHOTS and FRAMES, worked out for Kat standing at the centre) -------------------
def _where(shot, name):
    """What to type for a light of a mood: its place, Power, Size and Temperature."""
    spot, power, size, kelvin = SHOTS[shot][name]
    return f"Location {sl._xyz(sl._at(spot))}; Power {power:g} W, Size {size:g} m, Temperature {kelvin} K"


def _wall(shot):
    power, kelvin, angle = SHOTS[shot][BACK]
    return f"Power {power:g} W, Temperature {kelvin} K, Angle {angle}°"


def _look(shot):
    colour, strength = SHOTS[shot]["world"]
    return f"Color R {colour[0]:g}, G {colour[1]:g}, B {colour[2]:g}, Strength {strength:g}"


def _lens(frame):
    lens, distance, up, aim = FRAMES[frame]
    at = sl.KAT_FACE + Vector((0, -distance, up))
    tilt = 90 + math.degrees(math.atan2(aim - up, distance))
    return f"Focal Length {lens} mm, Location {sl._xyz(at)}, Rotation X {tilt:.1f}"


LOW_RATIO = SHOTS["low"][KEYLIGHT][1] / SHOTS["low"][FILL][1]

PAGES = [
    dict(title="One character, seven moods",
         goal="The same character, backdrop and few lights, lit seven ways. The one most people ask for comes first: a "
              "dim picture that does not simply look too dark.",
         steps=["Click your character, or let Do It for Me load Kat. The lighting tutorial (Light a character) explains "
                "each light; here you only move them and change their numbers.",
                f"Shift + A > Camera, F2: Shot Camera. {_lens('portrait')} (sidebar, N, and the green camera tab). "
                "Numpad 0 looks through it.",
                "Use the lighting tutorial's backdrop, or Do It for Me makes it. Switch every other light off in the "
                "Outliner (eye and camera icon).",
                "Make three area lights, each with Track To on her head bone, and a spot light behind her aimed at the "
                "wall: Shot Key, Shot Fill, Shot Rim, Shot Background Light. Tick Temperature on each.",
                f"An ordinary portrait to start from. Key: {_where('portrait', KEYLIGHT)}.",
                f"Fill: {_where('portrait', FILL)}. Rim: {_where('portrait', RIM)}. Background: {_wall('portrait')}."],
         keys=[("Click", "select"), ("Shift + A", "add menu"), ("F2", "rename"), ("N", "sidebar"),
               ("Numpad 0", "camera view"), ("Z", "shading menu: Rendered"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me sets all the lights for that page's mood, so you can start anywhere and go "
              "back and forth to compare. The positions are for Kat at the centre; on yours, judge by eye.",
         slow=True, do=page(START)),
    dict(title="Why dim pictures go wrong",
         goal="The obvious way to a dim picture is to turn everything down. Try it, and see why it does not work: this "
              "is the too-dark picture.",
         steps=["Render tab > Color Management: drag Exposure down to "
                f"{DARKENED:g}.",
                "Everything got darker by the same amount. The face is as dull as the wall, the eyes have gone, and "
                "nothing in it is bright.",
                "A real dim room does not look like that. Your eyes get used to it: the lamp and the face beside it "
                "look bright, and the rest falls away.",
                "So a picture looks dim because most of it is dark. It looks too dark when none of it is bright.",
                "Set Exposure back to 0, and leave it there for the next pages."],
         keys=[("Drag", "(on a field) change the value"), ("Z", "shading menu: Rendered")],
         note="The same goes for turning all the lights down, or a dark filter afterwards. In DAZ it is the same "
              "mistake as raising Exposure Value for a night scene.",
         slow=True, do=page(MUDDY)),
    dict(title="Dim, not too dark: low key",
         goal="Light a small part of the picture properly and let the rest fall into shadow. Photographers call it low "
              "key.",
         steps=["The key keeps nearly its full strength, but moves round to the other side, so it lights one side of the "
                f"face only. Shot Key: {_where('low', KEYLIGHT)}.",
                f"The fill almost goes: Shot Fill: {_where('low', FILL)}. Key to fill is {LOW_RATIO:.0f} to 1, where an "
                "ordinary portrait has about 3 or 4 to 1. Not 0: you should just make out the dark side.",
                f"A rim from behind, on the dark side, so her outline does not melt into the wall. Shot Rim: "
                f"{_where('low', RIM)}.",
                f"The wall well down, but not black. Shot Background Light: {_wall('low')}.",
                f"World tab: {_look('low')}. Exposure stays 0.",
                "Look at the eyes: at least one needs a spark of light in it. If not, bring the key a little nearer the "
                "camera, or lower."],
         keys=[("G", "move"), ("Click", "select"), ("Numpad 0", "camera view"), ("Z", "shading menu: Rendered")],
         note="Put the key on the side her hair leaves free, or the fringe throws its shadow over the face. Dark hair "
              "or dark clothes on a dark wall? The rim light matters most then.",
         slow=True, do=page(LOW)),
    dict(title="Measure it",
         goal="Your screen, and the room you sit in, fool your eyes. False Color shows how bright each part really is.",
         steps=["Render tab > Color Management > View Transform: False Color.",
                "Dark blue is nearly black, light blue is dark, green and yellow are the middle and bright tones. Red "
                "and white are close to burnt out.",
                "For a dim picture you want mostly blues, and a face whose lit side is green to yellow.",
                "All blue, face too: that is the too-dark picture. Give the key more power, not the exposure.",
                "Green all over: it is not dim yet. Take the fill and the background down.",
                "Set View Transform back to AgX when you are done: False Color also goes into the render."],
         keys=[("Z", "shading menu: Rendered")],
         note="After a render, the Image Editor's sidebar (N) has a Scopes tab with a Histogram. A low key picture piles "
              "up on the left but still reaches well to the right; a too-dark one stops halfway.",
         slow=True, do=page(MEASURE)),
    dict(title="Show where the light comes from",
         goal="A lamp in the picture explains the darkness: people see a room in the evening, not a badly lit one. It "
              "also gives the picture its brightest point.",
         steps=[f"Shift + A > Mesh > UV Sphere, Radius {LAMP_R} m, beside her face and a little behind it. F2: Shot "
                "Lamp. Right-click > Shade Smooth.",
                f"Material tab > New. Emission: an orange Color, Strength {SHOTS['lamp'][LAMP]:g}. Just enough to glow: "
                "at 20 it would be a flat white disc.",
                "The lamp alone is too weak to light her. The key does that for it, from the same side and in the same "
                f"colour. Shot Key: {_where('lamp', KEYLIGHT)}.",
                f"Warm the wall a little: Shot Background Light: {_wall('lamp')}.",
                "The rim and fill stay cool. Warm light against cool shadow is what evening looks like."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Right-click", "object menu"), ("G", "move")],
         note="Film crews call the lamp a practical. Candles, phone screens, a fridge door, a window: the same trick, "
              "with the key on their side. A candle is about 1900 K, a phone about 7000 K.",
         slow=True, do=page(PRACTICAL)),
    dict(title="Night and moonlight",
         goal="A night scene on film is full of light, but the light is cool, hard, and comes from behind. Nobody minds "
              "that the real moon is far dimmer.",
         steps=[f"The moon is the key: high, behind her and to one side, and small, so its shadows are hard. Shot Key: "
                f"{_where('night', KEYLIGHT)}.",
                f"A weak, cool fill so you can read the face: Shot Fill: {_where('night', FILL)}.",
                f"A second edge on the other side: Shot Rim: {_where('night', RIM)}.",
                f"The wall in deep blue: Shot Background Light: {_wall('night')}.",
                f"World tab: {_look('night')}: shadows at night are blue, not black. Switch the lamp off."],
         keys=[("Click", "select"), ("G", "move"), ("Z", "shading menu: Rendered")],
         note="Too blue soon looks like a cartoon. Add one small warm thing (a window, the lamp, a street light) and the "
              "blue looks right at once.",
         slow=True, do=page(NIGHT)),
    dict(title="Backlit: a silhouette",
         goal="Light the wall and not her. The outline tells the story: a doorway, a window, a stage.",
         steps=["Switch Shot Key off (its eye and camera icon in the Outliner).",
                f"Shot Background Light: {_wall('backlit')}. Even a grey wall turns white with enough light on it.",
                f"A trace of fill, so she is not a cut-out: {_where('backlit', FILL)}.",
                f"The rim picks out the hair: {_where('backlit', RIM)}.",
                "Turn her a little to the side if you can: a profile reads better as a silhouette than a face seen from "
                "the front."],
         keys=[("Click", "(eye, camera icon) hide, leave out of renders"), ("Numpad 0", "camera view")],
         note="For a full silhouette, switch the fill and the rim off as well. Pose matters more than light here: keep "
              "arms clear of the body, so their shape shows.",
         slow=True, do=page(BACKLIT)),
    dict(title="Bright and airy: high key",
         goal="The opposite of low key: soft light from everywhere, hardly any shadow, and a wall that is nearly white. "
              "Good for adverts, children, happy endings.",
         steps=[f"A big, soft key near the camera: {_where('high', KEYLIGHT)}.",
                f"A fill more than half as strong: {_where('high', FILL)}.",
                f"Shot Background Light: {_wall('high')}. Rim off: she stands out dark against the light now.",
                f"World tab: {_look('high')}: light in every shadow.",
                "Check it with False Color: the wall may be red or white, the face should not be."],
         keys=[("Click", "select"), ("Z", "shading menu: Rendered")],
         note="Something in the picture should still be dark (hair, eyes, a shirt), or it looks faded rather than bright: "
              "the same rule as for dim pictures, upside down.",
         slow=True, do=page(HIGH)),
    dict(title="Golden hour",
         goal="The hour before sunset: a low orange sun behind her, and the blue sky as a soft fill.",
         steps=[f"The sun is the key, low and behind her, small and strong: {_where('golden', KEYLIGHT)}.",
                f"The sky is the fill, big and cool, from the camera's side: {_where('golden', FILL)}.",
                f"More sun on the other edge: Shot Rim: {_where('golden', RIM)}.",
                f"Shot Background Light: {_wall('golden')}. World tab: {_look('golden')}.",
                "The face is in the shade, lit by the sky, and that is right: bright hair and a soft face make the "
                "look."],
         keys=[("Click", "select"), ("G", "move"), ("Z", "shading menu: Rendered")],
         note="Outdoors, use a Sun light a few degrees above the horizon (Angle 1 to 3°) with a sky photo in the World, as "
              "in the Iray tutorial. The balance is the same.",
         slow=True, do=page(GOLDEN)),
    dict(title="How close? Framing",
         goal="The same dim light, from further away. Choose how far away the camera stands first, then the lens: "
              "distance changes the face's shape, the lens only how much you see.",
         steps=[f"Close-up, for feelings: {_lens('close')}. The eyes a third of the way down; it may cut off the top of the "
                "hair.",
                f"Head and shoulders, the all-rounder: {_lens('portrait')}.",
                f"Medium, down to the waist, for gestures: {_lens('medium')}.",
                f"Full length, for clothes and places: {_lens('full')}, about as high as her waist.",
                "Cut between joints, not at them: mid-thigh, never at the knee or the wrist.",
                "Try the buttons. The further away you go, the more dark wall you see, so the dimmer it looks: give the "
                "background light a bit more."],
         keys=[("Numpad 0", "camera view"), ("N", "sidebar"), ("G", "move"), ("Home", "(camera view) fit the frame")],
         actions=[("Close-up", "CAMERA_DATA", frame_button("close")),
                  ("Head and Shoulders", "CAMERA_DATA", frame_button("portrait")),
                  ("Medium", "CAMERA_DATA", frame_button("medium")),
                  ("Full Length", "CAMERA_DATA", frame_button("full"))],
         note="Below 50 mm, close to a face, noses grow. A camera below her eyes makes her strong, one above makes her "
              "small; level is neutral.",
         slow=True, do=page(FRAMING)),
    dict(title="Render the dim one",
         goal="Back to the lamp, rendered cleanly. Dark pictures show grain more than bright ones, so they need more "
              "samples.",
         steps=[f"Render tab > Sampling > Render: Max Samples {SAMPLES}, Noise Threshold {NOISE:g}, Denoise ticked.",
                f"Color Management: View Transform AgX, Look {LOOK.split(' - ')[-1]}, Exposure 0. The Look deepens the "
                "shadows without touching the bright parts much.",
                "Press F12 (render). In the render window: Shift + Alt + S (Image > Save As).",
                "Look at it small, then on your phone with the screen half bright. Can you still see who it is, and what "
                "she feels? Then it is dim, not too dark.",
                "Still too dark? More key, or the rim nearer. Too light? Less background. Exposure comes last, half a "
                "stop at most."],
         keys=[("F12", "render"), ("F11", "show the last render"), ("Shift + Alt + S", "(render window) save as"),
               ("Esc", "stop a render"), ("Z", "shading menu: Rendered"), ("Numpad 0", "camera view"),
               ("Shift + A", "add menu"), ("F2", "rename"), ("G", "move")],
         note="One sentence to keep: make it dim with where the light is, not with how much of it there is.",
         slow=True, do=page(RENDER)),
]
