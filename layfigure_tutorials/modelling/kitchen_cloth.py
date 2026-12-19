"""A tablecloth: a round cloth dropped onto the dining table by a cloth simulation, then kept in its draped shape.

Teaches: a circle filled with a grid of quads (Grid Fill); Collision on the table; the Cloth physics settings
(Quality Steps, Stiffness: Tension, Compression, Shear, Bending; collision Distance; Self Collisions); playing a
simulation from the first frame and its cache; baking; keeping the settled shape (Apply as Shape Key); Solidify
and Subdivision Surface on the result.
"""
import bmesh
import bpy

from . import kit, kitchen_table, layout

KEY = "kitchen_cloth"
TITLE = "A tablecloth (cloth simulation)"
OBJECTS = ["Tablecloth"]

RADIUS = 0.75          # 1.5 m across: it hangs 20 cm over the 1.1 m table
SPAN = 40              # Grid Fill span: a 40 x 40 grid, squares of about 4 cm
DROP = 0.08            # it starts 8 cm above the table top
END = 72               # 3 seconds: settled by then
QUALITY = 8
BENDING = 2.0
DISTANCE = 0.005       # how close the cloth comes to the table, and to itself
TABLE_SKIN = 0.003     # the table's Collision: Thickness Outer
THICK = 0.003          # Solidify


def _table(stage):
    """The dining table (yours, or the table tutorial's own if there is none); from page 3 its top has Collision."""
    top = kit.need("Dining Table", lambda: kitchen_table.final()[0], kind="MESH")     # (it gets a Collision)
    if stage >= 3:
        kit.mod(top, "COLLISION")
        top.collision.thickness_outer = TABLE_SKIN
        top.collision.use_culling = False          # Single Sided off: it pushes the cloth back up over the round rim
    return top


def _disc():
    """A flat circle of SPAN * 4 points, filled with a SPAN x SPAN grid of quads (what Face > Grid Fill makes)."""
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=False, segments=SPAN * 4, radius=RADIUS)
    bm.verts.ensure_lookup_table()
    n = len(bm.verts)

    def side(start):
        vs = bm.verts
        return [next(e for e in vs[i % n].link_edges if e.other_vert(vs[i % n]) is vs[(i + 1) % n])
                for i in range(start, start + SPAN)]
    bmesh.ops.grid_fill(bm, edges=side(0) + side(2 * SPAN), use_interp_simple=False)
    if sum(f.normal.z for f in bm.faces) < 0:      # the top of the cloth faces up
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    return bm


def _simulate():
    """Work the cloth out frame by frame from the first (what playing it does)."""
    scene = bpy.context.scene
    for f in range(1, END + 1):
        scene.frame_set(f)


def _cloth_builder(stage):
    """The tablecloth at the end of page `stage`: 2 flat, 4 cloth, 5 its collisions, 6 played, 7 baked, 8 its
    draped shape kept as a shape key, 9 thick, smooth and linen-coloured."""
    def build():
        o = kit.mesh_object("Tablecloth", _disc(), kit.collection("Kitchen"))
        layout.place(o, layout.KITCHEN, "Tablecloth", dz=DROP)
        if stage < 4:
            return o
        m = o.modifiers.new("Cloth", "CLOTH")
        s = m.settings
        s.quality = QUALITY
        s.tension_stiffness = s.compression_stiffness = 15.0
        s.shear_stiffness = 5.0
        s.bending_stiffness = BENDING
        m.point_cache.frame_start, m.point_cache.frame_end = 1, END
        if stage >= 5:
            c = m.collision_settings
            c.distance_min = DISTANCE
            c.use_self_collision = True
            c.self_distance_min = DISTANCE
        scene = bpy.context.scene
        keep = scene.frame_current
        if stage == 6:
            _simulate()
        elif stage == 7:
            scene.frame_set(1)
            with bpy.context.temp_override(point_cache=m.point_cache, active_object=o, object=o):
                bpy.ops.ptcache.bake(bake=True)
            scene.frame_set(END)
        elif stage >= 8:
            _simulate()
            with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
                bpy.ops.object.modifier_apply_as_shapekey(modifier=m.name)
            o.data.shape_keys.key_blocks[-1].value = 1.0
            scene.frame_set(keep)
        if stage >= 9:
            kit.mod(o, "SOLIDIFY", thickness=THICK)
            kit.mod(o, "SUBSURF", levels=2, render_levels=2)
            kit.shade(o, True)
            kit.paint(o, "Linen")
        return o
    return build


def page(stage):
    def do():
        top = _table(stage)
        if stage == 3:
            kit.need("Tablecloth", _cloth_builder(2))
            kit.show(top)
            return
        if stage >= 4:
            scene = bpy.context.scene
            scene.frame_start, scene.frame_end = 1, END
        o = kit.put("Tablecloth", _cloth_builder(stage))
        kit.show(o)
    return do


def final():
    _table(3)
    return [kit.need("Tablecloth", _cloth_builder(9))]


