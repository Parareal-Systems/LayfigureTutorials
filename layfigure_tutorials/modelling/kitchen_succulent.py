"""A succulent in a pot: one fleshy leaf traced from a drawing, repeated into a rosette by an Array that steps
through an empty, in a spun terracotta pot with a disc of soil.

Teaches: a reference image (Add > Image > Reference, real size); a leaf from a plane (scaling it to the drawing,
loop cuts, fitting rows of points to the outline); Extrude, scaling the top, X-ray to select through, the pivot
point on the 3D cursor; Subdivision Surface; the Array modifier's Object Offset with a turned, scaled and lifted
empty (the golden angle); a Screw profile with Bevel and Subdivision; a filled Circle for the soil; parenting.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import kit, layout

KEY = "kitchen_succulent"
TITLE = "A succulent in a pot"
OBJECTS = ["Succulent", "Succulent Leaf Step", "Succulent Pot", "Succulent Soil"]
REFERENCE = "Succulent Leaf Reference"

X, Y, WORKTOP, _TURN = layout.KITCHEN["Succulent"]
SOIL = 0.07                                  # the soil's height in the pot
PLANT_AT = (X, Y, WORKTOP + SOIL)            # the middle of the rosette, on the soil
# The leaf: a 2 cm plane stretched 4.4 times along Y and moved 4.8 cm out, cut into 4 rows and 2 columns; each
# row of three points is then scaled along X onto the drawing's outline, and the tip's middle point pulled out.
ROWS = [0.004, 0.026, 0.048, 0.07, 0.092]
ROW_SCALE = [0.9, 1.8, 2.2, 1.8, 0.5]        # times the plane's half width, 1 cm
TIP_OUT = 0.006
THICK = 0.01
TOP_SCALE = 0.75
TIP_DOWN = 0.006
TILT = 18                                    # the whole leaf turned up about the plant's middle
CURL = 0.008                                 # the last two rows lifted further
# The rosette: each leaf is the one before, turned by the golden angle, smaller and a little higher
COUNT = 30
TURN = 137.5
SHRINK = 0.93
RISE = 0.002
# Half the pot's outline, drawn from the middle of its floor: out, up the inside, over the rim, down the rim band
# and the outside, under the base
POT = [(0.0, 0.008), (0.031, 0.008), (0.0435, 0.078), (0.044, 0.083), (0.051, 0.083), (0.051, 0.067),
       (0.046, 0.065), (0.037, 0.003), (0.035, 0.0), (0.0, 0.0)]
SOIL_RADIUS = 0.043
SHEET = 0.22                                 # the drawing, metres square


def _coll():
    return kit.collection("Kitchen")


# -- the drawing ---------------------------------------------------------------------------------------------------
def _cage():
    """The leaf's points as the drawing shows them, row by row (x, y), the tip's middle point pulled out."""
    rows = []
    for i, (y, s) in enumerate(zip(ROWS, ROW_SCALE)):
        w = 0.01 * s
        rows.append([(-w, y), (0.0, y + (TIP_OUT if i == len(ROWS) - 1 else 0.0)), (w, y)])
    return rows


def _drawing():
    """A real-size plan of one leaf, 22 cm square, centred on the plant's middle: 1 cm squares, the pot's rim,
    the leaf's outline with its rows and middle line, and a dot for every point to put there."""
    c = kit.Canvas(SHEET, SHEET, px_per_m=4000)
    c.grid(0.01, width=0.0005)
    c.circle((0, 0), POT[4][0], width=0.0005, colour=(0.75, 0.50, 0.40))
    rows = _cage()
    outline = [rows[0][0], rows[0][2]] + [r[2] for r in rows[1:]] + [rows[-1][1]] + [r[0] for r in rows[:0:-1]]
    c.fill(outline, colour=(0.78, 0.88, 0.78))
    for r in rows[1:-1]:
        c.line(r, width=0.0003, colour=(0.45, 0.6, 0.8))
    c.line([r[1] for r in rows], width=0.0003, colour=(0.45, 0.6, 0.8))
    c.line(outline, width=0.0007, closed=True)
    for r in rows:
        for p in r:
            c.circle(p, 0.0009, width=0.0004, fill=(0.10, 0.25, 0.60))
    c.line([(-0.006, 0), (0.006, 0)], width=0.0005, colour=(0.6, 0.15, 0.15))
    c.line([(0, -0.006), (0, 0.006)], width=0.0005, colour=(0.6, 0.15, 0.15))
    return c.image("Succulent Leaf Drawing")


