import os
import re
import shutil
import sys
from pathlib import Path
source = Path(sys.argv[1])
ignore_file = Path(sys.argv[2])
list_file = Path(sys.argv[3])
metadata_file = Path(sys.argv[4])
directories_stage = Path(sys.argv[5])
directories_file = Path(sys.argv[6])
mode = sys.argv[7]
archive_path = Path(sys.argv[8]) if mode in ("create", "count") else None
if mode not in ("create", "count", "estimate"):
    raise ValueError(f"unknown backup mode: {mode}")
def human_size(size):
    units = ("B", "KiB", "MiB", "GiB", "TiB", "PiB")
    value = float(size)
    for unit in units:
        if value < 1024.0 or unit == units[-1]:
            return f"{int(value)} {unit}" if unit == "B" else f"{value:.2f} {unit}"
        value /= 1024.0
def find_closing(text, start, opening, closing, escape):
    depth = 0
    i = start
    while i < len(text):
        if text[i] == escape and i + 1 < len(text):
            i += 2
            continue
        if text[i] == opening:
            depth += 1
        elif text[i] == closing:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1
def split_alternatives(text, escape):
    parts = []
    start = 0
    depth = 0
    i = 0
    while i < len(text):
        if text[i] == escape and i + 1 < len(text):
            i += 2
            continue
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
        elif text[i] == "," and depth == 0:
            parts.append(text[start:i])
            start = i + 1
        i += 1
    parts.append(text[start:])
    return parts
def glob_body(pattern, escape="\\"):
    result = []
    i = 0
    while i < len(pattern):
        char = pattern[i]
        if char == escape and i + 1 < len(pattern):
            result.append(re.escape(pattern[i + 1]))
            i += 2
            continue
        if char == "*":
            if i + 1 < len(pattern) and pattern[i + 1] == "*":
                if i + 2 < len(pattern) and pattern[i + 2] == "/":
                    # "**/" can also match zero intermediate directories.
                    result.append("(?:.*/)?")
                    i += 3
                else:
                    result.append(".*")
                    i += 2
            else:
                result.append("[^/]*")
                i += 1
            continue
        if char == "?":
            result.append("[^/]")
            i += 1
            continue
        if char == "[":
            end = i + 1
            while end < len(pattern) and pattern[end] != "]":
                end += 1
            if end == len(pattern):
                result.append(r"\[")
                i += 1
                continue
            content = pattern[i + 1:end]
            negate = content.startswith("!")
            if negate:
                content = content[1:]
            content = content.replace("\\", r"\\").replace("]", r"\]")
            result.append("[" + ("^" if negate else "") + content + "]")
            i = end + 1
            continue
        if char == "{":
            end = find_closing(pattern, i, "{", "}", escape)
            if end != -1:
                alternatives = split_alternatives(pattern[i + 1:end], escape)
                result.append("(?:" + "|".join(glob_body(part, escape) for part in alternatives) + ")")
                i = end + 1
                continue
        result.append(re.escape(char))
        i += 1
    return "".join(result)
def compile_pattern(pattern, case_insensitive, escape):
    rooted = pattern.startswith("/")
    if rooted:
        pattern = pattern[1:]
    # A trailing slash includes the directory itself *and* its contents.
    # This preserves empty directories such as !/Projects/ in a whitelist.
    directory_pattern = pattern.endswith("/")
    if directory_pattern:
        pattern = pattern[:-1]
    body = glob_body(pattern, escape)
    if directory_pattern:
        body += r"(?:/.*)?"
    expression = "^" + body + "$" if rooted else r"(?:^|.*/)" + body + "$"
    flags = re.IGNORECASE if case_insensitive or sys.platform in ("darwin", "win32") else 0
    return re.compile(expression, flags)
rules = []
loaded_files = set()
def load_rules(path):
    resolved = path.resolve()
    if resolved in loaded_files:
        raise ValueError(f"ignore file included more than once: {path}")
    loaded_files.add(resolved)
    escape = "\\"
    with path.open("r", encoding="utf-8") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line or line.startswith("//"):
                continue
            if line.startswith("#escape="):
                value = line[len("#escape="):]
                if len(value) != 1:
                    raise ValueError(f"invalid #escape directive in {path}: {line}")
                escape = value
                continue
            if line.startswith("#include "):
                included = line[len("#include "):].strip()
                if not included:
                    raise ValueError(f"empty #include directive in {path}")
                included_path = (path.parent / included)
                if not included_path.is_file():
                    raise ValueError(f"included ignore file does not exist: {included_path}")
                load_rules(included_path)
                continue
            include = False
            case_insensitive = False
            while True:
                if line.startswith("(?i)"):
                    case_insensitive = True
                    line = line[4:]
                elif line.startswith("(?d)"):
                    # Deletion semantics do not apply to a backup operation.
                    line = line[4:]
                elif line.startswith("!"):
                    include = True
                    line = line[1:]
                else:
                    break
            if not line:
                raise ValueError(f"empty pattern in {path}")
            rules.append((include, compile_pattern(line, case_insensitive, escape)))
