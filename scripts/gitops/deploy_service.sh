#!/bin/bash
# GitOps部署脚本包装器
set -euo pipefail

SCRIPT_DIR="$(dirname "$(readlink -f "$0")")"
PY_SCRIPT="$SCRIPT_DIR/deploy_service.py"

if [[ ! -f "$PY_SCRIPT" ]]; then
    echo "错误: 找不到 $PY_SCRIPT"
    exit 1
fi

# 检查是否需要sudo
# 如果已经是root或在容器中运行，不使用sudo
if [[ $EUID -eq 0 ]] || [[ -f /.dockerenv ]] || [[ -n "${GITHUB_ACTIONS:-}" ]]; then
    # 直接执行（已经是root或在容器中）
    exec python3 "$PY_SCRIPT" "$@"
else
    # 需要sudo权限
    exec sudo python3 "$PY_SCRIPT" "$@"
fi
