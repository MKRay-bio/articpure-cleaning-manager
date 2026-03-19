import os
import sys


def resource_path(relative_path: str) -> str:
    """
    Get absolute path to resource.
    Works for:
    - normal Python execution
    - PyInstaller packaged .exe
    """
    try:
        base_path = sys._MEIPASS
    except AttributeError:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)