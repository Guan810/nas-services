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
- Routes in `routes/` subfolder (Traefik YAML configs)
- Volumes in `volumes/` subfolder (ZFS dataset TOML configs)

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

## Deployment Scripts

### `scripts/ensure_routes.sh`
Syncs Traefik route configurations from service `routes/` folder to Traefik's dynamic config directory (`/var/lib/containers/services/traefik/config/dynamic`). Shows diffs and prompts for confirmation before overwriting. Use `-y` flag to skip confirmation.

### `scripts/ensure_volumes.sh` / `scripts/ensure_volumes.py`
Creates and configures ZFS datasets based on TOML definitions in service `volumes/` folder. Compares desired state with current ZFS properties, displays changes, and applies them after confirmation. Handles dataset creation, property updates, mounting, and permissions. Use `-y` flag to skip confirmation.

### `scripts/deploy_service.sh`
Deploys Podman Quadlet unit files (`.container` and `.pod`) from service folder to systemd directory (`/etc/containers/systemd`). Shows diffs, copies files, and runs `systemctl daemon-reload`. Use `-y` flag to skip confirmation.