def check():
    o = bpy.data.objects["Tablecloth"]
    top = bpy.data.objects["Dining Table"]
    assert [m.type for m in o.modifiers] == ["SOLIDIFY", "SUBSURF"], [m.type for m in o.modifiers]
    keys = o.data.shape_keys.key_blocks
    assert [k.name for k in keys] == ["Basis", "Cloth"] and keys["Cloth"].value == 1.0, [k.name for k in keys]
    assert "COLLISION" in [m.type for m in top.modifiers]
    assert len(o.data.polygons) == SPAN * SPAN and all(len(p.vertices) == 4 for p in o.data.polygons)
    lo, hi = kit.bounds([o])
    tlo, thi = kit.bounds([top])
    x, y, _z, _t = layout.KITCHEN["Tablecloth"]
    assert thi.z < hi.z < thi.z + 0.04, ("the cloth rests on the table top", hi.z, thi.z)
    assert thi.z - 0.26 < lo.z < thi.z - 0.12, ("it hangs about 20 cm over the edge", lo.z)
    for a in (0, 1):
        assert 1.12 < hi[a] - lo[a] < 1.45, ("wider than the table, narrower than flat", hi - lo)
    assert abs((lo.x + hi.x) / 2 - x) < 0.06 and abs((lo.y + hi.y) / 2 - y) < 0.06, "it stays centred"
    assert [s.material.name for s in o.material_slots] == ["Linen"]


