"""Sample scene: a dressed character walks up to the camera, waves and says a line.

In Blender: the Tutorials tab > Build Sample Scene (or follow the Sample Scene tutorial page by page).
Headless, from the repository (see cli.py):

    LAYFIGURE_LIBRARY=~/LayfigureLibrary blender -b --factory-startup --python layfigure_tutorials/cli.py -- build
    LAYFIGURE_LIBRARY=~/LayfigureLibrary blender -b samples/weekend.blend --python layfigure_tutorials/cli.py -- render

build   loads the character, clothes and hair, animates everything and saves weekend.blend
preview renders a few quick stills (preview_*.png) to check the shot
render  renders weekend.mp4 (Cycles, 1080p, denoised, motion blur, with the voice)

Needs only Genesis 9 Starter Essentials: everything loaded from the content library comes with it,
and the shirt and skirt are made from the figure (clothes.py). The spoken line is optional: it needs
a Parley voice server (http://localhost:8765); without one she walks up and waves, and stays quiet.
"""
import json
import math
import os
import sys
import time

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

from . import clothes, core

OUT = os.path.join(os.path.expanduser("~"), "LayfigureTutorials")    # where the scene, stills and movie go


def out(name):
    os.makedirs(OUT, exist_ok=True)
    return os.path.join(OUT, name)

LINE = "Hey buddy, why is it not the weekend yet?"
VOICE = "Gracie Wise"
START = Vector((0.35, 4.6, 0.0))          # where she starts, far back
STOP = Vector((0.0, -1.55, 0.0))          # where she stops, in front of the camera
WALK_STYLE = "neutral"                     # a captured walk style (motion/styles/)
CAMERA = Vector((0.0, -3.35, 1.42))

hands, look, walk, common = core.lazy("hands"), core.lazy("look"), core.lazy("walk"), core.lazy("common")
ctx = core.context
scene = core.scene
SHIRT, SKIRT = (0.86, 0.84, 0.80), (0.12, 0.20, 0.45)


def log(*a):
    print("WEEKEND", *a, flush=True)


# -- build ---------------------------------------------------------------------------------------------
def load_character():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    scene.render.fps = 24
    bpy.ops.layfigure.scan()
    bpy.ops.layfigure.load(path="/People/Genesis 9/Characters/Kat for Genesis 9.duf")
    arm = common.figure_of(ctx.active_object)
    for p in ("/People/Genesis 9/Anatomy/Daz Originals/Base Anatomy/Genesis 9 Eyes.duf",
              "/People/Genesis 9/Anatomy/Daz Originals/Base Anatomy/Genesis 9 Mouth.duf",
              "/People/Genesis 9/Anatomy/Daz Originals/Base Anatomy/Genesis 9 Eyelashes.duf",
              "/People/Genesis 9/Clothing/Daz Originals/Base Clothing/G9 Base Shorts.duf",
              "/People/Genesis 9/Hair/Daz Originals/Base Hair/G9 Base dForce Pixie Hair.duf"):
        ctx.view_layer.objects.active = arm
        bpy.ops.layfigure.load(path=p)
    # her own eye and lash colour, a grey shirt, blue shorts, auburn hair
    base = "/People/Genesis 9/Clothing/Daz Originals/Base Clothing/Materials"
    for piece, preset in (("Eyes", "/People/Genesis 9/Characters/Daz Originals/Kat G9/Materials/Kat G9 Eyes.duf"),
                          ("Eyelashes", "/People/Genesis 9/Characters/Daz Originals/Kat G9/Materials/Kat G9 Eyelashes.duf"),
                          ("Shorts", f"{base}/G9 Base Shorts Gray.duf"),
                          ("Pixie Cut", "/People/Genesis 9/Hair/Daz Originals/Base Hair/Materials/"
                                        "G9 Base dForce Pixie Hair Auburn.duf")):
        obj = next((o for o in arm.children if o.type == "MESH" and o.name.endswith(piece)), None)
        if obj is not None:
            for o in ctx.view_layer.objects:
                o.select_set(False)
            obj.select_set(True)
            ctx.view_layer.objects.active = obj
            bpy.ops.layfigure.load(path=preset)
    # a shirt and a skirt made from her own shape (no content needed), both cloth
    ctx.view_layer.objects.active = arm
    clothes.make_shirt(ctx, arm, colour=SHIRT)
    clothes.make_skirt(ctx, arm, length=0.55, flare=0.45, colour=SKIRT)
    ctx.view_layer.objects.active = arm
    return arm


