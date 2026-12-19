"""1. The room: the corner of a study room (floor, back wall, left wall) with a window, made from the default cube.

The first tutorial of the series, so it also introduces Blender: the editors, looking around, selecting, G / R / S
with axis locks and typed values, Object and Edit Mode, vertices, edges and faces. Then: deleting faces; Solidify
for the walls' thickness; Bevel for soft edges; a Boolean cutter (parented, shown as Wire) for the window hole;
loop cuts, inset and extrude for the window frame; material slots; extruding faces for a skirting board.
"""
import math

import bmesh

from . import kit, layout

KEY = "room_shell"
TITLE = "1. The room, walls and a window"
OBJECTS = ["Room", "Room Window Cutter", "Room Window Frame", "Room Window Glass", "Room Skirting"]

HALF = layout.ROOM_SIZE / 2          # 1.5: the inside faces of the walls are at y = 1.5 and x = -1.5
HEIGHT = layout.WALL_HEIGHT
THICK = layout.WALL_THICKNESS
BEVEL = 0.01
WIN_X, WIN_Z = -0.4, 1.5             # the middle of the window on the back wall
WIN_W, WIN_H = 0.9, 1.2              # the hole
FRAME_W, FRAME_H = 1.0, 1.3          # the frame: 5 cm over the wall all round the hole
BAR = 0.06                           # the frame's bars (the inset)
FRAME_BACK = HALF + THICK + 0.03     # the frame plane starts just behind the wall...
FRAME_DEPTH = 0.18                   # ...and is pushed out 18 cm, 3 cm proud of the wall inside the room
SKIRT, SKIRT_H = 0.02, 0.1           # the skirting board: 2 cm thick, 10 cm tall
COLL = "Study Room"
UPRIGHT = (math.radians(90), 0.0, 0.0)   # a plane stood up, facing the room (-Y)
LAST = 12


def _coll():
    return kit.collection(COLL)


def _cutter(room):
    def build():
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        o = kit.mesh_object("Room Window Cutter", bm, kit.utilities(), location=(WIN_X, HALF + THICK / 2, WIN_Z),
                            parent=room)
        o.scale = (WIN_W, 0.5, WIN_H)
        o.display_type = "WIRE"
        o.hide_render = True
        return o
    return kit.put("Room Window Cutter", build)


def _room(stage):
    """The room as it is at the end of page `stage`: 5 a box, 6 the corner (three faces), 7 Solidify, 8 Bevel,
    9 the window's Boolean, 11 two materials (plaster walls, a wooden floor)."""
    def build():
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=kit.matrix((0, 0, HEIGHT / 2), scale=(2 * HALF, 2 * HALF, HEIGHT)))
        bm.normal_update()
        if stage >= 6:          # the top, the front (-Y) and the right (+X): the faces Blender's first view shows
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z > 0.5 or f.normal.y < -0.5
                                       or f.normal.x > 0.5], context="FACES")
        for f in bm.faces:
            f.material_index = 1 if f.normal.z < -0.5 else 0
        o = kit.mesh_object("Room", bm, _coll())
        layout.place(o, layout.ROOM, "Room")
        if stage >= 11:
            kit.paint(o, "Plaster", "Light Wood")
        if stage >= 7:
            kit.mod(o, "SOLIDIFY", thickness=THICK, offset=1.0, use_even_offset=True)
        if stage >= 9:
            kit.mod(o, "BOOLEAN", operation="DIFFERENCE", solver="EXACT", object=_cutter(o))
        if stage >= 8:
            kit.mod(o, "BEVEL", width=BEVEL, segments=3, limit_method="ANGLE", harden_normals=True)
            kit.shade(o, True)
        return o
    return kit.put("Room", build)


