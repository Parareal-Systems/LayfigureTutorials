"""Floor tiles: one block of four tiles, repeated with two Array modifiers, given thickness and rounded edges.

Teaches: a plane scaled to size and its scale applied; duplicating faces in Edit Mode; material slots and
assigning them to faces; the Array modifier (constant offset, in metres); the modifier stack's order
(Solidify before Bevel); a grout plane under the gaps.
"""
import bmesh

from . import kit, layout

KEY = "kitchen_tiles"
TITLE = "Floor tiles"
OBJECTS = ["Floor Tiles", "Floor Grout"]

TILE = 0.38             # one tile, metres
GAP = 0.02              # the grout line between tiles
PITCH = TILE + GAP      # tile to tile
BLOCKS = 5              # blocks of 2 x 2 tiles along each side: 5 x 0.8 = the 4 m floor
THICK = 0.015
BEVEL = 0.004
START = -layout.KITCHEN_SIZE / 2 + GAP / 2 + TILE / 2      # the first tile's centre, near the front left corner


def _tiles(stage):
    """The tiles as they are at the end of page `stage`: 1 one tile, 2 a 2 x 2 block in two colours,
    3 an Array along X, 4 and along Y, 5 Solidify, 6 Bevel."""
    def build():
        bm = bmesh.new()
        spots = [(0, 0)] if stage < 2 else [(0, 0), (1, 0), (0, 1), (1, 1)]
        for i, j in spots:
            m = kit.matrix((i * PITCH, j * PITCH, 0))
            r = bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=TILE / 2, matrix=m)
            if (i + j) % 2:
                for f in {f for v in r["verts"] for f in v.link_faces}:
                    f.material_index = 1
        o = kit.mesh_object("Floor Tiles", bm, kit.collection("Kitchen"), location=(START, START, 0))
        kit.paint(o, "Tile Light", "Tile Dark") if stage >= 2 else kit.paint(o, "Tile Light")
        if stage >= 3:
            kit.mod(o, "ARRAY", "Array X", count=BLOCKS, use_relative_offset=False, use_constant_offset=True,
                    constant_offset_displace=(2 * PITCH, 0, 0))
        if stage >= 4:
            kit.mod(o, "ARRAY", "Array Y", count=BLOCKS, use_relative_offset=False, use_constant_offset=True,
                    constant_offset_displace=(0, 2 * PITCH, 0))
        if stage >= 5:
            kit.mod(o, "SOLIDIFY", thickness=THICK, offset=-1.0)
        if stage >= 6:
            kit.mod(o, "BEVEL", width=BEVEL, segments=2, limit_method="ANGLE")
        return o
    return kit.put("Floor Tiles", build)


def _grout(tiles):
    def build():
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=layout.KITCHEN_SIZE / 2)
        o = kit.mesh_object("Floor Grout", bm, kit.collection("Kitchen"), location=(0, 0, -THICK * 0.6))
        return kit.paint(o, "Grout")
    return kit.put("Floor Grout", build)


def page(stage):
    def do():
        o = _tiles(stage)
        if stage >= 7:
            _grout(o)
        kit.show(o)
    return do


def final():
    o = kit.need("Floor Tiles", lambda: _tiles(6))
    return [o, kit.need("Floor Grout", lambda: _grout(o))]


def check():
    import bpy
    o = bpy.data.objects["Floor Tiles"]
    assert [m.type for m in o.modifiers] == ["ARRAY", "ARRAY", "SOLIDIFY", "BEVEL"], [m.type for m in o.modifiers]
    lo, hi = kit.bounds([o])
    size = hi - lo
    assert abs(size.x - (layout.KITCHEN_SIZE - GAP)) < 0.01 and abs(size.y - (layout.KITCHEN_SIZE - GAP)) < 0.01, size
    assert abs(hi.z) < 1e-4 and abs(lo.z + THICK) < 1e-3, (lo.z, hi.z)    # the top of the tiles is the floor, z = 0
    assert len(o.data.materials) == 2


