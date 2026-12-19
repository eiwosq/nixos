#!/usr/bin/env python3
"""Render a terminal-width-aware Oh My Posh path with gutter on wraps."""

import os
import sys
import unicodedata

PREFIX_FIRST = '╭─ '
PREFIX_NEXT = '│  '


def cell_width(c: str) -> int:
    if unicodedata.category(c) in ('Mn', 'Me', 'Cf') or unicodedata.combining(c):
        return 0
    if c == '\t':
        return 4
    return 2 if unicodedata.east_asian_width(c) in ('F', 'W') else 1


def width(s: str) -> int:
    return sum(map(cell_width, s))


def split_folder_tokens(path: str) -> list[str]:
    """Keep separators at the end of the preceding component, preserving path."""
    tokens = []
    start = 0
    for i, char in enumerate(path):
        if char == '/':
            tokens.append(path[start:i + 1])
            start = i + 1
    if start < len(path):
        tokens.append(path[start:])
    return [token for token in tokens if token]


def wrapped_path(path: str, columns: int) -> str:
    # Reserve one cell at the right edge to avoid terminal auto-wrap quirks.
    columns = max(columns, 12)
    first_limit = columns - width(PREFIX_FIRST) - 1
    next_limit = columns - width(PREFIX_NEXT) - 1
    lines = []
    line = PREFIX_FIRST
    remaining = first_limit
    for token in split_folder_tokens(path):
        # Prefer putting the entire next folder onto the current line.
        if width(token) > remaining and line not in (PREFIX_FIRST, PREFIX_NEXT):
            lines.append(line)
            line = PREFIX_NEXT
            remaining = next_limit
        # Exception: one folder itself is too long; split by displayed cells.
        for char in token:
            w = cell_width(char)
            if w > remaining:
                lines.append(line)
                line = PREFIX_NEXT
                remaining = next_limit
            line += char
            remaining -= w
    lines.append(line)
    return '\n'.join(lines)


def display_path(pwd: str, home: str) -> str:
    pwd = pwd.rstrip('/') or '/'
    home = home.rstrip('/') or '/'
    if pwd == home:
        return '~'
    if home != '/' and pwd.startswith(home + '/'):
        return '~' + pwd[len(home):]
    return pwd


def main() -> None:
    pwd = os.environ.get('PWD', os.getcwd())
    home = os.environ.get('HOME', '')
    if len(sys.argv) > 1:
        pwd = sys.argv[1]
    if len(sys.argv) > 2:
        home = sys.argv[2]
    try:
        columns = int(sys.argv[3] if len(sys.argv) > 3 else os.environ.get('COLUMNS', '80'))
    except ValueError:
        columns = 80
    # Prevent control characters in names from damaging the prompt layout.
    path = display_path(pwd, home).replace('\r', '␍').replace('\n', '␊').replace('\x1b', '␛')
    sys.stdout.write(wrapped_path(path, columns))


if __name__ == '__main__':
    main()
