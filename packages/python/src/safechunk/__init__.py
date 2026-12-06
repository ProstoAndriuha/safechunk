"""safechunk: Intelligent text chunking preserving structure, markup, and Unicode graphemes."""

from ._splitter import TARGET_LIMITS, Format, Target, chunk

__version__ = "0.1.0"

__all__ = [
    "TARGET_LIMITS",
    "Format",
    "Target",
    "__version__",
    "chunk",
]
