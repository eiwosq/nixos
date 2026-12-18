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
CACHE = Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache"))) / "document-viewer"
LEASES = Path(os.environ["XDG_RUNTIME_DIR"]) / "document-viewer-leases"
FORMATS = {".docx", ".xlsx", ".pptx"}

def notify(message):
    print(message, file=sys.stderr)
    subprocess.run(["notify-send", "Document Viewer", message], check=False)

def entries():
    return sorted(CACHE.glob("*.pdf"), key=lambda p: p.stat().st_mtime)

def leased(path):
    return (LEASES / path.name).exists()

def prune(required=0, clear=False):
    now = time.time()
    for path in entries():
        if not leased(path) and (clear or now - path.stat().st_mtime > AGE):
            path.unlink()
    files = entries()
    total = sum(p.stat().st_size for p in files)
    for path in files:
        if total + required <= LIMIT:
            break
        if not leased(path):
            total -= path.stat().st_size
            path.unlink()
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
                if leased(target):
                    raise RuntimeError("Cached PDF is invalid and protected")
                target.unlink()
            subprocess.run([
                converter, "-env:UserInstallation=" + (work / "profile").as_uri(),
                "--headless", "--convert-to", "pdf", "--outdir", str(work),
                str(snapshot)
            ], check=True, timeout=180, capture_output=True)
            output = work / "input.pdf"
            if not valid_pdf(output):
                raise RuntimeError("Conversion did not produce a PDF")
            if not prune(output.stat().st_size):
                raise RuntimeError("Cache full; close session to release protected previews")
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
            print("Cleared unused previews; current-session previews remain protected.")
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
