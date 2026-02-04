#!/bin/bash
# GitOps部署脚本包装器
set -euo pipefail

SCRIPT_DIR="$(dirname "$(readlink -f "$0")")"
PY_SCRIPT="$SCRIPT_DIR/deploy_service.py"

if [[ ! -f "$PY_SCRIPT" ]]; then
    echo "错误: 找不到 $PY_SCRIPT"
    exit 1
fi

# 以root权限执行Python脚本
exec sudo python3 "$PY_SCRIPT" "$@"