PAGES = [
    dict(title="What you will make",
         goal="A round linen tablecloth, 1.5 m across, dropped onto the dining table. You make it flat, and a "
              "cloth simulation works out how it falls, folds and hangs.",
         steps=["You need the round dining table. Keep your scene if you made it; if not, Do It for Me on the next "
                "page makes one for you.",
                "The table is at X 0.55, Y -0.45, its top 76 cm up. Click it and press Numpad . (zoom to the "
                "selection).",
                "Look around: middle mouse drag to orbit, Shift + middle mouse drag to pan, mouse wheel to zoom."],
         keys=[("Click", "select"), ("Numpad .", "zoom to the selection"), ("Middle mouse drag", "orbit the view"),
               ("Shift + middle mouse drag", "pan the view"), ("Mouse wheel", "zoom"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere (pages that "
              "simulate take a few seconds). An object of yours with the same name is kept (renamed and hidden). "
              "Ctrl + Z undoes a Do It for Me."),
    dict(title="A round cloth",
         goal="Cloth can only bend where it has edges, so it needs plenty of evenly spaced points. Make a flat "
              "circle 1.5 m across, filled with a grid of square faces, floating just above the table.",
         steps=["Press Shift + A (add menu) > Mesh > Circle. In the Add Circle panel (bottom left), set Vertices 160, "
                "Radius 0.75 m, Fill Type Nothing.",
                "Press N (the sidebar). In its Item tab, set Location X 0.55, Y -0.45, Z 0.84: 8 cm above the table "
                "top.",
                "Press F2 (rename), type Tablecloth and press Enter.",
                "Press Tab (Edit Mode on and off) and A to select the whole ring. Press Ctrl + F (the Face menu) > "
                "Grid Fill.",
                "In the Grid Fill panel (bottom left), set Span 40 and Offset 0. The 160 points make four sides of "
                "40, and the circle fills with a 40 x 40 grid of squares.",
                "Press Tab to go back to Object Mode."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar on and off"), ("F2", "rename"), ("Enter", "confirm"),
               ("Tab", "Edit Mode on and off"), ("A", "select all"), ("Ctrl + F", "(Edit Mode) face menu")],
         note="Squares of about 4 cm suit a tablecloth. Smaller ones fold more finely but take longer to "
              "simulate.",
         do=page(2)),
    dict(title="The table is in the way: Collision",
         goal="Cloth only stops at objects that have Collision; everything else it falls through. Give the table "
              "top Collision, so the cloth lands on it.",
         steps=["Click the table top (or Dining Table in the Outliner, top right).",
                "In the Properties editor, open the Physics tab (the blue circle with an orbit round it, below the "
                "blue wrench). Click Collision.",
                "In Collision's Softbody & Cloth section, set Thickness Outer 0.003 m: the gap the cloth keeps from "
                "the table. Too big, and the cloth floats.",
                "Untick Single Sided.",
                "The column and the base need nothing: the cloth never reaches them."],
         keys=[("Click", "select")],
         note="Single Sided pushes cloth out to the side the faces point to. At this table's rounded rim, it would "
              "push the hanging cloth back up over the edge.",
         do=page(3)),
    dict(title="Make it cloth",
         goal="Turn the circle into cloth and say what kind of fabric it is: how carefully Blender works it out, "
              "how much it stretches and how easily it folds.",
         steps=["Click the Tablecloth. In the Physics tab, click Cloth.",
                "Set Quality Steps to 8. More steps per frame make steadier cloth, but it takes longer to work out.",
                "Under Stiffness, leave Tension and Compression at 15 and Shear at 5: how much it resists "
                "stretching and skewing.",
                "Set Bending to 2: how much it resists folding. Low is silk, high is leather.",
                "In the Timeline (along the bottom of the window), set End to 72: three seconds, long enough to "
                "settle.",
                "In the Cloth settings' Cache section, set End to 72 as well."],
         keys=[("Click", "select")],
         note="The presets button at the top right of the Cloth panel has Cotton, Denim, Leather, Rubber and Silk "
              "to start from.",
         do=page(4)),
    dict(title="Collisions with the table, and with itself",
         goal="Two more settings: how close the cloth comes to the table, and whether its folds may pass through "
              "each other.",
         steps=["In Cloth > Collisions > Object Collisions, set Distance 0.005 m.",
                "Tick Self Collisions (the checkbox in its header) and set its Distance to 0.005 m too. Where the "
                "cloth folds onto itself, the folds stay apart.",
                "Leave Collisions' Quality at 2."],
         keys=[],
         note="Self Collisions costs time, so it starts off. A flag or a flat curtain that never touches itself "
              "does not need it; folds and crumples do.",
         do=page(5)),
    dict(title="Let it fall",
         goal="Play the animation. Blender works the cloth out frame by frame as it drops onto the table and "
              "settles into folds.",
         steps=["Hover over the 3D view. Press Shift + Left Arrow (jump to frame 1: a simulation always starts "
                "there), then Space (play).",
                "The first time, it plays slowly: every frame is being worked out. Press Space to stop.",
                "Play it again: it is quick now, because the frames are kept in the cache. Left Arrow and Right "
                "Arrow step one frame back or on.",
                "Try it: set Bending to 0.5 and play again from frame 1. The cache is thrown away and the cloth "
                "falls again, softer, with smaller folds.",
                "Put Bending back to 2 and play it once more."],
         keys=[("Shift + Left Arrow", "back to the first frame"), ("Space", "play / stop"),
               ("Left Arrow / Right Arrow", "one frame back / on")],
         note="If the cloth falls through the table, check that the table top has Collision, then raise Quality "
              "Steps.",
         play=True, slow=True,
         do=page(6)),
    dict(title="Bake it",
         goal="Baking works out the whole simulation once and keeps it, so every frame is ready at once and the "
              "cloth cannot change by accident.",
         steps=["Click the Tablecloth. In Physics tab > Cloth > Cache, click Bake: Blender works through frames 1 "
                "to 72.",
                "Drag the playhead in the Timeline, or press Shift + Right Arrow (last frame): every frame shows "
                "straight away.",
                "While it is baked, the cloth's settings are greyed out. To change one, click Delete Bake, change "
                "it, then Bake again."],
         keys=[("Click", "select"), ("Drag", "(in the Timeline) move the playhead"),
               ("Shift + Right Arrow", "to the last frame"), ("Ctrl + S", "save the file")],
         note="A bake in an unsaved file is kept in memory and lost when Blender closes. Save the file first "
              "(Ctrl + S) and tick Disk Cache to keep it in a folder beside the .blend file.",
         play=True, slow=True,
         do=page(7)),
    dict(title="Keep the draped shape",
         goal="A tablecloth that has settled does not need to keep simulating. Make the last frame the cloth's own "
              "shape: then it stays draped on every frame, and other modifiers work on the draped shape.",
         steps=["Press Shift + Right Arrow to go to the last frame (72).",
                "Open the Modifier tab (the blue wrench). In the Cloth modifier's header, click the small down arrow "
                "and pick Apply as Shape Key.",
                "The Cloth modifier goes, and a shape key called Cloth holds its last frame.",
                "Open the Object Data tab (the green triangle) > Shape Keys. Click Cloth and set its Value to 1: the "
                "cloth lies draped over the table on every frame."],
         keys=[("Shift + Right Arrow", "to the last frame")],
         note="Basis is the flat circle you started from, and Value blends between the two: 0.5 is a cloth caught "
              "halfway.",
         slow=True,
         do=page(8)),
    dict(title="Thickness and soft folds",
         goal="Real cloth has a little thickness, and its folds are soft and round. Solidify gives it 3 mm, "
              "Subdivision Surface smooths the folds, and a linen colour finishes it.",
         steps=["In the Modifier tab, click Add Modifier > Generate > Solidify (it gives a surface thickness). Set "
                "Thickness 0.003 m.",
                "Hover over the 3D view and press Ctrl + 2 (Add Modifier > Generate > Subdivision Surface): it goes "
                "below the Solidify. Levels Viewport 2, Render 2.",
                "Right-click the cloth in the 3D view > Shade Smooth.",
                "In the Material tab (the red sphere), click New, name it Linen and give it a cream Base Color.",
                "Press Z (shading menu) > Material Preview to see it."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"),
               ("Ctrl + F", "(Edit Mode) face menu"), ("Shift + Left Arrow", "back to the first frame"),
               ("Space", "play / stop"), ("Shift + Right Arrow", "to the last frame"),
               ("Ctrl + 2", "add Subdivision Surface, level 2"), ("Right-click", "object menu"),
               ("Z", "shading menu")],
         note="Try a variation: a square cloth from a Grid (Shift + A > Mesh > Grid, Size 1.5 m, 40 subdivisions "
              "each way). Dropped the same way, its four corners hang down in points.",
         slow=True,
         do=page(9)),
]
