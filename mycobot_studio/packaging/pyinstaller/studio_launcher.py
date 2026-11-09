"""Entry point frozen by PyInstaller: the same command line as `python -m mycobot_studio`."""
import multiprocessing
import sys

from mycobot_studio.cli import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(main())
