# Oh My Posh wrapped path renderer.
# This file is sourced before oh-my-posh is initialized.
autoload -Uz add-zsh-hook

function _omp_wrapped_refresh() {
  local formatted
  formatted="$(python3 "$HOME/.poshthemes/omp-path-wrap.py" "$PWD" "$HOME" "${COLUMNS:-80}" 2>/dev/null)"
  if [[ $? -ne 0 || -z "$formatted" ]]; then
    # The theme has its own fallback too, should rendering fail.
    unset POSH_WRAPPED_PATH
    return 0
  fi
  export POSH_WRAPPED_PATH="$formatted"
}

# Oh My Posh versions differ in when they call set_poshcontext.
# Keep it for compatibility, but do not rely on it for initial rendering.
function set_poshcontext() {
  _omp_wrapped_refresh
}

# Refresh on cd and before each prompt (including terminal resize + Enter).
add-zsh-hook -d precmd _omp_wrapped_refresh 2>/dev/null || true
add-zsh-hook -d chpwd _omp_wrapped_refresh 2>/dev/null || true
add-zsh-hook precmd _omp_wrapped_refresh
add-zsh-hook chpwd _omp_wrapped_refresh
_omp_wrapped_refresh
