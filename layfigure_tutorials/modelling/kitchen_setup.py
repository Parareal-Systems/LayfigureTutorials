"""Set up the scene for modelling: a clean start, metric units, collections for the work, and a blockout of the room.

Teaches: deleting the startup light and camera; the toolbar and the sidebar (T, N); Scene properties > Units; the
Outliner's collections and their switches (eye, camera, exclude checkbox); moving objects between collections (M);
hiding versus excluding; a blockout from boxes typed to size, parented to an empty; keeping a backup copy.
"""
import bmesh
import bpy
from mathutils import Vector

from . import kit, layout

KEY = "kitchen_setup"
TITLE = "Set up the scene for modelling"
OBJECTS = ["Kitchen Blockout", "Kitchen Back Wall", "Kitchen Left Wall", "Kitchen Cabinets", "Kitchen Worktop",
           "Kitchen Worktop Backup"]
COLLECTIONS = ("Kitchen", "References", "Utilities", "Backups", "Trash")

HALF = layout.KITCHEN_SIZE / 2          # the floor is 4 x 4 m around the origin
WALL_T, WALL_H = 0.12, 2.6
TOP = layout.WORKTOP_HEIGHT             # 0.9
SLAB = 0.04                             # the worktop's thickness
# (name, lower corner, upper corner, material): the walls stand outside the floor, on its back (+Y) and left (-X)
BOXES = [
    ("Kitchen Back Wall", (-HALF - WALL_T, HALF, 0.0), (HALF, HALF + WALL_T, WALL_H), "Plaster"),
    ("Kitchen Left Wall", (-HALF - WALL_T, -HALF, 0.0), (-HALF, HALF, WALL_H), "Plaster"),
    ("Kitchen Cabinets", (-0.4, 1.43, 0.0), (1.9, HALF, TOP - SLAB), "Warm White"),
    ("Kitchen Worktop", (-0.4, 1.4, TOP - SLAB), (1.9, HALF, TOP), "Light Wood"),
]


# -- the scene ------------------------------------------------------------------------------------------------------
def _clean():
    """Delete the startup light, camera and cube while they are exactly as a new file has them (kit.startup). A
    light or camera you have changed is parked (renamed "(yours)", hidden, off in renders); a changed cube stays.
    Hide the toolbar, show the sidebar."""
    kit.object_mode()
    gone = kit.clear_startup("Light", "Camera", keep_changed=False) + kit.clear_startup("Cube")
    gone = [n.lower() for n in gone]
    for _w, area, _r in kit.views():
        area.spaces.active.show_region_toolbar = False
        area.spaces.active.show_region_ui = True
    if gone:
        kit.say("Deleted the startup " + ", ".join(gone) + ".")
    if "Cube" in bpy.data.objects:
        kit.say("The cube has been changed, so it stays: delete it yourself if you do not need it.")


def _units():
    u = bpy.context.scene.unit_settings
    u.system = "METRIC"
    u.scale_length = 1.0
    u.length_unit = "METERS"


# The switches the page leaves each collection with: exclude (the checkbox: out of the scene altogether), hide (the
# eye: not shown while you work), no_render (the camera icon: never rendered). Those not given stay as they are.
SETTLE = {"Kitchen": dict(exclude=False, hide=False), "References": dict(exclude=False, hide=False),
          "Utilities": dict(exclude=False, hide=False, no_render=True),
          "Backups": dict(exclude=False, hide=True, no_render=True), "Trash": dict(exclude=True)}
# switch: (its icon in the Outliner, what it makes the collection when on, when off)
SAID = {"exclude": ("its checkbox", "excluded from the view layer", "ticked back into the view layer"),
        "hide": ("its eye", "hidden", "shown"), "no_render": ("its camera icon", "off in renders", "on in renders")}


