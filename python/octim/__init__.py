"""octim: bake OCTIM_octahedral_impostor GLB files from rendered views. Needs numpy only."""
from .baker import Baker
from .check import inspect
from .glb import EXT, VERSION
from .grid import bounding_sphere, views

__all__ = ["Baker", "inspect", "bounding_sphere", "views", "EXT", "VERSION"]