def _reference():
    old = bpy.data.objects.get(REFERENCE)
    if kit.mine(old):            # (removed first: put() would take the drawing's image with it, as it is reused)
        kit.remove_tree(old)
    return kit.reference(REFERENCE, _drawing(), SHEET, location=PLANT_AT, rotation=(0, 0, 0), opacity=0.7)


def _save_drawing():
    kit.save_image(_drawing(), "succulent_leaf.png")


# -- the plant -------------------------------------------------------------------------------------------------
def _leaf(stage):
    """The leaf's bmesh at the end of page `stage`: 3 flat, traced; 4 extruded, shaped, tilted and curled."""
    bm = bmesh.new()
    grid = [[bm.verts.new((x, y, 0.0)) for x, y in row] for row in _cage()]
    for i in range(len(grid) - 1):
        for j in range(2):
            bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
    if stage >= 4:
        row = {v: i for i, r in enumerate(grid) for v in r}
        made = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))["geom"]
        top = [v for v in made if isinstance(v, bmesh.types.BMVert)]
        for v in top:                                   # (each top point is above a point of the outline)
            row[v] = next(i for b, i in row.items() if b not in top and (b.co.xy - v.co.xy).length < 1e-7)
        for v in top:                                   # E, 0.01 (up along the normal); then S, X, 0.75
            v.co.z += THICK
            v.co.x *= TOP_SCALE
            if row[v] == len(ROWS) - 1:                 # the top of the tip, down: a thin point
                v.co.z -= TIP_DOWN
        bmesh.ops.rotate(bm, verts=list(bm.verts), cent=(0, 0, 0),        # R, X, 18 about the 3D cursor
                         matrix=Matrix.Rotation(math.radians(TILT), 3, "X"))
        for v in bm.verts:                              # the last two rows, top and bottom: G, Z, 0.008
            if row[v] >= len(ROWS) - 2:
                v.co.z += CURL
    bm.normal_update()
    return bm


def _plant(stage):
    """The plant (named Succulent): the leaf, from page 6 repeated by an Array that steps through its empty."""
    def build():
        o = kit.mesh_object("Succulent", _leaf(stage), _coll(), location=PLANT_AT, smooth=stage >= 5)
        if stage >= 5:
            kit.mod(o, "SUBSURF", levels=2, render_levels=2)
            kit.paint(o, "Sage")
        if stage >= 6:
            step = kit.new_object("Succulent Leaf Step", None, _coll(), parent=o,
                                  location=(0, 0, RISE), rotation=(0, 0, math.radians(TURN)))
            step.scale = (SHRINK,) * 3
            step.empty_display_type, step.empty_display_size = "PLAIN_AXES", 0.03
            kit.mod(o, "ARRAY", fit_type="FIXED_COUNT", count=COUNT, use_relative_offset=False,
                    use_constant_offset=False, use_object_offset=True, offset_object=step)
        return o
    return kit.put("Succulent", build)


# -- the pot ---------------------------------------------------------------------------------------------------
def _pot(stage):
    """The pot at the end of page `stage`: 7 its outline spun (Screw), 8 Bevel, Subdivision and terracotta;
    9 with the soil."""
    def build():
        o = kit.profile("Succulent Pot", POT, _coll(), location=(X, Y, WORKTOP))
        kit.mod(o, "SCREW", angle=2 * math.pi, axis="Z", steps=32, render_steps=32, use_merge_vertices=True,
                use_normal_calculate=True)
        if stage >= 8:
            kit.mod(o, "BEVEL", width=0.0015, segments=2, limit_method="ANGLE", angle_limit=math.radians(30))
            kit.mod(o, "SUBSURF", levels=2, render_levels=2)
            kit.paint(o, "Terracotta")
        if stage >= 9:
            kit.put("Succulent Soil", lambda: _soil(o))
        return o
    return kit.put("Succulent Pot", build)


