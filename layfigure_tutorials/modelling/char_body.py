"""Model Pip, a simple character: one box, cut into a grid, half of it deleted and mirrored, then legs, arms and a
head pulled out of its faces, rounded with Subdivision Surface.

Teaches: Dimensions and applying transforms (the origin on the floor); loop cuts with several cuts at once (Ctrl +
R, mouse wheel); deleting half and the Mirror modifier with Clipping; Subdivision Surface (Ctrl + 2) over a low
cage; extruding faces (E) and shaping each new ring (S, Shift + Z); the cage's rings where joints bend; shaping
loops (Alt + click); separate objects for rigid parts (the eyes), parented with Keep Transform; applying the Mirror
before rigging. The body itself is built in character.py (cage), so the other character tutorials share it.
"""
import bpy

from . import character as ch
from . import kit

KEY = "char_body"
TITLE = "1. Model Pip, a simple character"
OBJECTS = ["Pip", "Pip Eye.L", "Pip Eye.R"]


def page(stage):
    def do():
        o = ch.pip(stage=stage)
        if stage == ch.BOX:
            kit.edit_select(o, faces=[], mode="FACE")
            return
        if stage in (ch.LEGS, ch.FEET, ch.ARMS, ch.HANDS, ch.HEADS):
            kit.show(o)
            return
        kit.show(o, *[bpy.data.objects.get(n) for n in ch.EYES] if stage == ch.EYE else [])
    return do


def final():
    o = kit.need(ch.BODY, lambda: ch.pip(stage=ch.FINAL), kind="MESH")
    return [o] + [bpy.data.objects[n] for n in ch.EYES if n in bpy.data.objects]


def check():
    import bmesh
    o = bpy.data.objects["Pip"]
    assert [m.type for m in o.modifiers] == ["SUBSURF"], [m.type for m in o.modifiers]   # the Mirror is applied
    assert o.modifiers[0].levels == 2 and o.data.polygons[0].use_smooth
    bm = bmesh.new()
    bm.from_mesh(o.data)
    assert all(e.is_manifold for e in bm.edges), "the body has holes or loose edges"
    assert not [v for v in bm.verts if not v.link_faces], "loose vertices"
    left = sorted((round(v.co.x, 4), round(v.co.y, 4), round(v.co.z, 4)) for v in bm.verts if v.co.x > 1e-4)
    right = sorted((round(-v.co.x, 4), round(v.co.y, 4), round(v.co.z, 4)) for v in bm.verts if v.co.x < -1e-4)
    assert left == right, "the two halves are not mirror images"
    bm.free()
    lo, hi = kit.bounds([o])
    assert abs(lo.z) < 0.03 and 1.15 < hi.z < 1.3, (lo.z, hi.z)            # stands on the floor, 1.2 m tall
    assert 0.95 < hi.x - lo.x < 1.15, hi.x - lo.x                          # arms straight out
    assert o.location.length < 1e-6 and tuple(o.scale) == (1.0, 1.0, 1.0)  # origin on the floor, scale applied
    for name in ch.EYES:
        e = bpy.data.objects[name]
        assert e.parent == o and e.data.materials[0].name == "Black", name
        assert 0.95 < e.matrix_world.translation.z < 1.1, e.matrix_world.translation
    assert bpy.data.objects["Pip Eye.L"].matrix_world.translation.x > 0      # the left eye on Pip's left (+X)