def _frame(stage):
    """The window frame: a plane cut in four (loop cuts), each pane inset, the middles deleted, the bars
    extruded towards the room; a small bevel. Warm white from page 11."""
    def build():
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=2, y_segments=2, size=0.5, matrix=kit.matrix(scale=(FRAME_W, FRAME_H, 1)))
        panes = bm.faces[:]
        bmesh.ops.inset_individual(bm, faces=panes, thickness=BAR, use_even_offset=True)
        bmesh.ops.delete(bm, geom=panes, context="FACES")        # (inset keeps the original faces in the middle)
        bars = bm.faces[:]
        ext = bmesh.ops.extrude_face_region(bm, geom=bars)
        bmesh.ops.translate(bm, verts=[v for v in ext["geom"] if isinstance(v, bmesh.types.BMVert)],
                            vec=(0, 0, FRAME_DEPTH))
        bmesh.ops.delete(bm, geom=bars, context="FACES")          # (E leaves the back open: nobody sees it)
        o = kit.mesh_object("Room Window Frame", bm, _coll(), location=(WIN_X, FRAME_BACK, WIN_Z), rotation=UPRIGHT)
        if stage >= 11:
            kit.paint(o, "Warm White")
        kit.mod(o, "BEVEL", width=0.004, segments=2, limit_method="ANGLE", harden_normals=True)
        kit.shade(o, True)
        return o
    return kit.put("Room Window Frame", build)


def _glass():
    def build():
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5, matrix=kit.matrix(scale=(WIN_W, WIN_H, 1)))
        o = kit.mesh_object("Room Window Glass", bm, _coll(), location=(WIN_X, HALF + THICK / 2, WIN_Z),
                            rotation=UPRIGHT)
        return kit.paint(o, "Glass")
    return kit.put("Room Window Glass", build)


def _skirting():
    """A 2 x 2 x 10 cm block in the back left corner, its right face extruded along the back wall and its front
    face along the left wall."""
    def build():
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=kit.matrix(scale=(SKIRT, SKIRT, SKIRT_H)))
        bm.normal_update()
        for axis, sign in ((0, 1), (1, -1)):
            face = next(f for f in bm.faces if f.normal[axis] * sign > 0.5 and
                        abs(f.calc_center_median()[axis] - sign * SKIRT / 2) < 1e-6 and
                        abs(f.calc_center_median()[1 - axis]) < SKIRT)
            ext = bmesh.ops.extrude_face_region(bm, geom=[face])
            vec = [0.0, 0.0, 0.0]
            vec[axis] = sign * (2 * HALF - SKIRT)
            bmesh.ops.translate(bm, verts=[v for v in ext["geom"] if isinstance(v, bmesh.types.BMVert)], vec=vec)
            bmesh.ops.delete(bm, geom=[face], context="FACES")
        o = kit.mesh_object("Room Skirting", bm, _coll(),
                            location=(-HALF + SKIRT / 2, HALF - SKIRT / 2, SKIRT_H / 2))
        kit.paint(o, "Warm White")
        kit.mod(o, "BEVEL", width=0.003, segments=2, limit_method="ANGLE", harden_normals=True)
        kit.shade(o, True)
        return o
    return kit.put("Room Skirting", build)


def page(stage):
    def do():
        if stage in (10, 12):                  # these pages leave the room as it is
            room = kit.need("Room", lambda: _room(stage))
        else:
            room = _room(stage)
        shown = room
        if stage == 10 or stage == 11:
            shown = _frame(stage)
        elif stage > 11:
            kit.need("Room Window Frame", lambda: _frame(stage))
        if stage == 11:
            _glass()
            shown = room
        elif stage > 11:
            kit.need("Room Window Glass", _glass)
        if stage >= 12:
            _skirting()
        kit.show(shown)
    return do


def final():
    room = kit.need("Room", lambda: _room(LAST))
    return [room, kit.need("Room Window Frame", lambda: _frame(LAST)), kit.need("Room Window Glass", _glass),
            kit.need("Room Skirting", _skirting)]