def _soil(pot):
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=32, radius=SOIL_RADIUS)
    o = kit.mesh_object("Succulent Soil", bm, _coll(), location=(0, 0, SOIL), parent=pot)
    return kit.paint(o, kit.material("Succulent Soil", colour=(0.07, 0.045, 0.03), roughness=1.0))


# -- pages -----------------------------------------------------------------------------------------------------
def _pivot(kind):
    bpy.context.scene.tool_settings.transform_pivot_point = kind


def page(stage):
    def do():
        scene = bpy.context.scene
        if stage == 2:
            scene.cursor.location = PLANT_AT
            kit.show(_reference())
            return
        if stage <= 6:
            if bpy.data.objects.get(REFERENCE) is None:
                _reference()
            scene.cursor.location = PLANT_AT
            if stage >= 4:
                _pivot("CURSOR")
            o = _plant(stage)
            kit.show(o, bpy.data.objects.get("Succulent Leaf Step") if stage >= 6 else None)
            return
        kit.need("Succulent", lambda: _plant(6))
        kit.show(_pot(stage))
    return do


def final():
    plant = kit.need("Succulent", lambda: _plant(6))
    pot = kit.need("Succulent Pot", lambda: _pot(9))
    if bpy.data.objects.get("Succulent Soil") is None:
        kit.put("Succulent Soil", lambda: _soil(pot))
    return [plant, bpy.data.objects.get("Succulent Leaf Step"), pot, bpy.data.objects["Succulent Soil"]]


def check():
    plant, step = bpy.data.objects["Succulent"], bpy.data.objects["Succulent Leaf Step"]
    pot, soil = bpy.data.objects["Succulent Pot"], bpy.data.objects["Succulent Soil"]
    ref = bpy.data.objects[REFERENCE]
    assert ref.type == "EMPTY" and ref.empty_display_type == "IMAGE" and ref.data is not None
    assert abs(ref.empty_display_size - SHEET) < 1e-6
    # one leaf (a slab of 2 x 15 points), smoothed, then repeated by an Array stepping through the empty
    assert len(plant.data.vertices) == 30 and len(plant.data.polygons) == 8 * 2 + 12, \
        (len(plant.data.vertices), len(plant.data.polygons))
    assert [m.type for m in plant.modifiers] == ["SUBSURF", "ARRAY"], [m.type for m in plant.modifiers]
    arr = plant.modifiers["Array"]
    assert arr.use_object_offset and not arr.use_relative_offset and arr.offset_object == step
    assert arr.count == COUNT and step.parent == plant and step.type == "EMPTY"
    assert abs(math.degrees(step.rotation_euler.z) - TURN) < 0.01 and abs(step.scale.x - SHRINK) < 1e-6
    # real-world size: a rosette about 15 cm across, sitting on the soil
    lo, hi = kit.bounds([plant])
    size = hi - lo
    assert 0.13 < size.x < 0.17 and 0.13 < size.y < 0.17 and 0.03 < size.z < 0.07, size
    assert abs(lo.z - (WORKTOP + SOIL)) < 0.004, (lo.z, WORKTOP + SOIL)
    # the pot: 10 cm across, 8.3 cm tall on the worktop, with the soil 7 cm up inside it
    assert [m.type for m in pot.modifiers] == ["SCREW", "BEVEL", "SUBSURF"], [m.type for m in pot.modifiers]
    plo, phi = kit.bounds([pot])
    psize = phi - plo
    assert 0.098 < psize.x < 0.104 and 0.081 < psize.z < 0.084 and abs(plo.z - WORKTOP) < 1e-3, (psize, plo.z)
    assert soil.parent == pot and abs(soil.matrix_world.translation.z - (WORKTOP + SOIL)) < 1e-4
    assert soil.data.materials[0].name == "Succulent Soil" and pot.data.materials[0].name == "Terracotta"
    # the soil reaches the pot's inside wall all round (no gap), and no leaf cuts through the rim
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    tree = BVHTree.FromObject(pot, dg)
    for a in range(0, 360, 45):
        d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
        hit = tree.ray_cast(Vector((0, 0, SOIL + 0.002)), d)[0]
        assert hit is not None and Vector((hit.x, hit.y)).length < SOIL_RADIUS, (a, hit)
    ev = plant.evaluated_get(dg)
    me = ev.to_mesh()
    rim_top = WORKTOP + POT[3][1]
    for v in me.vertices:
        p = ev.matrix_world @ v.co
        r = Vector((p.x - X, p.y - Y)).length
        if r > POT[3][0] - 0.002:
            assert p.z > rim_top + 0.001, ("a leaf goes through the rim", tuple(p), r)
    ev.to_mesh_clear()


