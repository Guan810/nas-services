#!/bin/bash
set -euo pipefail

SYSTEMD_DIR="/etc/containers/systemd"
SKIP_CONFIRM=false

usage() {
    echo "Usage: $0 [-y] <service_folder>"
    echo "  -y    Skip confirmation prompts"
    exit 1
}

while getopts "yh" opt; do
    case $opt in
        y) SKIP_CONFIRM=true ;;
        h) usage ;;
        *) usage ;;
    esac
done
shift $((OPTIND - 1))

[[ $# -ne 1 ]] && usage
SERVICE_DIR="$1"

[[ ! -d "$SERVICE_DIR" ]] && { echo "Error: '$SERVICE_DIR' is not a directory"; exit 1; }

# Get sudo upfront
sudo -v || { echo "Error: Failed to obtain sudo"; exit 1; }

# Find all .pod and .container files
mapfile -t FILES < <(find "$SERVICE_DIR" -maxdepth 1 -type f \( -name "*.pod" -o -name "*.container" \) 2>/dev/null)

[[ ${#FILES[@]} -eq 0 ]] && { echo "No .pod or .container files found in '$SERVICE_DIR'"; exit 0; }

# Show differences and confirm
for file in "${FILES[@]}"; do
    filename=$(basename "$file")
    target="$SYSTEMD_DIR/$filename"

    if [[ -f "$target" ]]; then
        if ! diff -q "$file" "$target" >/dev/null 2>&1; then
            echo "=== Changes for $filename ==="
            diff -u "$target" "$file" || true
            echo
        fi
    else
        echo "=== New file: $filename ==="
    fi
done

if [[ "$SKIP_CONFIRM" != true ]]; then
    read -rp "Deploy these files? [y/N] " answer
    [[ "$answer" != [yY] ]] && { echo "Aborted"; exit 0; }
fi

# Copy files
for file in "${FILES[@]}"; do
    sudo cp "$file" "$SYSTEMD_DIR/"
    echo "Deployed: $(basename "$file")"
done

# Reload systemd
sudo systemctl daemon-reload
echo "systemctl daemon-reload completed"
