"""Entry point for the packaged HAMLET.exe (PyInstaller). Double-click = start the station + open the console."""
import multiprocessing

from hamlet.cli import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