PAGES = [
    dict(title="What you will make",
         goal="Pip, a friendly character 1.2 m tall, standing with its arms straight out (a T-pose, the easiest pose "
              "to rig). You model one half from a box, and a Mirror modifier makes the other half.",
         steps=["Start a new file: File > New > General. Pip stands in the middle of the floor.",
                "Keep the cube: it becomes Pip's body.",
                "Press Numpad 1 for the front view (Pip faces you) and Numpad 3 for the side view. You will switch "
                "between them a lot.",
                "To look around: middle mouse drag orbits, Shift + middle mouse drag pans and the mouse wheel zooms. "
                "Numpad . zooms to what is selected.",
                "The next tutorials rig, pose, sculpt and paint this same Pip, so save it as you go."],
         keys=[("Numpad 1", "front view"), ("Numpad 3", "side view"), ("Middle mouse drag", "orbit the view"),
               ("Shift + middle mouse drag", "pan the view"), ("Mouse wheel", "zoom"),
               ("Numpad .", "zoom to the selection"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="A box for the body",
         goal="The cube becomes Pip's body: 36 cm wide, 26 cm deep and 38 cm tall, 40 cm off the floor. Loop cuts "
              "(new rings of edges round the box) divide it into faces for legs, arms and a neck.",
         steps=["Click the cube. Press N (the sidebar, on and off). In its Item tab set Dimensions X 0.36, Y 0.26, "
                "Z 0.38 and Location Z 0.59.",
                "Press Ctrl + A > All Transforms (Object menu > Apply > All Transforms). The scale becomes 1 and "
                "the origin (the orange dot) moves to the floor.",
                "Press F2 (rename) and name it Pip.",
                "Press Tab (Edit Mode on and off). Hover over a top edge that runs left to right and press Ctrl + R "
                "(loop cut). Roll the mouse wheel to 5 cuts, click, then right-click: they stay evenly spaced.",
                "Hover over a top edge that runs front to back: Ctrl + R, 1 cut, click, right-click.",
                "Hover over an upright edge: Ctrl + R, 3 cuts, click, right-click. The box is now a grid: 6 faces "
                "across, 2 deep and 4 high."],
         keys=[("Click", "select an object"), ("N", "sidebar on / off"), ("Ctrl + A", "apply menu"),
               ("F2", "rename"), ("Tab", "Edit Mode on / off"), ("Ctrl + R", "loop cut"),
               ("Mouse wheel", "(in a loop cut) more or fewer cuts"),
               ("Right-click", "(while sliding) keep it centred")],
         note="All Transforms applies the location too: the mesh stays put, but the origin goes to the world's centre "
              "on the floor. An origin between the feet makes rigging and posing simpler.",
         mode="EDIT", do=page(ch.BOX)),
    dict(title="Half of it, mirrored",
         goal="Delete the left half of the box and add a Mirror modifier, which shows the deleted half as a mirror "
              "image. From now on, everything you model happens on both sides.",
         steps=["Press Alt + Z for X-ray, so you can select through the box. Press Numpad 1 for the front view.",
                "Press 1 for vertex select (2 is edge select, 3 is face select).",
                "Drag a box round every vertex left of the middle line, but not the middle line itself. Press X "
                "(delete) > Vertices.",
                "Press Tab to go back to Object Mode. In the Properties editor (bottom right), Modifier tab (the blue "
                "wrench): Add Modifier > Generate > Mirror. Axis X is already on.",
                "In the Mirror modifier, tick Clipping: vertices on the middle line can slide along it but never "
                "cross it, so the two halves stay joined."],
         keys=[("Alt + Z", "X-ray on / off"), ("Numpad 1", "front view"), ("1 / 2 / 3", "vertex / edge / face select"),
               ("Drag", "(on empty space) box select"), ("X", "delete menu"), ("Tab", "back to Object Mode"),
               ("A", "select all"), ("G", "move")],
         note="The mirror works across the object's origin, so the origin must be on the middle line. If the mirrored "
              "half sits off to one side, press Tab, then A (select all), and move the mesh back with G.",
         do=page(ch.HALF)),
    dict(title="Rounder: Subdivision Surface",
         goal="Subdivision Surface turns the boxy shape into a smooth one, while you keep editing the simple box "
              "underneath (the cage). Everything you add now comes out soft and rounded.",
         steps=["In Object Mode press Ctrl + 2: a Subdivision Surface modifier at level 2 appears below the Mirror.",
                "Right-click Pip > Shade Smooth (also in the Object menu), so the faces blend instead of showing "
                "facets.",
                "Press Tab: you see the cage's edges, with the smooth result inside. You edit the cage; the modifier "
                "does the rest."],
         keys=[("Ctrl + 2", "Subdivision Surface, level 2"), ("Right-click", "object menu: Shade Smooth"),
               ("Tab", "Edit Mode")],
         note="Modifiers work top to bottom: Mirror first, then Subdivision, so the middle is smoothed as one surface. "
              "If you see a crease down Pip's middle, drag Subdivision below Mirror by the dots at the right of its "
              "header.",
         do=page(ch.SMOOTH)),
    dict(title="Legs",
         goal="Each leg grows out of the outer faces underneath the body, pulled down ring by ring. Rings close "
              "together at the knee give the leg somewhere to bend.",
         steps=["Press Tab, then 3 for face select. Press Ctrl + Numpad 7 to look from underneath.",
                "On the half you kept, click the four faces furthest from the middle line: two across, two deep. "
                "Shift + click adds a face to the selection.",
                "Press E (extrude), type -0.04, Enter: the top of the thigh. Press S (scale), Y (along Y only), "
                "0.65, Enter, so the leg is round, not as deep as the body.",
                "E, -0.09, Enter, then S, Shift + Z (all but up and down), 0.88, Enter: down to the knee. Then E, "
                "-0.035, Enter, and the same again: two rings close together, the knee.",
                "E, -0.10, Enter, then S, Shift + Z, 0.88, Enter: the ankle. E, -0.105, Enter, then S, Shift + Z, "
                "1.15, Enter: the foot, down to the floor.",
                "Press Tab: two legs, thanks to the Mirror."],
         keys=[("Tab", "Edit Mode on / off"), ("3", "face select"), ("Ctrl + Numpad 7", "view from below"),
               ("Shift + click", "add to the selection"), ("E", "extrude (type a distance)"), ("Enter", "confirm"),
               ("S then Y", "scale along Y only"), ("S then Shift + Z", "scale, but not up and down"),
               ("Ctrl + Z", "undo")],
         note="E moves faces the way they point, so faces underneath go down. If an extrusion goes the wrong way, "
              "press Ctrl + Z and type it again.",
         do=page(ch.LEGS)),
    dict(title="Feet",
         goal="Pull the front of each ankle forward into a foot, so Pip stands steady and the rig has a foot bone "
              "to work with.",
         steps=["Press Numpad 3 for the side view. Tab, and in face select click the two front faces of the lowest "
                "leg segment (between the ankle ring and the floor).",
                "Press E, Y, -0.11, Enter: the foot reaches forward.",
                "Press S, Z, 0.7, Enter: a thinner toe. Then S, X, 0.9, Enter.",
                "Orbit round (middle mouse drag): both feet point forward, under the body."],
         keys=[("Numpad 3", "side view"), ("Tab", "Edit Mode"), ("E then Y", "extrude along Y only"),
               ("S then Z / X", "scale along that axis only"), ("Middle mouse drag", "orbit")],
         note="Typing an axis after E (here Y) keeps the move along that axis, whichever way the faces point.",
         do=page(ch.FEET)),
    dict(title="Arms",
         goal="The arms come out of the top half of the body's side, straight out like the T in T-pose, with two "
              "rings close together at the elbow.",
         steps=["Press Numpad 1 (front view). You need four faces on the outer side of the half you kept (your right): "
                "the upper two rows, two high and two deep.",
                "In face select, click one and Shift + click the others. Alt + Z (X-ray) helps to reach the back ones; "
                "press it again after.",
                "E, 0.045, Enter: the shoulder. S, Y, 0.62, Enter, so it is as round as an arm.",
                "E, 0.085, Enter, then S, Shift + X (all but along the arm), 0.8, Enter: the upper arm. E, 0.03, "
                "Enter: the second elbow ring.",
                "E, 0.09, Enter, then S, Shift + X, 0.86, Enter: the forearm, ending at the wrist."],
         keys=[("Numpad 1", "front view"), ("Shift + click", "add to the selection"), ("Alt + Z", "X-ray on / off"),
               ("E", "extrude"), ("S then Y", "scale along Y only"),
               ("S then Shift + X", "scale, but not along the arm")],
         note="Joints need rings to bend: one ring at an elbow folds like cardboard, two or three close together fold "
              "smoothly. Places that do not bend, like the middle of the forearm, need few.",
         do=page(ch.ARMS)),
    dict(title="Hands",
         goal="Simple mitten hands: a flat, slightly wider end on each arm.",
         steps=["Keep the wrist's end faces selected (if not, click the four faces at the arm's end). Press E, 0.03, "
                "Enter.",
                "S, Z, 0.7, Enter (flatter), then S, Y, 1.28, Enter (wider front to back): the palm.",
                "E, 0.075, Enter, then S, Shift + X, 0.83, Enter: the end of the hand.",
                "Press Tab, then Numpad 7 for the top view: the hands are flat, like paddles."],
         keys=[("E", "extrude"), ("S then Z", "scale up and down only"), ("S then Y", "scale along Y only"),
               ("S then Shift + X", "scale, but not along the arm"), ("Tab", "Object Mode"), ("Numpad 7", "top view")],
         note="A mitten is enough for a character that holds a cup. For a thumb, pull one face on the side of the "
              "hand out with E.",
         do=page(ch.HANDS)),
    dict(title="Neck and head",
         goal="The neck and the big round head grow from the two top faces beside the middle line. The Mirror adds "
              "two more, so the neck sits right in the middle.",
         steps=["Press Numpad 1 (front view). Tab, and in face select click the top face nearest the middle line at "
                "the front, "
                "then Shift + click the one behind it.",
                "E, 0.04, Enter, then S, Y, 0.46, Enter: the neck. With Clipping on, its middle stays on the mirror "
                "line.",
                "E, 0.04, then S, Shift + Z, 2.1: the chin. E, 0.07, S, Shift + Z, 1.45. E, 0.11, S, Shift + Z, "
                "1.07: the widest part of the head. Press Enter after each value.",
                "E, 0.09, S, Shift + Z, 0.87. E, 0.06, S, Shift + Z, 0.6: the top.",
                "Press 1 for vertex select. Click the vertex in the middle of the top, on the mirror line. Press G "
                "(move), Z (up and down only), 0.03, Enter: a round crown."],
         keys=[("Numpad 1", "front view"), ("Tab", "Edit Mode"), ("Shift + click", "add to the selection"),
               ("E", "extrude"), ("S then Y", "scale along Y only"), ("S then Shift + Z", "scale, but not up and down"),
               ("Enter", "confirm"), ("1", "vertex select"), ("G then Z", "move up or down only"),
               ("Ctrl + Z", "undo")],
         note="If the neck comes out as a wall down the middle instead of a tube, Clipping is off. Press Ctrl + Z, "
              "tick Clipping in the Mirror modifier and extrude again.",
         do=page(ch.HEADS)),
    dict(title="Colour and shape",
         goal="Give Pip a colour and a little shape: a rounder belly and sloping shoulders. You scale whole loops "
              "(rings of edges right round the body).",
         steps=["In Edit Mode (Tab), press 1 for vertex select. Alt + click an edge of the loop round the body, "
                "second from the bottom: the whole loop is selected.",
                "Press S, Shift + Z, 1.05, Enter.",
                "Alt + click the loop round the top of the body. S, Shift + Z, 0.87, Enter: shoulders that slope into "
                "the arms.",
                "Press Tab. Properties editor > Material tab (the red sphere) > New. Name it Pip Skin and set its "
                "Base Color to a warm peach.",
                "Press Z (the shading pie) > Material Preview to see the colour."],
         keys=[("Tab", "Edit Mode on / off"), ("1", "vertex select"), ("Alt + click", "select a whole loop"),
               ("S then Shift + Z", "scale, but not up and down"), ("Z", "shading pie: Material Preview"),
               ("O", "Proportional Editing on / off"), ("Mouse wheel", "(while scaling) the circle's size")],
         note="For softer changes, press O (Proportional Editing) and roll the mouse wheel while scaling: nearby "
              "vertices follow less and less. Too big a circle moves the whole body.",
         do=page(ch.SHAPE)),
    dict(title="Eyes",
         goal="The eyes are separate objects, so they never bend when the face does. Two small black spheres, "
              "parented to the body (made its children), so they go where it goes.",
         steps=["In Object Mode, press Shift + A (add menu) > Mesh > UV Sphere (a ball made of rings). In the "
                "Adjust Last Operation panel (bottom left) set Segments 16, Rings 8, Radius 0.032.",
                "In the sidebar (N) set Location X 0.075 and Z 1.02. Set Y to about -0.15, so the eye just sits in the "
                "face (check from the side, Numpad 3). Set Scale Y 0.55, Z 1.15.",
                "Press F2 and name it Pip Eye.L. Give it a black material named Black.",
                "Press Shift + D (duplicate), then X (along X only), -0.15, Enter: the right eye. Name it Pip Eye.R.",
                "Click one eye, Shift + click the other, then Shift + click the body last, so it is active. Press Ctrl "
                "+ P (parent) > Object (Keep Transform)."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar"), ("Numpad 3", "side view"),
               ("F2", "rename"), ("Shift + D", "duplicate"), ("X", "(while moving) along X only"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent menu")],
         note="Pip's left is your right in the front view, so the left eye is on the +X side and ends in .L. "
              "Blender's mirror tools for bones read those endings, so name sides that way from the start.",
         do=page(ch.EYE)),
    dict(title="Ready for rigging: apply the Mirror",
         goal="A rig (the bones that will move Pip) moves real vertices, so the mirrored half has to become real. "
              "Apply the Mirror modifier: Pip is then one whole mesh, ready for bones.",
         steps=["Click Pip. In the Modifier tab, hover over the Mirror modifier and press Ctrl + A (or its header's "
                "drop-down arrow > Apply).",
                "Only Subdivision Surface is left. Press Tab: both halves are real now, joined down the middle. Press "
                "Tab again.",
                "In the sidebar's Item tab, check that Location is 0 (the origin on the floor between the feet) and "
                "Scale is 1, 1, 1.",
                "Press Ctrl + S to save the file: the next tutorial adds bones to this Pip."],
         keys=[("Tab", "Edit Mode on / off"), ("1 / 2 / 3", "vertex / edge / face select"), ("E", "extrude"),
               ("S then Shift + Z", "scale, but not up and down"), ("Alt + click", "select a loop"),
               ("Ctrl + R", "loop cut"), ("Ctrl + A", "apply menu (over a modifier: apply it)"),
               ("Shift + D", "duplicate"), ("Ctrl + S", "save"), ("Ctrl + Z", "undo")],
         note="Keep Subdivision Surface as a modifier: the rig then moves only the light cage, and the smoothing "
              "follows.",
         do=page(ch.FINAL)),
]
