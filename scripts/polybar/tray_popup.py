"""XEmbed overflow popup. One tray owner, kept alive between openings."""
import time

def hide(run, root):
    ids = run("xdotool", "search", "--class", "^stalonetray$").splitlines()
    for ident in ids:
        run("xdotool", "windowunmap", ident)
    (root / "tray-popup-visible").unlink(missing_ok=True)


def toggle(run, launch, root):
    import fcntl
    with (root / "tray-popup.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        ids = run("xdotool", "search", "--class", "^stalonetray$").splitlines()
        if not ids:
            launch("stalonetray", "--geometry", "6x2+0+0", "--icon-size", "22",
                   "--slot-size", "26", "--background", "#21252B",
                   "--decorations", "none", "--window-type", "normal",
                   "--window-layer", "top", "--no-shrink")
            for _ in range(20):
                time.sleep(.1)
                ids = run("xdotool", "search", "--class", "^stalonetray$").splitlines()
                if ids:
                    break
        if not ids:
            return
        ident = ids[0]
        flag = root / "tray-popup-visible"
        if "Map State: IsViewable" in run("xwininfo", "-id", ident) and flag.exists():
            run("xdotool", "windowunmap", ident)
            flag.unlink(missing_ok=True)
            return
        pos = dict(line.split("=", 1) for line in run("xdotool", "getmouselocation", "--shell").splitlines() if "=" in line)
        try:
            x, y = int(pos["X"]), int(pos["Y"])
        except (KeyError, ValueError):
            return
        run("xdotool", "windowmove", ident, str(max(0, x-78)), str(max(0, y-85)))
        run("xdotool", "windowmap", ident)
        run("xdotool", "windowraise", ident)
        flag.touch()
        run("xdotool", "windowactivate", "--sync", ident)
