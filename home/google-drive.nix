{ pkgs, ... }:
let
  configFile = "%h/.config/rclone/rclone.conf";
  mountPath = "$HOME/Data/Local/Google Drive";

  checkRemote = pkgs.writeShellApplication {
    name = "google-drive-remote-check";
    runtimeInputs = [ pkgs.rclone pkgs.gnugrep ];
    text = ''
      config_file="$HOME/.config/rclone/rclone.conf"
      if ! rclone listremotes --config "$config_file" | grep -Fqx 'gdrive:'; then
        echo "Google Drive remote 'gdrive:' is missing from $config_file." >&2
        echo "Create it with: rclone config --config '$config_file'" >&2
        exit 1
      fi
    '';
  };

  prepareMount = pkgs.writeShellApplication {
    name = "google-drive-mount-preflight";
    runtimeInputs = [ pkgs.coreutils pkgs.findutils pkgs.gnugrep pkgs.util-linux ];
    text = ''
      mount_path="${mountPath}"
      cache_path="$HOME/.cache/rclone/google-drive"

      if [[ -L "$mount_path" || -L "$cache_path" ]]; then
        echo "Refusing a symbolic link as Google Drive mount/cache path." >&2
        exit 1
      fi
      mkdir -p "$mount_path" "$cache_path"
      chmod 0700 "$cache_path"

      if mountpoint -q "$mount_path"; then
        echo "Google Drive is already mounted at $mount_path." >&2
        exit 1
      fi
      if find "$mount_path" -mindepth 1 -maxdepth 1 -print -quit | grep -q .; then
        echo "Mount point is not empty: $mount_path" >&2
        echo "Move existing files elsewhere before mounting; they must not be hidden." >&2
        exit 1
      fi
    '';
  };

  mountGoogleDrive = pkgs.writeShellApplication {
    name = "google-drive-mount";
    runtimeInputs = [ pkgs.rclone ];
    text = ''
      exec rclone mount gdrive: "${mountPath}" \
        --config="$HOME/.config/rclone/rclone.conf" \
        --cache-dir="$HOME/.cache/rclone/google-drive" \
        --vfs-cache-mode=full \
        --vfs-cache-max-size=10G \
        --vfs-cache-max-age=24h \
        --vfs-cache-poll-interval=1m \
        --vfs-write-back=5s \
        --dir-cache-time=5m \
        --poll-interval=1m \
        --umask=022
    '';
  };
in
{
  home.packages = [ pkgs.rclone ];

  # The foreground rclone process emits systemd's mount-ready notification.
  # OAuth data and the cache remain local mutable user data.
  systemd.user.services.google-drive-mount = {
    Unit = {
      Description = "Google Drive filesystem mount (rclone)";
      Documentation = [
        "https://rclone.org/drive/"
        "https://rclone.org/commands/rclone_mount/"
      ];
      ConditionPathExists = configFile;
    };

    Service = {
      Type = "notify";
      ExecCondition = "${checkRemote}/bin/google-drive-remote-check";
      ExecStartPre = "${prepareMount}/bin/google-drive-mount-preflight";
      ExecStart = "${mountGoogleDrive}/bin/google-drive-mount";
      Restart = "on-failure";
      RestartSec = "15s";
      TimeoutStartSec = "90s";
      TimeoutStopSec = "45s";
      UMask = "0077";
    };

    Install.WantedBy = [ "default.target" ];
  };
}
