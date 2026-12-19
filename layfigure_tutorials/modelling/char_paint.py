"""UVs, painting and a normal map: Pip unwrapped along seams, painted (clothes, a face), and the sculpt's detail baked.

Teaches: marking seams (edge select, Alt + click loops, Ctrl + click paths, Ctrl + E > Mark Seam); U > Unwrap (Angle
Based, Minimum Stretch) in the UV Editing workspace; checking stretch with a UV Grid image and UV Stretch; a paint image
from Texture Paint's Texture Slots (+ Base Color); painting with brush colour, radius and strength, X symmetry, face
selection masking (Paint Mask); saving or packing a painted image; baking a normal map from the sculpt with Cycles
(Bake Type Normal, Selected to Active, Extrusion, Max Ray Distance) into a Non-Color image, and a Normal Map node.

Pip's surface is the layer pip_surface of character.pip: surface(o, stage) gives a freshly built body the UVs, the
material and the images as they are at the end of page `stage`. Do It for Me paints by rasterising Pip's UV triangles
into the image, each texel coloured from the face it lies on (shirt, trousers, shoes: the same faces the steps select)
and from where it is on the body (cheeks, a mouth, brows, buttons: where the sculpt has them). The bake is Cycles'
own, from Pip Sculpt. Both are kept per session (they never change), so pages and other tutorials stay quick.
"""
import os

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

from . import char_sculpt as cs
from . import character as ch
from . import kit

KEY = "char_paint"
TITLE = "7. UVs, painting and a normal map"
OBJECTS = ["Pip"]

# what each page adds (the page numbers)
RINGS, LINES, UNWRAP, GRID, IMAGE, CLOTHES, FACE, SAVE, BAKE, NORMAL, LAST = 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12
SIZE = 1024                     # the images, pixels square
MATERIAL = "Pip Paint"
GRID_IMAGE, COLOUR, NORMAL_IMAGE = "Pip UV Grid", "Pip Colour", "Pip Normal"
EXTRUSION, RAY = 0.03, 0.06     # the bake's Extrusion and Max Ray Distance, metres

# the pieces of Pip (the UV islands), by where a face's middle is
NECK_Z = 0.79                   # above: the head and neck
LIMB_X = 0.185                  # further out: the arms
WRIST_X = 0.43                  # further out: the hands (the wrist ring)
LEG_Z = 0.395                   # below: the legs
ANKLE_Z = 0.10                  # below: the feet (the ankle ring)
SLEEVE_RING = 0.31              # the arm's second ring: the sleeves end here
# colours (linear), and what each piece is painted
SKIN, SHIRT, TROUSERS, SHOES = 0, 1, 2, 3
COLOURS = {SKIN: ch.SKIN, SHIRT: kit.PALETTE["Sky"][0], TROUSERS: kit.PALETTE["Navy"][0],
           SHOES: kit.PALETTE["Coral"][0]}
CHEEKS = kit.PALETTE["Pink"][0]
LIPS = (0.30, 0.04, 0.05)
BROWS = (0.12, 0.05, 0.02)
BUTTON = kit.PALETTE["Warm White"][0]

_page = 0                       # the page whose Do It for Me is running (it paints and bakes; others reuse)
_cache = {}                     # UVs, painted and baked pixels, worked out once per session


# -- seams and UVs ----------------------------------------------------------------------------------------------
def part(c):
    """Which piece of Pip a face with its middle at `c` belongs to."""
    side = "L" if c[0] > 0 else "R"
    if c[2] > NECK_Z:
        return "head"
    if abs(c[0]) > LIMB_X and c[2] > 0.5:
        return ("hand." if abs(c[0]) > WRIST_X else "arm.") + side
    if c[2] < LEG_Z:
        return ("foot." if c[2] < ANKLE_Z else "leg.") + side
    return "torso"


def piece(c):
    """What a face with its middle at `c` is painted: skin, the shirt, the trousers or the shoes."""
    p = part(c)
    if p.startswith("arm"):
        return SHIRT if abs(c[0]) < SLEEVE_RING else SKIN
    if p == "torso":
        return SHIRT if c[2] > cs.HEM_Z else TROUSERS
    return {"leg": TROUSERS, "foot": SHOES}.get(p[:-2], SKIN)


def _centres(me):
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    return co, [co[list(p.vertices)].mean(axis=0) for p in me.polygons]


def seam_edges(me, stage):
    """The edges marked as seams at the end of page `stage`: the rings where the pieces meet (page 2), then the lines
    that open each piece out flat (page 3)."""
    co, centres = _centres(me)
    parts = [part(c) for c in centres]
    faces = {}
    for p in me.polygons:
        for k in p.edge_keys:
            faces.setdefault(k, set()).add(parts[p.index])
    out = []
    for e in me.edges:
        ps = faces.get(e.key, set())
        if len(ps) > 1:
            out.append(e.index)
            continue
        if stage < LINES or len(ps) != 1:
            continue
        p = next(iter(ps))
        a, b = co[e.vertices[0]], co[e.vertices[1]]
        both = lambda test: test(a) and test(b)
        if ((p == "head" and both(lambda v: abs(v[0]) < 1e-4 and v[1] > ch.NECK_Y - 1e-4))     # up the back of the head
                or (p == "torso" and both(lambda v: abs(v[0]) < 1e-4 and v[1] > -1e-4))     # down the back
                or (p[:-2] == "arm" and both(lambda v: abs(v[1]) < 1e-4 and v[2] < ch.ARM_Z - 0.03))  # under the arm
                or (p[:-2] == "leg" and both(lambda v: abs(v[1]) < 1e-4 and abs(v[0]) < ch.LEG_X - 0.03))):  # inside
            out.append(e.index)
    return out


