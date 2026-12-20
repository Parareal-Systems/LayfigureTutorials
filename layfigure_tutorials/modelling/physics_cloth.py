"""Cloth in depth: what makes a cloth simulation look like cloth, one small experiment per idea.

Teaches: how many points a cloth needs (three cloths over three balls); fabrics (Vertex Mass, Stiffness, Bending,
Damping, Air Viscosity: silk, denim and leather side by side); a pinned edge that moves (a curtain drawn along its rail
by a keyed shape key); wind (Wind and Turbulence force fields, their Max Distance, a flag pinned to its pole); sewing
(two panels, loose edges, Sewing and Pressure: a pillow); a detailed cloth carried by a simple one (Surface Deform); what
to change when cloth goes wrong; caching and baking. It follows the tablecloth (kitchen_cloth: Collision, Self
Collisions, Apply as Shape Key) and comes before the dress (char_cloth: clothes on a moving body). Do It for Me plays the
page's simulation through to show the result.
"""
import math

import bmesh
import bpy

from . import kit

KEY = "physics_cloth"
TITLE = "2. Cloth in depth"
COLL = "Physics"

START, POINTS, FABRICS, CURTAIN, WIND, SEWING, PROXY, TROUBLE, BAKE, NEXT = range(1, 11)

ROW = 5.0                       # y of the first row of experiments (the rigid bodies are round 0)
ROW2 = 7.0                      # y of the second
STEP = 1.5                      # metres between two of them
END = 60                        # 2.5 seconds: every one has settled, or shows what it does
BALL, SIZE = 0.28, 1.0          # each ball's radius; each cloth is 1 m square
DROP = 0.03                     # how far above the ball a cloth starts
DISTANCE = 0.008                # Object Collisions and Self Collisions > Distance
SKIN = 0.004                    # each ball's Collision > Thickness Outer

# (name, squares along each side)
GRIDS = [("Cloth 8 Squares", 8), ("Cloth 20 Squares", 20), ("Cloth 40 Squares", 40)]
# Blender's own presets: name: (mass, tension = compression = shear, bending, damping, quality, colour)
FABRIC = {"Silk": (0.15, 5, 0.05, 0, 5, "Pink"), "Denim": (1.0, 40, 10, 25, 12, "Navy"),
          "Leather": (0.4, 80, 150, 25, 15, "Dark Wood")}
FABRIC_SQUARES = 32
BALLS = [f"Cloth Ball {i + 1}" for i in range(6)]

RAIL, CURTAINNAME = "Curtain Rail", "Curtain"
CURTAIN_W, CURTAIN_H, CURTAIN_AT = 1.6, 1.5, (-3.0, ROW2 + 2.0, 1.7)
CURTAIN_GRID = (48, 36)
OPEN_KEY, OPEN_TO, OPEN_FROM, OPEN_BY, CURTAIN_ACTION = "Open", 0.3, 5, 45, "Curtain Open"

POLE, FLAG, WINDNAME, GUSTS = "Flag Pole", "Flag", "Flag Wind", "Flag Gusts"
FLAG_W, FLAG_H, FLAG_AT, FLAG_GRID = 0.9, 0.6, (0.6, ROW2 + 2.0, 1.4), (30, 20)
WIND_FORCE, WIND_REACH = 7000.0, 1.6
GUST_FORCE, GUST_SIZE, GUST_FLOW = 8000.0, 0.5, 0.0

PILLOW = "Sewn Pillow"
PILLOW_AT, PILLOW_SIZE, PILLOW_GAP, PILLOW_SQUARES, PRESSURE = (3.2, ROW2 + 2.0, 0.4), 0.5, 0.12, 24, 4.0

SIMPLE, DETAIL = "Banner Simple", "Banner Detailed"
BANNER_AT, BANNER_W, BANNER_H, BANNER_GRID = (4.8, ROW2 + 2.0, 1.6), 0.8, 1.0, (20, 25)
BANNER_TO, BANNER_ACTION = 0.7, "Banner Sag"

OBJECTS = [n for n, _s in GRIDS] + [f"Cloth {f}" for f in FABRIC] + BALLS + \
    [RAIL, CURTAINNAME, POLE, FLAG, WINDNAME, GUSTS, PILLOW, SIMPLE, DETAIL]


