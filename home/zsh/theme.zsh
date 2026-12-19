# Theme selection is per user, persisted atomically.
typeset -ga _theme_names=(original violet cyan amber green)
typeset -gA _theme_colors=(
  original '#61AFEF #98C379 #E5C07B #E5C07B #56B6C2'
  violet '#C678DD #61AFEF #56B6C2 #E5C07B #98C379'
  cyan '#56B6C2 #C678DD #E5C07B #98C379 #61AFEF'
  amber '#E5C07B #56B6C2 #C678DD #61AFEF #98C379'
  green '#98C379 #E5C07B #61AFEF #56B6C2 #C678DD'
)
typeset -g _theme_dir="${XDG_CONFIG_HOME:-$HOME/.config}/zsh/themes"
typeset -g _theme_state="${XDG_STATE_HOME:-$HOME/.local/state}/zsh-theme"
_theme_apply() {
  local name="$1"
  local -a colors
  colors=(${=_theme_colors[$name]})
  (( ${#colors} == 5 )) || return 2
  typeset -gA ZSH_HIGHLIGHT_STYLES
  local key
  for key in command builtin function hashed-command; do ZSH_HIGHLIGHT_STYLES[$key]="fg=$colors[2]"; done
  for key in single-hyphen-option double-hyphen-option reserved-word; do ZSH_HIGHLIGHT_STYLES[$key]="fg=$colors[3]"; done
  for key in single-quoted-argument double-quoted-argument dollar-quoted-argument; do ZSH_HIGHLIGHT_STYLES[$key]="fg=$colors[4]"; done
  for key in alias suffix-alias global-alias commandseparator redirection; do ZSH_HIGHLIGHT_STYLES[$key]="fg=$colors[5]"; done
  ZSH_HIGHLIGHT_STYLES[path]="fg=$colors[1],underline"
  ZSH_HIGHLIGHT_STYLES[globbing]="fg=$colors[3],bold"
  ZSH_HIGHLIGHT_STYLES[unknown-token]='fg=#E06C75,bold'
  ZSH_HIGHLIGHT_STYLES[comment]='fg=#5C6370'
  ZSH_AUTOSUGGEST_HIGHLIGHT_STYLE='fg=#5C6370'
  typeset -g _theme_current="$name"
}
_theme_select() {
  local name="$1" tmp
  [[ -n ${_theme_colors[$name]-} ]] || return 2
  mkdir -p -- "$_theme_state" || return
  tmp=$(mktemp "$_theme_state/.theme.XXXXXX") || return
  cp -- "$_theme_dir/$name.omp.json" "$tmp" && mv -f -- "$tmp" "$_theme_state/active.omp.json" || { rm -f -- "$tmp"; return 1; }
  tmp=$(mktemp "$_theme_state/.name.XXXXXX") || return
  print -r -- "$name" > "$tmp" && mv -f -- "$tmp" "$_theme_state/name" || { rm -f -- "$tmp"; return 1; }
  _theme_apply "$name"
}
theme() {
  local name="${1:-}" i
  case "$name" in
    '') print -r -- "Current: $_theme_current; available: $_theme_names"; return ;;
    reset) name=original ;;
    next|prev)
      i=${_theme_names[(Ie)$_theme_current]}
      if [[ $name == next ]]; then i=$((i % 5 + 1)); else i=$(((i + 3) % 5 + 1)); fi
      name=$_theme_names[$i] ;;
    random) name=$_theme_names[$((RANDOM % 5 + 1))] ;;
  esac
  [[ -n ${_theme_colors[$name]-} ]] || { print -u2 'Usage: theme [original|violet|cyan|amber|green|next|prev|random|reset]'; return 2; }
  _theme_select "$name"
}
_theme_initial=original
[[ -r "$_theme_state/name" ]] && _theme_initial=$(<"$_theme_state/name")
[[ -n ${_theme_colors[$_theme_initial]-} ]] || _theme_initial=original
_theme_select "$_theme_initial" || return
unset _theme_initial
source "$HOME/.poshthemes/omp-wrap.zsh"
eval "$(oh-my-posh init zsh --config "$_theme_state/active.omp.json")"
