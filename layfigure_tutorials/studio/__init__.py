"""Studio tutorials: lighting and rendering a Layfigure character, Iray textures, and shots by mood.

They light the selected character, or load Kat (Genesis 9 Starter Essentials) when the scene has none, so they need
Layfigure and its content library. Each module has the modelling tutorials' contract (KEY, TITLE, PAGES, OBJECTS,
final(), check(); Do It for Me jumps to the end of its page): see modelling/__init__.py. tests/studio_check.py runs
them.
"""
from . import studio_iray, studio_light, studio_shots, studio_textures

MODULES = [studio_light, studio_iray, studio_textures, studio_shots]
