"""Read-only office document preview with a bounded, content-addressed cache."""
import fcntl
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

LIMIT = 256 * 1024 * 1024
AGE = 30 * 86400
LAUNCH_GRACE = 5 * 60
CACHE = Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache"))) / "document-viewer"
LEASES = Path(os.environ["XDG_RUNTIME_DIR"]) / "document-viewer-leases"
FORMATS = {".docx", ".xlsx", ".pptx"}


def notify(message):
    print(message, file=sys.stderr)
    subprocess.run(["notify-send", "Document Viewer", message], check=False)


def entries():
    return sorted(CACHE.glob("*.pdf"), key=lambda p: p.stat().st_mtime)


def launch_pending(path, now=None):
    """Protect a just-launched preview briefly until Okular opens the file."""
    marker = LEASES / path.name
    try:
        age = (time.time() if now is None else now) - marker.stat().st_mtime
    except FileNotFoundError:
        return False
    if 0 <= age <= LAUNCH_GRACE:
        return True
    marker.unlink(missing_ok=True)
    return False


def in_use(path):
    """Return true while a process (normally Okular) has the PDF open.

    Fail closed on fuser errors: an inspection failure must not delete a
    possibly active document. Exit status 1 specifically means no process.
    """
    try:
        result = subprocess.run(
            ["fuser", "-s", "--", str(path)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=3,
        )
    except (OSError, subprocess.TimeoutExpired):
        return True
    return result.returncode != 1


def protected(path, now=None):
    return launch_pending(path, now) or in_use(path)


def remove_entry(path):
    path.unlink(missing_ok=True)
    (LEASES / path.name).unlink(missing_ok=True)


def prune(required=0, clear=False):
    now = time.time()
    files = entries()
    protected_files = {path for path in files if protected(path, now)}

    for path in files:
        if path not in protected_files and (clear or now - path.stat().st_mtime > AGE):
            remove_entry(path)

    files = entries()
    total = sum(path.stat().st_size for path in files)
    for path in files:
        if total + required <= LIMIT:
            break
        if path not in protected_files:
            total -= path.stat().st_size
            remove_entry(path)
    return total + required <= LIMIT


def valid_pdf(path):
    if not path.is_file():
        return False
    with path.open("rb") as stream:
        return stream.read(5) == b"%PDF-"


def convert(source):
    suffix = source.suffix.lower()
    converter = shutil.which("libreoffice")
    if not converter:
        raise RuntimeError("LibreOffice not found")
    digest = hashlib.sha256()
    digest.update((suffix + "\0" + str(Path(converter).resolve()) + "\0").encode())
    with tempfile.TemporaryDirectory(prefix="convert-", dir=CACHE) as tmp:
        work = Path(tmp)
        snapshot = work / ("input" + suffix)
        with source.open("rb") as original, snapshot.open("wb") as copy:
            while chunk := original.read(1024 * 1024):
                digest.update(chunk)
                copy.write(chunk)
        target = CACHE / (digest.hexdigest() + ".pdf")
        if not valid_pdf(target):
            if target.exists():
                if protected(target):
                    raise RuntimeError("Cached PDF is invalid and protected")
                remove_entry(target)
            subprocess.run([
                converter, "-env:UserInstallation=" + (work / "profile").as_uri(),
                "--headless", "--convert-to", "pdf", "--outdir", str(work),
                str(snapshot)
            ], check=True, timeout=180, capture_output=True)
            output = work / "input.pdf"
            if not valid_pdf(output):
                raise RuntimeError("Conversion did not produce a PDF")
            if not prune(output.stat().st_size):
                raise RuntimeError("Cache full; close open previews to release protected files")
            os.replace(output, target)
        os.utime(target, None)
        (LEASES / target.name).touch()
        return target


def main():
    CACHE.mkdir(mode=0o700, parents=True, exist_ok=True)
    LEASES.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (CACHE / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if sys.argv[1:] == ["--clear-cache"]:
            prune(clear=True)
            print("Cleared unused previews; open previews remain protected.")
            return
        prune()
        for arg in sys.argv[1:]:
            source = Path(arg).expanduser().resolve()
            try:
                if not source.is_file():
                    raise RuntimeError("File not found")
                suffix = source.suffix.lower()
                if suffix == ".pdf":
                    target = source
                elif suffix in FORMATS:
                    target = convert(source)
                else:
                    raise RuntimeError("Unsupported document format")
                subprocess.Popen(["okular", "--unique", str(target)], close_fds=True)
            except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                notify(f"{source.name}: {exc}")
                if source.is_file() and source.suffix.lower() in FORMATS:
                    subprocess.Popen(["libreoffice", "--view", str(source)], close_fds=True)


if __name__ == "__main__":
    main()