use_ignore_rules = ignore_file.is_file()
if use_ignore_rules:
    load_rules(ignore_file)
if mode == "count":
    # Fast scan for the no-ignore case: do not materialize a potentially huge
    # list of all source files or stat them. 7-Zip still archives directly.
    if use_ignore_rules:
        raise ValueError('count mode requires a missing .backupignore')
    count = 0
    for current_root, directories, files in os.walk(source, followlinks=False):
        current = Path(current_root)
        for directory in list(directories):
            path = current / directory
            if path.is_symlink():
                directories.remove(directory)
                if path != archive_path:
                    count += 1
        for filename in files:
            if current / filename != archive_path:
                count += 1
    metadata_file.write_text(f"{count}\t0\t0\t0 B\n", encoding="utf-8")
    sys.exit(0)
def is_included(relative_path):
    # No .backupignore means "include everything".
    if not use_ignore_rules:
        return True
    relative_path = relative_path.replace(os.sep, "/")
    parts = relative_path.split("/")
    ancestors = ["/".join(parts[:index]) for index in range(1, len(parts))]
    for include, regex in rules:
        if regex.fullmatch(relative_path):
            return include
        # An ignored directory also ignores its descendants. An included
        # directory does not automatically include every descendant.
        if not include and any(regex.fullmatch(parent) for parent in ancestors):
            return False
    return True
selected = []
selected_relative = []
included_directories = []
total_size = 0
root_name = source.name
if "\n" in root_name or "\r" in root_name:
    raise ValueError("the source directory name contains a newline")
for current_root, directories, files in os.walk(source, followlinks=False):
    current = Path(current_root)
    if current != source:
        relative_directory = current.relative_to(source).as_posix()
        if is_included(relative_directory):
            if "\n" in relative_directory or "\r" in relative_directory:
                raise ValueError(f"a selected path contains a newline: {relative_directory!r}")
            included_directories.append(relative_directory)
    # os.walk lists symlinks to directories separately. Store the link itself
    # and do not traverse through it.
    for directory in list(directories):
        path = current / directory
        if path.is_symlink():
            directories.remove(directory)
            relative = path.relative_to(source).as_posix()
            if is_included(relative) and (archive_path is None or path != archive_path):
                if "\n" in relative or "\r" in relative:
                    raise ValueError(f"a selected path contains a newline: {relative!r}")
                selected.append(f"{root_name}/{relative}")
                selected_relative.append(relative)
    for filename in files:
        path = current / filename
        relative = path.relative_to(source).as_posix()
        if not is_included(relative) or (archive_path is not None and path == archive_path):
            continue
        if "\n" in relative or "\r" in relative:
            raise ValueError(f"a selected path contains a newline: {relative!r}")
        selected.append(f"{root_name}/{relative}")
        selected_relative.append(relative)
        if mode == "estimate" and not path.is_symlink():
            try:
                total_size += path.stat().st_size
            except OSError as error:
                raise OSError(f"cannot read file metadata for {path}: {error}") from error
directories_with_files = set()
for relative in selected_relative:
    parts = relative.split("/")
    for index in range(1, len(parts)):
        directories_with_files.add("/".join(parts[:index]))
empty_directories = sorted(
    directory
    for directory in included_directories
    if directory not in directories_with_files
)
# 7-Zip always descends into directories named explicitly, including with
# -r-. Build a clean directory-only copy so ignored source files cannot leak
# into the archive when these directories are added in a second pass.
archive_root = directories_stage / root_name
source_is_empty = not any(source.iterdir())
if mode == "create" and (empty_directories or (source_is_empty and not selected)):
    archive_root.mkdir(parents=True, exist_ok=True)
    for relative in empty_directories:
        (archive_root / relative).mkdir(parents=True, exist_ok=True)
    staged_directories = sorted(
        (path for path in archive_root.rglob("*") if path.is_dir()),
        key=lambda path: len(path.parts),
        reverse=True,
    )
    staged_directories.append(archive_root)
    for staged_directory in staged_directories:
        original = source / staged_directory.relative_to(archive_root)
        shutil.copystat(original, staged_directory, follow_symlinks=False)
    directories_file.write_text(f"{root_name}\n", encoding="utf-8")
elif mode == "create":
    directories_file.write_text("", encoding="utf-8")
empty_directory_count = len(empty_directories)
if source_is_empty and not selected:
    empty_directory_count = 1
if mode == "create":
    selected.sort()
    list_file.write_text("".join(path + "\n" for path in selected), encoding="utf-8")
metadata_file.write_text(
    f"{len(selected)}\t{empty_directory_count}\t{total_size}\t{human_size(total_size)}\n",
    encoding="utf-8",
)
