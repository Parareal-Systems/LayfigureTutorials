"""Modelling tutorials: plain Blender modelling, one project per tutorial, no content library needed.

Four groups, from first steps to a whole kitchen and a character:
- a cosy study room, in six parts (the interface, then modifiers, then a render);
- modelling basics (the kinds of modelling, bevels, subdivision surfaces);
- a kitchen, one piece per tutorial (each stands on its own; together they make one scene, see layout.py);
- a character, Pip, modelled, rigged, bound, posed, given props, sculpted, painted and dressed in cloth
  (see character.py).

Each module has KEY, TITLE, PAGES (the same page format as the Layfigure tutorials, see tutorials.py),
OBJECTS (the names of what it makes), final() (builds the finished pieces if missing, for other tutorials)
and check() (assertions about the finished result, run by tests/modelling_check.py).
"""
from . import (basics_bevel, basics_kinds, basics_subdivision, char_body, char_cloth, char_paint, char_pose,
               char_props, char_rig, char_sculpt, char_skin, kitchen_addons, kitchen_basket, kitchen_boards,
               kitchen_bowl, kitchen_breadbox, kitchen_chair, kitchen_cloth, kitchen_cookies, kitchen_fridge,
               kitchen_knife, kitchen_oven, kitchen_pin, kitchen_setup, kitchen_succulent, kitchen_table,
               kitchen_teacup, kitchen_teapot, kitchen_tiles, kitchen_vase, physics_bodies,
               physics_cloth, room_box, room_mug, room_render,
               room_shell, room_sofa, room_vase)

GROUPS = [
    ("room", "A cosy study room (start here)",
     [room_shell, room_sofa, room_mug, room_vase, room_box, room_render]),
    ("basics", "Modelling basics",
     [basics_kinds, basics_bevel, basics_subdivision]),
    ("physics", "Physics and cloth (after the basics)",
     [physics_bodies, physics_cloth]),
    ("kitchen", "A kitchen, piece by piece",
     [kitchen_addons, kitchen_setup, kitchen_tiles, kitchen_fridge, kitchen_oven, kitchen_table, kitchen_cloth,
      kitchen_chair, kitchen_breadbox, kitchen_cookies, kitchen_boards, kitchen_pin, kitchen_knife, kitchen_basket,
      kitchen_bowl, kitchen_teapot, kitchen_teacup, kitchen_vase, kitchen_succulent]),
    ("character", "A character: model, rig, sculpt, paint",
     [char_body, char_rig, char_skin, char_pose, char_props, char_sculpt, char_paint, char_cloth]),
]
MODULES = [m for _k, _h, mods in GROUPS for m in mods]
SECTIONS = [(k, h, [(m.KEY, m.TITLE, m.PAGES) for m in mods]) for k, h, mods in GROUPS]