def _mark(o, stage):
    me = o.data
    seams = np.zeros(len(me.edges), bool)
    seams[seam_edges(me, stage)] = True
    me.edges.foreach_set("use_seam", seams)
    me.update()
    return seams


def _loop_keys(me):
    """Each face corner by where it is (its face's middle and its vertex, to 0.1 mm): Pip's faces can come out of the
    body tutorial's builder in a different order each time, so UVs are matched by place, not by index."""
    co, centres = _centres(me)
    loops = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", loops)
    owner = np.repeat(np.arange(len(me.polygons)), [len(p.vertices) for p in me.polygons])
    keys = np.round(np.hstack([np.asarray(centres)[owner], co[loops]]) * 1e4).astype(np.int64)
    return [tuple(k) for k in keys]


def _unwrap(me):
    """U > Unwrap Minimum Stretch (everything selected) on a copy of `me` with its faces in a fixed order, so the
    islands land in the same places every time. Returns {face corner key: uv}."""
    co, centres = _centres(me)
    vorder = np.lexsort(np.round(co * 1e5).T[::-1])
    new_index = np.empty(len(vorder), np.int64)
    new_index[vorder] = np.arange(len(vorder))
    faces = []
    for p in sorted(me.polygons, key=lambda p: tuple(np.round(centres[p.index] * 1e5))):
        f = [int(new_index[v]) for v in p.vertices]
        k = f.index(min(f))
        faces.append(f[k:] + f[:k])
    tmp_me = bpy.data.meshes.new(ch.BODY + " (unwrap)")
    tmp_me.from_pydata(co[vorder].tolist(), [], faces)
    tmp_me.update()
    seams = np.zeros(len(tmp_me.edges), bool)
    seams[seam_edges(tmp_me, LAST)] = True
    tmp_me.edges.foreach_set("use_seam", seams)
    tmp_me.uv_layers.new(name="UVMap")
    tmp = bpy.data.objects.new(ch.BODY + " (unwrap)", tmp_me)
    bpy.context.scene.collection.objects.link(tmp)
    vl = bpy.context.view_layer
    active, selected = vl.objects.active, [x for x in vl.objects if x.select_get()]
    try:
        for x in vl.objects:
            x.select_set(False)
        tmp.select_set(True)
        vl.objects.active = tmp
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.unwrap(method="MINIMUM_STRETCH", margin=0.02)
        bpy.ops.object.mode_set(mode="OBJECT")
        uv = np.empty(len(tmp_me.loops) * 2)
        tmp_me.uv_layers.active.data.foreach_get("uv", uv)
        table = dict(zip(_loop_keys(tmp_me), uv.reshape(-1, 2)))
    finally:
        bpy.data.objects.remove(tmp)
        bpy.data.meshes.remove(tmp_me)
        for x in vl.objects:
            x.select_set(x in selected)
        vl.objects.active = active
    return table


def _uvs(o):
    """Pip's UVs, as U > Unwrap Minimum Stretch gives them with all the seams (worked out once a session)."""
    me = o.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    keys = _loop_keys(me)
    table = _cache.get("uv")
    if table is None or any(k not in table for k in keys):
        table = _cache["uv"] = _unwrap(me)
    me.uv_layers.active.data.foreach_set("uv", np.array([table[k] for k in keys]).ravel())
    me.update()                                   # (so the smoothed, evaluated mesh gets them too)


