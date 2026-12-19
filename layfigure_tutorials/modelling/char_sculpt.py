"""Sculpt a detailed Pip: a copy of Pip's body, remeshed, given big shapes, then fine detail on Multiresolution levels.

Teaches: sculpting on a copy (Shift + D, the Subdivision Surface applied); Sculpt Mode, the Sculpting workspace and
brush assets (the asset shelf, Shift + Space, the Essentials brushes and their keys); brush radius (F), strength
(Shift + F), Ctrl to invert, Shift to smooth; X symmetry; Voxel Remesh (voxel size, Ctrl + R) for even detail; big
shapes first (Grab, Inflate); the Multiresolution modifier (Subdivide, Levels Viewport / Sculpt / Render); detail with
Draw, Clay Strips, Crease Polish and Layer; one-sided detail with symmetry off; Dyntopo, and when to use which.

Do It for Me sculpts procedurally, as array operations that do what the brushes do (see Clay): every stroke moves the
vertices near a path along their normals with a soft falloff, then smooths. It is deterministic, so a page done twice
gives the same sculpt. Pip Sculpt stands BESIDE metres to Pip's left; the paint tutorial (char_paint) bakes its
detail onto Pip as a normal map and colours the same places (the constants below are shared with it).
"""
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import character as ch
from . import kit

KEY = "char_sculpt"
TITLE = "6. Sculpt a detailed Pip"
NAME = "Pip Sculpt"
OBJECTS = [NAME]

BESIDE = 1.4            # Pip Sculpt stands this far to Pip's left (+X)
VOXEL = 0.025           # the Voxel Remesh's voxel size, metres
LEVELS = 2              # Multiresolution subdivisions
# what each page adds (the page numbers)
COPY, MODE, REMESH, FORMS, MULTI, FACE, CLOTHES, DETAIL, DYNTOPO, LAST = 2, 3, 4, 5, 6, 7, 8, 9, 10, 11

# -- where the detail goes, in Pip's own coordinates (the paint tutorial colours the same places) --------------------
NOSE_TIP = (0.0, 0.975)                 # (x, z) as seen in the front view
CHEEK = (0.105, 0.948)
EYE = (0.075, 1.02)                     # where Pip's eyes are
BROW = [(0.040, 1.084), (0.072, 1.092), (0.108, 1.079)]
MOUTH = [(-0.052, 0.936), (-0.027, 0.922), (0.0, 0.918), (0.027, 0.922), (0.052, 0.936)]
BUTTONS = [0.56, 0.635, 0.71]           # z of the shirt's buttons, down the middle of the front
POCKET = [(0.062, 0.712), (0.064, 0.655), (0.116, 0.655), (0.118, 0.712)]    # on the left of the chest only
# The clothes' edges follow Pip's own rings, as the paint tutorial's clothes colours do:
HEM_Z = ch.ZS[1]        # the shirt ends at the torso's second ring (0.495 m up)
SLEEVE_X = 0.30         # the sleeves at the arm's second ring (0.31 in the cage, 0.30 once smoothed)
COLLAR_Z = 0.79         # the neckline, where the neck meets the shoulders
CUFF_Z = 0.10           # the trousers end at the ankle ring
SOLE_Z = 0.03           # the line between shoe and sole

_cache = {}             # the sculpt's stages as arrays, worked out once per session (they never change)


