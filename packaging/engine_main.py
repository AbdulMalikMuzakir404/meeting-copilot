"""Entry point of the frozen engine (PyInstaller): same as `python -m engine`."""
import multiprocessing

from engine.server import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
