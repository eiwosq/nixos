# File-object clipboard helpers for Wayland.
# cf copies filesystem references, not file contents.
# pf pastes those files/directories into the current working directory.

cf() {
    if [[ -z "${FILE_CLIPBOARD_SCRIPT:-}" || ! -r "$FILE_CLIPBOARD_SCRIPT" ]]; then
        print -u2 -- "Error: file clipboard helper is unavailable."
        return 127
    fi
    python3 "$FILE_CLIPBOARD_SCRIPT" copy "$@"
}

pf() {
    if (( $# != 0 )); then
        print -u2 -- "Usage: pf (paste into the current directory)"
        return 2
    fi
    if [[ -z "${FILE_CLIPBOARD_SCRIPT:-}" || ! -r "$FILE_CLIPBOARD_SCRIPT" ]]; then
        print -u2 -- "Error: file clipboard helper is unavailable."
        return 127
    fi
    python3 "$FILE_CLIPBOARD_SCRIPT" paste
}
