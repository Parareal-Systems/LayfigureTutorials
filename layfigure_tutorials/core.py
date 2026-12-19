"""Find the Layfigure add-on (wherever it is installed) and use its modules."""
import importlib
import sys

import bpy


def base():
    """The Layfigure package name: 'layfigure' when run from the source tree, or
    'bl_ext.<repository>.layfigure' when installed as an extension."""
    for name in list(sys.modules):
        if name == "layfigure" or name.endswith(".layfigure"):
            return name
    for name in bpy.context.preferences.addons.keys():
        if name == "layfigure" or name.endswith(".layfigure"):
            importlib.import_module(name)
            return name
    raise RuntimeError("Layfigure is not installed or enabled: the tutorials need it")


def mod(name):
    """A module of Layfigure's bl package, e.g. mod('walk')."""
    return importlib.import_module(f"{base()}.bl.{name}")


class lazy:
    """A Layfigure module looked up on first use (the add-ons can load in any order)."""

    def __init__(self, name):
        self._name = name

    def __getattr__(self, attr):
        return getattr(mod(self._name), attr)


class _Scene:
    """The current scene, whatever it is at the time of use."""

    def __getattr__(self, attr):
        return getattr(bpy.context.scene, attr)

    def __setattr__(self, attr, value):
        setattr(bpy.context.scene, attr, value)


class _Context:
    """bpy.context as it is at the time of use (an add-on sees a restricted one while it loads)."""

    def __getattr__(self, attr):
        return getattr(bpy.context, attr)


scene = _Scene()
context = _Context()
