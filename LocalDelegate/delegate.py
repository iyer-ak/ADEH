"""Source checkout launcher, including for isolated Python (-I)."""

import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from local_delegate.cli import main

    main()