# -- the brushes, as array operations ---------------------------------------------------------------------------------
class Clay:
    """A quad mesh as numpy arrays, with what Sculpt Mode's brushes do as operations on them."""

    def __init__(self, co, loops, starts):
        self.co = np.array(co, dtype=np.float64).reshape(-1, 3)
        self.loops = np.asarray(loops, dtype=np.int32)
        self.starts = np.asarray(starts, dtype=np.int32)
        assert len(self.loops) == 4 * len(self.starts), "quads only"
        self.quads = self.loops.reshape(-1, 4)
        e = np.concatenate([self.quads[:, [0, 1]], self.quads[:, [1, 2]], self.quads[:, [2, 3]], self.quads[:, [3, 0]]])
        e.sort(axis=1)
        self.edges = np.unique(e, axis=0)
        self.count = np.bincount(self.edges.ravel(), minlength=len(self.co)).astype(np.float64)

    def copy(self):
        c = Clay.__new__(Clay)
        c.__dict__.update(self.__dict__)
        c.co = self.co.copy()
        return c

    def normals(self):
        q, co = self.quads, self.co
        n = np.cross(co[q[:, 2]] - co[q[:, 0]], co[q[:, 3]] - co[q[:, 1]])
        vn = np.zeros_like(co)
        for k in range(4):
            np.add.at(vn, q[:, k], n)
        return vn / np.maximum(np.linalg.norm(vn, axis=1), 1e-12)[:, None]

    def bvh(self):
        return BVHTree.FromPolygons([tuple(v) for v in self.co], self.quads.tolist())

    # falloffs, t = distance / radius: soft (Draw, Inflate), sharp (Crease), plateau (Clay Strips: a flat top)
    @staticmethod
    def soft(t):
        return np.clip(1 - t * t, 0, 1) ** 2

    @staticmethod
    def sharp(t):
        return np.clip(1 - t, 0, 1) ** 3

    @staticmethod
    def plateau(t):
        s = np.clip((1 - t) / 0.6, 0, 1)
        return s * s * (3 - 2 * s)

    def line_distance(self, pts):
        """Each vertex's distance to the stroke through `pts`, and the nearest point of the stroke."""
        co = self.co
        best = np.full(len(co), 1e9)
        near = np.zeros_like(co)
        pts = np.asarray(pts, dtype=np.float64)
        if len(pts) == 1:
            pts = np.vstack([pts, pts])
        for a, b in zip(pts[:-1], pts[1:]):
            d = b - a
            t = np.clip((co - a) @ d / max(d @ d, 1e-12), 0, 1)
            q = a + t[:, None] * d
            dist = np.linalg.norm(co - q, axis=1)
            better = dist < best
            best[better] = dist[better]
            near[better] = q[better]
        return best, near

    def draw(self, pts, radius, height, falloff=None):
        """Draw along a stroke (a negative height is Draw with Ctrl; the plateau falloff is Clay Strips)."""
        d, _q = self.line_distance(pts)
        w = (falloff or self.soft)(d / radius)
        self.co += self.normals() * (height * w)[:, None]

    def crease(self, pts, radius, depth, pinch=0.2):
        """Crease Polish: a groove along the stroke, its sides pinched in towards it."""
        d, q = self.line_distance(pts)
        w = self.sharp(d / radius)
        nm = self.normals()
        pull = q - self.co
        pull -= nm * np.einsum("ij,ij->i", pull, nm)[:, None]       # (only along the surface)
        self.co += pull * (pinch * w)[:, None] - nm * (depth * w)[:, None]

    def ring(self, d, radius, depth):
        """Crease Polish all the way round: `d` is each vertex's distance to the ring (0 where it does not apply)."""
        w = self.sharp(np.abs(d) / radius)
        self.co -= self.normals() * (depth * w)[:, None]

    def inflate(self, centre, radius, amount):
        d = np.linalg.norm(self.co - np.asarray(centre), axis=1)
        self.co += self.normals() * (amount * self.soft(d / radius))[:, None]

    def grab(self, centre, radius, offset):
        d = np.linalg.norm(self.co - np.asarray(centre), axis=1)
        self.co += np.outer(self.soft(d / radius), np.asarray(offset))

    def smooth(self, weight, factor=0.5, repeat=1):
        """Smooth (Shift): each vertex moves towards the middle of its neighbours, as much as `weight` says."""
        e = self.edges
        for _ in range(repeat):
            total = np.zeros_like(self.co)
            np.add.at(total, e[:, 0], self.co[e[:, 1]])
            np.add.at(total, e[:, 1], self.co[e[:, 0]])
            avg = total / np.maximum(self.count, 1)[:, None]
            self.co += (avg - self.co) * (np.clip(weight, 0, 1) * factor)[:, None]

    def near(self, pts, radius):
        d, _q = self.line_distance(pts)
        return self.soft(d / radius)


def on_surface(tree, x, z, back=False):
    """The point of the body at (x, z) as seen from the front view (or from the back)."""
    y = 1.0 if back else -1.0
    hit, *_rest = tree.ray_cast(Vector((x, y, z)), Vector((0, -y, 0)))
    if hit is None:
        hit = tree.find_nearest(Vector((x, 0, z)))[0]
    return tuple(hit)


def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def regions(co, width=0.004):
    """How much each point (Pip's coordinates) is shirt, trousers and shoes, 0..1, soft across `width` at the edges;
    the rest is skin."""
    x, z = np.abs(co[:, 0]), co[:, 2]
    s = lambda d: smoothstep(0.5 + d / (2 * width))
    shirt = s(z - HEM_Z) * s(COLLAR_Z - z) * s(SLEEVE_X - x)
    shoes = s(CUFF_Z - z)
    trousers = s(HEM_Z - z) * (1 - shoes)
    return shirt, trousers, shoes


