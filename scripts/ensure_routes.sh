#!/bin/bash
set -euo pipefail

TARGET_DIR="/var/lib/containers/services/traefik/config/dynamic"
AUTO_YES=false

while getopts "y" opt; do
    case $opt in
        y) AUTO_YES=true ;;
        *) echo "Usage: $0 [-y] <source_dir>"; exit 1 ;;
    esac
done
shift $((OPTIND - 1))

if [[ $# -ne 1 ]]; then
    echo "Usage: $0 [-y] <source_dir>"
    exit 1
fi

SOURCE_DIR="$1"
ROUTES_DIR="$SOURCE_DIR/routes"

if [[ ! -d "$ROUTES_DIR" ]]; then
    echo "No routes directory found at $ROUTES_DIR"
    exit 0
fi

# Ensure target directory exists and is owned by root
mkdir -p "$TARGET_DIR"
# Assuming script runs with sudo, fixing directory perms
chown root:root "$TARGET_DIR"
chmod 755 "$TARGET_DIR"

for yaml in "$ROUTES_DIR"/*.yaml "$ROUTES_DIR"/*.yml; do
    [[ -e "$yaml" ]] || continue
    filename=$(basename "$yaml")
    target="$TARGET_DIR/$filename"

    if [[ -f "$target" ]]; then
        if diff -q "$yaml" "$target" >/dev/null 2>&1; then
            echo "Unchanged: $filename"
            # Ensure permissions even if content is unchanged
            chown root:root "$target"
            chmod 644 "$target"
            continue
        fi
        echo "=== Changes for $filename ==="
        diff -u "$target" "$yaml" || true
        if [[ "$AUTO_YES" != true ]]; then
            read -rp "Overwrite $filename? [y/N] " answer
            [[ "$answer" =~ ^[Yy]$ ]] || { echo "Skipped: $filename"; continue; }
        fi
    fi
    cp "$yaml" "$target"
    chown root:root "$target"
    chmod 644 "$target"
    echo "Copied: $filename"
done
