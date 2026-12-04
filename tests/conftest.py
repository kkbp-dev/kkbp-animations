"""Puts the contract and the extension on the path."""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
EXTENSION = REPO / "extension"
PACKAGE_PARENT = EXTENSION / "kkbp_animations"
SCHEMAS = PACKAGE_PARENT / "bundle" / "schema"

# bundle/ is imported as a top-level package, as the tools do; the rest as kkbp_animations.<module>.
for folder in (PACKAGE_PARENT, EXTENSION, Path(__file__).resolve().parent):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
