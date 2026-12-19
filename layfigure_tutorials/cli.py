"""Build, preview or render the sample scene without a window, straight from the source tree.

    LAYFIGURE_LIBRARY=~/LayfigureLibrary blender -b --factory-startup --python layfigure_tutorials/cli.py -- build [--out DIR]
    LAYFIGURE_LIBRARY=~/LayfigureLibrary blender -b DIR/weekend.blend --python layfigure_tutorials/cli.py -- preview|render [--out DIR]

Layfigure's repository is expected beside this one (LAYFIGURE_PATH points elsewhere). The output folder defaults to
samples/ in this repository.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.environ.get("LAYFIGURE_PATH") or os.path.join(os.path.dirname(ROOT), "Layfigure")]

import layfigure  # noqa: E402
import layfigure_tutorials  # noqa: E402
from layfigure_tutorials import scene  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
stage = args[0] if args else "build"
scene.OUT = args[args.index("--out") + 1] if "--out" in args else os.path.join(ROOT, "samples")

layfigure.register()
layfigure_tutorials.register()
{"build": scene.build, "preview": scene.preview, "render": scene.render}[stage]()