def stage_set(arm):
    """Camera, light (an HDRI courtyard) and a floor that catches her shadow."""
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.lens = 40
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 2.8
    cam.location = CAMERA
    aim = Vector((0.0, STOP.y, 1.12))
    cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()
    # focus follows her face
    focus = bpy.data.objects.new("Focus", None)
    scene.collection.objects.link(focus)
    c = focus.constraints.new("COPY_LOCATION")
    c.target, c.subtarget, c.head_tail = arm, "head", 0.5
    cam.data.dof.focus_object = focus

    world = bpy.data.worlds.new("Courtyard")
    scene.world = world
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
    # a soft key light from the camera side, and a rim from behind
    for name, loc, energy, size in (("Key", (-2.2, -3.0, 3.0), 260.0, 2.5), ("Rim", (1.8, 3.0, 2.8), 180.0, 1.5)):
        light = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA"))
        light.data.energy, light.data.size = energy, size
        light.location = loc
        light.rotation_euler = (Vector((0, -0.5, 1.2)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(light)
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    floor = ctx.active_object
    floor.name = "Floor"
    floor.is_shadow_catcher = True
    ctx.view_layer.objects.active = arm
    return cam


def aim_bone(arm, name, direction, palm=None):
    """Turn a bone (about its head) so it points along ``direction`` (world). With ``palm``, also roll it
    about that line so the palm side (the side that faces down in the rest pose) faces ``palm``."""
    P, mw = arm.pose.bones, arm.matrix_world
    pb = P[name]
    pb.rotation_mode = "QUATERNION"
    ctx.view_layer.update()
    m = mw @ pb.matrix
    head = m.translation.copy()
    now = (mw @ pb.tail - head).normalized()
    q = now.rotation_difference(direction)
    m = Matrix.Translation(head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-head) @ m
    if palm is not None:
        rest = pb.bone.matrix_local.to_3x3()
        normal_local = rest.inverted() @ Vector((0, 0, -1))           # the palm's side, in the bone
        normal = (m.to_3x3() @ normal_local).normalized()
        d = direction.normalized()
        a = (normal - d * normal.dot(d)).normalized()
        b = (palm - d * palm.dot(d)).normalized()
        roll = a.rotation_difference(b)
        m = Matrix.Translation(head) @ roll.to_matrix().to_4x4() @ Matrix.Translation(-head) @ m
    pb.matrix = mw.inverted() @ m
    ctx.view_layer.update()


def wave(arm, frame):
    """Raise the right hand beside the head (open hand, palm to the camera), wave, lower it."""
    P, mw = arm.pose.bones, arm.matrix_world
    names = ["r_shoulder", "r_upperarm", "r_forearm", "r_hand"] + hands.hand_bones(arm, "r")
    arm.layfigure.blend_edits = False                     # sparse keys here: key the poses as they are

    def key(f):
        for n in names:
            pb = P[n]
            pb.rotation_mode = "QUATERNION"
            pb.keyframe_insert("rotation_quaternion", frame=f, group=n)

    scene.frame_set(frame)
    key(frame)                                          # the pose she arrives in
    down = {n: P[n].rotation_quaternion.copy() for n in names}
    # hand up beside the head: the upper arm hangs down and a little out and forward (the elbow
    # drops by her side), the forearm points up, the palm turns to the camera
    _pos, yaw = walk.facing(ctx, arm)
    turn = Matrix.Rotation(yaw, 3, "Z")
    fwd, right, up_ = turn @ Vector((0, -1, 0)), turn @ Vector((-1, 0, 0)), Vector((0, 0, 1))
    scene.frame_set(frame + 10)
    aim_bone(arm, "r_upperarm", (right * 0.55 - up_ * 0.78 + fwd * 0.30).normalized())
    aim_bone(arm, "r_forearm", (up_ * 0.95 + right * 0.12 + fwd * 0.18).normalized())
    aim_bone(arm, "r_hand", (up_ * 0.97 + right * 0.08).normalized(), palm=fwd)
    for b, q in hands.shape_rotations(arm, "r", hands._dials(arm, "r", hands.SHAPES["OPEN"])).items():
        P[b].rotation_mode = "QUATERNION"
        P[b].rotation_quaternion = q
    ctx.view_layer.update()
    key(frame + 10)
    up = {n: P[n].rotation_quaternion.copy() for n in names}
    # wave: the forearm sways and the hand swings, about the axis towards the camera
    to_cam = fwd
    for i, f in enumerate(range(frame + 15, frame + 40, 5)):
        side = 1 if i % 2 == 0 else -1
        for n, q in up.items():
            P[n].rotation_quaternion = q
        ctx.view_layer.update()
        for bone, deg in (("r_forearm", 9.0), ("r_hand", 18.0)):
            pb = P[bone]
            w = mw @ pb.matrix
            r = Quaternion(to_cam, math.radians(deg * side)).to_matrix().to_4x4()
            pivot = w.translation.copy()
            pb.matrix = mw.inverted() @ (Matrix.Translation(pivot) @ r @ Matrix.Translation(-pivot) @ w)
            ctx.view_layer.update()
        key(f)
    for n, q in up.items():
        P[n].rotation_quaternion = q
    key(frame + 42)
    # and down again, relaxed
    for n, q in down.items():
        P[n].rotation_quaternion = q
    key(frame + 58)
    return frame + 34                                   # start speaking as the wave finishes


def say_line(arm, frame):
    """She says LINE from ``frame``: (the clip, ""), or (None, why) when no Parley voice server answers, so
    everything but the voice works without one."""
    ui = ctx.window_manager.layfigure
    ctx.view_layer.objects.active = arm
    try:
        bpy.ops.layfigure.speech_voices()                        # load the server's voice list
    except RuntimeError:                                      # (an operator's error report, called from Python)
        return None, f"no Parley voice server at {core.mod('speech').server_url()}"
    if any(v == VOICE for v, *_ in core.mod("props")._voice_items):
        ui.speech_voice = VOICE                               # (else the server's own default)
    ui.speech_text = LINE
    ui.speech_emotion = "HAPPY"
    ui.speech_emotion_strength = 0.55
    ui.speech_emotion_voice = True
    scene.frame_set(frame)
    bpy.ops.layfigure.speak()
    return json.loads(arm["layfigure_speech"])[-1], ""


def build():
    arm = load_character()
    arm.location = START
    ctx.view_layer.update()
    worn = {o.name: o for o in arm.children if o.type == "MESH"}
    hair_mesh = next(o for o in worn.values() if o.name.endswith("Pixie Cut"))       # its dForce strands
    bpy.ops.layfigure.hair_convert(name=hair_mesh.name)
    cam = stage_set(arm)
    log("loaded:", sorted(worn))

    # walk up to the camera in the captured Neutral style, ending facing it
    ctx.view_layer.objects.active = arm
    m = arm.layfigure_marionette
    m.walk_style = WALK_STYLE
    scene.frame_start, scene.frame_end = 1, 400
    scene.frame_set(1)
    info = walk.walk_to(ctx, arm, STOP, goal_yaw=0.0, style=WALK_STYLE, pace=m.walk_pace,
                        look_ahead=m.walk_look_ahead)
    end_walk = info["frame_end"]
    log("walk:", info["seconds"], "s, frames", info["frame_start"], "-", end_walk)

    # wave, then the line (when there is a voice server)
    speak_at = wave(arm, end_walk + 6)
    clip, why = say_line(arm, speak_at)
    if clip:
        scene.frame_end = clip["start"] + clip["frames"] + 30
        log("line:", clip["frames"], "frames from", clip["start"], "| scene 1 -", scene.frame_end)
    else:
        ctx.view_layer.objects.active = arm
        scene.frame_end = speak_at + 40                       # the hand is down again, and a moment more
        log("no line:", why, "| scene 1 -", scene.frame_end)

    # she looks at us; the head follows the eyes a little
    arm.layfigure.look_head = 0.35
    look.enable(ctx, arm)
    look.follow(arm, cam)
    look.target_of(arm).hide_render = True
    # blinking and breathing over everything
    assert bpy.ops.layfigure.life_apply() == {"FINISHED"}
    scene.frame_set(1)
    # record the skirt and hair simulations (the shirt is tucked in, the skirt swings), so any frame shows them right (and renders match)
    cloth = core.mod("cloth")
    log("baked:", cloth.bake(ctx, arm))
    # the marionette's helpers never show
    for o in bpy.data.objects:
        if o.name.startswith(("MB ", "MJ ", "MS ", "MX ")) or "Floor" in o.name and o.name != "Floor":
            o.hide_render = True
    for c in m.controllers:
        h = bpy.data.objects.get(c.handle)
        if h:
            h.hide_render = True
    scene.frame_set(1)
    render_settings()
    bpy.ops.wm.save_as_mainfile(filepath=out("weekend.blend"))
    log("saved", out("weekend.blend"))


# -- render ------------------------------------------------------------------------------------------
def _media(kind):
    """Blender 5 picks image or video output first, then the format."""
    im = scene.render.image_settings
    if hasattr(im, "media_type"):
        im.media_type = kind


def render_settings(preview=False):
    r = scene.render
    r.resolution_x, r.resolution_y = (960, 540) if preview else (1920, 1080)
    r.resolution_percentage = 100
    if preview:
        r.engine = "BLENDER_EEVEE"
        return
    r.engine = "CYCLES"
    cyc = ctx.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            cyc.compute_device_type = kind
            cyc.get_devices()
            if any(d.type == kind for d in cyc.devices):
                for d in cyc.devices:
                    d.use = d.type == kind
                break
        except TypeError:
            continue
    scene.cycles.device = "GPU"
    scene.cycles.samples = 160
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.01
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPTIX"
    except TypeError:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 8
    r.use_motion_blur = True
    r.motion_blur_shutter = 0.5
    scene.view_settings.view_transform = "AgX"
    for look_name in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            scene.view_settings.look = look_name
            break
        except TypeError:
            continue
    _media("VIDEO")
    r.image_settings.file_format = "FFMPEG"
    r.ffmpeg.format = "MPEG4"
    r.ffmpeg.codec = "H264"
    r.ffmpeg.constant_rate_factor = "HIGH"
    r.ffmpeg.ffmpeg_preset = "GOOD"
    r.ffmpeg.audio_codec = "AAC"
    r.ffmpeg.audio_bitrate = 192
    r.ffmpeg.audio_channels = "STEREO"
    r.filepath = out("weekend.mp4")


def preview():
    render_settings(preview=True)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    want = {1: "start", 60: "walking"}
    clips = json.loads(arm.get("layfigure_speech", "[]"))
    if clips:
        want.update({clips[-1]["start"] - 20: "wave", clips[-1]["start"] + clips[-1]["frames"] // 2: "talking"})
    else:                                          # built without a voice server: see say_line, build
        want[scene.frame_end - 60] = "wave"
    for f in range(1, max(want) + 1):              # in order, so the cloth simulates
        scene.frame_set(f)
        if f in want:
            r = scene.render
            r.filepath = out(f"preview_{want[f]}")
            _media("IMAGE")
            r.image_settings.file_format = "PNG"
            bpy.ops.render.render(write_still=True)
            log("preview", want[f], f)


def render():
    render_settings()
    scene.frame_set(scene.frame_start)
    t0 = time.time()
    if os.environ.get("WEEKEND_TIME_ONE"):
        _media("IMAGE")
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = out("frame_test")
        bpy.ops.render.render(write_still=True)
        log(f"one frame took {time.time() - t0:.1f} s")
        return
    bpy.ops.render.render(animation=True)
    log(f"rendered {scene.frame_end - scene.frame_start + 1} frames in {(time.time() - t0) / 60:.1f} min -> {out('weekend.mp4')}")
