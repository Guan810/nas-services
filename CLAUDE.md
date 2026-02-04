# Base Service Deploy Guide on NAS

## System Requirements

- NAS boots on ZFS
- Running Fedora 43

## Technical Requirements

- All services deploy via Podman Quadlet
- Use root namespace, not user namespace
- Services must be idempotent and declarative

## Service Structure

- Each service in its own folder
- Standard files: `<service>.container`, `<service>.pod` (if multi-container)
- Routes in `routes/` subfolder (Traefik YAML configs) - see [routes.md](docs/routes.md)
- Volumes in `volumes/` subfolder (ZFS dataset TOML configs) - see [volumes.md](docs/volumes.md)

## Network Architecture

- All services use `@base/nas.network` (10.100.0.0/16)
- External access only through Traefik gateway
- Traefik uses dynamic configuration (YAML in `routes/`)
- Internal service communication via network name resolution

## Storage Architecture

- ZFS datasets defined in TOML files under `volumes/`
- Volume mounts reference ZFS mount points
- Persistent data must use ZFS-backed volumes

## Core Services

- **Traefik** (`@traefik`): Reverse proxy and gateway
- **Gitea** (`@gitea`): Git infrastructure
- Other services in separate repositories

## Principles

- Minimize external port exposure
- Services discover each other via DNS on nas.network
- Configuration as code - all settings in version control
- No manual container management - Quadlet handles lifecycle

## Deployment

### GitOps (推荐)

推送代码到main分支自动触发部署。详见 [README.md](README.md) 和 [docs/gitops.md](docs/gitops.md)。

### 手动部署

```bash
# 部署服务
./scripts/gitops/deploy_service.sh <service>

# 模拟运行
./scripts/gitops/deploy_service.sh --dry-run <service>

# 详细输出
./scripts/gitops/deploy_service.sh -v <service>
```

### 旧脚本（已弃用）

以下脚本已被GitOps脚本替代，保留仅用于兼容性：
- `scripts/ensure_routes.sh` - 路由配置同步
- `scripts/ensure_volumes.sh` / `scripts/ensure_volumes.py` - ZFS卷管理