# -- the sculpt, page by page -----------------------------------------------------------------------------------------
def forms(c):
    """Page 5's big shapes on the remeshed copy: a nose pulled out (Grab) and rounded (Inflate), cheeks and a round
    tummy (Inflate), all smoothed (Shift)."""
    tree = c.bvh()
    tip = np.array(on_surface(tree, *NOSE_TIP))
    c.grab(tip, 0.04, (0.0, -0.024, -0.004))
    c.inflate(tip + (0, -0.02, -0.004), 0.022, 0.005)
    for s in (1, -1):
        c.inflate(on_surface(tree, s * CHEEK[0], CHEEK[1]), 0.05, 0.008)
    c.inflate(on_surface(tree, 0.0, 0.53), 0.12, 0.012)
    c.smooth(np.full(len(c.co), 0.4), repeat=2)
    return c


def face(c):
    """Page 7: eyes (Draw), brows (Clay Strips), a smile (Crease Polish), smoothed, on Multires level 2."""
    tree = c.bvh()
    f = lambda x, z: on_surface(tree, x, z)
    for s in (1, -1):
        c.draw([f(s * EYE[0], EYE[1])], 0.028, 0.007, c.plateau)
        c.draw([f(s * x, z) for x, z in BROW], 0.011, 0.005, c.plateau)
    mouth = [f(x, z) for x, z in MOUTH]
    c.crease(mouth, 0.012, 0.005, pinch=0.12)
    c.smooth(c.near(mouth, 0.02) * 0.6, repeat=2)
    return c


def clothes(c):
    """Page 8: the shirt, trousers and shoes raised a little off the skin (Layer), a crease along every edge: the
    collar, the shirt's hem, the sleeves, the trouser cuffs and the soles."""
    shirt, trousers, shoes = regions(c.co)
    c.co += c.normals() * (0.0025 * shirt + 0.0015 * trousers + 0.003 * shoes)[:, None]
    x, z = np.abs(c.co[:, 0]), c.co[:, 2]
    for d, where in ((z - HEM_Z, x < 0.2), (x - SLEEVE_X, (x > 0.2) & (z > 0.55)), (z - CUFF_Z, z < 0.3),
                     (z - SOLE_Z, z < 0.08)):
        c.ring(np.where(where, d, 1.0), 0.006, 0.0025)
    tree, centre = c.bvh(), Vector((0, ch.NECK_Y, COLLAR_Z))      # the collar: once round the neck at its base
    collar = [tree.ray_cast(centre, Vector((np.cos(a), np.sin(a), 0)))[0] for a in np.linspace(0, 2 * np.pi, 25)]
    c.ring(c.line_distance([tuple(p) for p in collar if p is not None])[0], 0.006, 0.0025)
    return c


def detail(c):
    """Page 9: three buttons (Draw), a pocket on one side (Crease Polish, X symmetry off), soft folds from the
    armpits and above the cuffs (Draw and Crease Polish), and a light smooth all over."""
    tree = c.bvh()
    f = lambda x, z: on_surface(tree, x, z)
    for z in BUTTONS:
        c.draw([f(0.0, z)], 0.013, 0.0045, c.plateau)
    pocket = [f(*p) for p in POCKET]
    c.crease(pocket + pocket[:1], 0.009, 0.003, pinch=0.1)
    for s in (1, -1):
        for back in (False, True):              # a soft fold from each armpit, front and back
            g = lambda x, z: on_surface(tree, x, z, back)
            c.draw([g(s * 0.17, 0.64), g(s * 0.14, 0.60), g(s * 0.115, 0.575)], 0.018, 0.003)
            c.crease([g(s * 0.172, 0.615), g(s * 0.145, 0.578)], 0.012, 0.0022, pinch=0.1)
    z = c.co[:, 2]
    for zz in (0.13, 0.155):                    # the trousers bunched above the cuffs
        w = c.soft(np.abs(z - zz) / 0.009) * (z < 0.3)
        c.co += c.normals() * (0.0018 * w)[:, None]
    c.smooth(np.full(len(c.co), 0.15))
    return c


# -- meshes from arrays and back --------------------------------------------------------------------------------------
def _arrays(me):
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    loops = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", loops)
    starts = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_start", starts)
    return Clay(co, loops, starts)


def _mesh(name, clay):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(clay.co))
    me.vertices.foreach_set("co", clay.co.ravel())
    me.loops.add(len(clay.loops))
    me.loops.foreach_set("vertex_index", clay.loops)
    me.polygons.add(len(clay.starts))
    me.polygons.foreach_set("loop_start", clay.starts)
    me.update()
    me.shade_smooth()
    return me


def _override(o, *others):
    sel = [o, *others]
    return bpy.context.temp_override(object=o, active_object=o, selected_objects=sel, selected_editable_objects=sel)


def _scratch(name, me):
    """A helper object in the scene for an operator to work on (removed again with _drop)."""
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def _drop(o):
    me = o.data
    bpy.data.objects.remove(o)
    if me is not None and me.users == 0:
        bpy.data.meshes.remove(me)


