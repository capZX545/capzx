#!/usr/bin/env python3
"""First-run installer for Stick Nodes Clone.

Asks the user where to install, copies the portable StickNodesClone.exe there
with a progress bar, and drops a Desktop shortcut. Pure stdlib (tkinter), so it
builds with PyInstaller with no extra dependencies.
"""

import os
import sys
import tkinter as tk
from tkinter import filedialog, ttk, messagebox

HERE = os.path.dirname(os.path.abspath(sys.executable))
EXE = os.path.join(HERE, "StickNodesClone.exe")


def make_shortcut(target):
    # Windows-only: create a Desktop .lnk via PowerShell.
    try:
        import subprocess
        desk = os.path.join(os.environ.get("USERPROFILE", ""), "Desktop")
        link = os.path.join(desk, "Stick Nodes Clone.lnk")
        ps = (
            f'$ws = New-Object -ComObject WScript.Shell; '
            f'$s = $ws.CreateShortcut("{link}"); '
            f'$s.TargetPath = "{target}"; $s.Save()'
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                       check=False, capture_output=True)
    except Exception:
        pass


def main():
    if not os.path.exists(EXE):
        tk.Tk().withdraw()
        messagebox.showerror("Error",
                             "StickNodesClone.exe not found next to this installer.")
        return

    root = tk.Tk()
    root.title("Stick Nodes Clone - Installer")
    root.geometry("480x210")

    dest = tk.StringVar(value=os.path.join(os.path.expanduser("~"),
                                            "StickNodesClone"))
    tk.Label(root, text="Where do you want to install?").pack(pady=6)

    frm = tk.Frame(root)
    frm.pack()
    ent = tk.Entry(frm, textvariable=dest, width=42)
    ent.pack(side=tk.LEFT)
    tk.Button(frm, text="Browse",
              command=lambda: dest.set(filedialog.askdirectory() or dest.get())
              ).pack(side=tk.LEFT)

    bar = ttk.Progressbar(root, orient="horizontal", length=420,
                         mode="determinate")
    bar.pack(pady=10)
    status = tk.Label(root, text="")
    status.pack()

    def install():
        d = dest.get()
        try:
            os.makedirs(d, exist_ok=True)
        except Exception as e:
            messagebox.showerror("Error", f"Cannot create folder:\n{e}")
            return
        target = os.path.join(d, "StickNodesClone.exe")
        total = os.path.getsize(EXE)
        copied = 0
        with open(EXE, "rb") as fsrc, open(target, "wb") as fdst:
            while True:
                chunk = fsrc.read(1024 * 1024)
                if not chunk:
                    break
                fdst.write(chunk)
                copied += len(chunk)
                bar["value"] = 100.0 * copied / total
                root.update_idletasks()
        make_shortcut(target)
        status.config(text=f"Installed to: {target}")
        messagebox.showinfo("Done", f"Installed successfully:\n{target}")
        root.quit()

    tk.Button(root, text="Install", command=install).pack(pady=6)
    root.mainloop()


if __name__ == "__main__":
    main()