# -- cloth -----------------------------------------------------------------------------------------------------------
def _cloth(o, mass=0.3, stiff=15.0, bend=0.5, damp=5.0, quality=5, selfish=True):
    """Make `o` cloth (Physics tab > Cloth), its cache as long as the page's simulation. The usual numbers are the
    Cotton preset's."""
    m = o.modifiers.new("Cloth", "CLOTH")
    s, c = m.settings, m.collision_settings
    s.quality, s.mass, s.bending_stiffness = quality, mass, bend
    s.tension_stiffness = s.compression_stiffness = s.shear_stiffness = stiff
    s.tension_damping = s.compression_damping = s.shear_damping = damp
    c.distance_min = c.self_distance_min = DISTANCE
    c.use_self_collision = selfish
    m.point_cache.frame_start, m.point_cache.frame_end = 1, END
    return m


def cloth_of(o):
    return next((m for m in o.modifiers if m.type == "CLOTH"), None) if o is not None else None


def _pin(o, held, name="Pin"):
    """A vertex group holding the points for which held(co) is true: the cloth's Pin Group."""
    g = o.vertex_groups.new(name=name)
    g.add([v.index for v in o.data.vertices if held(v.co)], 1.0, "REPLACE")
    m = cloth_of(o)
    if m is not None:
        m.settings.vertex_group_mass = name
    return g


def _play(to=END):
    scene = bpy.context.scene
    for f in range(1, to + 1):
        scene.frame_set(f)


def _grid(nx, ny, w, h, upright=False, top=False):
    """A w x h metre sheet of nx x ny squares, flat, or standing in XZ; top: its top edge at 0, not its middle."""
    bm = bmesh.new()
    rows = []
    for j in range(ny + 1):
        y = h * (j / ny - (1.0 if top else 0.5))
        rows.append([bm.verts.new((w * (i / nx - 0.5), 0, y) if upright else (w * (i / nx - 0.5), y, 0))
                     for i in range(nx + 1)])
    for a, b in zip(rows, rows[1:]):
        for i in range(nx):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    return bm


# -- the experiments ---------------------------------------------------------------------------------------------------
def _spot(i):
    """Where ball i stands: three in the first row, three in the second."""
    return ((i % 3 - 1) * STEP, ROW if i < 3 else ROW2, BALL)


def _ball(i):
    def build():
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=BALL)
        o = kit.mesh_object(BALLS[i], bm, kit.collection(COLL), location=_spot(i), smooth=True)
        kit.paint(o, "Warm White")
        kit.mod(o, "COLLISION")
        o.collision.thickness_outer = SKIN
        return o
    return build


def _dropped(name, i, squares, colour, **cloth):
    def build():
        x, y, z = _spot(i)
        o = kit.mesh_object(name, _grid(squares, squares, SIZE, SIZE), kit.collection(COLL),
                            location=(x, y, z + BALL + DROP), smooth=True)
        kit.paint(o, colour)
        _cloth(o, **cloth)
        return o
    return build


def _fabric(i, kind):
    mass, stiff, bend, damp, quality, colour = FABRIC[kind]
    return _dropped(f"Cloth {kind}", 3 + i, FABRIC_SQUARES, colour, mass=mass, stiff=stiff, bend=bend, damp=damp,
                    quality=quality)


def _rod(name, at, length, upright, radius=0.015):
    def build():
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=radius, radius2=radius, depth=length)
        o = kit.mesh_object(name, bm, kit.collection(COLL), location=at,
                            rotation=(0, 0 if upright else math.radians(90), 0), smooth=30)
        return kit.paint(o, "Dark Wood")
    return build


def _drawn(o, where, action_name):
    """A shape key on `o`, Open, that moves the points `where` gives a new place (index: co), keyed from 0 to 1: the
    points held by the Pin Group follow it, and the cloth follows them."""
    o.shape_key_add(name="Basis")
    key = o.shape_key_add(name=OPEN_KEY, from_mix=False)
    for i, co in where.items():
        key.data[i].co = co
    old = kit.ours(bpy.data.actions, action_name)
    if old is not None:
        bpy.data.actions.remove(old)
    o.data.shape_keys.animation_data_create().action = kit.new_data(bpy.data.actions, action_name)
    for frame, value in ((OPEN_FROM, 0.0), (OPEN_BY, 1.0)):
        key.value = value
        key.keyframe_insert("value", frame=frame)