PAGES = [
    dict(title="What you will make",
         goal="A tiled kitchen floor, 4 m square, in two colours with grout lines between the tiles. You model one "
              "block of four tiles, and modifiers repeat it, give it thickness and round its edges.",
         steps=["Start a new file: press Ctrl + N > General (File > New > General). Or keep your scene: the floor goes "
                "in the middle.",
                "Delete the default cube: click it, press X and pick Delete.",
                "Hover over the 3D view to look around: middle mouse drag orbits, Shift + middle mouse drag pans and "
                "the mouse wheel zooms.",
                "Press Numpad 7 to look straight down. Numpad . (the full stop on the number pad) zooms to the "
                "selected object."],
         keys=[("Ctrl + N", "new file menu"), ("Click", "select an object"), ("X", "delete menu"),
               ("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom in and out"), ("Numpad 7", "look straight down"),
               ("Numpad .", "zoom to the selection"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="One tile",
         goal="Start with a single square tile, 38 cm across, near the front left corner of the floor.",
         steps=["Press Shift + A (the Add menu) > Mesh > Plane. A 2 m square appears at the 3D cursor.",
                "Press S (scale), type 0.19 and press Enter: 2 m x 0.19 is 0.38 m.",
                "Press Ctrl + A > Scale (Object menu > Apply > Scale). The scale reads 1 again, and the tile is "
                "0.38 m in its own right.",
                "Press N for the sidebar. In its Item tab, set Location X -1.8 and Y -1.8.",
                "Press F2 (rename), type Floor Tiles and press Enter."],
         keys=[("Shift + A", "add menu"), ("S", "scale"), ("Enter", "confirm"), ("Ctrl + A", "apply menu: Scale"),
               ("N", "sidebar on and off"), ("F2", "rename")],
         note="Apply the scale before adding modifiers: they work in the object's own size. On an object scaled to "
              "0.19, a 4 mm bevel would come out 0.76 mm. Item tab > Scale should read 1, 1, 1.",
         do=page(1)),
    dict(title="A block of four, in two colours",
         goal="Make a 2 x 2 block of tiles with the two dark ones on a diagonal. Repeating this block makes a "
              "chequered floor.",
         steps=["With the tile selected, press Tab (Edit Mode on and off), then A to select it all.",
                "Press Shift + D (duplicate), then X, type 0.4 and press Enter: a copy 40 cm to the right (38 cm "
                "tile + 2 cm grout).",
                "Press A to select both, then Shift + D, Y, 0.4, Enter: four tiles.",
                "Properties editor (bottom right) > Material tab (the red sphere, near the bottom of the tab column): "
                "click New and name it Tile Light.",
                "Click + (right of the slot list) to add a second slot. Click New, name it Tile Dark and make its "
                "Base Color dark.",
                "Press 3 (face select). Click the top left tile, Shift + click the bottom right one, pick Tile Dark "
                "in the list and click Assign. Press Tab."],
         keys=[("Tab", "Edit Mode on and off"), ("A", "select all"), ("Shift + D", "duplicate"),
               ("X / Y", "(while moving) only along that axis"), ("Enter", "confirm"),
               ("3", "face select (1 vertex, 2 edge)"), ("Click", "select"), ("Shift + click", "add to the selection")],
         note="A material slot is a place for one material; faces remember which slot they use. Assign puts the "
              "selected faces in the highlighted slot.",
         do=page(2)),
    dict(title="Repeat it along X",
         goal="An Array modifier repeats the block. Five copies, 0.8 m apart, cover the floor from left to right.",
         steps=["Properties editor > Modifier tab (the blue wrench) > Add Modifier > Generate > Array (Legacy).",
                "Set Count 5.",
                "Untick Relative Offset (it counts in object widths) and tick Constant Offset (in metres). Set its "
                "Distance X to 0.8 (two tiles and two grout lines), Y and Z to 0.",
                "Double-click the modifier's name in its header, type Array X and press Enter."],
         keys=[("Double-click", "rename the modifier"), ("Enter", "confirm"), ("Ctrl + Z", "undo")],
         note="Pick Array (Legacy), not the plain Array above it: that one is a newer, node-based array with "
              "different settings.",
         do=page(3)),
    dict(title="And along Y",
         goal="A second Array repeats the row of blocks five times away from you: the whole floor.",
         steps=["Add Modifier > Generate > Array (Legacy) again. It goes below the first one.",
                "Set Count 5. Untick Relative Offset, tick Constant Offset, and set Distance X 0, Y 0.8.",
                "Double-click its name, type Array Y and press Enter.",
                "Press Numpad 7 to look from above: 10 x 10 tiles in a chequer."],
         keys=[("Double-click", "rename the modifier"), ("Enter", "confirm"), ("Numpad 7", "top view")],
         note="Modifiers run from the top of the list down: the second Array repeats everything the first one "
              "made. Their order matters, as the Bevel page shows.",
         do=page(4)),
    dict(title="Thickness: Solidify",
         goal="Real tiles are a centimetre or two thick. The Solidify modifier gives every tile a thickness, without "
              "modelling it.",
         steps=["Add Modifier > Generate > Solidify. It goes at the bottom of the stack (the list of modifiers), "
                "after the arrays.",
                "Set Thickness 0.015 m and Offset -1, so the tiles grow downwards and their tops stay at floor level.",
                "Orbit (middle mouse drag) down to the floor's edge to see the thickness."],
         keys=[("Middle mouse drag", "orbit the view"), ("Tab", "Edit Mode on and off"), ("A", "select all"),
               ("Shift + N", "make faces point outwards")],
         note="If Solidify grows the wrong way, the faces point down. Press Tab, A, then Shift + N (Mesh > Normals > "
              "Recalculate Outside), or set Offset to 1.",
         do=page(5)),
    dict(title="Rounded edges: Bevel",
         goal="Sharp edges never catch the light. A small bevel rounds every tile's edges, which is what makes a "
              "model look real.",
         steps=["Add Modifier > Generate > Bevel, at the bottom of the stack.",
                "Set Amount 0.004 m and Segments 2.",
                "Limit Method: Angle (30°). Only the tiles' corners and rims are rounded.",
                "Try dragging Bevel above Solidify by its grip (the dots at the right of its header). The flat tiles "
                "have no edges to round yet, so the bevel does nothing. Drag it back to the bottom."],
         keys=[("Drag", "(grip) move a modifier up or down"), ("Ctrl + Z", "undo")],
         note="Bevel after Solidify: the stack is a recipe, applied top to bottom. A bevel can only round edges "
              "that already exist.",
         do=page(6)),
    dict(title="The grout",
         goal="Fill the gaps with grout: one dark plane just below the tiles.",
         steps=["Press Shift + A > Mesh > Plane. Press S, type 2 and press Enter: 4 m across, the size of the floor.",
                "Press G (move), then Z (up and down only), type -0.009 and press Enter. The plane sits just under "
                "the tiles' tops, so it shows only in the gaps.",
                "Material tab: New, name it Grout and give it a mid grey. Press F2 and name the plane Floor Grout.",
                "Press Z (the shading menu) > Material Preview to see the colours."],
         keys=[("Shift + A", "add menu"), ("G", "move"), ("S", "scale"),
               ("X / Y / Z", "(while moving) only along that axis"), ("Enter", "confirm"),
               ("Tab", "Edit Mode on and off"), ("Shift + D", "duplicate"),
               ("Ctrl + A", "apply menu: Scale"), ("F2", "rename"), ("Z", "shading menu")],
         note="That is the whole floor. To change the tiles, change the first block in Edit Mode: the arrays, "
              "thickness and bevels follow.",
         do=page(7)),
]