def copied():
    """Pip's finished body with its Subdivision Surface applied: what Shift + D and Apply give."""
    if "copy" not in _cache:
        bm = ch.cage(ch.FINAL)
        me = bpy.data.meshes.new(NAME)
        bm.to_mesh(me)
        bm.free()
        tmp = _scratch(NAME + " (copy)", me)
        kit.mod(tmp, "SUBSURF", "Subdivision", levels=2, render_levels=2)
        bpy.context.view_layer.update()
        sub = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        _cache["copy"] = _arrays(sub)
        _drop(tmp)
        bpy.data.meshes.remove(sub)
    return _cache["copy"].copy()


def remeshed():
    """The copy after Voxel Remesh: even squares VOXEL apart all over."""
    if "remesh" not in _cache:
        tmp = _scratch(NAME + " (remesh)", _mesh(NAME, copied()))
        tmp.data.remesh_voxel_size = VOXEL
        with _override(tmp):
            bpy.ops.object.voxel_remesh()
        _cache["remesh"] = _arrays(tmp.data)
        _drop(tmp)
    return _cache["remesh"].copy()


def base(stage):
    """The base mesh (Multires level 0) as it is at the end of page `stage`."""
    if stage < REMESH:
        return copied()
    if stage < FORMS:
        return remeshed()
    if "forms" not in _cache:
        _cache["forms"] = forms(remeshed())
    return _cache["forms"].copy()


def _subdivide(o):
    """Add the Multiresolution modifier and click Subdivide LEVELS times."""
    kit.mod(o, "MULTIRES", "Multires")
    with _override(o):
        for _ in range(LEVELS):
            bpy.ops.object.multires_subdivide(modifier="Multires", mode="CATMULL_CLARK")


def top(stage):
    """Multires level 2 as it is at the end of page `stage` (needs the smooth level 2 worked out: _cache["l2"])."""
    if stage not in _cache:
        c = _cache["l2"].copy()
        for step, fn in ((FACE, face), (CLOTHES, clothes), (DETAIL, detail)):
            if stage >= step:
                c = fn(c)
        _cache[stage] = c
    return _cache[stage]


def _reshape(o, clay):
    """Multires > Reshape: level 2 takes the positions of a helper object's vertices (as sculpting it would)."""
    tmp = _scratch(NAME + " (reshape)", _mesh(NAME + " (reshape)", clay))
    with _override(o, tmp):
        bpy.ops.object.multires_reshape(modifier="Multires")
    _drop(tmp)


def _reusable(old):
    """Is `old` our Pip Sculpt with its Multires levels already made on page 5's base mesh? Then it only needs its
    level 2 set (subdividing again would take a second or two)."""
    if not kit.mine(old) or old.type != "MESH" or old.data.users != 1 or "l2" not in _cache or "forms" not in _cache:
        return False
    mods = list(old.modifiers)
    if len(mods) != 1 or mods[0].type != "MULTIRES" or mods[0].total_levels != LEVELS:
        return False
    me, want = old.data, _cache["forms"]
    if len(me.vertices) != len(want.co) or len(me.polygons) != len(want.quads) or me.shape_keys is not None:
        return False
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    return bool(np.abs(co - want.co.ravel()).max() < 1e-6)


def _level2_is(o, clay):
    """Does `o`'s level 2 already have exactly these vertex positions?"""
    bpy.context.view_layer.update()
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    same = len(me.vertices) == len(clay.co)
    if same:
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        same = bool(np.abs(co - clay.co.ravel()).max() < 1e-5)
    ev.to_mesh_clear()
    return same


def _finish(o, stage):
    """What every Pip Sculpt has at the end of page `stage`, besides its shape."""
    o.parent = None
    o.location, o.rotation_euler, o.scale = (BESIDE, 0, 0), (0, 0, 0), (1, 1, 1)
    me = o.data
    me.use_mirror_x = stage >= MODE
    if stage >= REMESH:
        me.remesh_voxel_size = VOXEL
    kit.paint(o, kit.material("Pip Clay", colour=(0.60, 0.56, 0.52), roughness=0.6))
    o["pip_sculpt"] = stage
    return o


def make(stage, name=NAME):
    """A new Pip Sculpt object as it is at the end of page `stage` (not yet in place of an old one: see sculpt)."""
    o = kit.new_object(name, _mesh(name, base(stage)), ch.collection())
    if stage >= MULTI:
        _subdivide(o)
        if "l2" not in _cache:
            bpy.context.view_layer.update()
            ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
            _cache["l2"] = _arrays(ev.to_mesh())
            ev.to_mesh_clear()
        if stage > MULTI:
            _reshape(o, top(stage))
        m = o.modifiers["Multires"]
        m.levels = m.sculpt_levels = m.render_levels = LEVELS
    return _finish(o, stage)