def _settle(c, name):
    """Collection `c`'s switches as the page leaves collection `name` (SETTLE). One of yours of that name gets them
    too, as it would by hand; when it holds objects, the status line says what was switched and how to switch it
    back."""
    changed = []
    for switch, want in SETTLE[name].items():
        lc = kit.layer(c)                   # (again after each switch: the view layer is rebuilt)
        if lc is None:
            return
        now = lc.exclude if switch == "exclude" else lc.hide_viewport if switch == "hide" else c.hide_render
        if now == want:
            continue
        if switch == "exclude":
            lc.exclude = want
        elif switch == "hide":
            lc.hide_viewport = want
        else:
            c.hide_render = want
        changed.append((switch, want))
    if changed and not kit.mine(c) and c.all_objects:
        states = " and ".join(SAID[s][1 if want else 2] for s, want in changed)
        icons = " and ".join(SAID[s][0] for s, _want in changed)
        kit.say(f"Your own collection '{c.name}' is now {states}, as on this page; what is in it is kept (Outliner: "
                f"click {icons} to switch {'it' if len(changed) == 1 else 'them'} back).")


def _collections(settle=True):
    """The five collections with their switches (SETTLE). settle=False only makes the missing ones (later pages keep
    the switches as you left them)."""
    scene = bpy.context.scene
    old = bpy.data.collections.get("Collection")
    if (bpy.data.collections.get("Kitchen") is None and old is not None and not old.objects and not old.children
            and old.name in scene.collection.children):
        old.name = "Kitchen"                # the startup scene's empty collection, renamed as on the page
    for name in COLLECTIONS:
        had = kit.ours(bpy.data.collections, name) or bpy.data.collections.get(name)
        new = had is None or had not in scene.collection.children_recursive
        c = (kit.utilities(keep_switches=True) if name == "Utilities"
             else kit.collection(name, keep_switches=True))
        if settle or new:
            _settle(c, name)
    if settle:
        lc = kit.layer(kit.collection("Kitchen", keep_switches=True))
        if lc is not None and not lc.exclude:
            bpy.context.view_layer.active_layer_collection = lc        # new objects go into Kitchen
        for win in bpy.context.window_manager.windows:
            for area in win.screen.areas:
                if area.type == "OUTLINER":
                    area.spaces.active.show_restrict_column_render = True   # the camera icons show


# -- the blockout ---------------------------------------------------------------------------------------------------
def _box(name, lo, hi, colour, parent, coll="Kitchen"):
    """A box with its origin in its middle and its scale applied, parented like Ctrl + P > Object."""
    centre = [(a + b) / 2 for a, b in zip(lo, hi)]
    bm = bmesh.new()
    r = bmesh.ops.create_cube(bm, size=1.0)
    for v in r["verts"]:
        v.co = [c * (b - a) for c, a, b in zip(v.co, lo, hi)]
    old = bpy.data.objects.get(name)
    if old is not None:
        kit.remove_tree(old) if kit.mine(old) else kit.park(old)
    # (Backups stays hidden, as page 4 leaves it: the backup vanishes from view)
    o = kit.mesh_object(name, bm, kit.collection(coll, keep_switches=coll == "Backups"), location=centre,
                        parent=parent)
    return kit.paint(o, colour)


def _blockout(stage):
    """The blockout at the end of page `stage`: 5 an empty and the two walls, 6 the cabinets and worktop too,
    7 and a backup copy of the worktop in Backups."""
    def build():
        o = kit.new_object("Kitchen Blockout", None, kit.collection("Kitchen"))
        o.empty_display_type = "PLAIN_AXES"
        for name, lo, hi, colour in BOXES[:2 if stage < 6 else 4]:
            _box(name, lo, hi, colour, o)
        if stage >= 7:
            _name, lo, hi, colour = BOXES[3]
            _box("Kitchen Worktop Backup", lo, hi, colour, o, coll="Backups")
        return o
    return kit.put("Kitchen Blockout", build)


def page(stage):
    def do():
        if stage == 2:
            _clean()
            return
        if stage == 3:
            _units()
            return
        if stage == 4:
            _collections(settle=True)
            return
        _collections(settle=False)
        o = _blockout(stage)
        kit.show(o, *o.children)
    return do


