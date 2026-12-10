"""Build the Windows program: GloPaSaSe.exe (PyInstaller, one folder) and the installer
GloPaSaSe-Setup-<version>.exe (Inno Setup), both in build/.

    python build_exe.py            exe + installer
    python build_exe.py --exe      only the exe folder (build/dist/GloPaSaSe)

Needs: pip install pyinstaller, and Inno Setup 6 (winget install JRSoftware.InnoSetup).
The program files hold no personal data: playlists, settings and recordings
stay in the data folder chosen during setup (see data_folder() in IPTV_Player.py).
"""
import glob
import os
import subprocess
import sys

import app_icon

from error_log import APP_VERSION as VERSION   # shown in the error log too
ROOT = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(ROOT, "build")


def find_iscc():
    candidates = [os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Inno Setup 6", "ISCC.exe"),
                  r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe", r"C:\Program Files\Inno Setup 6\ISCC.exe"]
    return next((c for c in candidates if os.path.exists(c)), None)


def build_exe():
    icon = app_icon.make_icon()
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
        "--name", "GloPaSaSe", "--icon", icon,
        "--add-data", f"{os.path.join(ROOT, 'assets')}{os.pathsep}assets",
        "--collect-data", "customtkinter",
        "--hidden-import", "pystray._win32",
        "--distpath", os.path.join(BUILD, "dist"), "--workpath", os.path.join(BUILD, "work"),
        "--specpath", BUILD,
        os.path.join(ROOT, "IPTV_Player.py"),
    ], check=True, cwd=ROOT)


def build_installer():
    iscc = find_iscc()
    if not iscc:
        sys.exit("Inno Setup 6 not found (winget install JRSoftware.InnoSetup)")
    subprocess.run([iscc, "/Qp", f"/DAppVersion={VERSION}", f"/DBuildDir={BUILD}", f"/DDefaultData={ROOT}",
                    os.path.join(ROOT, "installer", "GloPaSaSe.iss")], check=True)
    print("Installer:", *glob.glob(os.path.join(BUILD, f"GloPaSaSe-Setup-{VERSION}.exe")))


if __name__ == "__main__":
    build_exe()
    if "--exe" not in sys.argv:
        build_installer()
