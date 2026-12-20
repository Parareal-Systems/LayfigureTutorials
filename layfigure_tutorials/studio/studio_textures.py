"""Iray textures and the light that shows them: Iray Uber's channels in Blender's Principled BSDF, on test swatches.

Teaches: where Iray's maps go in the Principled BSDF, which of them Layfigure brings across and which it does not (bump,
top coat, second gloss lobe, translucency, displacement); colour maps (sRGB) and number maps (Non-Color); roughness and
glossiness (Invert Color); bump and normal maps; how the light's direction shows or hides relief (raking light); metal,
which only shows what it reflects; a top coat and Iray's dual lobe (Coat); cutout opacity (Alpha).

The swatches stand beside the character as a photographer's test balls do, so her skin is seen in the same light. Their
maps are drawn here (leather and lace), and can be saved as PNGs for the by-hand route. The character is not changed.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector

from ..modelling import kit
from . import figure as fig, studio_light as sl

KEY = "studio_textures"
TITLE = "Iray textures and the light that shows them"
LIGHT, CARD = "Swatch Light", "Swatch Reflector"
LEATHER, METAL, COAT, LACE = fig.SWATCHES
OBJECTS = [LIGHT, CARD, LEATHER, METAL, COAT, LACE, fig.CAMERA]
WORLD = "Swatch Grey"

START, BENCH, COLOUR, ROUGH, BUMP, RAKE, METALS, COATS, CUTOUT, RENDER = range(1, 11)

R = 0.062                                       # each ball's radius
AT = {LEATHER: (0.185, -0.12, 0.13), METAL: (0.185, -0.12, -0.01), COAT: (0.185, -0.12, -0.15),
      LACE: (-0.19, -0.10, 0.0)}
LACE_W, LACE_H = 0.13, 0.36
FRONT_AT, RAKE_AT = (8, 12, 1.6), (78, 18, 1.5)  # (as the lighting tutorial: round from the camera, up, metres)
LIGHT_POWER, RAKE_POWER, LIGHT_SIZE = 45.0, 75.0, 0.35
CARD_AT, CARD_POWER, CARD_SIZE = (-70, 10, 1.5), 12.0, (0.5, 1.4)
GREY_LIGHT = 0.12
RELIEF, STRENGTH = 0.0015, 0.8                  # Bump: Distance in metres, Strength
BROWN, DARK = (0.42, 0.17, 0.06), (0.13, 0.045, 0.02)
PIXELS = 512
MAPS = {"colour": "Swatch Leather Colour", "rough": "Swatch Leather Roughness", "height": "Swatch Leather Bump",
        "lace": "Swatch Lace Cutout"}


# -- the maps ----------------------------------------------------------------------------------------------------------
_pixels_cache = {}


def _cells(n=22, seed=3):
    """Leather's grain: 0 in the creases, 1 on the pebbles (the distance between the two nearest of a jittered grid of
    points, which tiles)."""
    rng = np.random.default_rng(seed)
    jitter = rng.random((n, n, 2)) * 0.9 + 0.05
    v, u = np.mgrid[0:PIXELS, 0:PIXELS] * (n / PIXELS)
    iu, iv = u.astype(int), v.astype(int)
    d = []
    for dv in (-1, 0, 1):
        for du in (-1, 0, 1):
            p = jitter[(iv + dv) % n, (iu + du) % n]
            d.append(np.hypot(iu + du + p[..., 0] - u, iv + dv + p[..., 1] - v))
    d = np.sort(np.stack(d), axis=0)
    return np.clip((d[1] - d[0]) / 0.35, 0, 1)


def _smooth_noise(n, seed):
    """Soft blotches, 0 to 1, that tile."""
    g = np.random.default_rng(seed).random((n, n))
    v, u = np.mgrid[0:PIXELS, 0:PIXELS] * (n / PIXELS)
    i, j, fu, fv = u.astype(int), v.astype(int), u % 1, v % 1
    fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    top = g[j, i] * (1 - fu) + g[j, (i + 1) % n] * fu
    low = g[(j + 1) % n, i] * (1 - fu) + g[(j + 1) % n, (i + 1) % n] * fu
    return top * (1 - fv) + low * fv


def _lace():
    """1 where there is thread, 0 in the holes: rows of rings on a net, with a solid border."""
    h, w = PIXELS, PIXELS // 2
    v, u = np.mgrid[0:h, 0:w] / w                # (u 0 to 1, v 0 to 2)
    cu, cv = (u * 5) % 1 - 0.5, (v * 5) % 1 - 0.5
    r = np.hypot(cu, cv)
    on = (np.abs(r - 0.36) < 0.07) | (r < 0.13)
    on |= (np.abs(((u + v) * 20) % 1 - 0.5) > 0.4) | (np.abs(((u - v) * 20) % 1 - 0.5) > 0.4)
    edge = np.minimum(np.minimum(u, 1 - u), np.minimum(v, 2 - v))
    return (on | (edge < 0.035)).astype(float)


def _srgb(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


def _pixels(kind):
    if kind not in _pixels_cache:
        if kind == "lace":
            g = _lace()
        else:
            cells = _cells()
            worn = _smooth_noise(5, 8)
            if kind == "colour":
                t = np.clip(0.25 + 0.6 * cells * (0.5 + worn), 0, 1)[..., None]
                g = _srgb(np.array(DARK) * (1 - t) + np.array(BROWN) * t)
            elif kind == "rough":               # (worn places are shinier, creases are dull)
                g = np.clip(0.75 - 0.45 * cells * np.clip(worn * 1.8 - 0.4, 0, 1), 0, 1)
            else:
                g = np.sqrt(cells)
        if g.ndim == 2:
            g = np.repeat(g[..., None], 3, axis=2)
        _pixels_cache[kind] = np.concatenate([g, np.ones((*g.shape[:2], 1))], axis=2).astype(np.float32)
    return _pixels_cache[kind]


def image(kind):
    """Our map, packed: colour in sRGB, the others Non-Color (they are numbers, not colours)."""
    img = kit.ours(bpy.data.images, MAPS[kind])
    if img is None:
        px = _pixels(kind)
        img = kit.new_data(bpy.data.images, MAPS[kind], px.shape[1], px.shape[0], alpha=False)
        img.colorspace_settings.name = "sRGB" if kind == "colour" else "Non-Color"
        img.pixels.foreach_set(px.ravel())
        img.pack()
    return img


def save_maps():
    """The button: the four maps as PNGs, to load by hand (Image Texture > Open)."""
    for kind, name in MAPS.items():
        kit.save_image(image(kind), name.replace(" ", "_").lower() + ".png", folder="Swatches")


# -- the swatches ------------------------------------------------------------------------------------------------------
STAGE = "swatch_stage"          # (on a swatch of ours: the page it was built for)


def _principled(name, **values):
    """Our material `name`, made afresh: (its node tree, its Principled BSDF)."""
    m = kit.ours(bpy.data.materials, name)
    if m is None:
        m = kit.new_data(bpy.data.materials, name)
        m.use_nodes = True
    nt = m.node_tree
    for n in [n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image is not None]:
        taken = n.image
        n.image = None
        kit.keep_unused(taken, m.name, "that Image Texture node's browse button, in the Shader Editor,")
    nt.nodes.clear()
    b, out = nt.nodes.new("ShaderNodeBsdfPrincipled"), nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (320, 0)
    nt.links.new(b.outputs[0], out.inputs["Surface"])
    for k, v in values.items():
        b.inputs[k.replace("_", " ")].default_value = v
    m.diffuse_color = b.inputs["Base Color"].default_value
    return m, nt, b


def _texture(nt, kind, y, to=None):
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image, n.location = image(kind), (-560, y)
    if to is not None:
        nt.links.new(n.outputs["Color"], to)
    return n


def _ball_mesh():
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=R, calc_uvs=True)
    uv = bm.loops.layers.uv.active
    for f in bm.faces:
        for loop in f.loops:                    # (twice round: the grain is about as wide as it is high)
            loop[uv].uv.x *= 2
    return bm


def _swatch(a, name, stage, bm, material, rotation=(0, 0, 0)):
    from mathutils import Euler
    o = kit.mesh_object(name, bm, fig.collection(), smooth=True)
    o.matrix_world = fig.frame(a) @ kit.matrix(fig.face(a) + Vector(AT[name])) @ Euler(rotation).to_matrix().to_4x4()
    o[STAGE] = stage
    return kit.paint(o, material)


def _leather(a, stage):
    def build():
        m, nt, b = _principled("Swatch Leather", Base_Color=(*BROWN, 1), Roughness=0.5)
        if stage >= COLOUR:
            _texture(nt, "colour", 300, b.inputs["Base Color"])
        if stage >= ROUGH:
            _texture(nt, "rough", 0, b.inputs["Roughness"])
        if stage >= BUMP:
            bump = nt.nodes.new("ShaderNodeBump")
            bump.location = (-240, -300)
            bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = STRENGTH, RELIEF
            _texture(nt, "height", -300, bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
        return _swatch(a, LEATHER, stage, _ball_mesh(), m)
    return kit.put(LEATHER, build)


def _metal(a, stage):
    def build():
        m, _nt, _b = _principled("Swatch Metal", Base_Color=(0.95, 0.64, 0.38, 1), Metallic=1.0, Roughness=0.18)
        return _swatch(a, METAL, stage, _ball_mesh(), m)
    return kit.put(METAL, build)


def _coat(a, stage):
    def build():
        m, _nt, _b = _principled("Swatch Coat", Base_Color=(0.30, 0.01, 0.015, 1), Roughness=0.55, Coat_Weight=1.0,
                                 Coat_Roughness=0.04)
        return _swatch(a, COAT, stage, _ball_mesh(), m)
    return kit.put(COAT, build)


def _lace_panel(a, stage):
    """A strip of cloth, hanging in soft folds: the cutout map decides where there is thread."""
    def build():
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        nx, nz = 32, 12
        rows = [[bm.verts.new((LACE_W * (i / nx - 0.5), 0.010 * math.sin(i / nx * 4 * math.pi), LACE_H * (j / nz - 0.5)))
                 for i in range(nx + 1)] for j in range(nz + 1)]
        for j in range(nz):
            for i in range(nx):
                f = bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
                for loop, (x, z) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                    loop[uv].uv = (x / nx, z / nz)
        m, nt, b = _principled("Swatch Lace", Base_Color=(0.80, 0.74, 0.62, 1), Roughness=0.9)
        _texture(nt, "lace", -100, b.inputs["Alpha"])
        return _swatch(a, LACE, stage, bm, m)
    return kit.put(LACE, build)


def _world():
    w = fig.own_world(WORLD)
    nt = w.node_tree
    out, bg = nt.nodes.new("ShaderNodeOutputWorld"), nt.nodes.new("ShaderNodeBackground")
    out.location = (220, 0)
    bg.inputs["Color"].default_value = (1, 1, 1, 1)
    bg.inputs["Strength"].default_value = GREY_LIGHT
    nt.links.new(bg.outputs[0], out.inputs["Surface"])


def _light(a, stage):
    rake = stage >= RAKE
    o = sl._light(LIGHT, "AREA", a, fig.around(a, *(RAKE_AT if rake else FRONT_AT)), RAKE_POWER if rake else LIGHT_POWER,
                  LIGHT_SIZE)
    o[STAGE] = stage
    return o


def _card(a, stage):
    o = sl._light(CARD, "AREA", a, fig.around(a, *CARD_AT), CARD_POWER, CARD_SIZE)
    o[STAGE] = stage
    return o


# each piece: the page it comes on, the last page that changes it, how it is built, the type it has to be
PIECES = {LIGHT: (BENCH, RAKE, _light, "LIGHT"), LEATHER: (BENCH, BUMP, _leather, "MESH"),
          CARD: (METALS, METALS, _card, "LIGHT"), METAL: (METALS, METALS, _metal, "MESH"),
          COAT: (COATS, COATS, _coat, "MESH"), LACE: (CUTOUT, CUTOUT, _lace_panel, "MESH")}
SHOWN = {BENCH: LEATHER, COLOUR: LEATHER, ROUGH: LEATHER, BUMP: LEATHER, RAKE: LIGHT, METALS: METAL, COATS: COAT,
         CUTOUT: LACE}


def _piece(a, name, stage):
    """The piece as page `stage` has it: built on the pages that change it, and when ours is as an earlier or a later
    page left it (you went back); else the one there is."""
    first, last, build, kind = PIECES[name]
    want = min(stage, last)
    o = kit.named(name)
    again = first <= stage <= last or (kit.mine(o) and o.get(STAGE) is not None
                                       and min(o[STAGE], last) != want)
    fig.piece(a, name, lambda: build(a, stage), again=again, kind=kind)


def page(stage):
    def do():
        a = fig.figure()
        fig.camera(a)
        fig.cycles()
        fig.piece(a, sl.BACKDROP, lambda: sl._backdrop(a))
        _world()
        for name, (first, *_r) in PIECES.items():
            if stage >= first:
                _piece(a, name, stage)
        if stage == START:
            _piece(a, LIGHT, BENCH)
        own = [n for n, (first, *_r) in PIECES.items() if stage >= first or (stage == START and n == LIGHT)]
        fig.hide_others(own)                     # (last: see there; swatches of later pages too)
        if stage == RENDER:
            sl._render_settings()
        fig.look_through()
        fig.rendered_view()
        kit.show(bpy.data.objects[SHOWN[stage]] if stage in SHOWN else fig.body(a) if stage == START else a, frame=False)
    return do


def final():
    page(RENDER)()
    return [bpy.data.objects[n] for n in OBJECTS]


def _bsdf(name):
    return next(n for n in bpy.data.objects[name].material_slots[0].material.node_tree.nodes
                if n.type == "BSDF_PRINCIPLED")


def check():
    a, obj = fig.find(), bpy.data.objects
    assert bpy.context.scene.camera is obj[fig.CAMERA]
    bpy.context.view_layer.update()
    off = [n for n in OBJECTS if n != fig.CAMERA and not (obj[n].visible_get() and fig.in_renders(obj[n]))]
    assert not off, f"hidden or left out of the render: {off}"
    on = [o.name for o in bpy.context.view_layer.objects if o is not None and fig.other_light(o, OBJECTS)
          and (o.visible_get() or not o.hide_render)]
    assert not on, f"other lights still light her: {on}"
    b = _bsdf(LEATHER)

    def source(socket):
        return socket.links[0].from_node if socket.is_linked else None
    colour, rough, bump = (source(b.inputs[n]) for n in ("Base Color", "Roughness", "Normal"))
    assert colour.image.colorspace_settings.name == "sRGB" and rough.image.colorspace_settings.name == "Non-Color"
    assert bump.type == "BUMP" and source(bump.inputs["Height"]).image.colorspace_settings.name == "Non-Color"
    assert _bsdf(METAL).inputs["Metallic"].default_value == 1.0
    c = _bsdf(COAT).inputs
    assert c["Coat Weight"].default_value == 1.0 and c["Coat Roughness"].default_value < c["Roughness"].default_value
    assert source(_bsdf(LACE).inputs["Alpha"]).image.colorspace_settings.name == "Non-Color"
    inv, face = fig.frame(a).inverted(), fig.face(a)
    at = inv @ obj[LIGHT].matrix_world.translation - face
    assert at.x < -1.2 and abs(at.y) < 0.5, "the light rakes across from the side"
    from bpy_extras.object_utils import world_to_camera_view
    for n in fig.SWATCHES:
        for c in obj[n].bound_box:
            p = world_to_camera_view(bpy.context.scene, obj[fig.CAMERA], obj[n].matrix_world @ Vector(c))
            assert 0 < p.x < 1 and 0 < p.y < 1, f"{n} is in the picture: {tuple(p)}"


# -- the pages (the by-hand numbers are for Kat standing at the centre) ------------------------------------------------
def _spot(name):
    return sl._xyz(sl.KAT_FACE + Vector(AT[name]))


PAGES = [
    dict(title="Where Iray's textures go",
         goal="In DAZ Studio a surface is a long list of Iray Uber channels. In Blender it is one node, the Principled "
              "BSDF, with images plugged into it. Start by looking at what came across on your character.",
         steps=["Click your character's skin (or let Do It for Me load Kat). Click the Shading tab at the top of the "
                "window: the node editor (bottom half) shows the material. Pick Head in the slot menu above it.",
                "Each orange Image Texture node is a DAZ map. Follow its line to see the channel it drives.",
                "Layfigure brings across: Base Color (and its tint), Glossy Roughness, Metallic Weight, Normal Map, Cutout "
                "Opacity and Emission.",
                "It does not bring across: Base Bump, Top Coat, Dual Lobe's second gloss, Translucency and Displacement. "
                "Add those by hand, when a surface needs them: that is what the next pages are for.",
                "Click the Layout tab to go back. The next pages use test swatches held beside her, so nothing on her is "
                "changed."],
         keys=[("Click", "select"), ("Home", "(node editor) show every node"), ("Mouse wheel", "zoom"),
               ("Middle mouse drag", "(node editor) pan"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. Other tutorials' "
              "lights are switched off (their eye and camera icons bring them back). An object of yours with the same "
              "name is kept (renamed and hidden).",
         slow=True, do=page(START)),
    dict(title="A swatch and a light",
         goal="Photographers hold test balls next to a face to judge the light. A plain ball and one light in front make "
              "a good test bench for textures too.",
         steps=[f"Shift + A > Mesh > UV Sphere: Segments 64, Rings 32, Radius {R} m. Sidebar (N) > Item: Location "
                f"{_spot(LEATHER)}. F2: Swatch Leather. Right-click > Shade Smooth.",
                "Material tab (the red sphere) > New: a brown Base Color, Roughness 0.5.",
                f"Shift + A > Light > Area. F2: Swatch Light. Location {sl._xyz(sl._at(FRONT_AT))}: just beside the "
                f"camera. Power {LIGHT_POWER:g} W, Size {LIGHT_SIZE} m, and Track To on her head bone, as in the lighting "
                "tutorial.",
                f"World tab: white, Strength {GREY_LIGHT}: a little light from all round.",
                "Press Z > Rendered, and Numpad 0 for the camera."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar"), ("F2", "rename"), ("Right-click", "object menu"),
               ("Z", "shading menu"), ("Numpad 0", "camera view")],
         note="Material Preview is handy while you connect nodes, but it uses its own light. Judge roughness and bumps in "
              "Rendered view.",
         slow=True, do=page(BENCH)),
    dict(title="Base Color",
         goal="Iray's Base Color map goes into Base Color. It is the only map here that is a picture of colours.",
         steps=["Press Save the Maps below: four PNGs go into a Swatches folder in the output folder.",
                "Shading tab, the ball selected. Shift + A > Texture > Image Texture, Open, and pick "
                "swatch_leather_colour.png.",
                "Drag from its Color output to the Principled BSDF's Base Color.",
                "Leave its Color Space at sRGB: the setting for anything that is a picture.",
                "Does the DAZ surface have a colour as well as a map? Iray multiplies the two. Here: Shift + A > Color > "
                "Mix Color between them, set to Multiply, Factor 1."],
         keys=[("Shift + A", "(node editor) add a node"), ("Drag", "connect two sockets"),
               ("Ctrl + right mouse drag", "(node editor) cut a connection")],
         actions=[("Save the Maps", "FILE_IMAGE", save_maps)],
         note="Under this light the leather looks like a printed picture of leather. Colour alone never makes a "
              "material: the shine and the relief do.",
         slow=True, do=page(COLOUR)),
    dict(title="Roughness, and Non-Color",
         goal="A roughness map says where a surface is shiny (dark) and where it is dull (light). It holds numbers, not "
              "colours, and Blender has to be told so.",
         steps=["Add an Image Texture with swatch_leather_roughness.png, and drag its Color to Roughness.",
                "Set its Color Space to Non-Color. Left at sRGB, every value is bent, and the surface comes out too "
                "shiny.",
                "The rule: Base Color and Emission are sRGB; roughness, metallic, bump, normal and opacity are "
                "Non-Color.",
                "Iray's Glossy Roughness is the same number: 0 a mirror, 1 chalk.",
                "Some surfaces use Glossiness, which runs the other way. Put Shift + A > Color > Invert Color between the "
                "map and Roughness."],
         keys=[("Shift + A", "(node editor) add a node"), ("Drag", "connect two sockets")],
         actions=[("Save the Maps", "FILE_IMAGE", save_maps)],
         note="Skin that looks like plastic is nearly always too smooth: try Roughness 0.4 to 0.6 on a face, a little "
              "less on the nose and lips.",
         slow=True, do=page(ROUGH)),
    dict(title="Bump and normal maps",
         goal="These fake relief: the surface stays flat, but takes the light as if it had pebbles and creases. "
              "Layfigure brings normal maps, not bump maps, so this is the one you will add most often.",
         steps=["Add an Image Texture with swatch_leather_bump.png, Color Space Non-Color.",
                "Shift + A > Displacement > Bump. Drag the image's Color to its Height, and its Normal to the Principled BSDF's "
                "Normal.",
                f"Distance {RELIEF} m: how high the relief is, 1.5 mm here. Strength {STRENGTH}: how much of it you see.",
                "Iray's numbers do not carry over. Set Distance to the real height first (pores 0.0002 m, knitting 0.002 "
                "m), then Strength by eye.",
                "Both a normal and a bump map? Normal Map node (same menu) into the Bump node's own Normal input, Bump into the "
                "BSDF: they add up.",
                "Look at the ball. Hardly any difference? That is the light's doing: next page."],
         keys=[("Shift + A", "(node editor) add a node"), ("Drag", "connect two sockets")],
         actions=[("Save the Maps", "FILE_IMAGE", save_maps)],
         note="Do the pebbles look like dents? For a bump map, tick Invert on the Bump node. A normal map made for "
              "DirectX needs its green channel turned over.",
         slow=True, do=page(BUMP)),
    dict(title="Raking light",
         goal="Relief is only visible where light crosses it at a slant. Move the same light to the side, and the leather "
              "stands out, and so do her pores.",
         steps=["Click Swatch Light. Keep an eye on the ball in Rendered view.",
                f"Move it round to the side: Location {sl._xyz(sl._at(RAKE_AT))}. Power {RAKE_POWER:g} W, as it lights "
                "less of what you see.",
                "Light beside the camera fills every crease and flattens texture. Light from the side leaves each crease "
                "in shadow.",
                "So before you raise a Bump Strength, move the light. Too strong a bump looks like tree bark as soon as "
                "the light changes.",
                "The other way round: to hide skin texture, light from near the camera with a big soft light."],
         keys=[("Click", "select"), ("G", "move"), ("Z", "shading menu: Rendered")],
         note="Size counts too. A small light shows more texture than a big one, as its shadows are crisper: cloth and "
              "leather like 0.2 to 0.4 m, faces 1 m and more.",
         slow=True, do=page(RAKE)),
    dict(title="Metal needs something to reflect",
         goal="Metal has no colour of its own to light up: it shows its surroundings. In an empty dark studio, gold is "
              "black. Give it something to see.",
         steps=[f"Shift + D the ball, G, Z: Location {_spot(METAL)}. F2: Swatch Metal. Give it a new material: an orange "
                "gold Base Color, Metallic 1, Roughness 0.18.",
                "Metallic is Iray's Metallic Weight: 1 for metal, 0 for everything else. In between only for dusty or "
                "worn edges, from a map.",
                f"Shift + A > Light > Area, F2: Swatch Reflector. Location {sl._xyz(sl._at(CARD_AT))}, Power "
                f"{CARD_POWER:g} W, Shape Rectangle, Size {CARD_SIZE[0]} by {CARD_SIZE[1]} m, Track To on her head.",
                "Its long bright streak is what makes the ball look like metal. Move it about and watch the streak, not "
                "the ball.",
                "Scratched or brushed? A roughness map does more than any colour. Anisotropic stretches the highlight."],
         keys=[("Shift + D", "duplicate"), ("G", "move"), ("Z", "(while moving) only up and down"),
               ("Shift + A", "add menu"), ("F2", "rename")],
         note="For jewellery, buckles and eyes, a sky photo in the World (the Iray tutorial's dome) gives the richest "
              "reflections, even at Strength 0.2.",
         slow=True, do=page(METALS)),
    dict(title="Top coat and dual lobe",
         goal="Lacquer, wet skin, patent leather: a smooth, clear layer over a rougher one, so two highlights at once. "
              "Iray has Top Coat and Dual Lobe Specular for it; Blender has Coat.",
         steps=[f"Shift + D the ball again: Location {_spot(COAT)}. F2: Swatch Coat. New material: a dark red Base Color, "
                "Roughness 0.55.",
                "Open Coat in the Principled BSDF: Weight 1 (Iray's Top Coat Weight), Roughness 0.04 (Top Coat Roughness).",
                "You see a sharp highlight on top of a soft one. Set Weight to 0 and back to see what it adds.",
                "Dual Lobe, on many DAZ skins, is the same idea: the rougher lobe goes into Roughness, the sharper one "
                "into Coat Roughness, and Coat Weight takes the place of Dual Lobe Reflectivity.",
                "For skin, keep Coat Weight low: 0.1 to 0.3 on a face, 1 only on lips or when she is wet."],
         keys=[("Shift + D", "duplicate"), ("F2", "rename"), ("Z", "shading menu: Rendered")],
         note="Coat has a Normal of its own: leave it empty, and the lacquer stays smooth over a bumpy base. Velvet and "
              "fuzz are Sheen, not Coat.",
         slow=True, do=page(COATS)),
    dict(title="Cutout opacity: lace",
         goal="Lace, lashes, leaves and torn cloth are flat pieces with holes cut by a map: Iray's Cutout Opacity, "
              "Blender's Alpha.",
         steps=[f"Shift + A > Mesh > Plane, turned upright (R, X, 90), {LACE_W} by {LACE_H} m, at Location {_spot(LACE)}. "
                "F2: Swatch Lace. New material, cream, Roughness 0.9.",
                "Add an Image Texture with swatch_lace_cutout.png, Color Space Non-Color, its Color into Alpha. White is "
                "cloth, black is a hole.",
                "In Cycles that is all. In EEVEE, if see-through parts sort wrongly, set Material tab > Settings > Render "
                "Method to Dithered.",
                "Every layer light has to pass costs a little time. Holes turning black? Raise Render tab > "
                "Light Paths > Max Bounces > Transparent (8 is usual; hair and lace may need 16 or more).",
                "Glass and water are not cutouts: for them use Transmission Weight 1, Iray's Refraction Weight."],
         keys=[("Shift + A", "add menu"), ("R", "rotate"), ("X", "(while rotating) round the X axis"), ("F2", "rename"),
               ("Drag", "connect two sockets")],
         actions=[("Save the Maps", "FILE_IMAGE", save_maps)],
         note="Grey in a cutout map is half see-through. Thin cloth that glows with light behind it (Iray's Translucency "
              "with Thin Walled) is something else: mix in a Translucent BSDF with a Mix Shader.",
         slow=True, do=page(CUTOUT)),
    dict(title="Put it to use",
         goal="Render the test bench, then take one thing you learned to your own character's clothes or skin.",
         steps=["Press F12 (render): skin, leather, metal, lacquer and lace in the same light.",
                "Pick a piece of clothing that looks flat. Find its bump map: in DAZ Studio's Surfaces pane, or beside its "
                "other maps in the library's Runtime/Textures folder.",
                "Add it as on the bump page: Image Texture, Non-Color, Bump, Normal.",
                "Rake a light over it, set Distance, then Strength. Then move the light back where it was.",
                "Skin: subsurface scattering is in From Iray to Cycles. Add a Coat of 0.1 to 0.3 for a healthy shine."],
         keys=[("F12", "render"), ("F11", "show the last render"), ("Shift + Alt + S", "(render window) save as"),
               ("Shift + A", "add menu, also in the node editor"), ("Drag", "connect two sockets"),
               ("Shift + D", "duplicate"), ("Z", "shading menu: Rendered"), ("Numpad 0", "camera view")],
         note="Work in this order: the light, the roughness, the relief, and the colour last. Most textures that look "
              "wrong are fine, and wrongly lit.",
         slow=True, do=page(RENDER)),
]