# -- images ---------------------------------------------------------------------------------------------------------
def srgb(c):
    c = np.clip(np.asarray(c, dtype=np.float64), 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def _image(name, colour_space="sRGB"):
    """Our image `name`, SIZE square, made if missing. Returns (image, made now)."""
    img = kit.ours(bpy.data.images, name)
    if img is not None and tuple(img.size) == (SIZE, SIZE):
        return img, False
    if img is not None:
        bpy.data.images.remove(img)
    img = kit.new_data(bpy.data.images, name, SIZE, SIZE, alpha=False)
    img.colorspace_settings.name = colour_space
    return img, True


def _grid():
    img, _new = _image(GRID_IMAGE)
    if img.source == "GENERATED" and img.generated_type != "UV_GRID":
        img.generated_type = "UV_GRID"
    return img


def _set_pixels(img, rgb):
    px = np.ones((SIZE, SIZE, 4), np.float32)
    px[..., :3] = rgb
    img.pixels.foreach_set(px.ravel())
    img.update()


def _evaluated(o):
    """Pip's smoothed surface (the Subdivision Surface as it renders) as triangles: positions, UVs, the cage face each
    triangle comes from."""
    bpy.context.view_layer.update()
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    tv = np.empty(n * 3, np.int32)
    tl = np.empty(n * 3, np.int32)
    tp = np.empty(n, np.int32)
    me.loop_triangles.foreach_get("vertices", tv)
    me.loop_triangles.foreach_get("loops", tl)
    me.loop_triangles.foreach_get("polygon_index", tp)
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers.active.data.foreach_get("uv", uv)
    sub = len(me.polygons) // len(o.data.polygons)          # (each cage quad became `sub` quads, in order)
    ev.to_mesh_clear()
    return co.reshape(-1, 3)[tv].reshape(n, 3, 3), uv.reshape(-1, 2)[tl].reshape(n, 3, 2), tp // sub


def rasterise(tris, uvs, colour):
    """Fill an image (SIZE x SIZE x 3, rows from the bottom) from triangles: each texel inside a triangle's UVs gets
    colour(triangle indices, 3D points) of the point on the triangle there. Then the colours bleed 8 texels out past
    the islands' edges, so the seams do not show."""
    rgb = np.zeros((SIZE, SIZE, 3))
    done = np.zeros((SIZE, SIZE), bool)
    u = uvs * SIZE - 0.5                                    # texel centres on whole numbers
    lo = np.floor(u.min(axis=1)).astype(int)
    ext = (np.ceil(u.max(axis=1)).astype(int) - lo).max(axis=1) + 1
    a, b, c = u[:, 0], u[:, 1], u[:, 2]
    v0, v1 = b - a, c - a
    d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
    den = d00 * d11 - d01 * d01
    prev = 0
    for k in (4, 8, 16, 32, 64, 128, 256, 1024):
        sel = np.nonzero((ext > prev) & (ext <= k) & (np.abs(den) > 1e-12))[0]
        prev = k
        if not len(sel):
            continue
        gy, gx = np.mgrid[0:k, 0:k]
        px = lo[sel, 0][:, None] + gx.ravel()[None, :]
        py = lo[sel, 1][:, None] + gy.ravel()[None, :]
        w2x, w2y = px - a[sel, 0][:, None], py - a[sel, 1][:, None]
        d20 = w2x * v0[sel, 0][:, None] + w2y * v0[sel, 1][:, None]
        d21 = w2x * v1[sel, 0][:, None] + w2y * v1[sel, 1][:, None]
        lb = (d11[sel][:, None] * d20 - d01[sel][:, None] * d21) / den[sel][:, None]
        lc = (d00[sel][:, None] * d21 - d01[sel][:, None] * d20) / den[sel][:, None]
        la = 1 - lb - lc
        inside = (la > -1e-6) & (lb > -1e-6) & (lc > -1e-6) & (px >= 0) & (px < SIZE) & (py >= 0) & (py < SIZE)
        ti, gi = np.nonzero(inside)
        t = sel[ti]
        p = (tris[t, 0] * la[ti, gi][:, None] + tris[t, 1] * lb[ti, gi][:, None] + tris[t, 2] * lc[ti, gi][:, None])
        rgb[py[ti, gi], px[ti, gi]] = colour(t, p)
        done[py[ti, gi], px[ti, gi]] = True
    for _ in range(8):
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            src = np.roll(done, (dy, dx), axis=(0, 1))
            take = src & ~done
            rgb[take] = np.roll(rgb, (dy, dx), axis=(0, 1))[take]
            done |= take
    rgb[~done] = COLOURS[SKIN]
    for axis in (0, 1):                                     # a slight blur: no stair steps along the edges
        rgb = (np.roll(rgb, 1, axis) + 2 * rgb + np.roll(rgb, -1, axis)) / 4
    return rgb


def _strokes(o):
    """The sculpt's face and buttons, as points on Pip's own surface (seen from the front, as the sculpt placed
    them)."""
    tris, _uv, _f = _evaluated(o)
    corners = np.arange(len(tris) * 3).reshape(-1, 3).tolist()
    tree = BVHTree.FromPolygons([tuple(v) for v in tris.reshape(-1, 3)], corners)
    f = lambda x, z: np.array(cs.on_surface(tree, x, z))
    brows = [[f(s * x, z) for x, z in cs.BROW] for s in (1, -1)]
    return dict(brows=brows, mouth=[f(x, z) for x, z in cs.MOUTH], buttons=[f(0.0, z) for z in cs.BUTTONS],
                cheeks=[f(s * cs.CHEEK[0], cs.CHEEK[1]) for s in (1, -1)])


def _distance(p, pts):
    best = np.full(len(p), 1e9)
    pts = np.asarray(pts)
    if len(pts) == 1:
        return np.linalg.norm(p - pts[0], axis=1)
    for a, b in zip(pts[:-1], pts[1:]):
        d = b - a
        t = np.clip((p - a) @ d / max(d @ d, 1e-12), 0, 1)
        best = np.minimum(best, np.linalg.norm(p - (a + t[:, None] * d), axis=1))
    return best


def colours(o, stage):
    """The painted image's colours (sRGB, SIZE x SIZE x 3) at the end of page `stage`: Pip's skin colour all over
    (page 6), the clothes (page 7), then a face and buttons (page 8)."""
    want = IMAGE if stage < CLOTHES else CLOTHES if stage < FACE else FACE
    if ("paint", want) in _cache:
        return _cache["paint", want]
    if want == IMAGE:
        rgb = np.broadcast_to(srgb(COLOURS[SKIN]), (SIZE, SIZE, 3)).copy()
        _cache["paint", want] = rgb
        return rgb
    tris, uvs, faces = _evaluated(o)
    _co, centres = _centres(o.data)
    pieces = np.array([piece(c) for c in centres])[faces]
    table = np.array([COLOURS[k] for k in (SKIN, SHIRT, TROUSERS, SHOES)])
    marks = _strokes(o) if want >= FACE else None

    def colour(t, p):
        c = table[pieces[t]]
        if marks is None:
            return c
        blend = lambda c, mask, to: c + (np.asarray(to) - c) * np.clip(mask, 0, 1)[:, None]
        for cheek in marks["cheeks"]:
            c = blend(c, 0.55 * cs.Clay.soft(np.linalg.norm(p - cheek, axis=1) / 0.032), CHEEKS)
        edge = lambda d, r: np.clip((r - d) / 0.0012, 0, 1)        # a brush's edge, about a millimetre soft
        c = blend(c, edge(_distance(p, marks["mouth"]), 0.0042), LIPS)
        for brow in marks["brows"]:
            c = blend(c, edge(_distance(p, brow), 0.0055), BROWS)
        for button in marks["buttons"]:
            c = blend(c, edge(np.linalg.norm(p - button, axis=1), 0.0105), BUTTON)
        return c
    rgb = srgb(rasterise(tris, uvs, colour))
    _cache["paint", want] = rgb
    return rgb


# -- the material and the bake ----------------------------------------------------------------------------------
def material(stage):
    """Our Pip Paint material as it is at the end of page `stage`: a UV Grid image in its Base Color (page 5), then
    the painted image (page 6), then the baked normal map beside it (page 10), wired through a Normal Map node (11).
    An image of yours in one of its Image Texture nodes is kept (see kit.keep_unused)."""
    m = kit.ours(bpy.data.materials, MATERIAL) or kit.material(MATERIAL, colour=ch.SKIN, roughness=0.55)
    m.use_nodes = True
    nt = m.node_tree
    yours = [n.image for n in nt.nodes if getattr(n, "image", None) is not None and not kit.mine(n.image)]
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (300, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (0, 0)
    bsdf.inputs["Roughness"].default_value = 0.55
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-420, 120)
    if stage < IMAGE:
        tex.name = tex.label = GRID_IMAGE
        tex.image = _grid()
    else:
        tex.name = tex.label = COLOUR
        tex.image = _image(COLOUR)[0]
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.nodes.active = tex
    normal = None
    if stage >= BAKE:
        normal = nt.nodes.new("ShaderNodeTexImage")
        normal.name = normal.label = NORMAL_IMAGE
        normal.location = (-620, -260)
        normal.image = _image(NORMAL_IMAGE, "Non-Color")[0]
        if stage == BAKE:
            nt.nodes.active = normal              # (a bake writes into the active Image Texture node)
    if stage >= NORMAL:
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.location = (-300, -260)
        nm.space = "TANGENT"
        nm.uv_map = "UVMap"
        nt.links.new(normal.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    for img in yours:
        kit.keep_unused(img, f"the {m.name} material", "Shader Editor: the Image Texture node's browse button")
    return m, normal


def _bake_settings(scene):
    """Render Properties > Bake, as the bake page sets it."""
    scene.cycles.bake_type = "NORMAL"
    bk = scene.render.bake
    bk.normal_space, bk.target, bk.use_clear, bk.margin = "TANGENT", "IMAGE_TEXTURES", True, 16
    bk.use_selected_to_active, bk.use_cage = True, False
    bk.cage_extrusion, bk.max_ray_distance = EXTRUSION, RAY


def _source():
    """What bake() bakes from, and the key its bake is kept under for the session: (Pip Sculpt, "ours") for our
    finished sculpt, (Pip Sculpt, None) for any other, (None, "ours") when there is none in the view layer (the
    finished one is then made for the bake). Pip Sculpt is taken out of Edit Mode and Sculpt Mode first: in Edit Mode
    Blender leaves out its Multires levels (see character.out_of_mode)."""
    s = bpy.data.objects.get(cs.NAME)
    if s is None or s.type != "MESH" or s.name not in bpy.context.view_layer.objects:
        return None, "ours"
    ch.out_of_mode(s)
    return s, ("ours" if cs.finished(s) else None)


def ready(stage):
    """Before character.pip takes the old Pip apart: can the surface at the end of page `stage` be made? Not when its
    normal map is to be baked (not baked yet, or this is the bake page) with the Cycles add-on switched off and no bake
    kept for the session: the error says so, and Pip stays as it was."""
    if stage < BAKE or hasattr(bpy.context.scene, "cycles"):
        return
    img = kit.ours(bpy.data.images, NORMAL_IMAGE)
    if _page != BAKE and img is not None and tuple(img.size) == (SIZE, SIZE) and img.get("pip_bake") is not None:
        return                                    # (baked already: used as it is)
    _s, key = _source()
    if key and ("normal", key) in _cache:
        return
    raise RuntimeError("the bake needs Cycles, and its add-on is switched off: tick Cycles Render Engine in Edit > "
                       "Preferences > Add-ons")


def bake(o, img):
    """Bake Pip Sculpt's detail onto Pip `o` as a tangent-space normal map in `img` (Cycles, Selected to Active, the
    sculpt moved onto Pip for the bake and put back after). Without a Pip Sculpt, the finished one is made for the
    bake and removed again; our finished sculpt always bakes the same, so that bake is kept for the session. What is
    switched off on Pip, the sculpt or their collections is on for the bake (see character.at_hand)."""
    vl = bpy.context.view_layer
    s, key = _source()
    if key and ("normal", key) in _cache:
        img.pixels.foreach_set(_cache["normal", key])
        img.update()
        return img
    temp = None
    if s is None:
        temp = s = cs.make(cs.LAST, cs.NAME + " (bake)")
    scene = bpy.context.scene
    r, cy, bk = scene.render, scene.cycles, scene.render.bake
    keep = (r.engine, cy.samples, cy.device, cy.bake_type,
            {k: getattr(bk, k) for k in ("use_selected_to_active", "cage_extrusion", "max_ray_distance", "use_cage",
                                         "normal_space", "target", "margin", "use_clear")})
    active, selected = vl.objects.active, [x for x in vl.objects if x.select_get()]
    where = s.matrix_world.copy()
    nt = o.active_material.node_tree
    target = next(n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image == img)
    was_active = nt.nodes.active
    try:
        with ch.at_hand(s, o):
            nt.nodes.active = target              # (the bake writes into the active Image Texture node)
            r.engine = "CYCLES"
            cy.samples, cy.device = 4, "CPU"
            _bake_settings(scene)
            s.matrix_world = o.matrix_world
            for x in vl.objects:
                x.select_set(False)
            for x in (s, o):
                x.select_set(True)
            vl.objects.active = o
            bpy.ops.object.bake(type="NORMAL", use_selected_to_active=True, cage_extrusion=EXTRUSION,
                                max_ray_distance=RAY, normal_space="TANGENT", target="IMAGE_TEXTURES", margin=16,
                                use_clear=True)
    finally:
        nt.nodes.active = was_active
        s.matrix_world = where
        r.engine, cy.samples, cy.device, cy.bake_type = keep[:4]
        for k, v in keep[4].items():
            setattr(bk, k, v)
        for x in vl.objects:
            x.select_set(x in selected)
        vl.objects.active = active
        if temp is not None:
            kit.remove_tree(temp)
    if key:
        px = np.empty(SIZE * SIZE * 4, np.float32)
        img.pixels.foreach_get(px)
        _cache["normal", key] = px
    return img


# -- the surface on Pip -----------------------------------------------------------------------------------------
def surface(o, stage):
    """Called by character.pip on a freshly built, finished body: give it the paint tutorial's surface as it is at
    the end of page `stage` (seams, UVs, the material, the painted image, the normal map). Images of ours that are
    already there are used as they are; on this tutorial's own pages (and when they are missing) they are painted
    or baked again."""
    if stage < RINGS:
        return o
    _mark(o, stage)
    if stage < UNWRAP:
        return o
    _uvs(o)
    if stage < GRID:
        return o
    m, normal = material(stage)
    kit.paint(o, m)
    if stage >= IMAGE:
        img = m.node_tree.nodes[COLOUR].image
        want = IMAGE if stage < CLOTHES else CLOTHES if stage < FACE else FACE
        fresh = img.get("pip_paint") is None or (_page and img.get("pip_paint") != want)
        if fresh:
            _set_pixels(img, colours(o, stage))
            img["pip_paint"] = want
        if stage >= SAVE and (fresh or img.packed_file is None):
            _pack(img)                            # (Image > Pack: kept inside the .blend file)
    if normal is not None:
        img = normal.image
        if img.get("pip_bake") is None or _page == BAKE:
            bake(o, img)
            img["pip_bake"] = 1
            _pack(img)
    return o


def _pack(img):
    """Image > Pack. Blender packs an unchanged image from its file, so when the image has no file (a saved PNG
    deleted since), its pixels are set again first: then the pixels it shows are packed."""
    if not img.is_dirty and not os.path.isfile(img.filepath_from_user()):
        px = np.empty(len(img.pixels), np.float32)
        img.pixels.foreach_get(px)
        img.pixels.foreach_set(px)
    img.pack()


# -- the pages -------------------------------------------------------------------------------------------------
def page(stage):
    def do():
        global _page
        _page = stage
        try:
            if stage >= BAKE:                     # (the sculpt is worked on and baked from: see _source)
                ch.out_of_mode(bpy.data.objects.get(cs.NAME))
            ready(stage)                          # (a bake that cannot be done fails before anything is made)
            if stage >= BAKE:
                cs.final()                        # (the sculpt to bake from: built if missing)
            o = ch.pip(stage=ch.FINAL, surface=stage)
        finally:
            _page = 0
        if stage >= BAKE and hasattr(bpy.context.scene, "cycles"):
            _bake_settings(bpy.context.scene)     # (Render Properties > Bake as the page sets it, to look at)
        sculpt = bpy.data.objects.get(cs.NAME)
        if stage >= LAST and kit.mine(sculpt):
            kit.hide(sculpt)
        if stage in (RINGS, LINES):
            kit.edit_select(o, edges=seam_edges(o.data, stage), mode="EDGE")
        elif stage == UNWRAP:
            kit.edit_select(o, faces=range(len(o.data.polygons)))
        else:
            kit.show(o)
            if IMAGE <= stage <= FACE:
                bpy.context.scene.tool_settings.image_paint.mode = "MATERIAL"
                bpy.ops.object.mode_set(mode="TEXTURE_PAINT")
        if stage == GRID:
            kit.shading("SOLID", "TEXTURE")
        elif stage >= NORMAL:
            kit.shading("MATERIAL")
    return do


def save_colour():
    img = kit.ours(bpy.data.images, COLOUR)
    if img is None:
        kit.say(f"There is no painted image of ours yet: click Do It for Me on page {IMAGE} "
                f"({PAGES[IMAGE - 1]['title']}) first. To save one you painted yourself, use "
                "Image > Save As (Shift + Alt + S) in the image editor.")
        return
    kit.save_image(img, "pip_colour.png", folder="Pip", copy=False)


def save_normal():
    img = kit.ours(bpy.data.images, NORMAL_IMAGE)
    if img is None:
        kit.say("There is no baked normal map of ours yet: click Do It for Me on this page first. To save one you "
                "baked yourself, use Image > Save As (Shift + Alt + S) in the image editor.")
        return
    kit.save_image(img, "pip_normal.png", folder="Pip", copy=False)


def final():
    o = bpy.data.objects.get(ch.BODY)
    if o is None or (kit.mine(o) and ch.layers(o)["surface"] < LAST):
        o = ch.pip(stage=ch.FINAL, surface=LAST)
    return [o] + [bpy.data.objects[n] for n in ch.EYES if n in bpy.data.objects]


def check():
    o = bpy.data.objects[ch.BODY]
    assert kit.mine(o) and ch.layers(o)["surface"] == LAST
    me = o.data
    seams = np.zeros(len(me.edges), bool)
    me.edges.foreach_get("use_seam", seams)
    assert seams.sum() == len(seam_edges(me, LAST)) > 80, seams.sum()
    # UVs: inside 0..1, and little stretch (each face's share of the UVs against its share of the surface)
    assert len(me.uv_layers) == 1
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    assert uv.min() >= 0.0 and uv.max() <= 1.0, (uv.min(), uv.max())
    co, _c = _centres(me)
    a3, a2 = [], []
    for p in me.polygons:
        q, t = co[list(p.vertices)], uv[list(p.loop_indices)]
        a3.append(np.linalg.norm(np.cross(q[2] - q[0], q[1] - q[3])) / 2)
        d1, d2 = t[2] - t[0], t[1] - t[3]
        a2.append(abs(d1[0] * d2[1] - d1[1] * d2[0]) / 2)
    ratio = (np.array(a2) / sum(a2)) / (np.array(a3) / sum(a3))
    assert np.mean(np.abs(np.log(ratio))) < 0.3 and sum(a2) > 0.4, (np.mean(np.abs(np.log(ratio))), sum(a2))
    # the material: the painted image in Base Color, the normal map through a Normal Map node
    m = me.materials[0]
    assert m.name.startswith(MATERIAL), m.name
    nodes = m.node_tree.nodes
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    assert bsdf.inputs["Base Color"].links[0].from_node.image.name.startswith(COLOUR)
    nm = bsdf.inputs["Normal"].links[0].from_node
    assert nm.type == "NORMAL_MAP" and nm.space == "TANGENT"
    normal = nm.inputs["Color"].links[0].from_node.image
    assert normal.colorspace_settings.name == "Non-Color" and tuple(normal.size) == (SIZE, SIZE)
    colour = bsdf.inputs["Base Color"].links[0].from_node.image
    assert tuple(colour.size) == (SIZE, SIZE) and colour.packed_file is not None
    # the painting: every colour of the clothes and the face is there, in sensible amounts
    px = np.empty(SIZE * SIZE * 4, np.float32)
    colour.pixels.foreach_get(px)
    px = px.reshape(-1, 4)[:, :3]
    for name, c, lo, hi in (("skin", COLOURS[SKIN], 0.05, 0.8), ("shirt", COLOURS[SHIRT], 0.05, 0.5),
                            ("trousers", COLOURS[TROUSERS], 0.05, 0.5), ("shoes", COLOURS[SHOES], 0.01, 0.3),
                            ("lips", LIPS, 1e-5, 0.01), ("brows", BROWS, 1e-5, 0.01), ("buttons", BUTTON, 1e-5, 0.01)):
        share = np.mean(np.abs(px - srgb(c)).max(axis=1) < 0.02)
        assert lo < share < hi, (name, share)
    # the normal map: mostly facing straight out (lilac), with the detail where the sculpt has it
    nx = np.empty(SIZE * SIZE * 4, np.float32)
    normal.pixels.foreach_get(nx)
    nx = nx.reshape(-1, 4)[:, :3]
    flat = np.abs(nx - (0.5, 0.5, 1.0)).max(axis=1) < 0.03
    assert 0.3 < flat.mean() < 0.97 and nx[:, 2].mean() > 0.8, (flat.mean(), nx[:, 2].mean())


PAGES = [
    dict(title="What you will make",
         goal="Pip, painted: a sky-blue shirt, navy trousers, coral shoes and a face with brows, cheeks and a smile. "
              "The sculpt's creases and buttons are baked on as a normal map, so a light mesh looks detailed.",
         steps=["You need Pip (part 1) and, for the bake, Pip Sculpt (part 6). Keep your scene, or start a new file "
                "(File > New > General): Do It for Me makes whatever is missing.",
                "Pip stays where it is, in the middle; Pip Sculpt stands 1.4 m to its left.",
                "The pictures you make here live inside Blender until you save them: page 9 shows how.",
                "The first pages are in Edit Mode: Tab turns it on and off, and 1, 2 and 3 pick vertex, edge or face "
                "select."],
         keys=[("Tab", "Edit Mode on / off"), ("1 / 2 / 3", "(Edit Mode) vertex / edge / face select"),
               ("Middle mouse drag", "orbit the view"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="Seams round the joins",
         goal="A UV map (Pip's skin laid out flat, like a sewing pattern) lets a flat picture wrap round it. Seams "
              "are where it is cut: first round the neck, shoulders, wrists, tops of the legs and ankles.",
         steps=["Select Pip, press Tab for Edit Mode and 2 for edge select.",
                "Alt + click an edge where the neck meets the shoulders: the ring round it is selected.",
                "Where a ring stops at a corner (a vertex with five edges), Ctrl + click an edge further round to "
                "carry it on.",
                "Shift + Alt + click to add the other rings: where each arm and each leg meets the body, and round "
                "each wrist and ankle. Nine rings in all.",
                "Press Ctrl + E (the Edge menu) > Mark Seam: the selected edges turn red."],
         keys=[("Tab", "Edit Mode"), ("2", "edge select"), ("Alt + click", "select a ring"),
               ("Ctrl + click", "add the shortest path to here"), ("Shift + Alt + click", "add a ring"),
               ("Ctrl + E", "edge menu: Mark Seam")],
         note="Seams go where nobody looks or where there is an edge anyway: round joins, under the arms, down the "
              "back. A picture can show a slight break along a seam, so keep them off the face.",
         mode="EDIT", do=page(RINGS)),
    dict(title="Seams that open each piece",
         goal="Each piece is still a closed tube or ball, and cannot lie flat until it has a cut along it. Cut each "
              "one where it is least seen.",
         steps=["Still in edge select: click the edge at the back of the neck, just above its ring. Ctrl + click an "
                "edge at the very top of the head.",
                "The shortest path between them is selected, up the back of the neck and head.",
                "Shift + click to start another path, and Ctrl + click to carry it on: down the middle of the back, "
                "from the neck to between the legs.",
                "The same along the underside of each arm, from the armpit to the wrist, and down the inside of each "
                "leg, from the top to the ankle.",
                "Press Ctrl + E > Mark Seam."],
         keys=[("Click", "select an edge"), ("Ctrl + click", "shortest path"), ("Shift + click", "add an edge"),
               ("Ctrl + E", "Mark Seam"), ("Ctrl + Z", "undo")],
         note="If a path takes a detour, press Ctrl + Z and Ctrl + click a nearer edge first. The path takes the "
              "fewest edges, which is not always the way you meant.",
         mode="EDIT", do=page(LINES)),
    dict(title="Unwrap",
         goal="Unwrapping flattens every piece along its seams into an island in the square of the UV map: ten islands "
              "for Pip.",
         steps=["Click the UV Editing tab at the top: the UV editor on the left, the 3D view with Pip in Edit Mode on "
                "the right.",
                "Hover over the 3D view, press A to select everything, then U (the UV menu) > Unwrap Minimum Stretch.",
                "In the panel that opens at the bottom left, set Margin to 0.02, so the islands keep a little apart.",
                "The UV editor shows ten islands: the head, the body, two arms, two hands, two legs and two feet.",
                "Try U > Unwrap Angle Based too and compare; then unwrap with Minimum Stretch again."],
         keys=[("A", "select all"), ("U", "UV menu: Unwrap")],
         note="If an island comes out folded or tangled, a seam is missing (a tube with no cut). Check the red lines "
              "and unwrap again.",
         mode="EDIT", do=page(UNWRAP)),
    dict(title="Check the stretch",
         goal="A test picture shows where the UVs are stretched: a grid whose squares should stay square on the body.",
         steps=["Hover over the UV editor and press Alt + N (Image > New). Name Pip UV Grid, Width and Height 1024, "
                "Generated Type UV Grid, OK.",
                "Properties editor > Material tab: click the copy button right of Pip Skin's name (two sheets) and "
                "rename the copy Pip Paint.",
                "Click the yellow dot beside Base Color > Image Texture, and pick Pip UV Grid in its image list.",
                "3D view: Viewport Shading drop-down (the arrow right of the four spheres) > Color: Texture. Squares "
                "of about the same size and shape all over mean good UVs.",
                "UV editor: Overlays drop-down > tick UV Stretch (Area). Blue is fine; green to red is stretched.",
                "Press Tab to go back to Object Mode."],
         keys=[("Alt + N", "(image editor) new image"), ("Tab", "Object Mode")],
         note="A little stretch on the hands and feet is normal. Big red patches mean a seam is missing nearby; long "
              "thin squares mean an island is squashed one way.",
         do=page(GRID)),
    dict(title="A paint image",
         goal="Make the image you will paint on: 1024 pixels square, filled with Pip's skin colour, in the material's "
              "Base Color.",
         steps=["Click the Texture Paint tab at the top: an image editor on the left, the 3D view in Texture Paint "
                "mode on the right. Elsewhere, Ctrl + Tab > Texture Paint does the same.",
                "In the 3D view's header, open Texture Slots. Mode: Material. Click + > Base Color.",
                "Name Pip Colour, Width and Height 1024, Color: Pip's skin colour (click the swatch, Hex F1BC9B), "
                "untick Alpha, OK.",
                "Pip turns skin-coloured again: the new image has taken the grid's place in Base Color."],
         keys=[("Ctrl + Tab", "mode pie: Texture Paint")],
         note="The + made an Image Texture node and plugged it into Base Color. The grid's node is still in Pip "
              "Paint, unplugged, if you want to check the UVs again.",
         mode="PAINT_TEXTURE", do=page(IMAGE)),
    dict(title="Paint the clothes",
         goal="Paint a shirt, trousers and shoes. A paint mask keeps the paint inside the faces you pick, so the edges "
              "run clean along Pip's rings, where the sculpt has its hems.",
         steps=["Mode menu (top left of the 3D view) > Edit Mode. Press 3 for face select, Alt + Z for X-ray and "
                "Numpad 1 for the front view.",
                "Press B (box select) and drag a box from the waist (the torso's second ring) up to the base of the "
                "neck. Make it wide enough to take the arms out to the sleeve line (the arm's second ring).",
                "Mode menu > Texture Paint. Press 1 (Paint Mask: the cube with one face lit, in the header right of "
                "the mode menu): only the selected faces take paint now.",
                "Pick Paint Hard in the asset shelf at the bottom (or Shift + Space). Click the colour swatch in the "
                "header and pick a sky blue; Strength 1.",
                "Press F for a big radius and paint over the whole shirt, turning round (middle mouse drag) to reach "
                "the back.",
                "The same for the trousers (Edit Mode: the faces from the waist to the ankle ring) in navy, and the "
                "shoes (the faces below the ankles) in coral. Press 1 to turn Paint Mask off again."],
         keys=[("3", "face select"), ("Alt + Z", "X-ray"), ("Numpad 1", "front view"), ("B", "box select"),
               ("Drag", "draw the box; paint"), ("1", "(Texture Paint) Paint Mask on / off"),
               ("Shift + Space", "brushes"), ("F", "brush radius"), ("Middle mouse drag", "orbit")],
         note="Use X-ray while selecting: without it, box select only takes the faces you can see, and the back of "
              "the shirt stays out.",
         mode="PAINT_TEXTURE", slow=True, do=page(CLOTHES)),
    dict(title="A face and buttons",
         goal="Paint the face on: rosy cheeks, a mouth along the sculpted smile, dark brows on the sculpted brows, and "
              "white buttons.",
         steps=["Press Numpad 1 and zoom in on the face (mouse wheel). Click X beside the mirror (butterfly) icon in "
                "the header, so each stroke is mirrored to the other side.",
                "Cheeks: Paint Soft, a pink colour, Strength about 0.3 (Shift + F), radius about 3 cm (F): a few dabs "
                "on one cheek.",
                "Mouth: Paint Hard, a dark red, a small radius (4 mm): one stroke from the middle of the smile to one "
                "corner. Look at Pip Sculpt for where.",
                "Brows: dark brown, the same small brush, one stroke along a brow.",
                "Buttons: warm white, a dab for each of the three down the middle of the shirt."],
         keys=[("Numpad 1", "front view"), ("Mouse wheel", "zoom"), ("Shift + F", "brush strength"),
               ("F", "brush radius"), ("Shift + X", "pick up the colour under the mouse"),
               ("X", "swap the two brush colours")],
         note="Shift + X picks up the colour under the mouse, and X swaps the brush's two colours: handy for going "
              "back and forth between two colours.",
         mode="PAINT_TEXTURE", slow=True, do=page(FACE)),
    dict(title="Save the painted image",
         goal="A painted image lives in Blender's memory until you save it. Quit without saving it and the painting "
              "is gone, even if you saved the .blend file.",
         steps=["The image editor (left, in Texture Paint) shows Pip Colour. Its menu reads * Image while there are "
                "unsaved changes.",
                "Hover over the image editor and press Shift + Alt + S (Image > Save As). Pick a folder, name it "
                "pip_colour.png and click Save As Image.",
                "Or keep it inside the .blend file: Image > Pack. A packed image travels with the file.",
                "Or click Save the Painted Image below: it writes pip_colour.png into the Pip folder of the "
                "tutorials' output folder (the Tutorials tab's Save in)."],
         keys=[("Shift + Alt + S", "(image editor) save as"), ("Alt + S", "(image editor) save"),
               ("Ctrl + S", "save the .blend")],
         note="After the first save, Alt + S over the image editor (Image > Save) saves the image again. Ctrl + S "
              "saves only the .blend file.",
         actions=[("Save the Painted Image", "IMAGE_DATA", save_colour)],
         do=page(SAVE)),
    dict(title="Bake the sculpt's detail",
         goal="A normal map is a picture of which way the surface faces at every point. Baked from the sculpt, it lets "
              "Pip's light mesh catch the light as if it had every crease, button and fold.",
         steps=["Properties editor > Render tab (the back of a camera) > Render Engine: Cycles. Sampling > Render > "
                "Max Samples: 16 (plenty for a bake; raise it again before you render a picture).",
                "Click the Shading tab and select Pip. In the node editor, press Shift + A (add a node) > Texture > "
                "Image Texture, then New: Name Pip Normal, 1024 x 1024, untick Alpha, OK. Set its Color Space to "
                "Non-Color.",
                "Leave the node unplugged but selected: a bake writes into the selected image node. Move Pip Sculpt "
                "onto Pip: select it, then N > Item tab > Location X 0.",
                "If Pip is posed, set Pip Rig's Object Data tab > Pose to Rest Position first. In the Outliner, click "
                "Pip Sculpt, then Ctrl + click Pip: Pip, the active one, receives the bake.",
                "Render tab > Bake: Bake Type Normal, Space Tangent (relative to the surface). Tick Selected to "
                "Active; Extrusion 0.03 m, Max Ray Distance 0.06 m. Click Bake.",
                "When it is done, set Pip Sculpt's Location X back to 1.4. The new image is unsaved: save it as on "
                "the last page, or click Save the Normal Map below."],
         keys=[("Click", "select an object"), ("Shift + A", "(node editor) add a node"), ("N", "sidebar: Item"),
               ("Ctrl + click", "(Outliner) add to the selection")],
         note="Extrusion must be more than the sculpt ever stands out from Pip (the nose, about 2.5 cm), and Max Ray "
              "Distance a little more again. Too little leaves flat lilac patches.",
         actions=[("Save the Normal Map", "IMAGE_DATA", save_normal)],
         slow=True, do=page(BAKE)),
    dict(title="Use the normal map",
         goal="Plug the normal map in: a Normal Map node turns the picture's colours back into directions for the "
              "shader.",
         steps=["In the Shading workspace's node editor: Shift + A > Displacement > Normal Map.",
                "Drag from the Pip Normal node's Color to the Normal Map's Color, and from the Normal Map's Normal to "
                "the Principled BSDF's Normal.",
                "On the Normal Map node: Tangent Space, UV Map: UVMap.",
                "In the 3D view press Z > Material Preview and orbit: the collar, hems, buttons, pocket and brows "
                "catch the light."],
         keys=[("Shift + A", "add a node"), ("Drag", "(between sockets) connect"),
               ("Z", "shading pie: Material Preview"),
               ("Middle mouse drag", "orbit")],
         note="The image's Color Space must be Non-Color: it stores directions, not colours. Read as colours (sRGB), "
              "every direction comes out bent.",
         slow=True, do=page(NORMAL)),
    dict(title="Pip, painted",
         goal="That is Pip finished: a light mesh, painted, with the sculpt's detail baked on. Hide the sculpt and "
              "look at Pip on its own.",
         steps=["Click Pip Sculpt and press H to hide it (Alt + H shows it again).",
                "Press Z > Material Preview, and orbit round Pip.",
                "Save the images (image editor: Image > Save All Images, or pack them) and the file (Ctrl + S).",
                "If Pip is bound to its rig (part 3), pose it: the paint and the normal map move with the skin."],
         keys=[("Tab", "Edit Mode on / off"), ("Alt + click", "select a ring"), ("Ctrl + click", "shortest path"),
               ("Ctrl + E", "edge menu: Mark Seam"), ("U", "UV menu: Unwrap"), ("F / Shift + F", "radius / strength"),
               ("Shift + Alt + S", "(image editor) save as"), ("H / Alt + H", "hide / show"),
               ("Z", "shading pie"), ("Ctrl + S", "save")],
         note="To try: a second outfit. Texture Slots > + > Base Color makes another image: paint it, and switch "
              "between the two in the Image Texture node's image list. The UVs stay the same, so it fits Pip.",
         slow=True, do=page(LAST)),
]
