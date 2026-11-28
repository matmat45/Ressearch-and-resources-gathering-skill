#!/usr/bin/env python3
"""ra - research & assets toolkit for video research (entry point).

Usually invoked through the `ra` wrapper that install.sh puts on PATH.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ralib.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