def _curtain():
    """Pinned along its top; a shape key squeezes the pinned edge to the left, and the cloth below gathers into folds."""
    o = kit.mesh_object(CURTAINNAME, _grid(*CURTAIN_GRID, CURTAIN_W, CURTAIN_H, upright=True, top=True),
                        kit.collection(COLL), location=CURTAIN_AT, smooth=True)
    kit.paint(o, "Sage")
    left, n = -CURTAIN_W / 2, CURTAIN_GRID[0]
    where = {}
    for v in o.data.vertices:                   # (squeezed to the left, in a wave front to back: pleats)
        if v.co.z > -1e-4:
            k = round((v.co.x - left) / CURTAIN_W * n)
            where[v.index] = (left + (v.co.x - left) * OPEN_TO, 0.03 * math.sin(math.pi * k / 4), v.co.z)
    _drawn(o, where, CURTAIN_ACTION)
    _cloth(o, quality=8)
    _pin(o, lambda co: co.z > -1e-4)
    return o


def _flag():
    o = kit.mesh_object(FLAG, _grid(*FLAG_GRID, FLAG_W, FLAG_H, upright=True), kit.collection(COLL),
                        location=(FLAG_AT[0] + FLAG_W / 2, FLAG_AT[1], FLAG_AT[2]), smooth=True)
    kit.paint(o, "Coral")
    _cloth(o, mass=0.15, bend=0.1, damp=1.0)
    _pin(o, lambda co: co.x < -FLAG_W / 2 + 1e-4)
    return o


def _field(name, kind, location, rotation, strength, display):
    def build():
        o = kit.new_object(name, None, kit.collection(COLL), location=location, rotation=rotation)
        o.empty_display_type, o.empty_display_size = display, 0.4
        with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
            bpy.ops.object.forcefield_toggle()
        f = o.field
        f.type, f.strength = kind, strength
        f.use_max_distance, f.distance_max = True, WIND_REACH       # (else it blows on every cloth in the scene)
        if kind == "TURBULENCE":
            f.size, f.flow = GUST_SIZE, GUST_FLOW
        return o
    return build


# (an empty behind the pole, its arrow along the flag and a little across it)
_wind = _field(WINDNAME, "WIND", (FLAG_AT[0] - 0.6, FLAG_AT[1] - 0.15, FLAG_AT[2]),
               (0, math.radians(90), math.radians(12)), WIND_FORCE, "SINGLE_ARROW")
_gusts = _field(GUSTS, "TURBULENCE", (FLAG_AT[0] + 0.5, FLAG_AT[1], FLAG_AT[2]), (0, 0, 0), GUST_FORCE, "SPHERE")


def _pillow():
    """Two flat panels with nothing between their rims but loose edges: Sewing pulls those shut, Pressure fills it."""
    n, s = PILLOW_SQUARES, PILLOW_SIZE
    bm = bmesh.new()
    sheets = []
    for z in (-PILLOW_GAP / 2, PILLOW_GAP / 2):
        sheet = [[bm.verts.new((s * (i / n - 0.5), s * (j / n - 0.5), z)) for i in range(n + 1)] for j in range(n + 1)]
        for j in range(n):
            for i in range(n):
                quad = (sheet[j][i], sheet[j][i + 1], sheet[j + 1][i + 1], sheet[j + 1][i])
                bm.faces.new(quad if z > 0 else quad[::-1])
        sheets.append(sheet)
    for j in range(n + 1):
        for i in range(n + 1):
            if i in (0, n) or j in (0, n):
                bm.edges.new((sheets[0][j][i], sheets[1][j][i]))
    o = kit.mesh_object(PILLOW, bm, kit.collection(COLL), location=PILLOW_AT, smooth=True)
    kit.paint(o, "Mustard")
    m = _cloth(o, quality=8)
    s = m.settings
    s.use_sewing_springs, s.sewing_force_max = True, 5.0
    s.use_pressure, s.uniform_pressure_force = True, PRESSURE
    s.effector_weights.gravity = 0.0
    return o


def _banner_simple():
    o = kit.mesh_object(SIMPLE, _grid(*BANNER_GRID, BANNER_W, BANNER_H, upright=True, top=True), kit.collection(COLL),
                        location=BANNER_AT, smooth=True)
    def corner(co):
        return co.z > -1e-4 and abs(co.x) > BANNER_W / 2 - 1e-4
    _drawn(o, {v.index: (v.co.x * BANNER_TO, 0, v.co.z) for v in o.data.vertices if corner(v.co)}, BANNER_ACTION)
    _cloth(o, bend=2.0)
    _pin(o, corner)                             # (held by its two top corners, which come closer together)
    o.hide_render = True
    o.display_type = "WIRE"
    return o


