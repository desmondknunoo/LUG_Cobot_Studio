"""`python -m mycobot_studio` starts the Studio web server (see cli.py for the options)."""
import sys

from mycobot_studio.cli import main

if __name__ == "__main__":
    sys.exit(main())
