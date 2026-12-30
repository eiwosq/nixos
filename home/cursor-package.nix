{ pkgs }:

pkgs.runCommand "simp1e-one-dark-cursor" {
  nativeBuildInputs = [ pkgs.python3 ];
} ''
  mkdir -p "$out/share/icons"
  cp -aL "${pkgs.simp1e-cursors}/share/icons/Simp1e-Breeze-Dark" "$out/share/icons/Simp1e-One-Dark"
  chmod -R u+w "$out/share/icons/Simp1e-One-Dark"
  python3 ${../scripts/theme/recolor_xcursor.py} "$out/share/icons/Simp1e-One-Dark/cursors"
  if [ -f "$out/share/icons/Simp1e-One-Dark/index.theme" ]; then
    sed -i 's/Simp1e-Breeze-Dark/Simp1e-One-Dark/g' "$out/share/icons/Simp1e-One-Dark/index.theme"
  fi
''