def _banner_detail():
    """The banner you see: a thick cloth with a raised border and studs, far more than you would want to simulate."""
    w, h = BANNER_W, BANNER_H
    bm = _grid(80, 100, w, h, upright=True, top=True)
    bm.normal_update()
    front = [f for f in bm.faces if 0.03 < w / 2 - abs(f.calc_center_median().x) < 0.07
             or 0.03 < -f.calc_center_median().z < 0.07 or 0.03 < h + f.calc_center_median().z < 0.07]
    for f in front:
        f.material_index = 1
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.006)
    for i in range(5):
        for j in range(6):
            x, z = w * (i - 2) / 6.5, -h * (j + 1) / 7
            got = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=0.018,
                                            matrix=kit.matrix((x, -0.004, z), scale=(1, 0.5, 1)))
            for f in {f for v in got["verts"] for f in v.link_faces}:
                f.material_index = 1
    o = kit.mesh_object(DETAIL, bm, kit.collection(COLL), location=BANNER_AT, smooth=30)
    kit.paint(o, "Teal", "Mustard")
    return o


def _bind():
    """Surface Deform: the detailed banner follows the simple one, bound at frame 1 while both are flat."""
    simple, detail = bpy.data.objects[SIMPLE], bpy.data.objects[DETAIL]
    bpy.context.scene.frame_set(1)
    m = kit.mod(detail, "SURFACE_DEFORM", target=simple)
    bpy.context.view_layer.update()
    if m.is_bound:
        return
    with bpy.context.temp_override(object=detail, active_object=detail, selected_objects=[detail]):
        bpy.ops.object.surfacedeform_bind(modifier=m.name)
    if not m.is_bound:
        raise RuntimeError(f"the Surface Deform on {DETAIL} could not be bound to {SIMPLE}")


# -- the pages ------------------------------------------------------------------------------------------------------------
PIECES = [(POINTS, BALLS[i], _ball(i)) for i in range(3)] + \
         [(POINTS, n, _dropped(n, i, s, "Sky")) for i, (n, s) in enumerate(GRIDS)] + \
         [(FABRICS, BALLS[3 + i], _ball(3 + i)) for i in range(3)] + \
         [(FABRICS, f"Cloth {f}", _fabric(i, f)) for i, f in enumerate(FABRIC)] + \
         [(CURTAIN, RAIL, _rod(RAIL, (CURTAIN_AT[0], CURTAIN_AT[1], CURTAIN_AT[2] + 0.02), CURTAIN_W + 0.2, False)),
          (CURTAIN, CURTAINNAME, _curtain),
          (WIND, POLE, _rod(POLE, (FLAG_AT[0], FLAG_AT[1], 0.9), 1.8, True)),
          (WIND, FLAG, _flag), (WIND, WINDNAME, _wind), (WIND, GUSTS, _gusts),
          (SEWING, PILLOW, _pillow),
          (PROXY, SIMPLE, _banner_simple), (PROXY, DETAIL, _banner_detail)]
SHOWN = {POINTS: 50, FABRICS: 50, CURTAIN: 55, WIND: 45, SEWING: 40, PROXY: 55, BAKE: 50}


def _made(stage):
    return [n for first, n, _b in PIECES if first == stage]


def _bake(o):
    m = cloth_of(o)
    with bpy.context.temp_override(point_cache=m.point_cache, active_object=o, object=o):
        bpy.ops.ptcache.bake(bake=True)


def _unbake(o):
    m = cloth_of(o)
    if m is not None and m.point_cache.is_baked:
        with bpy.context.temp_override(point_cache=m.point_cache, active_object=o, object=o):
            bpy.ops.ptcache.free_bake()


def page(stage):
    """Each page's experiment stands alone, so a page builds only its own (played through), and leaves the others as
    they are. The bake page works on the flag."""
    def do():
        kit.object_mode()
        scene = bpy.context.scene
        scene.frame_start, scene.frame_end = 1, END
        scene.frame_set(1)
        if stage == BAKE:
            for first, name, build in PIECES:
                if first == WIND:
                    kit.need(name, build, kind="EMPTY" if name in (WINDNAME, GUSTS) else "MESH")
            flag = bpy.data.objects[FLAG]
            if cloth_of(flag) is None:          # (one of yours that is not cloth)
                flag = kit.put(FLAG, _flag)
            _unbake(flag)
            _bake(flag)
            scene.frame_set(SHOWN[stage])
            kit.show(flag)
            return
        for first, name, build in PIECES:
            if first == stage:
                kit.put(name, build)
        if stage == PROXY:
            _bind()
        _play(SHOWN[stage])
        made = [bpy.data.objects[n] for n in _made(stage)]
        kit.show(*made)
        kit.show(made[-1] if stage != WIND else bpy.data.objects[FLAG], frame=False)
    return do


