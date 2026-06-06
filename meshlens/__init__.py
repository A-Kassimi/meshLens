"""
MeshLens — A FiftyOne-like platform for 3D mesh visualization
with ground-truth / prediction label support (vertex, face, edge).
"""

from meshlens.core import Dataset, Sample, LabelField
from meshlens.server import launch_app

__version__ = "0.1.0"
__all__ = ["Dataset", "Sample", "LabelField", "launch_app"]
