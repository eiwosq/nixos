# Linux port of the WSL backup helpers.
# The scanner is a standalone Python program managed by Nix.

_backup_scan() {
    local mode="$1"
    local source_dir="$2"
    local temp_dir="$3"
    local archive_path="${4:-}"

    if [[ -z "${BACKUP_SCAN_SCRIPT:-}" || ! -r "$BACKUP_SCAN_SCRIPT" ]]; then
        print -u2 -- "Error: backup scanner is unavailable."
        return 127
    fi

    python3 "$BACKUP_SCAN_SCRIPT" \
        "$source_dir" "$source_dir/.backupignore" \
        "$temp_dir/files.txt" "$temp_dir/metadata.txt" \
        "$temp_dir/directory-tree" "$temp_dir/directories.txt" \
        "$mode" "$archive_path"
}

backup_size() {
    if (( $# != 1 )); then
        print -u2 -- "Usage: backup_size SOURCE_DIRECTORY"
        return 2
    fi

    local source_dir="${1:A}"
    if [[ ! -d "$source_dir" ]]; then
        print -u2 -- "Error: source directory does not exist: $source_dir"
        return 2
    fi
    if (( ! $+commands[python3] )); then
        print -u2 -- "Error: python3 was not found."
        return 127
    fi

    local temp_dir
    temp_dir="$(mktemp -d "${TMPDIR:-/tmp}/backup-size.XXXXXXXX")" || return 1
    {
        if ! _backup_scan estimate "$source_dir" "$temp_dir"; then
            print -u2 -- "Error: could not estimate backup size."
            return 1
        fi

        local file_count directory_count total_bytes total_human
        IFS=$'\t' read -r file_count directory_count total_bytes total_human < "$temp_dir/metadata.txt"

        print -r -- "Source: $source_dir"
        if [[ -f "$source_dir/.backupignore" ]]; then
            print -r -- "Ignore rules: $source_dir/.backupignore"
        else
            print -r -- "Ignore rules: none (all files included)"
        fi
        print -r -- "Files and symlinks: $file_count"
        print -r -- "Empty directories: $directory_count"
        print -r -- "Total uncompressed file size: $total_human ($total_bytes bytes)"
        print -r -- "No archive was created. Compressed size may differ."
    } always {
        [[ -d "$temp_dir" ]] && rm -rf -- "$temp_dir"
    }
}

backup() {
    if (( $# < 1 || $# > 2 )); then
        print -u2 -- "Usage: backup SOURCE_DIRECTORY [ARCHIVE_PATH.7z]"
        return 2
    fi

    local source_dir="${1:A}"
    local archive_arg="${2:-}"
    local archive_path=""
    local destination_dir=""
    local seven_zip=""

    if [[ ! -d "$source_dir" ]]; then
        print -u2 -- "Error: source directory does not exist: $source_dir"
        return 2
    fi

    if (( $+commands[7zz] )); then
        seven_zip="$commands[7zz]"
    elif (( $+commands[7z] )); then
        seven_zip="$commands[7z]"
    elif (( $+commands[7za] )); then
        seven_zip="$commands[7za]"
    else
        print -u2 -- "Error: 7-Zip was not found (expected 7zz, 7z, or 7za)."
        return 127
    fi

    local source_name="${source_dir:t}"
    local source_parent="${source_dir:h}"
    local timestamp="$(date '+%Y-%m-%d_%H-%M-%S')"

    if [[ -n "$archive_arg" ]]; then
        archive_path="${archive_arg:A}"
        destination_dir="${archive_path:h}"
    else
        destination_dir="$source_dir"
        archive_path="$destination_dir/${source_name}_${timestamp}.7z"
        local suffix=1
        while [[ -e "$archive_path" ]]; do
            archive_path="$destination_dir/${source_name}_${timestamp}_$suffix.7z"
            (( suffix++ ))
        done
    fi

    if [[ "${archive_path:e}" != "7z" ]]; then
        print -u2 -- "Error: destination archive path must end with .7z: $archive_path"
        return 2
    fi

    # Missing ignore rules must never silently turn a filtered backup into a
    # full-disk archive. An invalid/unreadable ignore file is always an error.
    local ignore_file="$source_dir/.backupignore"
    local use_ignore=0
    if [[ -f "$ignore_file" && -r "$ignore_file" ]]; then
        use_ignore=1
    elif [[ -e "$ignore_file" || -L "$ignore_file" ]]; then
        print -u2 -- "Error: .backupignore exists but is not a readable regular file: $ignore_file"
        return 2
    else
        local unfiltered_answer=""
        print -u2 -- "WARNING: .backupignore was not found: $ignore_file"
        print -u2 -- "Without ignore rules, ALL source contents will be archived."
        if ! read -r "unfiltered_answer?Continue without filtering? [y/N]: "; then
            print -u2 -- "Backup cancelled."
            return 130
        fi
        case "${unfiltered_answer:l}" in
            y|yes) ;;
            *) print -r -- "Backup cancelled. No archive was created."
               return 0 ;;
        esac
    fi

    if (( ! $+commands[python3] )); then
        print -u2 -- "Error: python3 was not found (needed to count selected files)."
        return 127
    fi

    local overwrite_existing=0
    if [[ -e "$archive_path" ]]; then
        local overwrite_answer=""
        print -r -- "An archive already exists at: $archive_path"
        if ! read -r "overwrite_answer?Replace the existing archive with a new backup? [y/N]: "; then
            print -u2 -- "Cancelled."
            return 130
        fi
        case "${overwrite_answer:l}" in
            y|yes) overwrite_existing=1 ;;
            *) print -r -- "Backup cancelled. The existing archive was not changed."
               return 0 ;;
        esac
    fi

    if ! mkdir -p -- "$destination_dir"; then
        print -u2 -- "Error: could not create destination directory: $destination_dir"
        return 1
    fi

    local password=""
    local password_confirm=""
    if ! read -r -s "password?Enter archive password (leave blank to create the archive without a password): "; then
        print
        print -u2 -- "Cancelled."
        return 130
    fi
    print

    if [[ -n "$password" ]]; then
        if ! read -r -s "password_confirm?Enter the password again to confirm: "; then
            print
            password=""
            print -u2 -- "Cancelled."
            return 130
        fi
        print
        if [[ "$password" != "$password_confirm" ]]; then
            password=""
            password_confirm=""
            print -u2 -- "Error: the passwords do not match. Backup was not created."
            return 2
        fi
    fi
    password_confirm=""

    local temp_dir
    temp_dir="$(mktemp -d "${TMPDIR:-/tmp}/backup.XXXXXXXX")" || {
        print -u2 -- "Error: could not create a temporary directory."
        password=""
        return 1
    }

    local list_file="$temp_dir/files.txt"
    local directories_file="$temp_dir/directories.txt"
    local directories_stage="$temp_dir/directory-tree"
    local log_file="$temp_dir/7z.log"

    {
        local file_count=0 directory_count=0
        local total_bytes total_human
        if (( use_ignore )); then
            # Scan only directory entries. No file sizes are measured.
            if ! _backup_scan create "$source_dir" "$temp_dir" "$archive_path"; then
                print -u2 -- "Error: could not build the archive file list."
                return 1
            fi
        else
            # For an unfiltered archive, count files without building a huge list.
            if ! _backup_scan count "$source_dir" "$temp_dir" "$archive_path"; then
                print -u2 -- "Error: could not count files to be archived."
                return 1
            fi
        fi

        IFS=$'\t' read -r file_count directory_count total_bytes total_human < "$temp_dir/metadata.txt"
        if (( use_ignore )) && (( file_count == 0 && directory_count == 0 )); then
            print -u2 -- "Error: .backupignore excludes every file and directory; no archive was created."
            return 1
        fi
        print -r -- "Source: $source_dir"
        if (( use_ignore )); then
            print -r -- "Ignore rules: $ignore_file (active)"
            print -r -- "Selected files and symlinks: $file_count"
            print -r -- "Selected empty directories: $directory_count"
        else
            print -r -- "Ignore rules: none (unfiltered archive explicitly confirmed)"
            print -r -- "Files and symlinks: $file_count"
        fi

        if (( overwrite_existing )); then
            if ! rm -f -- "$archive_path"; then
                print -u2 -- "Error: could not remove the existing archive: $archive_path"
                return 1
            fi
        fi

        local -a password_options
        password_options=()
        if [[ -n "$password" ]]; then
            password_options=(-p"$password" -mhe=on)
        fi

        print -r -- "Archive: $archive_path"
        print -r -- "Archiving started (no size pre-calculation)..."
        local archive_status=0

        if (( use_ignore )); then
            if (( file_count > 0 )); then
                (
                    cd -- "$source_parent" || exit 1
                    "$seven_zip" a -t7z -mx=9 -y -scsUTF-8 -spd -snl \
                        "${password_options[@]}" "$archive_path" "@$list_file"
                ) > "$log_file" 2>&1
                archive_status=$?
            fi

            if (( archive_status == 0 && directory_count > 0 )); then
                (
                    cd -- "$directories_stage" || exit 1
                    "$seven_zip" a -t7z -mx=9 -y -scsUTF-8 -spd -snl \
                        "${password_options[@]}" "$archive_path" "@$directories_file"
                ) >> "$log_file" 2>&1
                archive_status=$?
            fi
        else
            # Fast path: no pre-scan; let 7-Zip discover all entries itself.
            local -a archive_exclusions
            archive_exclusions=()
            if [[ "$archive_path" == "$source_dir/"* ]]; then
                # Do not add the archive currently being written to itself.
                archive_exclusions=("-x!${archive_path#$source_parent/}")
            fi
            (
                cd -- "$source_parent" || exit 1
                "$seven_zip" a -t7z -mx=9 -y -scsUTF-8 -spd -snl \
                    "${password_options[@]}" "${archive_exclusions[@]}" \
                    "$archive_path" "$source_name"
            ) > "$log_file" 2>&1
            archive_status=$?
        fi

        if (( archive_status != 0 )); then
            print -u2 -- "Archiving failed (7-Zip exit code: $archive_status):"
            command cat -- "$log_file" >&2
            [[ -e "$archive_path" ]] && print -u2 -- "A partial archive may remain at: $archive_path"
            return "$archive_status"
        fi

        # Display the final archive size; this is NOT a preliminary estimate.
        local archive_bytes archive_human
        archive_bytes="$(stat -c %s -- "$archive_path")" || {
            print -u2 -- "Archive was created, but its size could not be read: $archive_path"
            return 1
        }
        if (( $+commands[numfmt] )); then
            archive_human="$(numfmt --to=iec-i --suffix=B -- "$archive_bytes")"
        else
            archive_human="$archive_bytes bytes"
        fi

        print -r -- "Archiving completed successfully."
        print -r -- "Final archive size: $archive_human"
        print -r -- "Saved to: $archive_path"
    } always {
        password=""
        [[ -d "$temp_dir" ]] && rm -rf -- "$temp_dir"
    }
}

alias backup-size=backup_size
