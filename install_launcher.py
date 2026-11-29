# Copyright (c) 2026 Zeflrur. Licensed under the GNU Affero General Public License v3.0 or later (see LICENSE).
# SPDX-License-Identifier: AGPL-3.0-or-later
import os
import platform
import stat
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LAUNCHER_SCRIPT = os.path.join(BASE_DIR, "fdip_launcher.py")
PYTHON_EXE = sys.executable

def install_linux_steamos():
    desktop_content = f"""[Desktop Entry]
Version=1.0
Type=Application
Name=FDIP Control Center
Comment=Launch FDIP Simulator Host, Module Sandbox, Bundler & Headless Solver
Exec="{PYTHON_EXE}" "{LAUNCHER_SCRIPT}"
Path={BASE_DIR}
Icon=applications-science
Terminal=false
Categories=Science;Math;Development;
"""
    targets = [
        os.path.expanduser("~/Desktop/FDIP_Control_Center.desktop"),
        os.path.expanduser("~/.local/share/applications/FDIP_Control_Center.desktop"),
    ]
    for path in targets:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(desktop_content)
        st = os.stat(path)
        os.chmod(path, st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
        print(f"Created executable launcher shortcut: {path}")

def install_windows():
    bat_path = os.path.expanduser("~/Desktop/FDIP_Control_Center.bat")
    with open(bat_path, "w", encoding="utf-8") as f:
        f.write(f'@echo off\ncd /d "{BASE_DIR}"\nstart "" "{PYTHON_EXE}" "{LAUNCHER_SCRIPT}"\n')
    print(f"Created Windows desktop launcher: {bat_path}")

def install_macos():
    cmd_path = os.path.expanduser("~/Desktop/FDIP_Control_Center.command")
    with open(cmd_path, "w", encoding="utf-8") as f:
        f.write(f'#!/bin/bash\ncd "{BASE_DIR}"\n"{PYTHON_EXE}" "{LAUNCHER_SCRIPT}"\n')
    st = os.stat(cmd_path)
    os.chmod(cmd_path, st.st_mode | stat.S_IEXEC)
    print(f"Created macOS desktop launcher: {cmd_path}")

if __name__ == "__main__":
    sys_name = platform.system()
    if sys_name == "Linux":
        install_linux_steamos()
    elif sys_name == "Windows":
        install_windows()
    elif sys_name == "Darwin":
        install_macos()
    else:
        print(f"Unsupported OS ({sys_name}): run python3 fdip_launcher.py directly.")
    print("Desktop integration complete! You will never need to type a terminal command to start FDIP.")