PAGES = [
    dict(title="What you will make",
         goal="A small succulent in a terracotta pot, about 15 cm across, for the end of the worktop. You trace one "
              "fleshy leaf, and an Array repeats it, each leaf turned and a little smaller.",
         steps=["Press Ctrl + N > General for a new file (File > New > General). Or keep your kitchen: the pot goes "
                "at the right end of the worktop.",
                "Delete the default cube if it is there: click it, press X (delete) and pick Delete.",
                "Hover over the 3D view and look around: middle mouse drag orbits, Shift + middle mouse drag pans "
                "and the mouse wheel zooms.",
                "You trace in the top view (Numpad 7). Numpad . (full stop) zooms to the selection."],
         keys=[("Ctrl + N", "new file menu"), ("Click", "select"), ("X", "delete"),
               ("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom"), ("Numpad 7", "top view"), ("Numpad .", "zoom to the selection"),
               ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="A drawing to trace",
         goal="Modelling from a picture is easier than modelling from memory. Load a real-size drawing of one "
              "leaf, seen from above, where the plant will grow.",
         steps=["Put the 3D cursor where the plant grows: press N (sidebar), View tab > 3D Cursor, Location X 1.7, "
                "Y 1.78, Z 0.97.",
                "Click Save the Reference Image below: it writes succulent_leaf.png and copies its path.",
                "Press Numpad 7 (top view), then Shift + A (add menu) > Image > Reference. It will lie flat at the "
                "cursor.",
                "In the file browser, click the path field at the top, press Ctrl + V (paste) and Enter. "
                "Double-click succulent_leaf.png.",
                "Properties editor > Object Data tab (the image icon): set Size 0.22 m, so the drawing is real size "
                "(each square is 1 cm). Tick Opacity and set it to 0.7.",
                "Press F2 (rename) and name it Succulent Leaf Reference."],
         keys=[("N", "sidebar"), ("Numpad 7", "top view"), ("Shift + A", "add menu"), ("Ctrl + V", "paste"),
               ("Enter", "confirm"), ("Double-click", "open a file"), ("F2", "rename")],
         note="The red cross is the middle of the plant, the brown circle the pot's rim, and the dots are where "
              "the leaf's points go.",
         actions=[("Save the Reference Image", "IMAGE_DATA", _save_drawing)],
         do=page(2)),
    dict(title="The leaf's outline: a plane",
         goal="Start the leaf as a plane cut into rows. Fit each row of points to the drawing: narrow at the "
              "plant's middle, widest two thirds of the way out, pointed at the tip.",
         steps=["Press Shift + A > Mesh > Plane: it lands at the cursor. Press F2 and name it Succulent.",
                "Press Tab (Edit Mode), A (select all), then S (scale), 0.01, Enter: a 2 cm square. Press S, Y, "
                "4.4, Enter: as long as the leaf.",
                "Press G (move), Y, 0.048, Enter: its near end is now at the drawing's first row of dots.",
                "Hover over a long side, press Ctrl + R (loop cut), roll the mouse wheel to 3 cuts, click and "
                "right-click. Ctrl + R over a short side: 1 cut down the middle.",
                "Press 1 (vertex select). Drag a box round each row in turn and press S, X and a number, so its ends "
                "land on the dots.",
                "The numbers, from the plant's middle to the tip: 0.9, 1.8, 2.2, 1.8 and 0.5. Then click the tip's "
                "middle point and press G, Y, 0.006, Enter. Press Tab."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("A", "select all"),
               ("S", "scale"), ("Enter", "confirm"), ("Y", "only along Y"), ("G", "move"), ("Ctrl + R", "loop cut"),
               ("Mouse wheel", "(while loop cutting) more cuts"), ("Click", "confirm; select a point"),
               ("Right-click", "(while sliding) leave it centred"), ("1", "vertex select"), ("Drag", "box select"),
               ("X", "only along X")],
         note="Off by a little? Click single points and move them onto their dots with G: the drawing is the "
              "guide, not the numbers.",
         do=page(3)),
    dict(title="Thickness and shape",
         goal="A succulent leaf is fat and fleshy. Extrude the outline into a slab, slim its top edges and its "
              "tip, then tip the leaf up and curl its end.",
         steps=["Press Tab, A, then E (extrude), 0.01, Enter: the leaf is now 1 cm thick. Only the top stays "
                "selected: press S, X, 0.75, Enter to slim its edges.",
                "Press Alt + Z (X-ray), so a box selects points behind others too. Press Numpad 3 (side view).",
                "Drag a box round the top points at the tip end only, then press G, Z, -0.006, Enter: a thin tip.",
                "Press . (full stop: the pivot point menu) > 3D Cursor, so turning happens about the plant's middle.",
                "Press A, then R (rotate), X, 18, Enter: the leaf tips up. If it tips down, press Ctrl + Z and type "
                "-18 instead.",
                "Still in the side view, drag a box round the last two rows of points, top and bottom. Press G, Z, "
                "0.008, Enter: the end curls up a little more. Press Alt + Z and Tab."],
         keys=[("Tab", "Edit Mode on and off"), ("A", "select all"), ("E", "extrude"), ("Enter", "confirm"),
               ("S", "scale"), ("X", "only along or about X"), ("Alt + Z", "X-ray on and off"),
               ("Numpad 3", "side view"), ("Drag", "box select"), ("G", "move"), ("Z", "only up and down"),
               (".", "pivot point menu"), ("R", "rotate"), ("Ctrl + Z", "undo")],
         note="Without X-ray, a box only catches the points you can see. The hidden ones stay behind and the shape "
              "twists.",
         do=page(4)),
    dict(title="Fleshy: Subdivision Surface",
         goal="Subdivision Surface turns the boxy slab into a smooth, plump leaf with a soft point.",
         steps=["In Object Mode, with the leaf selected, press Ctrl + 2: Subdivision Surface at level 2.",
                "Use Object > Shade Smooth.",
                "Material tab (the red sphere): New, named Sage, with a dusty blue-green Base Color and Roughness "
                "0.6."],
         keys=[("Ctrl + 2", "Subdivision Surface, level 2")],
         note="Few points make a smooth shape: the leaf is only 30 points, and Subdivision does the rest. Keep it "
              "that light: the next page repeats it thirty times.",
         do=page(5)),
    dict(title="A rosette: an Array and an empty",
         goal="An Array can step through an empty: each copy is moved, turned and scaled the way the empty is. "
              "Turn, shrink and lift the empty a little, and the copies spiral in to the middle.",
         steps=["Press Shift + A > Empty > Plain Axes: it lands at the cursor, the leaf's origin. Set Radius 0.03 in "
                "its panel, then press F2 and name it Succulent Leaf Step.",
                "Click the empty, Shift + click the leaf and press Ctrl + P (parent) > Object: the empty now moves "
                "with the leaf.",
                "Click the leaf. Properties editor > Modifier tab (the blue wrench) > Add Modifier > Generate > "
                "Array (Legacy), below the Subdivision. Set Count 30.",
                "Untick Relative Offset, tick Object Offset and pick Succulent Leaf Step as its Object. All 30 "
                "leaves sit on top of each other and flicker for now.",
                "Click the empty and press R, Z, 137.5, Enter; S, 0.93, Enter; G, Z, 0.002, Enter.",
                "The rosette appears: each leaf is 7 % smaller and 2 mm higher than the one before."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Click", "select"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent"), ("R", "rotate"),
               ("Z", "about or along Z only"), ("Enter", "confirm"), ("S", "scale"), ("G", "move")],
         note="137.5 degrees is the golden angle: however many leaves there are, no two line up exactly. Real "
              "rosettes and sunflower seeds grow this way.",
         do=page(6)),
    dict(title="The pot: an outline and a Screw",
         goal="A pot is round: draw half of its outline, with the wall's thickness, and spin it with a Screw "
              "modifier.",
         steps=["Press Shift + S > Cursor to World Origin, then Shift + A > Mesh > Plane. Press Tab, A, then M "
                "(merge) > At Center: one point.",
                "Press Numpad 1 (front view). In the sidebar (N), Item tab under Vertex, type X 0, Y 0, Z 0.008: the "
                "middle of the floor.",
                "Ctrl + right-click for each next point and type its X and its Z. Up the inside: 0.031, 0.008; 0.0435, "
                "0.078. The rim's top: 0.044, 0.083; 0.051, 0.083.",
                "Under the rim band: 0.051, 0.067; 0.046, 0.065. Down the outside and under the base: 0.037, 0.003; "
                "0.035, 0; 0, 0.",
                "Press Tab, then F2, and name it Succulent Pot. Set Location X 1.7, Y 1.78, Z 0.9: on the worktop, "
                "under the plant.",
                "Add Modifier > Generate > Screw: Steps Viewport 32, Render 32, tick Merge. In its Normals panel "
                "(the way faces point), tick Calculate Order."],
         keys=[("Shift + S", "snap menu"), ("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"),
               ("A", "select all"), ("M", "merge menu"), ("Numpad 1", "front view"), ("N", "sidebar"),
               ("Ctrl + right-click", "add a joined point"), ("F2", "rename")],
         note="If the Screw makes a ring with a hole in the middle, the outline is off the object's origin. Its "
              "first and last points must have X 0.",
         do=page(7)),
    dict(title="Terracotta: Bevel and Subdivision",
         goal="The Screw shades every face smooth, so the pot's sharp corners look smeared. A narrow Bevel gives "
              "each corner faces of its own, Subdivision smooths the rest, and terracotta gives it its colour.",
         steps=["Add Modifier > Generate > Bevel, below the Screw: Amount 0.0015 m, Segments 2, Limit Method Angle "
                "(30 degrees).",
                "Press Ctrl + 2 for Subdivision Surface at level 2, at the bottom of the stack.",
                "Material tab: New, named Terracotta, with an orange-brown Base Color and Roughness 0.7."],
         keys=[("Ctrl + 2", "Subdivision Surface, level 2")],
         note="Without the Bevel, Subdivision would round the rim and the band into soft sausages. The bevel puts "
              "two edges close to every sharp corner, and close edges keep a corner crisp.",
         do=page(8)),
    dict(title="Soil, and a variation",
         goal="A flat disc of dark soil fills the pot just below its rim, under the rosette.",
         steps=["Click the pot, then press Shift + S > Cursor to Selected: the middle of its base.",
                "Press Shift + A > Mesh > Circle. In its panel: Vertices 32, Radius 0.043, Fill Type N-Gon (one face "
                "with many sides).",
                "Press G, Z, 0.07, Enter: up to the plant's base. Press F2 and name it Succulent Soil.",
                "Material tab: New, named Succulent Soil, a very dark brown with Roughness 1.",
                "Click the soil, Shift + click the pot and press Ctrl + P > Object: move the pot and the soil goes "
                "with it.",
                "Press Z (shading menu) > Material Preview to see the colours."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar"), ("Tab", "Edit Mode on and off"), ("Ctrl + R", "loop cut"),
               ("E", "extrude"), ("Alt + Z", "X-ray on and off"), (".", "pivot point menu"),
               ("Ctrl + 2", "Subdivision Surface"), ("Ctrl + P", "parent"), ("Z", "shading menu")],
         note="Try a variation: click Succulent Leaf Step and change its Rotation Z in the sidebar's Item tab. 120 "
              "lines the leaves up in three rows, 90 in four.",
         do=page(9)),
]
