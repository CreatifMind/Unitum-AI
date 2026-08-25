"""
Unitum-AI: Zero-friction, cross-agent shared working memory and contextual state bus.
"""

__version__ = "0.1.0"
__author__ = "Unitum AI Contributors"

import warnings

# Filter LibreSSL notice on legacy macOS python builds for clean CLI output
warnings.filterwarnings("ignore", message=".*urllib3 v2 only supports OpenSSL.*")

from unitum.db import DatabaseManager, StateEntry
from unitum.formatter import ContextFormatter
from unitum.sync_adapter import SyncAdapter

__all__ = [
    "DatabaseManager",
    "StateEntry",
    "ContextFormatter",
    "SyncAdapter",
    "__version__",
]