def final():
    _collections(settle=False)
    o = kit.need("Kitchen Blockout", lambda: _blockout(7))
    return [o] + [bpy.data.objects[n] for n in OBJECTS[1:] if n in bpy.data.objects]


def check():
    assert not [o.name for o in bpy.data.objects if not kit.mine(o) and (o.name, o.type) in
                (("Light", "LIGHT"), ("Camera", "CAMERA"), ("Cube", "MESH"))], "the startup objects are still there"
    u = bpy.context.scene.unit_settings
    assert u.system == "METRIC" and abs(u.scale_length - 1) < 1e-6 and u.length_unit == "METERS"
    scene = bpy.context.scene
    cols = {n: bpy.data.collections[n] for n in COLLECTIONS}
    assert all(c in scene.collection.children_recursive for c in cols.values())
    assert cols["Utilities"].hide_render and not kit.layer(cols["Utilities"]).hide_viewport
    assert cols["Backups"].hide_render and kit.layer(cols["Backups"]).hide_viewport
    assert kit.layer(cols["Trash"]).exclude and not kit.layer(cols["Kitchen"]).exclude
    root = bpy.data.objects["Kitchen Blockout"]
    assert root.type == "EMPTY" and root.location.length < 1e-6
    for name, lo, hi, colour in BOXES:
        o = bpy.data.objects[name]
        assert o.parent == root and o.users_collection == (cols["Kitchen"],), name
        assert tuple(o.scale) == (1.0, 1.0, 1.0) and o.data.materials[0].name == colour, name
        blo, bhi = kit.bounds([o])
        assert (blo - Vector(lo)).length < 1e-4 and (bhi - Vector(hi)).length < 1e-4, (name, blo, bhi)
    # the walls stand outside the 4 x 4 m floor, and the worktop's top is at worktop height
    assert kit.bounds([bpy.data.objects["Kitchen Back Wall"]])[0].y >= HALF - 1e-6
    assert kit.bounds([bpy.data.objects["Kitchen Left Wall"]])[1].x <= -HALF + 1e-6
    assert abs(kit.bounds([bpy.data.objects["Kitchen Worktop"]])[1].z - TOP) < 1e-6
    backup = bpy.data.objects["Kitchen Worktop Backup"]
    assert backup.users_collection == (cols["Backups"],) and not backup.visible_get() and backup.parent == root


