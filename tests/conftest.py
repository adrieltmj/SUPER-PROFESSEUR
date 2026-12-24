"""Keep standalone tools importable during repository-wide pytest runs."""
from pathlib import Path
import sys


# Legacy tool modules are executed as scripts and imported by their bare names.
# This test-only path leaves the installed application package unchanged.
TOOLS = str(Path(__file__).resolve().parents[1] / 'tools')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