def sculpt(stage):
    """Our Pip Sculpt as it is at the end of page `stage` (one of yours of that name is parked). Ours is worked on,
    so Blender has to evaluate it first. When it does not (its collection excluded or disabled in viewports, or its
    own Disable in Viewports on), its collection is switched on and its own Disable in Viewports off, as the status
    line says (see kit.evaluated). (Not evaluated, it measures as its base mesh only, and one left in Sculpt Mode
    points at Multires levels Blender has freed until it is evaluated again.) It is then taken out of Edit Mode and
    Sculpt Mode, active or not (see character.out_of_mode): in Edit Mode Blender leaves out its Multires levels, and
    Multires > Reshape on it crashes Blender."""
    old = bpy.data.objects.get(NAME)
    if kit.mine(old):
        kit.evaluated(old)
        ch.out_of_mode(old)                     # (left in Edit or Sculpt Mode: see character.out_of_mode)
    kit.object_mode()
    if stage >= MULTI and _reusable(old):
        # (the same as building it again: only level 2 differs, and Reshape sets all of it)
        m = old.modifiers[0]
        m.levels = m.sculpt_levels = m.render_levels = LEVELS
        want = top(stage) if stage > MULTI else _cache["l2"]
        if not _level2_is(old, want):
            _reshape(old, want)
        kit.link(old, ch.collection())
        kit.hide(old, False)
        old.hide_render = False
        return _finish(old, stage)
    return kit.put(NAME, lambda: make(stage))


def finished(o):
    """Is `o` our Pip Sculpt exactly as the last page leaves it (nothing sculpted on it since)?"""
    return (kit.mine(o) and o.get("pip_sculpt") == LAST and _reusable(o) and _level2_is(o, top(LAST)))


def page(stage):
    def do():
        ch.body()                               # (Pip, beside it: built if missing)
        o = sculpt(stage)
        kit.show(o)
        if MODE <= stage < LAST:
            bpy.ops.object.mode_set(mode="SCULPT")
    return do


def final():
    o = bpy.data.objects.get(NAME)
    if o is None or (kit.mine(o) and o.get("pip_sculpt", 0) < LAST):
        o = sculpt(LAST)
    return [o]


def check():
    o = bpy.data.objects[NAME]
    assert kit.mine(o) and o.get("pip_sculpt") == LAST
    assert [m.type for m in o.modifiers] == ["MULTIRES"], [m.type for m in o.modifiers]
    m = o.modifiers[0]
    assert m.total_levels == m.levels == m.sculpt_levels == m.render_levels == LEVELS
    assert o.data.use_mirror_x and abs(o.data.remesh_voxel_size - VOXEL) < 1e-6
    assert len(o.data.materials) == 1 and o.data.materials[0].name.startswith("Pip Clay")
    # the base is the remeshed copy, much denser and more even than Pip's own cage; level 2 is 16 times that
    base_n = len(o.data.vertices)
    cage = ch.cage(ch.FINAL)
    cage_n = len(cage.verts)
    cage.free()
    assert 3000 < base_n < 12000 and base_n != cage_n, base_n
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    n = len(me.vertices)
    co = np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    edges = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", edges)
    ev.to_mesh_clear()
    assert 50000 < n < 200000, n
    co, edges = co.reshape(-1, 3), edges.reshape(-1, 2)
    # sculpted: level 2 stands off the smooth subdivision by a few millimetres (the clothes) and more only in small
    # places (eyes, brows, buttons: detail, not noise); no edge is stretched into a spike
    smooth = _cache["l2"].co if "l2" in _cache else co
    moved = np.linalg.norm(co - smooth, axis=1)
    assert smooth is co or (0.005 < moved.max() < 0.02 and np.mean(moved > 0.004) < 0.03), (moved.max(),
                                                                                           np.mean(moved > 0.004))
    longest = np.linalg.norm(co[edges[:, 0]] - co[edges[:, 1]], axis=1).max()
    assert longest < VOXEL, longest
    lo, hi = kit.bounds([o])
    assert abs((lo.x + hi.x) / 2 - BESIDE) < 0.01 and abs(lo.z) < 0.02 and 1.2 < hi.z < 1.3, (lo, hi)


