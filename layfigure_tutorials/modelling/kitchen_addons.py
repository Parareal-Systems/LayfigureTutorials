"""Add-ons that help: switching on the bundled Node Wrangler, getting LoopTools, Bool Tool and Edit Mesh Tools from
Blender's online extensions platform, installing an add-on from a .zip, and switching add-ons off.

Do It for Me switches Node Wrangler on. For the online extensions it only says which are installed: it never
downloads anything. Nothing here changes the scene.
"""
import bpy

from . import kit

KEY = "kitchen_addons"
TITLE = "Add-ons that help"
OBJECTS = []

# (name on the platform, module names it has had: as an extension, and as the add-on that came with older Blenders)
EXTENSIONS = [
    ("LoopTools", ("looptools", "mesh_looptools")),
    ("Bool Tool", ("bool_tool", "object_boolean_tools")),
    ("Edit Mesh Tools", ("edit_mesh_tools", "mesh_tools")),
]


def _installed():
    """{name: (module, enabled)} for the EXTENSIONS found on this computer."""
    import addon_utils
    enabled = set(bpy.context.preferences.addons.keys())
    found = {}
    for mod in addon_utils.modules(refresh=False):
        last = mod.__name__.rsplit(".", 1)[-1]
        try:
            name = addon_utils.module_bl_info(mod).get("name", "")
        except Exception:                   # noqa: BLE001 - a broken add-on must not stop the report
            name = ""
        for title, ids in EXTENSIONS:
            if last in ids or name.casefold() == title.casefold():
                found[title] = (mod.__name__, mod.__name__ in enabled)
    return found


def _report(*titles):
    def do():
        found = _installed()
        for title in titles:
            if title not in found:
                kit.say(f"{title} is not installed: Get Extensions, search '{title}', Install.")
            elif found[title][1]:
                kit.say(f"{title} is installed and on.")
            else:
                kit.say(f"{title} is installed but off: tick it in the Add-ons list.")
    return do


def _node_wrangler():
    import addon_utils
    if not addon_utils.check("node_wrangler")[1]:
        addon_utils.enable("node_wrangler", default_set=True)
    if not addon_utils.check("node_wrangler")[1]:
        kit.say("Node Wrangler could not be switched on: tick it by hand in Preferences > Add-ons, and look in "
                "Window > Toggle System Console for the reason.")
        return
    kit.say("Node Wrangler is on. Its keys work in the node editors (the Shading workspace's bottom half). Ctrl + Z "
            "does not switch it off: untick it in Preferences > Add-ons.")


def _open(section):
    def fn():
        bpy.context.preferences.active_section = section
        bpy.ops.screen.userpref_show(section=section)
    return fn


def final():
    return []


def check():
    import addon_utils
    assert addon_utils.check("node_wrangler")[1], "Node Wrangler is not enabled"
    assert "node_wrangler" in bpy.context.preferences.addons
    found = _installed()                     # (whatever is installed here: the report must not fail)
    assert set(found) <= {t for t, _ids in EXTENSIONS}
    from .. import tutorials
    status = tutorials.state["status"]       # the last page's report names both of its extensions
    assert "Bool Tool is " in status and "Edit Mesh Tools is " in status, status


