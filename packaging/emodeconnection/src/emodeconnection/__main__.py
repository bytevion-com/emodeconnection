"""``python -m emodeconnection``: the command line of ``emode``, under the old name."""

from __future__ import annotations

import sys

from emode.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
