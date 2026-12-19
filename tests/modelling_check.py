"""Modelling tutorials: every page's Do It for Me runs in order, on its own (as in a new Blender) and twice in a row;
your own objects, and copies you make of the tutorial's objects, materials, images, worlds and actions, are kept; each
tutorial's finished result passes its own check() (see tutorial_pages.check_tutorial). No content library or
Layfigure needed.

    blender -b --factory-startup --python-exit-code 1 --python tests/modelling_check.py [-- KEY ...]

KEY: tutorial keys (e.g. kitchen_tiles) or group keys (room, basics, kitchen, character); none means all.
LAYFIGURE_TEST_OUT=dir   renders <key>.png of each finished tutorial (Workbench, quick)
LAYFIGURE_TEST_PAGES=1   also renders <key>_pNN.png after each page (with LAYFIGURE_TEST_OUT)
LAYFIGURE_TEST_FAST=1    only the in-order run (skips the on-its-own and twice-in-a-row runs)
"""
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import layfigure_tutorials  # noqa: E402

layfigure_tutorials.register()
from layfigure_tutorials import modelling  # noqa: E402
import tutorial_pages as tp  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.environ.get("LAYFIGURE_TEST_OUT")
PER_PAGE = bool(os.environ.get("LAYFIGURE_TEST_PAGES"))
FAST = bool(os.environ.get("LAYFIGURE_TEST_FAST"))
groups = {k: mods for k, _h, mods in modelling.GROUPS}
by_key = {m.KEY: [m] for m in modelling.MODULES}
unknown = [a for a in args if a not in groups and a not in by_key]
assert not unknown, f"no tutorial or group called {unknown}: groups {sorted(groups)}, tutorials {sorted(by_key)}"
mods = [m for a in args for m in (groups.get(a) or by_key[a])] if args else modelling.MODULES
fails = []

for mod in mods:
    print(f"== {mod.KEY}: {mod.TITLE} ({len(mod.PAGES)} pages)")
    try:
        tp.check_tutorial(mod, out=OUT, per_page=PER_PAGE, fast=FAST)
    except Exception as e:                  # noqa: BLE001 - every tutorial is checked, failures listed at the end
        traceback.print_exc()
        fails.append(f"{mod.KEY}: {e}")

print("MODELLING " + ("OK" if not fails else f"FAILED ({len(fails)}): " + "; ".join(fails)))
sys.exit(1 if fails else 0)
