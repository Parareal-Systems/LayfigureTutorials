"""Layfigure Tutorials: step-by-step tutorials and the sample scene for Layfigure, and plain Blender
modelling tutorials (a study room, modelling basics, a kitchen piece by piece; see modelling/).

A separate add-on, so the main one stays lean. The Layfigure tutorials need Layfigure installed and
enabled; the modelling ones need nothing else. Open the 3D view's sidebar (N), Tutorials tab.
"""
from . import tutorials


def register():
    import bpy
    bpy.types.WindowManager.layfigure_tut_out = bpy.props.StringProperty(
        name="Output Folder", subtype="DIR_PATH", default="",
        description="Where the tutorials save files: the sample scene, its stills and movie, and the modelling "
                    "tutorials' reference images (empty: LayfigureTutorials in your home folder)")
    for c in tutorials.CLASSES:
        bpy.utils.register_class(c)


def unregister():
    import bpy
    for c in reversed(tutorials.CLASSES):
        bpy.utils.unregister_class(c)
    del bpy.types.WindowManager.layfigure_tut_out
