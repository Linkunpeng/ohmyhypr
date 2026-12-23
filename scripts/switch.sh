#!/usr/bin/env bash
# Make ohmyhypr the live Hyprland config, or roll back. Neither operation reloads it.
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HYPR="${XDG_CONFIG_HOME:-$HOME/.config}/hypr"
TARGET="$HYPR/hyprland.lua"
MARK="-- ohmyhypr:switch"
RESTORE="-- ohmyhypr:restore "
STAMP='[0-9]{8}-[0-9]{6}'

fail() { echo "$*" >&2; exit 1; }
is_enabled() { [[ -f "$TARGET" && ! -L "$TARGET" && "$(head -1 "$TARGET")" == "$MARK" ]]; }

case "${1:-status}" in
  status)
    if is_enabled; then echo "enabled ($TARGET → $REPO)"; else echo "disabled"; fi
    exit 0
    ;;
  enable) mkdir -p -- "$HYPR" ;;
  disable) [[ -d "$HYPR" ]] || { echo "not enabled"; exit 0; } ;;
  *) echo "usage: $0 enable|disable|status"; exit 2 ;;
esac

# Serialize switches. Only replace directory entries, never write through the
# target or a restored link. Keep temporary files on the same filesystem.
exec 9<"$HYPR"
flock -x 9
stage="$(mktemp -d "$HYPR/.ohmyhypr.XXXXXXXX")"
trap 'rm -f -- "$stage/config"; rmdir -- "$stage"' EXIT

if [[ "$1" == enable ]]; then
  if is_enabled; then echo "already enabled"; exit 0; fi
  [[ ! -e "$TARGET" || -f "$TARGET" || -L "$TARGET" ]] || fail "unexpected file type: $TARGET"
  local_config="$REPO/hypr/lua/omh/local.lua"
  if [[ ! -e "$local_config" && ! -L "$local_config" ]]; then
    cp -- "$REPO/hypr/lua/omh/local.example.lua" "$local_config"
    echo "created hypr/lua/omh/local.lua from the example — check monitors before reloading"
  fi
  if ! out="$(Hyprland --verify-config -c "$REPO/hypr/hyprland.lua" 2>&1 | tail -1)" || [[ "$out" != "config ok" ]]; then
    fail "ohmyhypr config invalid: $out"
  fi

  # Record the exact backup, including the case where the original was absent.
  # cp -a preserves mtimes, so sorting backups by mtime is unreliable.
  token=none
  if [[ -f "$TARGET" || -L "$TARGET" ]]; then
    token="$(date +%Y%m%d-%H%M%S)-${stage##*.}"
    backup="$TARGET.pre-ohmyhypr-$token"
    [[ ! -e "$backup" && ! -L "$backup" ]] || fail "backup already exists: $backup"
    cp -a -- "$TARGET" "$backup"
    echo "backup: $backup"
  fi
  path=${REPO//\\/\\\\}
  path=${path//\"/\\\"}
  printf '%s\n%s%s\ndofile("%s/hypr/hyprland.lua")\n' "$MARK" "$RESTORE" "$token" "$path" > "$stage/config"
  mv -fT -- "$stage/config" "$TARGET"
  echo "enabled. Apply with: hyprctl reload   (roll back: $0 disable)"
  exit 0
fi

is_enabled || { echo "not enabled"; exit 0; }
mapfile -t -n 4 lines < "$TARGET"
if [[ ${#lines[@]} == 3 && ${lines[1]} == "$RESTORE"* && ${lines[2]} == 'dofile("'*'/hypr/hyprland.lua")' ]]; then
  token=${lines[1]#"$RESTORE"}
  if [[ "$token" == none ]]; then
    rm -- "$TARGET"
    echo "restored original absence of $TARGET. Apply with: hyprctl reload"
    exit 0
  fi
  [[ "$token" =~ ^$STAMP-[[:alnum:]]{8}$ ]] || fail "invalid backup reference"
  backup="$TARGET.pre-ohmyhypr-$token"
elif [[ ${#lines[@]} == 2 && ${lines[1]} == 'dofile("'*'/hypr/hyprland.lua")' ]]; then
  # Wrappers written by earlier versions only have the marker and dofile line.
  backup=""
  for candidate in "$TARGET".pre-ohmyhypr-*; do
    if [[ ${candidate##*.pre-ohmyhypr-} =~ ^$STAMP$ && "$candidate" > "$backup" ]]; then
      backup="$candidate"
    fi
  done
else
  fail "wrapper modified, refusing to overwrite $TARGET"
fi
[[ -f "$backup" || -L "$backup" ]] || fail "no matching backup found next to $TARGET"
cp -a -- "$backup" "$stage/config"
mv -fT -- "$stage/config" "$TARGET"
echo "restored $backup. Apply with: hyprctl reload"