PAGES = [
    dict(title="What you will set up",
         goal="Add-ons are small programs that add tools to Blender. Switch on Node Wrangler, which comes with "
              "Blender, and get three modelling helpers from the online platform: LoopTools, Bool Tool and Edit Mesh "
              "Tools.",
         steps=["Keep any scene open: add-ons belong to Blender, not to the file, so nothing in the scene changes.",
                "Everything happens in the Preferences window: press Ctrl + Comma (Edit > Preferences). It opens as a "
                "window of its own; close it when you are done.",
                "The kitchen tutorials after this one never need these add-ons: they show the plain Blender way. "
                "The add-ons are quicker ways to do some of the same things."],
         keys=[("Ctrl + Comma", "open Preferences")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. Here it "
              "switches Node Wrangler on, or says which online extensions you already have. It never downloads "
              "anything or changes your scene."),
    dict(title="The Add-ons list",
         goal="Every add-on Blender knows about is listed in one place, with a checkbox that switches it on or off.",
         steps=["Press Ctrl + Comma (Edit > Preferences) and click Add-ons in the list on the left. Or click Open the "
                "Add-ons List below.",
                "The search box at the top finds an add-on by name. Enabled Only, beside it, shows just the ones "
                "that are on.",
                "Each line has an arrow and a checkbox. The arrow opens its details: what it does, where its tools "
                "are, and its own settings.",
                "The icon at the right end shows where it came from: the Blender logo means it came with Blender "
                "(its details say Built-in).",
                "Tick the checkbox to switch an add-on on; untick it to switch it off. Its tools appear or go at "
                "once, without restarting Blender."],
         keys=[("Ctrl + Comma", "open Preferences")],
         note="Preferences save themselves when Blender closes if Auto-Save Preferences is ticked. It is in the menu "
              "at the bottom left of the Preferences window (the three lines). If it is not ticked, click Save "
              "Preferences there, or the add-on is off again next time.",
         actions=[("Open the Add-ons List", "PREFERENCES", _open("ADDONS"))]),
    dict(title="Node Wrangler",
         goal="Node Wrangler comes with Blender and speeds up work in the node editors, where materials are built. "
              "Switch it on now: the kitchen's materials are easier with it.",
         steps=["In Preferences > Add-ons, type node wrangler in the search box and tick Node Wrangler.",
                "Try it: click the Shading tab at the top of the main window. The bottom half is the Shader Editor, "
                "showing the selected object's material as nodes.",
                "Click an Image Texture node and press Ctrl + T. Node Wrangler adds a Texture Coordinate and a "
                "Mapping node, already wired, so you can move, turn and scale the texture.",
                "Click the Principled BSDF and press Ctrl + Shift + T. Pick a folder's colour, roughness and normal "
                "maps at once, and it wires them all up.",
                "Shift + W opens its menu; the sidebar (N) has a Node Wrangler tab with the same tools. Alt + right "
                "mouse drag from one node to another connects them.",
                "Ctrl + Shift + click a node to see its result on the model. This one is built into Blender now, so "
                "it works without the add-on too."],
         keys=[("Click", "select a node"), ("Ctrl + T", "texture coordinates and mapping"),
               ("Ctrl + Shift + T", "(on a Principled BSDF) load texture maps"), ("Shift + W", "Node Wrangler menu"),
               ("N", "sidebar on and off"), ("Alt + right mouse drag", "connect two nodes"),
               ("Ctrl + Shift + click", "preview one node on the model")],
         note="Node Wrangler's keys only work with the mouse over a node editor, not over the 3D view.",
         do=_node_wrangler),
    dict(title="Get Extensions: the online platform",
         goal="Many more add-ons are on Blender's online extensions platform: free, looked over by moderators "
              "before they are listed, and installed and updated from inside Blender.",
         steps=["Preferences > Get Extensions, or click Open Get Extensions below.",
                "The first time, a box says internet access is required: click Allow Online Access. Blender only goes "
                "online after you allow it (Preferences > System > Network).",
                "The list fills. Type a name in the search box, then click Install on its line.",
                "Installed extensions are listed at the top under Installed, switched on, and appear in the Add-ons "
                "list too. When an update comes out, an Update button shows on the line."],
         keys=[],
         note="Working offline? Download the extension's .zip from the platform's website and use Install from Disk, "
              "as on the last page.",
         actions=[("Open Get Extensions", "WORLD", _open("EXTENSIONS"))],
         do=_report("LoopTools", "Bool Tool", "Edit Mesh Tools")),
    dict(title="LoopTools",
         goal="LoopTools reshapes selected edge loops (rings of edges) in Edit Mode. Circle, Relax and Bridge are the "
              "ones you will use most.",
         steps=["Get Extensions: search LoopTools and click Install.",
                "Click a mesh, press Tab (Edit Mode on and off) and Alt + click an edge to select its whole loop.",
                "Right-click > LoopTools (at the top of the menu), or the sidebar (N) > Edit tab > LoopTools.",
                "Circle turns the loop into a perfect circle: a round hole for a tap or a knob, cut into a flat face.",
                "Relax evens out a bumpy loop. Bridge joins two selected loops with a ring of faces, like a pipe "
                "between two openings."],
         keys=[("Click", "select an object"), ("Tab", "Edit Mode on and off"),
               ("Alt + click", "(Edit Mode) select an edge loop"), ("Right-click", "context menu"),
               ("N", "sidebar: Edit tab")],
         note="After each LoopTools tool, its panel at the bottom left fine-tunes it, as with Blender's own tools: "
              "Circle's Radius, Relax's Iterations.",
         do=_report("LoopTools")),
    dict(title="Bool Tool and Edit Mesh Tools",
         goal="Bool Tool makes Boolean cuts (one object cut out of another) and joins in one key. Edit Mesh Tools "
              "adds extra Edit Mode tools, such as offsetting and filleting edges.",
         steps=["Get Extensions: install Bool Tool and Edit Mesh Tools.",
                "Bool Tool, in Object Mode: click the cutter, then Shift + click the object to cut (it becomes the "
                "active one).",
                "Press Ctrl + Shift + B (Object menu > Bool Tool) > Difference. Under Auto Boolean the cut is made at "
                "once; under Brush Boolean the cutter stays, as a live Boolean modifier you can still move.",
                "Its shortcuts: Ctrl + Shift + Numpad minus cuts at once, Ctrl + Numpad minus makes a brush cut.",
                "Edit Mesh Tools, in Edit Mode: right-click > Mesh Tools, or the sidebar (N) > Edit tab > Mesh Tools. "
                "It has Offset Edges, Fillet Edges, Vertex Chamfer, Multi Extrude and more."],
         keys=[("Click", "select"), ("Shift + click", "add to the selection"),
               ("Ctrl + Shift + B", "(Object Mode) Bool Tool menu"),
               ("Ctrl + Shift + Numpad minus", "Bool Tool: cut now"), ("Ctrl + Numpad minus", "Bool Tool: brush cut"),
               ("Right-click", "context menu"), ("N", "sidebar: Edit tab"), ("Tab", "Edit Mode on and off"),
               ("A", "select all"), ("Shift + N", "make faces point outwards")],
         note="Booleans need closed meshes, with no holes, whose faces point outwards. If a cut fails, select the "
              "cutter, press Tab, A, then Shift + N, and try again.",
         do=_report("Bool Tool", "Edit Mesh Tools")),
    dict(title="From the makers, and switching off",
         goal="Some popular add-ons are sold or shared on their authors' own sites, as a .zip file you install from "
              "disk. And add-ons you no longer use are best switched off.",
         steps=["Download the add-on's .zip and keep it zipped.",
                "Preferences > Add-ons: click the drop-down arrow at the top right > Install from Disk... Pick the "
                ".zip and click Install from Disk.",
                "Find it in the list (the search box) and tick its checkbox if it is not on already. Its details "
                "(the arrow) say where its tools are and which keys it uses.",
                "Switching off: untick the checkbox. Its tools and keys go away, but it stays installed.",
                "To remove an extension altogether: Get Extensions > the drop-down arrow on its line > Uninstall. An "
                "add-on installed from disk has an Uninstall button in its details."],
         keys=[("Ctrl + Comma", "open Preferences"), ("Ctrl + T", "(Node Wrangler) texture setup"),
               ("Ctrl + Shift + T", "(Node Wrangler) load texture maps"), ("Shift + W", "Node Wrangler menu"),
               ("Ctrl + Shift + click", "preview a node"), ("Alt + click", "(Edit Mode) select a loop"),
               ("Right-click", "context menu: LoopTools, Mesh Tools"), ("Ctrl + Shift + B", "Bool Tool menu"),
               ("Ctrl + Numpad minus", "Bool Tool: brush cut")],
         note="Install only from people you trust: an add-on has the same access to your computer as Blender. If "
              "Blender acts strangely after an install, switch the newest add-on off first."),
]