PAGES = [
    dict(title="What you will make",
         goal="Get the scene ready for the kitchen: a clean start, units in metres and collections to keep things "
              "apart. Then block out the room (two walls and the worktop), so every later piece has its place.",
         steps=["Start a new file: press Ctrl + N > General (File > New > General). Or keep your scene: the next page "
                "only deletes the startup light, camera and cube.",
                "The other kitchen tutorials build on this scene. The floor goes between the walls, the fridge and "
                "oven against the back wall, small things on the worktop.",
                "Hover over the 3D view (the big area in the middle). Middle mouse drag orbits (turns the view "
                "round), Shift + middle mouse drag pans (slides it) and the mouse wheel zooms.",
                "Press Numpad 7 to look straight down, and Home to fit everything in the view.",
                "Click the cube to select it. Press G (move), R (rotate) or S (scale) and move the mouse: a click "
                "confirms, a right-click cancels.",
                "Press Tab: Edit Mode, for changing the cube's points, edges and faces. Press Tab again to go back "
                "to Object Mode."],
         keys=[("Ctrl + N", "new file menu"), ("Middle mouse drag", "orbit the view"),
               ("Shift + middle mouse drag", "pan the view"), ("Mouse wheel", "zoom in and out"),
               ("Numpad 7", "look straight down"), ("Home", "show everything"), ("Click", "select an object"),
               ("G", "move"), ("R", "rotate"), ("S", "scale"), ("Right-click", "cancel a move"),
               ("Tab", "Edit Mode on and off"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="A clean start",
         goal="The startup light and camera get in the way while modelling, and the cube is not part of the kitchen. "
              "Delete them, and give the 3D view more room.",
         steps=["Hover over the 3D view and press A (select all). In a new file, that selects the cube, the light "
                "and the camera.",
                "In a scene of your own, select only these three: click one, then Shift + click the others (it adds "
                "to the selection).",
                "Press X > Delete (or the Delete key).",
                "Press T to fold away the toolbar on the left (T again brings it back). These tutorials use keys "
                "for the tools.",
                "Press N if the sidebar is not showing on the right. Its Item tab shows the selected object's exact "
                "location, rotation and size, and you type into it often.",
                "Press Shift + C: the view shows everything, and the 3D cursor goes back to the middle of the scene."],
         keys=[("A", "select all"), ("Click", "select one object"), ("Shift + click", "add to the selection"),
               ("X", "delete menu"), ("Delete", "delete the selection"), ("T", "toolbar on and off"),
               ("N", "sidebar on and off"),
               ("Shift + C", "show all, cursor to the middle"), ("Shift + right-click", "move the 3D cursor"),
               ("Shift + S", "snap menu")],
         note="The 3D cursor (the red and white ring) is where new objects appear. Shift + right-click moves it; "
              "Shift + C or Shift + S > Cursor to World Origin puts it back.",
         do=page(2)),
    dict(title="Units in metres",
         goal="Model at real size, one Blender unit to one metre: a worktop 90 cm high is 0.9. Modifiers, physics "
              "and light then behave as they would in a real room.",
         steps=["Open the Properties editor (bottom right) > Scene tab (the cone and two spheres).",
                "Under Units, set Unit System Metric, Unit Scale 1.000 and Length Meters.",
                "Lengths now show their unit. In any length field you can type 0.9, 90cm or 900mm: all three mean "
                "90 centimetres."],
         keys=[("Ctrl + Z", "undo")],
         note="Leave Unit Scale at 1: it changes what the numbers mean, so bevel amounts, imported models and "
              "simulations stop matching. To read centimetres instead, set Length to Centimeters.",
         do=page(3)),
    dict(title="Collections for the work",
         goal="Collections are folders for objects. Make five: Kitchen (models), References (drawings), Utilities "
              "(helpers, never rendered), Backups (hidden copies) and Trash (switched off).",
         steps=["In the Outliner (top right), double-click 'Collection', type Kitchen and press Enter.",
                "Click Scene Collection (the top line), then click the New Collection button at the Outliner's top "
                "right four times.",
                "Double-click each new collection and name them References, Utilities, Backups and Trash.",
                "Click the funnel at the Outliner's top right > Restriction Toggles: switch on the camera icon. Each "
                "collection now has an eye (shown while you work) and a camera (rendered).",
                "Utilities: click its camera off. Backups: click its eye and its camera off. Trash: untick its "
                "checkbox (Exclude from View Layer).",
                "Click Kitchen, so new objects go into it."],
         keys=[("Double-click", "(Outliner) rename"), ("Enter", "confirm"), ("Click", "select a collection")],
         note="A collection is not a parent: objects in it do not move with it. To move things together, parent "
              "them, as on the next page.",
         do=page(4)),
    dict(title="Block out the walls",
         goal="A blockout is the room in plain boxes: it shows sizes and places before anything is modelled. Start "
              "with the back and left walls, 12 cm thick and 2.6 m high, just outside the 4 x 4 m floor.",
         steps=["Press Shift + A (the Add menu) > Empty > Plain Axes. Press F2 (rename), type Kitchen Blockout and "
                "press Enter. This empty holds the blockout's parts together.",
                "Press Shift + A > Mesh > Cube, then F2: Kitchen Back Wall. In the sidebar's Item tab: Location "
                "X -0.06, Y 2.06, Z 1.3; Dimensions X 4.12, Y 0.12, Z 2.6.",
                "Press Ctrl + A > Scale (apply the scale, so it reads 1). Material tab (the red sphere): click New, "
                "name it Plaster and pick a warm, pale Base Color.",
                "Press Shift + D (duplicate), then right-click so the copy stays in place. F2: Kitchen Left Wall. "
                "Location X -2.06, Y 0, Z 1.3; Dimensions X 0.12, Y 4, Z 2.6; Ctrl + A > Scale.",
                "Parent them: click one wall, Shift + click the other, then Shift + click Kitchen Blockout last (in "
                "the Outliner, Ctrl + click). Press Ctrl + P > Object."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Enter", "confirm"), ("Ctrl + A", "apply menu: Scale"),
               ("Shift + D", "duplicate"), ("Right-click", "(after Shift + D) stay in place"),
               ("Click", "select"), ("Shift + click", "add to the selection"),
               ("Ctrl + click", "(Outliner) add to the selection"), ("Ctrl + P", "parent to the last one clicked")],
         note="Typing Dimensions changes the object's Scale. Ctrl + A > Scale puts that size into the mesh, so "
              "later bevels and arrays are not stretched.",
         do=page(5)),
    dict(title="Block out the worktop run",
         goal="The base cabinets along the back wall, with the worktop on top: from x -0.4 to 1.9 m, 60 cm deep, its "
              "top 90 cm up. Everything that stands on the worktop later uses this height.",
         steps=["Press Shift + A > Mesh > Cube, then F2: Kitchen Cabinets. Location X 0.75, Y 1.715, Z 0.43; "
                "Dimensions X 2.3, Y 0.57, Z 0.86.",
                "Press Ctrl + A > Scale. Material tab: click New and name it Warm White.",
                "Press Shift + A > Mesh > Cube, then F2: Kitchen Worktop. Location X 0.75, Y 1.7, Z 0.88; "
                "Dimensions X 2.3, Y 0.6, Z 0.04.",
                "Press Ctrl + A > Scale. Material tab: New, name it Light Wood and give it a light brown Base Color.",
                "Parent both to Kitchen Blockout: click one, Shift + click the other, Shift + click the empty last, "
                "then press Ctrl + P > Object.",
                "Press Numpad 7 to look from above: the worktop stands 3 cm out in front of the cabinets. The gap on "
                "its left is for the oven and the fridge."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Ctrl + A", "apply menu: Scale"), ("Click", "select"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent"), ("Numpad 7", "top view")],
         note="Blockout boxes are stand-ins: keep them plain, no bevels, no detail. When the real piece is "
              "modelled, it takes the box's place and the box goes into Trash.",
         do=page(6)),
    dict(title="Move, hide and exclude",
         goal="Put each object in the right collection, keep a copy before a risky edit, and know the difference "
              "between hiding and excluding.",
         steps=["Anything that landed in the wrong collection: click it, press M (move to collection) and pick "
                "Kitchen.",
                "Keep a backup: click Kitchen Worktop, press Shift + D, then right-click. F2: Kitchen Worktop Backup. "
                "Press M > Backups: the copy vanishes from view, as Backups is hidden.",
                "Hiding: H hides the selected objects and Alt + H shows them all again; a collection's eye does the "
                "same. Hidden things still render unless their camera is off.",
                "Excluding: untick a collection's checkbox and it leaves the scene: not shown, not rendered, not "
                "even calculated. Move things you may want back to Trash (M > Trash) instead of deleting them.",
                "Save: press Ctrl + Shift + S (File > Save As) and name it kitchen.blend. After that, Ctrl + S saves "
                "it again."],
         keys=[("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom in and out"), ("Shift + A", "add menu"), ("G / R / S", "move / rotate / scale"),
               ("Shift + D", "duplicate"), ("F2", "rename"), ("M", "move to a collection"),
               ("H / Alt + H", "hide / show all again"), ("Ctrl + S / Ctrl + Shift + S", "save / save as")],
         note="To bring a backup back, click it in the Outliner and press M > Kitchen. It kept its parent, so it is "
              "still in the right place. Next, the floor tiles tutorial puts a floor between these walls.",
         do=page(7)),
]