def check():
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    room = bpy.data.objects["Room"]
    assert [m.type for m in room.modifiers] == ["SOLIDIFY", "BOOLEAN", "BEVEL"], [m.type for m in room.modifiers]
    assert room.modifiers["Boolean"].object == bpy.data.objects["Room Window Cutter"]
    assert room.modifiers["Bevel"].harden_normals and room.data.polygons[0].use_smooth
    cutter = bpy.data.objects["Room Window Cutter"]
    assert cutter.parent == room and cutter.display_type == "WIRE" and kit.UTILITIES in cutter.users_collection[0].name
    assert len(room.data.polygons) == 3, "the room is three faces: the floor and two walls"
    lo, hi = kit.bounds([room])
    want_lo, want_hi = Vector((-HALF - THICK, -HALF, -THICK)), Vector((HALF, HALF + THICK, HEIGHT))
    assert (lo - want_lo).length < 0.01 and (hi - want_hi).length < 0.01, (lo, hi)  # thickness grows outwards
    dg = bpy.context.evaluated_depsgraph_get()
    tree = BVHTree.FromObject(room, dg)
    through = tree.ray_cast(Vector((WIN_X, 1.0, WIN_Z)), Vector((0, 1, 0)), 2.0)[0]
    beside = tree.ray_cast(Vector((0.8, 1.0, WIN_Z)), Vector((0, 1, 0)), 2.0)[0]
    assert through is None and beside is not None and abs(beside.y - HALF) < 1e-3, (through, beside)
    assert [m.name for m in room.data.materials] == ["Plaster", "Light Wood"]
    floor = next(p for p in room.data.polygons if p.normal.z < -0.5)
    assert floor.material_index == 1 and all(p.material_index == 0 for p in room.data.polygons if p != floor)
    frame = bpy.data.objects["Room Window Frame"]
    lo, hi = kit.bounds([frame])
    assert abs((hi.x - lo.x) - FRAME_W) < 0.01 and abs((hi.z - lo.z) - FRAME_H) < 0.01, (lo, hi)
    assert abs(lo.y - (FRAME_BACK - FRAME_DEPTH)) < 1e-3 and abs(hi.y - FRAME_BACK) < 1e-3, (lo.y, hi.y)
    assert len(frame.data.polygons) == 16 + 24, len(frame.data.polygons)   # 16 bars, 24 sides; open back
    skirt = bpy.data.objects["Room Skirting"]
    lo, hi = kit.bounds([skirt])
    assert (lo - Vector((-HALF, -HALF, 0))).length < 1e-3, lo                  # from the front of the left wall...
    assert (hi - Vector((HALF, HALF, SKIRT_H))).length < 1e-3, hi               # ...to the end of the back wall
    assert bpy.data.objects["Room Window Glass"].data.materials[0].name == "Glass"


