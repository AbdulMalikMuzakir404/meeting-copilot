"""Engine sidecar entry point: `python -m engine` (JSON lines over stdio; see ARCHITECTURE.md)."""
from .server import main

if __name__ == "__main__":
    main()
