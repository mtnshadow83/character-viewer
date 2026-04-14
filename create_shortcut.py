"""Create a Windows desktop shortcut for Character Viewer."""

import sys
from pathlib import Path

try:
    import win32com.client
except ImportError:
    print("pywin32 is required: pip install pywin32")
    sys.exit(1)

APP_DIR = Path(__file__).parent
APP_SCRIPT = APP_DIR / "character_viewer.py"
ICON_FILE = APP_DIR / "character_viewer_icon.ico"
SHORTCUT_PATH = Path("C:/Users/ctgau/Desktop") / "Character Viewer.lnk"

# Find pythonw.exe (no console window)
python_dir = Path(sys.executable).parent
pythonw = python_dir / "pythonw.exe"
if not pythonw.exists():
    pythonw = Path(sys.executable)


def create_shortcut():
    shell = win32com.client.Dispatch("WScript.Shell")
    shortcut = shell.CreateShortCut(str(SHORTCUT_PATH))
    shortcut.TargetPath = str(pythonw)
    shortcut.Arguments = f'"{APP_SCRIPT}"'
    shortcut.WorkingDirectory = str(APP_DIR)
    if ICON_FILE.exists():
        shortcut.IconLocation = str(ICON_FILE)
    shortcut.Description = "Character Viewer \u2014 D&D 5e Compendium"
    shortcut.save()
    print(f"Shortcut created at {SHORTCUT_PATH}")


if __name__ == "__main__":
    create_shortcut()