def final():
    for stage in (POINTS, FABRICS, CURTAIN, WIND, SEWING, PROXY, BAKE):
        page(stage)()
    return [bpy.data.objects[n] for n in OBJECTS]


def _shape(o):
    """`o`'s evaluated points, in the world."""
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    pts = [ev.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    return pts


def _size(pts, axis):
    return max(p[axis] for p in pts) - min(p[axis] for p in pts)


def check():
    scene, obj = bpy.context.scene, bpy.data.objects
    keep = scene.frame_current
    try:
        _play(END)
        shapes = {n: _shape(obj[n]) for n in OBJECTS if obj[n].type == "MESH"}
        for i, n in enumerate([n for n, _s in GRIDS] + [f"Cloth {f}" for f in FABRIC]):
            x, y, z = _spot(i)
            pts = shapes[n]
            top = max(p.z for p in pts)
            assert z + BALL - 0.005 < top < z + BALL + 0.06, (n, "lies on its ball", top)
            assert min(p.z for p in pts) < z, (n, "hangs down round it")
            inside = min(math.dist(p, (x, y, z)) for p in pts) if n != GRIDS[0][0] else BALL
            assert inside > BALL - 0.01, (n, "goes into the ball", inside)
        wide = {f: _size(shapes[f"Cloth {f}"], 0) + _size(shapes[f"Cloth {f}"], 1) for f in FABRIC}
        assert wide["Silk"] < wide["Leather"], ("silk hangs closer than leather", wide)
        curtain = shapes[CURTAINNAME]
        assert _size(curtain, 0) < CURTAIN_W * 0.55, ("the curtain is drawn", _size(curtain, 0))
        assert _size(curtain, 1) > 0.05, "and hangs in folds"
        flag = shapes[FLAG]
        assert max(p.x for p in flag) > FLAG_AT[0] + FLAG_W * 0.6, "the wind holds the flag out"
        assert cloth_of(obj[FLAG]).point_cache.is_baked
        pillow = shapes[PILLOW]
        half = len(pillow) // 2
        n = PILLOW_SQUARES + 1
        rim = [j * n + i for j in range(n) for i in range(n) if i in (0, n - 1) or j in (0, n - 1)]
        seam = max(math.dist(pillow[k], pillow[half + k]) for k in rim)
        assert seam < 0.03, ("the pillow is sewn shut", seam)
        assert _size(pillow, 2) > 0.12, ("and full", _size(pillow, 2))
        simple, detail = shapes[SIMPLE], shapes[DETAIL]
        assert next(m for m in obj[DETAIL].modifiers if m.type == "SURFACE_DEFORM").is_bound
        assert obj[SIMPLE].hide_render and len(detail) > 10 * len(simple)
        assert abs(min(p.z for p in simple) - min(p.z for p in detail)) < 0.03, "the detailed banner follows"
        assert _size(detail, 1) > 0.03, "the banner sags"
        for n in (WINDNAME, GUSTS):             # (they blow on the flag alone)
            f, at = obj[n].field, obj[n].matrix_world.translation
            near = [m for m, pts in shapes.items() if m != FLAG and cloth_of(obj[m])
                    and min(math.dist(p, at) for p in pts) < f.distance_max]
            assert f.use_max_distance and not near, (n, "reaches other cloths", near)
    finally:
        scene.frame_set(keep)


PAGES = [
    dict(title="How cloth works",
         goal="The tablecloth and Pip's dress use cloth; this tutorial takes it apart. Each page is one small experiment "
              "to play with: points, fabric, pinning, wind, sewing, and detail carried by a simple cloth.",
         steps=["Cloth is a mesh whose points are held together by springs along its edges. Each frame, gravity and wind "
                "pull the points, and the springs pull back.",
                "So three things decide how it looks: how many points it has, how stiff the springs are (the fabric), "
                "and what holds it or stops it (pins and collisions).",
                "It always plays from the first frame: Shift + Left Arrow, then Space.",
                "New to cloth? Do the kitchen's tablecloth first: it has the basic steps, one at a time.",
                f"In the Timeline (along the bottom), set End to {END}."],
         keys=[("Shift + Left Arrow", "back to the first frame"), ("Space", "play / stop"), ("Ctrl + Z", "undo"),
               ("Numpad .", "zoom to the selection"), ("Middle mouse drag", "orbit the view")],
         note="On every page, Do It for Me builds that page's experiment and plays it, so you can start anywhere. An "
              "object of yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="How many points?",
         goal="The same 1 m cloth three times, with 8, 20 and 40 squares along each side, dropped on three balls. Cloth "
              "can only bend at its points.",
         steps=[f"Press Shift + A > Mesh > UV Sphere, Segments 48, Rings 24, Radius {BALL} m; sidebar (N) > Item: "
                f"Location X {-STEP}, Y {ROW:g}, Z {BALL}. Right-click > Shade Smooth.",
                f"Physics tab (the blue circle with an orbit) > Collision. Softbody & Cloth: Thickness Outer {SKIN} m.",
                "Shift + A > Mesh > Grid: X and Y Subdivisions 8, Size 1 m. Same X and Y as the ball, Z "
                f"{2 * BALL + DROP:.2f}. Physics tab > Cloth.",
                f"Collisions: Object Collisions Distance {DISTANCE} m; tick Self Collisions, Distance {DISTANCE} m. Cache: "
                f"End {END}.",
                f"Make two more balls at X 0 and {STEP}, and over them grids with 20 and 40 subdivisions, set up the "
                "same way.",
                "Play it. 8 squares fall like cardboard, 20 like a thick towel, 40 like a sheet."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar"), ("Right-click", "object menu"),
               ("Shift + Left Arrow", "back to the first frame"), ("Space", "play / stop")],
         note="Twice as many squares along a side is four times the points, and much slower. Start coarse to get the "
              "movement right, then add points. For clothes on a person, squares of 1 to 2 cm do well.",
         play=True, slow=True, do=page(POINTS)),
    dict(title="What fabric is it?",
         goal="Silk, denim and leather on three balls: the same 32 x 32 grid with three sets of numbers.",
         steps=["Make three more balls and grids as before (32 subdivisions), or copy them with Shift + D.",
                "On each cloth, click the presets icon at the right of the Cloth panel's header: Silk, Denim, Leather.",
                "Play it, then look at what differs: Physical Properties > Vertex Mass, Stiffness and Damping.",
                "Bending decides most of the look: how much it resists folding. Silk 0.05, denim 10, leather 150.",
                "Tension and Compression: how much it resists stretching and squashing. Raise them if cloth sags like "
                "rubber.",
                "Damping takes the wobble out. Vertex Mass is how hard wind and bumps move it: light cloth flutters, "
                "heavy cloth hangs."],
         keys=[("Click", "select"), ("Shift + D", "duplicate"), ("Shift + Left Arrow", "back to the first frame"),
               ("Space", "play / stop")],
         note="The numbers belong to the points, not to the metre. With many more points the same numbers look heavier "
              "and stretchier, so set the number of points first, then the fabric. Raise Quality Steps if it stretches.",
         play=True, slow=True, do=page(FABRICS)),
    dict(title="Pins that move: a curtain",
         goal="Pinned points do not simulate: they go where your animation puts them, and the rest of the cloth follows. "
              "Pull a curtain's top edge to one side and it falls into real folds.",
         steps=[f"Shift + A > Mesh > Grid: {CURTAIN_GRID[0]} x {CURTAIN_GRID[1]} subdivisions, Size 1 m. Rotation X 90, "
                f"Scale X {CURTAIN_W}, Y {CURTAIN_H}, then Ctrl + A > Rotation & Scale. F2: Curtain.",
                "Press Tab (Edit Mode), 1 (vertex select), and box select (B) the top row. Object Data tab (the green "
                "triangle) > Vertex Groups > +, name it Pin, then Assign. Press Tab.",
                "Object Data tab > Shape Keys: click + twice (Basis, then Key 1). Double-click Key 1: Open.",
                f"With Open picked, press Tab: the top row is still selected. Press S, X, type {OPEN_TO}, Enter; then G, X "
                "and move it to the left end. Press Tab.",
                f"At frame {OPEN_FROM}, hover over Open's Value (0) and press I. At frame {OPEN_BY}, set it to 1 and press "
                "I again.",
                "Physics tab > Cloth: Quality Steps 8; Shape > Pin Group: Pin; Self Collisions ticked. Play it."],
         keys=[("Shift + A", "add menu"), ("Ctrl + A", "apply menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"),
               ("1", "vertex select"), ("B", "box select"), ("S", "scale"), ("G", "move"),
               ("X", "(while scaling or moving) sideways only"), ("I", "(over a field) insert a keyframe")],
         note="Do It for Me also puts the top edge in a small wave, as curtain hooks do, so the pleats come out even. "
              "Weights between 0 and 1 hold a little: a soft edge between held and free looks better than a hard one.",
         play=True, slow=True, do=page(CURTAIN)),
    dict(title="Wind",
         goal="A flag pinned to its pole, held out by one force field and made to billow by another.",
         steps=[f"Make a grid {FLAG_W} x {FLAG_H} m with {FLAG_GRID[0]} x {FLAG_GRID[1]} subdivisions, standing beside a "
                "thin cylinder (the pole). Put its edge at the pole in a Pin group.",
                "Physics tab > Cloth: Vertex Mass 0.15, Stiffness > Bending 0.1, Pin Group Pin.",
                "Shift + A > Force Field > Wind. It blows along its arrow (its Z axis): turn it to point from the pole "
                "along the flag, and a little across it (R).",
                f"Physics tab > Force Fields > Settings: Strength {WIND_FORCE:g}. Falloff: tick Max Distance, "
                f"{WIND_REACH} m.",
                f"Shift + A > Force Field > Turbulence, in the middle of the flag: Strength {GUST_FORCE:g}, Size "
                f"{GUST_SIZE}, the same Max Distance.",
                "Play it. Wind alone holds the flag out stiffly; the turbulence makes it billow."],
         keys=[("Shift + A", "add menu"), ("R", "rotate"), ("F2", "rename"),
               ("Shift + Left Arrow", "back to the first frame"), ("Space", "play / stop")],
         note="A force field blows on every cloth in the scene. Max Distance keeps it in one place; so does the cloth's "
              "own Field Weights, where Wind 0 switches it off for that cloth. Low Field Weights > Gravity makes cloth "
              "float.",
         play=True, slow=True, do=page(WIND)),
    dict(title="Sewing",
         goal="Clothes are sewn from flat pieces, and Blender can sew too. Loose edges between two panels become threads "
              "that pull shut: here a pillow, then filled with air.",
         steps=[f"Shift + A > Mesh > Grid: {PILLOW_SQUARES} x {PILLOW_SQUARES} subdivisions, Size {PILLOW_SIZE} m. Tab, A, "
                f"then Shift + D, Z, {PILLOW_GAP}, Enter: two panels, one above the other.",
                "Press 2 (edge select), Alt + click the rim of one panel, Shift + Alt + click the other's. Right-click > "
                "Bridge Edge Loops: walls between them.",
                "With the walls selected, press X > Only Faces: just their edges are left, one thread between each "
                "pair of points. Press Tab.",
                "Physics tab > Cloth > Shape: tick Sewing, Max Sewing Force 5 (0 means no limit, and it snaps shut).",
                f"Physical Properties > Pressure: tick it, Pressure {PRESSURE:g}. Field Weights: Gravity 0, so it stays in "
                "the air. Play it.",
                "Like the result? Modifier tab, the arrow beside Cloth > Apply; then Tab, A, M > By Distance, 1 cm, joins "
                "the seam for good."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("A", "select all"), ("Shift + D", "duplicate"),
               ("2", "edge select"), ("Alt + click", "select a loop"), ("Shift + Alt + click", "add a loop"),
               ("X", "delete menu"), ("M", "merge menu"), ("Enter", "confirm")],
         note="This is how a shirt is made from a pattern: front and back panels either side of the body, threads at the "
              "shoulders and sides, Collision on the body. Give both panels the same number of points along a seam.",
         play=True, slow=True, do=page(SEWING)),
    dict(title="Detail on top of a simple cloth",
         goal="Never simulate studs, hems and thickness. Simulate a simple sheet, and let the detailed piece ride on it "
              "with Surface Deform.",
         steps=[f"The simple one: a grid {BANNER_W} x {BANNER_H:g} m, {BANNER_GRID[0]} x {BANNER_GRID[1]} subdivisions, "
                "cloth, with only its two top corners pinned. F2: Banner Simple.",
                f"Key the corners closer together ({BANNER_TO:g} of their distance) with a shape key, as for the curtain.",
                "The detailed one: the same size and in the same place, with thickness, a border and studs. F2: Banner "
                "Detailed. It is not cloth.",
                "Go to the first frame, where both are flat. On Banner Detailed: Modifier tab > Add Modifier > Deform > "
                "Surface Deform, Target Banner Simple, then click Bind.",
                "On Banner Simple: Object tab (the orange square) > Visibility, untick Renders; Viewport Display > "
                "Display As Wire.",
                f"Play it: {(BANNER_GRID[0] + 1) * (BANNER_GRID[1] + 1)} points are simulated, and thousands follow."],
         keys=[("Shift + Left Arrow", "back to the first frame"), ("Space", "play / stop"), ("F2", "rename"),
               ("Click", "select")],
         note="Best trick there is for bought clothes with buttons, zips and layers. Bind at the first frame, and bind "
              "again (Unbind, Bind) after any change to either mesh.",
         play=True, slow=True, do=page(PROXY)),
    dict(title="When it goes wrong",
         goal="Cloth fails in a few ways, and each has its own cure. Change one thing at a time, and play from the first "
              "frame each time.",
         steps=["Falls through: does the object have Collision? Then raise Cloth > Quality Steps (to 10, 15), then "
                "Collisions > Quality (to 4, 6).",
                "Pokes through a little: more points in both meshes, or a larger Object Collisions Distance. Thin things "
                "need Thickness Outer on their Collision.",
                "Explodes on frame 2: it starts inside something, or closer to it than the two distances together. Start "
                "it clear, or make the distances smaller.",
                "Trembles for ever: lower Self Collisions Distance to less than half a square, raise Damping, raise "
                "Quality Steps.",
                "Stretches like rubber: raise Tension, and Quality Steps with it.",
                "Moves like syrup, or far too fast: check its size (N > Item > Dimensions: a shirt is 0.7 m, not 70) "
                "and apply its scale with Ctrl + A."],
         keys=[("N", "sidebar"), ("Ctrl + A", "apply menu"), ("Shift + Left Arrow", "back to the first frame"),
               ("Space", "play / stop")],
         note="A body that moves fast is the hardest case. Start the animation with a second or so of standing still for "
              "the cloth to settle, and ease into the pose: cloth cannot follow a jump."),
    dict(title="Bake, and keep it on disk",
         goal="Baking keeps every frame, so you can jump about in the Timeline and render without surprises. The flag is "
              "baked here.",
         steps=["Save the file first: Ctrl + S.",
                "Click the Flag. Physics tab > Cloth > Cache: tick Disk Cache, and the frames go into a folder beside "
                "your .blend file.",
                "Click Bake. Its settings go grey: Delete Bake brings them back.",
                "Several cloths, or cloth on cloth? Bake All Dynamics works them all out together.",
                "Right with a low Quality? Raise it once more for the last bake. Do It for Me leaves Disk Cache off."],
         keys=[("Ctrl + S", "save"), ("Click", "select"), ("Drag", "(in the Timeline) move the playhead"),
               ("Space", "play / stop")],
         note="Always bake before rendering an animation. For a still, Apply as Shape Key (the arrow in the Cloth "
              "modifier's header) keeps the one frame you like, and the simulation can go.",
         play=True, slow=True, do=page(BAKE)),
    dict(title="What next",
         goal="All this goes for clothes on a figure as well: the body has Collision, the waistband and collar are "
              "pinned, the rest is free.",
         steps=["A dress that moves (the character tutorials): cloth on a body, held by a Pin group and moved by "
                "bones.",
                "Make a simple shirt and skirt (the Layfigure tutorials): clothes cut from a Genesis figure.",
                "With Layfigure, Simulate Cloth sets all this up on a fitted garment. Its pins are the vertex group "
                "layfigure_pin: paint it in Weight Paint to hold more or less.",
                "Try it: give the curtain the Silk preset, then Denim. Put the wind on it (Max Distance up). Hang the "
                "pillow from one corner."],
         keys=[("Shift + Left Arrow", "back to the first frame"), ("Space", "play / stop"), ("Ctrl + A", "apply menu"),
               ("Tab", "Edit Mode on and off"), ("Ctrl + Tab", "mode menu: Weight Paint"), ("Ctrl + S", "save"),
               ("I", "(over a field) insert a keyframe")],
         note="Most cloth looks wrong first time. Change one number, play, look; write down what worked."),
]
