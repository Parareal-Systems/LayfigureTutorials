"""Where each tutorial's piece goes, so pieces made in separate tutorials make one scene.

All in metres, Blender's axes: X to the right, Y away from the front view (Numpad 1 looks along +Y), Z up.
Each entry is (x, y, z, turn about Z in degrees). z is where the piece's base stands.
"""

# -- the study room: an isometric corner, floor 3 x 3 m, walls on the back (+Y) and left (-X) sides -------------
ROOM_SIZE = 3.0            # floor width and depth
WALL_HEIGHT = 2.6
WALL_THICKNESS = 0.12      # (the Solidify modifier's thickness)
ROOM = {
    "Room": (0.0, 0.0, 0.0, 0),                # floor centre
    "Sofa": (-1.05, 0.15, 0.0, 90),            # against the left wall, facing +X (its front turned from -Y)
    "Rug": (0.15, 0.05, 0.0, 0),
    "Coffee Table": (0.15, 0.05, 0.0, 0),
    "Mug": (0.32, 0.12, 0.42, 30),             # on the coffee table (its top is 0.42 m up)
    "Floor Lamp": (-1.15, 1.15, 0.0, 0),       # the back left corner
    "Chest of Drawers": (0.75, 1.22, 0.0, 0),  # against the back wall
    "Shelves": (0.75, 1.40, 1.35, 0),          # on the back wall, above the chest
    "Books": (0.75, 1.40, 1.35, 0),            # standing on the shelves
    "Picture Frames": (-1.50, 0.15, 1.45, 90),  # on the left wall's surface, above the sofa
    "Photo Frame": (0.50, 1.20, 0.80, -15),    # on the chest of drawers (its top is 0.80 m up)
    "Flower Vase": (1.00, 1.22, 0.80, 0),      # on the chest of drawers
    "Storage Box": (1.05, -0.85, 0.0, 20),     # on the floor, front right
}

# -- the kitchen: floor 4 x 4 m centred on the origin; back wall at y = 2, left wall at x = -2 ------------------
KITCHEN_SIZE = 4.0
WORKTOP_HEIGHT = 0.90
TABLE_HEIGHT = 0.76
KITCHEN = {
    "Floor Tiles": (0.0, 0.0, 0.0, 0),
    "Kitchen Blockout": (0.0, 0.0, 0.0, 0),    # walls and the worktop run (the set-up tutorial)
    "Refrigerator": (-1.55, 1.58, 0.0, 0),     # back left corner, door facing -Y
    "Oven": (-0.75, 1.66, 0.0, 0),             # beside it, door facing -Y
    # (the worktop run is x -0.4 .. 1.9, y 1.4 .. 2.0, its top WORKTOP_HEIGHT up)
    "Bread Box": (-0.05, 1.75, WORKTOP_HEIGHT, 0),
    "Cookie Tins": (0.42, 1.78, WORKTOP_HEIGHT, 0),
    "Chopping Boards": (0.95, 1.85, WORKTOP_HEIGHT, 0),   # leaning against the wall
    "Rolling Pin": (0.95, 1.58, WORKTOP_HEIGHT, 10),
    "Kitchen Knife": (1.30, 1.55, WORKTOP_HEIGHT, 75),
    "Succulent": (1.70, 1.78, WORKTOP_HEIGHT, 0),
    "Dining Table": (0.55, -0.45, 0.0, 0),     # round, its top TABLE_HEIGHT up
    "Tablecloth": (0.55, -0.45, TABLE_HEIGHT, 0),
    "Dining Chair": (0.55, -1.25, 0.0, 0),     # in front of the table, facing it (+Y); more around it
    "Teapot": (0.38, -0.30, TABLE_HEIGHT, 30),
    "Teacup": (0.25, -0.62, TABLE_HEIGHT, 0),
    "Ceramic Bowl": (0.85, -0.28, TABLE_HEIGHT, 0),
    "Egg Basket": (0.80, -0.72, TABLE_HEIGHT, 15),
    "Kitchen Vase": (0.58, -0.47, TABLE_HEIGHT, 0),  # the middle of the table
}


def place(o, where, key, dz=0.0):
    """Put object `o` at its spot: place(o, KITCHEN, "Oven")."""
    import math
    x, y, z, turn = where[key]
    o.location = (x, y, z + dz)
    o.rotation_euler = (0.0, 0.0, math.radians(turn))
    return o