PAGES = [
    dict(title="What you will make",
         goal="The corner of a study room: a wooden floor 3 m square, two walls 2.6 m high, a window with a frame and "
              "glass, and a skirting board. The next tutorials furnish this room, and on the way you learn how "
              "Blender works.",
         steps=["Start a new file: press Ctrl + N > General (File > New > General).",
                "You get Blender's starting scene: a cube, a camera and a light. The cube will become the room.",
                "Drag this tutorial window by its title bar and put it beside Blender's main window.",
                "Made a mistake? Press Ctrl + Z (undo), as many times as you need. Ctrl + Shift + Z redoes.",
                "The next three pages are a tour of Blender: what is where, how to look around and how to move "
                "things. Modelling starts on page 5."],
         keys=[("Ctrl + N", "new file"), ("Drag", "move a window"), ("Ctrl + Z", "undo"), ("Ctrl + Shift + Z", "redo")],
         note="On every page from page 5, Do It for Me jumps to the end of that page, so you can start anywhere. An "
              "object of yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="The Blender window",
         goal="Blender's window is split into editors, each with its own job. Get to know the four that are always on "
              "screen.",
         steps=["The big area in the middle is the 3D Viewport (the 3D view): your scene, seen through a view you can "
                "move. Ctrl + Space makes the editor under the mouse fill the window; press it again to go back.",
                "The header is the bar along the top of the 3D view. On its left is the mode menu (it says Object "
                "Mode); on its right are the shading buttons.",
                "Top right is the Outliner, a list of everything in the scene (Camera, Cube, Light). Click a name to "
                "select it, double-click it to rename it, click its eye to hide it.",
                "Below it is the Properties editor: the settings of what is selected. Its tabs are the column of "
                "small icons on its left edge. You will use the orange square (Object), the blue wrench (Modifiers) "
                "and the red sphere (Material) most.",
                "Along the bottom is the Timeline, for animation. Modelling does not need it.",
                "Hover over the 3D view and press N: the sidebar opens on its right. Its Item tab shows the exact "
                "position, rotation, scale and size of what is selected. T shows or hides the toolbar on the left."],
         keys=[("Ctrl + Space", "fill the window (and back)"), ("Click", "select"), ("Double-click", "rename"),
               ("N", "sidebar"), ("T", "toolbar")],
         note="Keys work on the editor under the mouse pointer. If a key does nothing, or the wrong thing, check "
              "where the mouse is. The status bar along the very bottom shows what the mouse buttons and keys do now."),
    dict(title="Look around",
         goal="Move your view around the scene. This changes only how you look at the scene, never the scene itself, "
              "so try everything.",
         steps=["Hover over the 3D view. Hold the middle mouse button (press the wheel down) and drag: the view "
                "orbits round the scene.",
                "Shift + middle mouse drag pans (slides the view sideways). Roll the mouse wheel to zoom in and out.",
                "Press Numpad 1 to look from the front, Numpad 3 from the right and Numpad 7 from the top. With Ctrl "
                "held, the same keys look from the back, the left and the bottom.",
                "Numpad 5 switches between perspective and orthographic (flat: handy for lining things up). Click the "
                "cube, then press Numpad . (the numpad's full stop): the view zooms in on it. Home shows everything.",
                "No numpad or middle button? Use the navigation gizmo at the top right of the 3D view. Click a "
                "coloured ball (X, Y, Z) to look along that axis, or drag the gizmo to orbit. Drag the hand and "
                "magnifier icons below it to pan and zoom.",
                "On a laptop, Edit > Preferences > Input > Mouse > Emulate 3 Button Mouse lets Alt + drag orbit."],
         keys=[("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom"), ("Numpad 1", "front view"), ("Numpad 3", "right view"),
               ("Numpad 7", "top view"), ("Ctrl + Numpad 1 / 3 / 7", "back / left / bottom view"),
               ("Numpad 5", "orthographic on and off"), ("Click", "select"), ("Numpad .", "zoom in on the selection"),
               ("Home", "show everything"), ("Alt + drag", "orbit (Emulate 3 Button Mouse)"),
               ("Shift + C", "show everything, centre the cursor")],
         note="Lost? Press Shift + C. It shows everything and puts the 3D cursor (the red and white ring, where new "
              "objects appear) back in the middle."),
    dict(title="Select, move, rotate and scale",
         goal="Everything in Blender changes the same way: select it, then press G to move it (grab), R to rotate it "
              "or S to scale it. Practise on the cube; the next page puts it to use.",
         steps=["Click the cube to select it: it gets an orange outline. Click empty space to select nothing. A "
                "selects everything, Alt + A nothing. Shift + click adds to the selection (Shift + click again takes "
                "it out).",
                "With the cube selected, press G and move the mouse: the cube follows. Click (or press Enter) to drop "
                "it. Right-click (or press Esc) to cancel and put it back.",
                "Lock a move to one axis: press G, then Z. The cube now moves only up and down, along a blue line. "
                "Type 1 and press Enter: it moves exactly 1 m up (-1 would go down).",
                "R and S work the same way. R, Z, 45, Enter turns the cube 45 degrees round the up axis. S, 2, Enter "
                "doubles its size; S, X, 0.5, Enter halves only its width.",
                "Watch the sidebar's Item tab (N) as you go: Location, Rotation and Scale change.",
                "Put the cube back: Alt + G clears the move, Alt + R the rotation and Alt + S the scale."],
         keys=[("Click", "select"), ("A", "select all"), ("Alt + A", "select none"),
               ("Shift + click", "add to the selection"), ("G", "move (grab)"), ("Enter", "confirm"),
               ("Right-click", "cancel"), ("Esc", "cancel"), ("Z", "(while moving) only along Z"),
               ("Type a number", "an exact amount"), ("R", "rotate"), ("S", "scale"),
               ("X", "(while scaling) only along X"), ("N", "sidebar"), ("Alt + G", "clear the move"),
               ("Alt + R", "clear the rotation"), ("Alt + S", "clear the scale")],
         note="Red, green and blue always mean X, Y and Z: in the gizmo, on the grid and on the line you move along. "
              "X and Y run along the floor; Z points up."),
    dict(title="A box the size of the room",
         goal="The room starts as the cube, sized to a floor 3 m square and walls 2.6 m high. You size it in Edit "
              "Mode, which changes the shape itself.",
         steps=["Click the cube. If you moved it on the last page, press Alt + G, Alt + R and Alt + S. No cube? Press "
                "Shift + A (the Add menu) > Mesh > Cube.",
                "Press Tab (Edit Mode on and off). Now you see the cube's corners, its vertices. They should all be "
                "selected (orange); if not, press A.",
                "Press S, X, 1.5, Enter: the 2 m cube is 3 m wide. Then S, Y, 1.5, Enter (3 m deep) and S, Z, 1.3, "
                "Enter (2.6 m tall).",
                "Press G, Z, 1.3, Enter: the box rises so its bottom is on the grid. The small orange dot, the "
                "object's origin, stays in the middle of the floor.",
                "Press Tab to go back to Object Mode. Press F2 (rename), type Room and press Enter.",
                "In the sidebar's Item tab (N), Dimensions read 3, 3, 2.6 m and Scale is still 1, 1, 1."],
         keys=[("Alt + G", "clear the move"), ("Alt + R", "clear the rotation"), ("Alt + S", "clear the scale"),
               ("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("A", "select all"), ("S", "scale"),
               ("X / Y / Z", "(while scaling) only that axis"), ("Enter", "confirm"), ("G", "move"), ("F2", "rename"),
               ("N", "sidebar"), ("Ctrl + A", "apply menu")],
         note="Scaling in Object Mode looks the same, but Scale then reads 1.5, 1.5, 1.3 and stretches the modifiers "
              "on the next pages. To fix it, press Ctrl + A > Scale (Object menu > Apply > Scale).",
         do=page(5)),
    dict(title="Open the corner: vertices, edges and faces",
         goal="A mesh, the shape of an object, is made of vertices (points), edges (lines between two vertices) and "
              "faces (the surfaces between edges). Delete three faces of the box to leave the floor and two walls.",
         steps=["Select the room and press Tab (Edit Mode).",
                "Press 1, 2 and 3 in turn: vertex, edge and face select. They are also the three small icons beside "
                "the mode menu. Stay in face select (3).",
                "Press Alt + A to select nothing, then click the top face.",
                "Shift + click the front face (the side towards -Y, which the front view looks at) and the right "
                "face. Blender's starting view shows all three; orbit if you have turned away.",
                "Press X (delete) and pick Faces, not Vertices (that would delete the walls too). Left over: the "
                "floor, the back wall and the left wall.",
                "Press Tab for Object Mode, and orbit (middle mouse drag) round the corner."],
         keys=[("Tab", "Edit Mode on and off"), ("1 / 2 / 3", "vertex / edge / face select"),
               ("Alt + A", "select nothing"), ("Click", "select"), ("Shift + click", "add to the selection"),
               ("X", "delete menu"), ("Middle mouse drag", "orbit the view"), ("Alt + Z", "X-ray (see through)")],
         note="To click a face hidden behind another, press Alt + Z (X-ray: see through the model) and click it. Alt "
              "+ Z again turns X-ray off.",
         do=page(6)),
    dict(title="Wall thickness: Solidify",
         goal="A Solidify modifier gives the faces 12 cm of thickness, growing outwards so the room stays 3 m square "
              "inside. Like every modifier, it changes the object without touching its mesh.",
         steps=["In Object Mode, select the room. Go to the Properties editor (bottom right) > Modifier tab (the blue "
                "wrench).",
                "Click Add Modifier > Generate > Solidify.",
                "Set Thickness to 0.12 m.",
                "Set Offset to 1: the thickness grows on the outside of the walls. The default, -1, grows it into the "
                "room.",
                "Tick Even Thickness, so the corners are the full 12 cm too.",
                "Orbit (middle mouse drag) to the open front edge: the floor and the walls are slabs now."],
         keys=[("Middle mouse drag", "orbit the view")],
         note="Every face has a front and a back; the way it points is called its normal. Open the Viewport Overlays "
              "menu (the small arrow beside the two-circles icon in the header) and tick Face Orientation: blue is a "
              "front, red a back. If Solidify grows the wrong way, change the sign of the Offset.",
         do=page(7)),
    dict(title="Soft edges: Bevel",
         goal="Nothing in a real room has a razor-sharp edge. A Bevel modifier rounds the edges a little so they "
              "catch the light, and that makes a model look real.",
         steps=["In the Modifier tab, click Add Modifier > Generate > Bevel. It goes under Solidify, so it rounds the "
                "edges Solidify made.",
                "Set Amount to 0.01 m (1 cm) and Segments to 3.",
                "Leave Limit Method on Angle, 30 degrees (the default): only edges sharper than 30 degrees are "
                "rounded.",
                "In the header, click Object > Shade Smooth. Then, in the Bevel modifier, open Shading and tick "
                "Harden Normals.",
                "Press Tab: you still edit the same three faces, and the modifiers' result is drawn round them. Press "
                "Tab again."],
         keys=[("Tab", "Edit Mode on and off")],
         note="Shade Smooth blends the light across faces, so rounded edges look round. On its own it leaves dark "
              "smudges on big flat walls; Harden Normals keeps flat faces flat and smooths only the bevels.",
         do=page(8)),
    dict(title="Cut a window: Boolean",
         goal="A Boolean modifier cuts one object out of another. A box where the window goes (the cutter) punches a "
              "hole through the back wall; move the cutter and the hole follows.",
         steps=["Press Shift + A > Mesh > Cube. Open the Add Cube panel at the bottom left of the 3D view (or press "
                "F9). Set Size 1 and Location X -0.4, Y 1.56, Z 1.5: inside the back wall, 1.5 m up.",
                "In the sidebar (N), Item tab, set Dimensions X 0.9, Y 0.5, Z 1.2. It is deeper than the wall, so it "
                "cuts right through. Press F2 and name it Room Window Cutter.",
                "Object tab (orange square) > Viewport Display > Display As: Wire, to see through it. Then Visibility "
                "> Show In: untick Renders.",
                "Click the cutter, then Shift + click the room: the room is now the active object (lighter orange). "
                "Press Ctrl + P (parent) > Object: the cutter is the room's child and moves with it.",
                "Click the room alone. Add Modifier > Generate > Boolean: Difference, Object: Room Window Cutter "
                "(click the field and pick it), Solver: Exact.",
                "Drag the Boolean by its grip (the dots at the right of its header) up between Solidify and Bevel, so "
                "the hole's edges are bevelled too."],
         keys=[("Shift + A", "add menu"), ("F9", "last action's settings"), ("N", "sidebar"), ("F2", "rename"),
               ("Click", "select"), ("Shift + click", "add to the selection"), ("Ctrl + P", "parent to active"),
               ("Drag", "reorder modifiers")],
         note="If no hole appears, check that the cutter is a closed box (all six faces) and goes right through the "
              "wall. Once the hole is right, hide the cutter with its eye in the Outliner: the hole stays.",
         do=page(9)),
    dict(title="The window frame: loop cuts, inset, extrude",
         goal="A frame with four panes, made from one plane. Loop cuts split it in four, Inset gives each pane a "
              "border, and Extrude pushes the bars out.",
         steps=["Press Shift + A > Mesh > Plane. In the Add Plane panel (F9): Size 1; Location X -0.4, Y 1.65, Z 1.5; "
                "Rotation X 90. It stands just behind the back wall, facing the room. Name it Room Window Frame "
                "(F2).",
                "Press Tab, A, then S, Z, 1.3, Enter: 1 m wide and 1.3 m tall, 5 cm bigger than the hole all round.",
                "Press Ctrl + R (loop cut) and hover over the top edge: a yellow line shows the cut. Click, then "
                "right-click to keep it in the middle. Do the same over a side edge: four panes.",
                "Press 3 (face select) and A. Press I, I (inset; twice for each pane on its own), type 0.06, Enter: "
                "each pane gets a 6 cm border. Press X > Faces to delete the four middles.",
                "Press A, then E (extrude), type 0.18, Enter: the bars come 18 cm towards you, through the wall and 3 "
                "cm out of it.",
                "Press Tab. Add Modifier > Generate > Bevel: Amount 0.004 m, Segments 2, Shading > Harden Normals. "
                "Then Object > Shade Smooth."],
         keys=[("Shift + A", "add menu"), ("F9", "last action's settings"), ("F2", "rename"),
               ("Tab", "Edit Mode on and off"), ("A", "select all"), ("S", "scale"), ("Z", "(while scaling) only Z"),
               ("Enter", "confirm"), ("Ctrl + R", "loop cut"), ("Click", "place the cut"),
               ("Right-click", "keep it in the middle"), ("3", "face select"), ("I", "inset (twice: each face)"),
               ("X", "delete menu"), ("E", "extrude"), ("Ctrl + Z", "undo")],
         note="If the bars went the wrong way, the plane was facing away from the room: press Ctrl + Z and type -0.18 "
              "instead. The frame's back is open; nobody sees it.",
         do=page(10)),
    dict(title="Glass and colours",
         goal="A pane of glass for the window, and colours. A material is how a surface looks (its colour, how shiny "
              "it is); one object can carry several, one in each material slot.",
         steps=["Press Shift + A > Mesh > Plane. In the Add Plane panel (F9): Size 1; Location X -0.4, Y 1.56, Z 1.5; "
                "Rotation X 90. Press F2 and name it Room Window Glass.",
                "Press Tab, A, S, X, 0.9, Enter, then S, Z, 1.2, Enter: the size of the hole, in the middle of the "
                "wall. Press Tab.",
                "Select the room. Material tab (the red sphere, near the bottom of the tabs): click New. Double-click "
                "the material's name, call it Plaster and set its Base Color to a warm off-white.",
                "Click + (right of the material list) for a second slot, then New. Call it Light Wood, with a light "
                "brown Base Color.",
                "Press Tab, then 3 (face select), and click the floor. Pick Light Wood in the list and click Assign: "
                "the selected faces use that slot. Press Tab.",
                "Select the frame: New, named Warm White. Select the glass: New, named Glass, with Base Color pale "
                "blue, Roughness 0 and Transmission > Weight 1 (see-through in renders)."],
         keys=[("Shift + A", "add menu"), ("F9", "last action's settings"), ("F2", "rename"),
               ("Tab", "Edit Mode on and off"), ("A", "select all"), ("S", "scale"),
               ("X / Z", "(while scaling) only that axis"), ("Enter", "confirm"), ("Double-click", "rename"),
               ("3", "face select"), ("Click", "select"), ("Z", "shading menu")],
         note="To see the colours, press Z (shading menu) > Material Preview. Solid shading shows your materials grey "
              "until you set each one's Viewport Display > Color (Do It for Me does).",
         do=page(11)),
    dict(title="A skirting board, and the finished room",
         goal="A skirting board along the bottom of both walls: one small block in the corner, with two of its faces "
              "extruded along the walls. Then the room is done.",
         steps=["Press Shift + A > Mesh > Cube. In the Add Cube panel (F9): Size 1; Location X -1.49, Y 1.49, Z 0.05. "
                "Press F2 and name it Room Skirting.",
                "Press Tab, A, S, 0.02, Enter, then S, Z, 5, Enter: a block 2 x 2 x 10 cm in the back left corner.",
                "Press Numpad . to zoom in on it. Press 3 (face select), click the block's right face, then E, 2.98, "
                "Enter: a strip along the back wall to its end.",
                "Click the block's front face, then E, 2.98, Enter: a strip along the left wall.",
                "Press Tab. Add Modifier > Generate > Bevel: Amount 0.003 m, Segments 2, Shading > Harden Normals. "
                "Then Object > Shade Smooth.",
                "Material tab: instead of New, pick Warm White from the list beside it (one material can be shared). "
                "Press Z > Material Preview, orbit round your room and save: Ctrl + Shift + S (File > Save As)."],
         keys=[("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom"), ("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"),
               ("G / R / S", "move / rotate / scale"), ("E", "extrude"), ("Shift + D", "duplicate"),
               ("Ctrl + Z", "undo"), ("Ctrl + Shift + S", "save as")],
         note="Try a second window on the left wall. Select the cutter, frame and glass, then press Shift + D "
              "(duplicate) and right-click. Turn the copies with R, Z, 90, move them (G) onto the left wall and give "
              "the room a second Boolean for the new cutter.",
         do=page(12)),
]
