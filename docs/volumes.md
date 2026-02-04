# ZFS Volume Configuration

## Overview

Volume files define ZFS datasets for persistent storage. Each service should have its volume definitions in `<service>/volumes/*.toml`.

## File Format

TOML format with sections for metadata, ZFS properties, mount configuration, and snapshot policy.

## Basic Structure

```toml
[meta]
dataset = "data_pool/containers/default/<service-name>"
description = "Description of volume purpose"
enabled = true

[zfs]
quota = "10G"
compression = "zstd"
atime = "off"
mountpoint = "/var/lib/containers/services/<service>/<volume>"
canmount = "noauto"

[mount]
host_path = "/var/lib/containers/services/<service>/<volume>"
container_path = "/data"
uid = 1000
gid = 1000
mode = "0755"

[snapshot]
policy = "daily"
keep = 7
```

## Dataset Organization

Datasets should be organized under standard parent datasets. Parent datasets must be created manually before running `ensure_volumes.sh`.

### Standard Parent Datasets

1. `data_pool/containers/configs` - Configuration files
2. `data_pool/containers/databases` - Database data
3. `data_pool/containers/default` - General service data
4. `data_pool/containers/logs` - Log files
5. `naspool/containers/media` - Media files
6. `scratch_pool/containers/cache` - Cache and temporary data

Use `default` unless data fits a specific category. Only create new parent datasets when multiple services share similar data types.

## Sections

### [meta]
- **dataset**: ZFS dataset path under a standard parent dataset
- **description**: Human-readable description
- **enabled**: Whether to create/manage this dataset

### [zfs]
- **quota**: Size limit (e.g., "10G", "1T")
- **compression**: Compression algorithm ("zstd", "lz4", "off")
- **atime**: Access time updates ("on", "off")
- **mountpoint**: Where ZFS mounts the dataset
- **canmount**: Mount behavior (shall be "noauto")
- **other zfs properties**: Additional ZFS properties

### [mount]
- **host_path**: Host filesystem path (always same as ZFS mountpoint)
- **container_path**: Path inside container
- **uid/gid**: Owner user/group ID
- **mode**: Permissions (e.g., "0755")

### [snapshot]
- **policy**: Snapshot frequency ("daily", "hourly")
- **keep**: Number of snapshots to retain

## Deployment

Run `scripts/ensure_volumes.sh <service>` to create and configure ZFS datasets.