PAGES = [
    dict(title="What you will make",
         goal="A detailed copy of Pip, sculpted like clay: a face, and clothes with a collar, buttons, a pocket and "
              "cuffs. Pip stays light enough to animate; the next tutorial bakes this detail onto it as a normal map "
              "(a picture of the bumps).",
         steps=["Keep your scene from the earlier parts, or start a new file (File > New > General). The next page's "
                "Do It for Me makes Pip if it is missing.",
                "The sculpt stands 1.4 m to Pip's left (on your right in the front view), so you can compare the two.",
                "A pen tablet helps, as the brushes follow its pressure, but a mouse is fine for everything here.",
                "Look around with middle mouse drag (orbit), Shift + middle mouse drag (pan) and the mouse wheel "
                "(zoom). Numpad 1 is the front view."],
         keys=[("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom"), ("Numpad 1", "front view"), ("Numpad .", "zoom to the selection"),
               ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me, and each "
              "brush stroke too."),
    dict(title="A copy to sculpt",
         goal="Sculpt on a copy, not on Pip: Pip keeps its light, tidy mesh for the rig, and the copy can have as many "
              "vertices as the detail needs.",
         steps=["Click Pip. Press Shift + D (duplicate), then X (along X), type 1.4 and press Enter: a copy 1.4 m to "
                "the side. Press F2 and name it Pip Sculpt.",
                "Properties editor > Modifier tab (the blue wrench). If the copy has an Armature modifier (Pip is "
                "bound to its rig), hover over it and press X to delete it.",
                "Then, over the 3D view, press Alt + P > Clear and Keep Transformation: the sculpt should not follow "
                "the rig.",
                "Hover over the Subdivision modifier and press Ctrl + A (or its drop-down arrow > Apply): the smooth "
                "shape becomes real geometry, about 5,400 vertices.",
                "Material tab (the red sphere): click the copy button right of the material's name (two sheets). "
                "Rename the copy Pip Clay and give it a light grey-brown Base Color, so you can tell the two apart."],
         keys=[("Shift + D", "duplicate"), ("X (while moving)", "along X only"), ("F2", "rename"),
               ("X (over a modifier)", "delete it"), ("Alt + P", "clear parent menu"),
               ("Ctrl + A (over a modifier)", "apply it")],
         note="Sculpted detail takes tens of thousands of vertices, far too many to bind to bones. So the light mesh "
              "is animated, and the heavy one's detail is baked onto it as a picture of its bumps (next tutorial).",
         do=page(COPY)),
    dict(title="Sculpt Mode and its brushes",
         goal="In Sculpt Mode you shape the surface with brushes, like pushing clay with your thumbs. Learn the few "
              "keys that matter before you start.",
         steps=["Select Pip Sculpt and click the Sculpting tab at the top of the window: Sculpt Mode, with a clay-like "
                "look. Elsewhere, Ctrl + Tab > Sculpt Mode enters it and Ctrl + Tab > Object Mode leaves it.",
                "Brushes sit in the asset shelf along the bottom of the 3D view; Shift + Space opens them under the "
                "mouse. Blender's own set is called Essentials.",
                "Some brushes have keys: V Draw, C Clay Strips, Shift + C Crease Polish, I Inflate/Deflate, G Grab, "
                "S Smooth, P Pinch/Magnify, K Snake Hook.",
                "Drag across the model to make a stroke. F changes the radius (move the mouse, then click), Shift + F "
                "the strength. Hold Ctrl to do the opposite (Draw digs in), Shift to smooth.",
                "Symmetry: at the top right of the 3D view, the X beside the mirror (butterfly) icon should be blue. "
                "Every stroke is then mirrored across Pip's middle.",
                "Make a few strokes to get the feel, then press Ctrl + Z until they are gone."],
         keys=[("Ctrl + Tab", "mode pie: Sculpt Mode / Object Mode"), ("Shift + Space", "brushes under the mouse"),
               ("V / C / Shift + C", "Draw / Clay Strips / Crease Polish"), ("I / G / S", "Inflate / Grab / Smooth"),
               ("P / K", "Pinch / Snake Hook"), ("Drag", "a stroke"), ("F / Shift + F", "radius / strength"),
               ("Ctrl + drag", "invert the brush"), ("Shift + drag", "smooth"), ("Ctrl + Z", "undo a stroke")],
         note="If strokes seem to do nothing, check the strength (Shift + F) and that the brush circle is over the "
              "model.",
         mode="SCULPT", do=page(MODE)),
    dict(title="Even detail: Voxel Remesh",
         goal="A brush can only move vertices that are there, and the copy has big faces on the head and tiny ones on "
              "the hands. The fix is Voxel Remesh: it rebuilds the whole surface from even squares, 2.5 cm apart.",
         steps=["At the top of the 3D view (Sculpt Mode), open the Remesh drop-down. It is also in the sidebar: N > "
                "Tool tab > Remesh.",
                "Set Voxel Size to 0.025 m. (Or hover over the model, press R and drag: a grid shows the size.)",
                "Press Ctrl + R (Voxel Remesh), or click Remesh. The surface is rebuilt: about 3,600 vertices, evenly "
                "spread.",
                "To see the squares: Viewport Overlays drop-down (the two overlapping circles, top right) > tick "
                "Wireframe. Untick it again when you have looked."],
         keys=[("N", "sidebar"), ("R", "set the voxel size by eye"), ("Ctrl + R", "Voxel Remesh")],
         note="Voxel Remesh fills the model with little cubes (voxels) and wraps a new skin round them. Detail smaller "
              "than a voxel is lost, so remesh before you detail, never after.",
         mode="SCULPT", do=page(REMESH)),
    dict(title="Big shapes first",
         goal="Sculpt the big shapes while the mesh is still light: pull out a nose, round it, puff up the cheeks and "
              "give Pip a round tummy.",
         steps=["Press Numpad 3 (side view) and zoom in on the face (mouse wheel). Press G for the Grab brush, and F "
                "to make it about 4 cm across.",
                "Put it on the front of the face, a little below eye height, and drag a short way forwards (to the "
                "left): a nose. With X symmetry on, a stroke on the middle stays in the middle.",
                "Press I (Inflate/Deflate), F for a small radius, and dab the end of the nose once or twice to round "
                "it.",
                "Press Numpad 1 (front view). Inflate with a bigger brush (5 cm): two or three dabs on one cheek, "
                "below and "
                "outside the eye. Symmetry does the other one.",
                "Inflate with a big brush, about a hand's width: one stroke across the tummy.",
                "Hold Shift and brush lightly over everything you changed, to blend it in."],
         keys=[("Numpad 3 / Numpad 1", "side / front view"), ("Mouse wheel", "zoom"), ("G", "Grab"),
               ("F", "radius"), ("Drag", "a stroke"), ("I", "Inflate/Deflate"), ("Shift + drag", "smooth"),
               ("Ctrl + Z", "undo")],
         note="If Grab pulls a spike instead of a nose, the brush was too small for the pull. Press Ctrl + Z, make it "
              "bigger (F) and pull less.",
         mode="SCULPT", do=page(FORMS)),
    dict(title="Multiresolution: detail in levels",
         goal="Fine detail needs many more vertices. A Multiresolution modifier (Multires for short) splits the mesh "
              "into levels: sculpt fine detail on the top one, and step down to change the big shapes.",
         steps=["Properties editor > Modifier tab > Add Modifier > Generate > Multiresolution.",
                "Click Subdivide twice. Each click splits every face into four: 3,600 vertices become about 58,000.",
                "The panel has three numbers: Levels Viewport (what the 3D view shows), Sculpt (the level the brushes "
                "work on) and Render. Leave all three at 2.",
                "Brushes now work on level 2. To change a big shape later, set Sculpt to 0 (Ctrl + 0) and sculpt. "
                "Then set it back to 2 (Ctrl + 2): the detail rides along on top."],
         keys=[("Ctrl + 0 / Ctrl + 1 / Ctrl + 2", "(Sculpt Mode) sculpt on that level")],
         note="Voxel Remesh and Dyntopo (page 10) rebuild the mesh underneath, so they cannot be used once there are "
              "levels. That is why the remesh came first.",
         mode="SCULPT", slow=True, do=page(MULTI)),
    dict(title="The face: eyes, brows and a smile",
         goal="On the fine level, give the sculpt its face: two eyes where Pip's are, brows above them and a smile.",
         steps=["Press Numpad 1 and zoom in on the face: the brush's radius is measured on the screen, so it covers "
                "less of the model. Keep X symmetry on.",
                "Eyes: press V (Draw), radius about 3 cm (F). Make a few dabs on one side at the height of Pip's eyes "
                "(look across at Pip): a round lump. Symmetry makes the other.",
                "Brows: press C (Clay Strips), radius about 1 cm, and make one stroke in a gentle arch above the eye.",
                "Smile: press Shift + C (Crease Polish), radius about 1 cm. Make one stroke below the nose, from one "
                "corner of the mouth to the other, curving down in the middle.",
                "Hold Shift and smooth lightly where a line looks rough."],
         keys=[("Numpad 1", "front view"), ("Mouse wheel", "zoom"), ("V", "Draw"), ("F", "radius"),
               ("C", "Clay Strips"), ("Shift + C", "Crease Polish"), ("Shift + drag", "smooth")],
         note="Symmetry mirrors across the object's own middle, not the world's, so the copy can stand 1.4 m to the "
              "side. If a mirrored stroke lands in the wrong place, the object's origin is not on its middle line.",
         mode="SCULPT", slow=True, do=page(FACE)),
    dict(title="Clothes: collar, hems and cuffs",
         goal="Turn the smooth body into clothes. The shirt, trousers and shoes stand a hair off the skin, and a "
              "crease marks every edge: collar, hem, sleeves, cuffs and soles.",
         steps=["Press Shift + Space > Layer. In the sidebar (N) > Tool tab > Brush Settings, turn its Height down "
                "low.",
                "Paint over the shirt: chest, back and the tops of the arms to where the sleeves end. Then the "
                "trousers and the shoes: each rises a little above the skin.",
                "Press Shift + C (Crease Polish), radius about 6 mm. Make a stroke round the base of the neck, round "
                "the waist (the shirt's hem) and round each arm where the sleeve ends.",
                "Then a stroke round each ankle, and round each foot just above the floor.",
                "Go round in short strokes, turning the view (middle mouse drag) as you go.",
                "Smooth (Shift + drag) anywhere a crease wobbles."],
         keys=[("Shift + Space", "brushes"), ("N", "sidebar"), ("Drag", "paint a stroke"),
               ("Shift + C", "Crease Polish"), ("Middle mouse drag", "orbit"), ("Shift + drag", "smooth")],
         note="The edges follow Pip's own rings (the torso's second ring, the arm's second ring, the ankle ring). The "
              "painting tutorial colours the clothes along the same rings, so colour and creases meet.",
         mode="SCULPT", slow=True, do=page(CLOTHES)),
    dict(title="Buttons, a pocket and folds",
         goal="Small things make it look made: three buttons, a pocket on one side and a few soft folds where cloth "
              "gathers.",
         steps=["Press V (Draw), radius about 1.3 cm: one dab for each of three buttons down the middle of the shirt.",
                "The pocket is on one side only, so click the X symmetry button off. Press Shift + C (Crease Polish), "
                "a small radius: a small square on the left of Pip's chest (your right in the front view).",
                "Click X on again.",
                "Folds: Draw with a wide brush (2 cm) and low strength (Shift + F, about 0.2). Make a short stroke "
                "from each "
                "armpit down towards the middle, front and back, then a light Crease Polish just under it.",
                "Add two soft rings above each cuff, where the trousers bunch.",
                "A light smooth (Shift + drag) all over softens it."],
         keys=[("V", "Draw"), ("Shift + C", "Crease Polish"), ("F", "radius"), ("Shift + F", "strength"),
               ("Shift + drag", "smooth"), ("Ctrl + Z", "undo")],
         note="If a stroke leaves a jagged ridge, the strength was too high for the mesh. Press Ctrl + Z, lower the "
              "strength and go over it twice.",
         mode="SCULPT", slow=True, do=page(DETAIL)),
    dict(title="Dyntopo: the other way to add detail",
         goal="Dyntopo (dynamic topology: the mesh grows as you sculpt) adds triangles only where the brush goes. It "
              "is good for sketching new shapes, like a horn or a tail.",
         steps=["Dyntopo cannot work with Multiresolution, so try it on something new. Press Ctrl + Tab > Object Mode, "
                "then Shift + A (add menu) > Mesh > UV Sphere (a ball).",
                "Move the sphere out of the way (G), then press Ctrl + Tab > Sculpt Mode.",
                "At the top of the 3D view, open Dyntopo and tick it. Detailing: Relative Detail, Detail Size about "
                "12 px (smaller is finer).",
                "Press K (Snake Hook) and drag a long horn out of the sphere. Dyntopo keeps adding triangles, so it "
                "never stretches thin.",
                "When you are done: Ctrl + Tab > Object Mode, click the sphere, X > Delete."],
         keys=[("Ctrl + Tab", "mode pie"), ("Shift + A", "add menu"), ("G", "move"), ("K", "Snake Hook"),
               ("Drag", "a stroke"), ("X", "delete menu")],
         note="When to use which: Voxel Remesh for even detail before you start, and Multiresolution to sculpt in "
              "levels (the usual way to finish). Dyntopo is for sketching new shapes."),
    dict(title="Pip, sculpted",
         goal="That is the sculpt: about 58,000 vertices of detail beside Pip's few hundred. Compare the two.",
         steps=["Press Ctrl + Tab > Object Mode, then click the Layout tab at the top.",
                "Press Numpad 1 for the front view: Pip and Pip Sculpt side by side.",
                "Save the file (Ctrl + S).",
                "Next, tutorial 7 unwraps and paints Pip and bakes this detail onto it as a normal map."],
         keys=[("Ctrl + Tab", "mode pie: Sculpt / Object Mode"), ("Shift + Space", "brushes under the mouse"),
               ("F / Shift + F", "radius / strength"), ("Ctrl + drag", "invert the brush"), ("Shift + drag", "smooth"),
               ("V / C / Shift + C", "Draw / Clay Strips / Crease Polish"), ("G / I", "Grab / Inflate"),
               ("Ctrl + R", "Voxel Remesh"), ("Numpad 1", "front view"), ("Ctrl + S", "save")],
         note="To try: give Pip Sculpt a character of its own, such as a frown, a bigger nose or a cap's peak pulled "
              "out with Snake Hook. Keep big changes small: a normal map changes how the surface catches the light, "
              "not its outline.",
         do=page(LAST), slow=True),
]
