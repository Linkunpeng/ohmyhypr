#!/usr/bin/env bash
# Freeze before selecting. Only the selected PNG goes to Satty.
set -euo pipefail

pictures_dir=$(/usr/bin/xdg-user-dir PICTURES)
if [[ -z "$pictures_dir" || "$pictures_dir" == "$HOME" ]]; then
    pictures_dir="$HOME/Pictures"
fi
output_dir="$pictures_dir/Screenshots"
mkdir -p "$output_dir"

exec /usr/bin/python3 "$(dirname "$0")/freeze.py" \
    --output-filename "$output_dir/screenshot-%Y%m%d-%H%M%S-%f.png" \
    --initial-tool arrow \
    --copy-command '/usr/bin/wl-copy --type image/png' \
    --actions-on-enter save-to-clipboard \
    --actions-on-escape exit \
    --floating-hack --resize smart --early-exit all
