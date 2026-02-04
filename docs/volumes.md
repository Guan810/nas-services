# ZFS Volume Configuration

## ⚠️ 硬约束

配置ZFS卷时必须遵守：

1. **数据集约束**: 所有数据集必须使用标准父数据集
2. **父数据集**: 必须先手动创建父数据集，子数据集由脚本自动创建

## Overview

Volume files define ZFS datasets for persistent storage. Each service should have its volume definitions in `<service>/volumes/*.toml`.

## 标准父数据集

所有数据集必须使用以下标准父数据集之一：

| 父数据集 | 用途 | 示例 |
|---------|------|------|
| `data_pool/containers/configs` | 配置文件 | `data_pool/containers/configs/app/config` |
| `data_pool/containers/databases` | 数据库数据 | `data_pool/containers/databases/postgres/data` |
| `data_pool/containers/default` | 通用服务数据 | `data_pool/containers/default/memos/data` |
| `data_pool/containers/logs` | 日志文件 | `data_pool/containers/logs/app/logs` |
| `naspool/containers/media` | 媒体文件 | `naspool/containers/media/fileserver/storage` |
| `scratch_pool/containers/cache` | 缓存和临时数据 | `scratch_pool/containers/cache/redis/data` |

**选择原则**: 除非数据明确属于特定类别，否则使用 `default`

## File Format

TOML format with sections for metadata, ZFS properties, and mount configuration.

## Basic Structure

```toml
[meta]
dataset = "data_pool/containers/default/<service>/<volume>"
description = "Description of volume purpose"
enabled = true

[zfs]
quota = "10G"
compression = "lz4"
atime = "off"
mountpoint = "/var/lib/containers/services/<service>/<volume>"
canmount = "on"
recordsize = "128K"
primarycache = "all"
logbias = "latency"

[mount]
host_path = "/var/lib/containers/services/<service>/<volume>"
uid = "1000"
gid = "1000"
mode = "755"
```

## 配置章节说明

### [meta]

元数据配置：

- **dataset**: ZFS数据集路径
  - ⚠️ 必须使用标准父数据集
  - 格式: `<pool>/containers/<category>/<service>/<volume>`
  - 示例: `data_pool/containers/default/memos/data`
  
- **description**: 人类可读的描述
  - 说明此卷的用途
  
- **enabled**: 是否创建/管理此数据集
  - `true`: 启用（默认）
  - `false`: 禁用，跳过此卷

### [zfs]

ZFS属性配置：

- **quota**: 存储配额
  - 格式: `"10G"`, `"1T"`, `"500M"`
  - 根据服务需求设置
  
- **compression**: 压缩算法
  - `lz4`: 快速压缩，推荐用于大多数场景
  - `zstd`: 更高压缩率，适合存储密集型
  - `gzip`: 传统压缩
  - `off`: 不压缩
  
- **atime**: 访问时间更新
  - `off`: 关闭（推荐，提升性能）
  - `on`: 开启
  
- **mountpoint**: ZFS挂载点
  - 格式: `/var/lib/containers/services/<service>/<volume>`
  - 必须与 `mount.host_path` 一致
  
- **canmount**: 挂载行为
  - `on`: 可以挂载（推荐）
  - `off`: 不可挂载
  - `noauto`: 不自动挂载
  
- **recordsize**: 记录大小
  - 数据库: `8K` - `16K`
  - 通用数据: `128K`
  - 大文件: `1M`
  
- **primarycache**: 主缓存策略
  - `all`: 缓存所有数据（默认）
  - `metadata`: 只缓存元数据（适合大文件）
  - `none`: 不缓存
  
- **logbias**: 日志偏好
  - `latency`: 低延迟（推荐用于数据库）
  - `throughput`: 高吞吐量

### [mount]

挂载和权限配置：

- **host_path**: 主机文件系统路径
  - 必须与 `zfs.mountpoint` 一致
  
- **uid**: 所有者用户ID
  - 容器内运行用户的UID
  
- **gid**: 所有者组ID
  - 容器内运行用户的GID
  
- **mode**: 权限模式
  - 格式: `"755"`, `"750"`, `"700"`

## 配置示例

### 通用服务数据

```toml
# memos/volumes/data.toml
[meta]
dataset = "data_pool/containers/default/memos/data"
description = "Memos应用数据"
enabled = true

[zfs]
quota = "10G"
compression = "lz4"
atime = "off"
mountpoint = "/var/lib/containers/services/memos/data"
canmount = "on"
recordsize = "128K"
primarycache = "all"
logbias = "latency"

[mount]
host_path = "/var/lib/containers/services/memos/data"
uid = "1000"
gid = "1000"
mode = "755"
```

### 数据库数据

```toml
# postgres/volumes/data.toml
[meta]
dataset = "data_pool/containers/databases/postgres/data"
description = "PostgreSQL数据库数据"
enabled = true

[zfs]
quota = "50G"
compression = "lz4"
atime = "off"
mountpoint = "/var/lib/containers/services/postgres/data"
canmount = "on"
recordsize = "16K"  # 适合数据库
primarycache = "all"
logbias = "latency"  # 低延迟

[mount]
host_path = "/var/lib/containers/services/postgres/data"
uid = "999"  # postgres用户
gid = "999"
mode = "700"  # 数据库需要严格权限
```

### 媒体文件存储

```toml
# fileserver/volumes/storage.toml
[meta]
dataset = "naspool/containers/media/fileserver/storage"
description = "文件服务器存储"
enabled = true

[zfs]
quota = "500G"
compression = "zstd"  # 更高压缩率
atime = "off"
mountpoint = "/var/lib/containers/services/fileserver/storage"
canmount = "on"
recordsize = "1M"  # 适合大文件
primarycache = "metadata"  # 只缓存元数据
logbias = "throughput"

[mount]
host_path = "/var/lib/containers/services/fileserver/storage"
uid = "1000"
gid = "1000"
mode = "755"
```

### 缓存数据

```toml
# redis/volumes/data.toml
[meta]
dataset = "scratch_pool/containers/cache/redis/data"
description = "Redis缓存数据"
enabled = true

[zfs]
quota = "5G"
compression = "lz4"
atime = "off"
mountpoint = "/var/lib/containers/services/redis/data"
canmount = "on"
recordsize = "8K"  # 适合小对象
primarycache = "all"
logbias = "latency"

[mount]
host_path = "/var/lib/containers/services/redis/data"
uid = "999"  # redis用户
gid = "999"
mode = "755"
```

### 配置文件

```toml
# app/volumes/config.toml
[meta]
dataset = "data_pool/containers/configs/app/config"
description = "应用配置文件"
enabled = true

[zfs]
quota = "1G"
compression = "lz4"
atime = "off"
mountpoint = "/var/lib/containers/services/app/config"
canmount = "on"
recordsize = "128K"
primarycache = "all"
logbias = "latency"

[mount]
host_path = "/var/lib/containers/services/app/config"
uid = "1000"
gid = "1000"
mode = "755"
```

### 日志文件

```toml
# app/volumes/logs.toml
[meta]
dataset = "data_pool/containers/logs/app/logs"
description = "应用日志"
enabled = true

[zfs]
quota = "20G"
compression = "gzip"  # 日志压缩率高
atime = "off"
mountpoint = "/var/lib/containers/services/app/logs"
canmount = "on"
recordsize = "128K"
primarycache = "metadata"
logbias = "throughput"

[mount]
host_path = "/var/lib/containers/services/app/logs"
uid = "1000"
gid = "1000"
mode = "755"
```

## ZFS属性选择指南

### 根据工作负载选择recordsize

| 工作负载类型 | 推荐recordsize | 说明 |
|-------------|---------------|------|
| 数据库（PostgreSQL, MySQL） | `8K` - `16K` | 匹配数据库页面大小 |
| 键值存储（Redis） | `8K` | 小对象优化 |
| 通用应用数据 | `128K` | 默认值，平衡性能 |
| 大文件存储 | `1M` | 减少元数据开销 |
| 日志文件 | `128K` | 顺序写入优化 |

### 根据数据类型选择compression

| 数据类型 | 推荐compression | 说明 |
|---------|----------------|------|
| 通用数据 | `lz4` | 快速，CPU开销小 |
| 媒体文件 | `lz4` 或 `off` | 已压缩的文件不需要再压缩 |
| 日志文件 | `gzip` 或 `zstd` | 文本压缩率高 |
| 数据库 | `lz4` | 平衡压缩率和性能 |
| 缓存数据 | `lz4` | 快速访问 |

### 根据访问模式选择primarycache

| 访问模式 | 推荐primarycache | 说明 |
|---------|-----------------|------|
| 频繁随机读 | `all` | 缓存所有数据 |
| 大文件顺序读 | `metadata` | 只缓存元数据，节省内存 |
| 写入密集 | `metadata` | 减少缓存压力 |
| 数据库 | `all` | 最大化性能 |

## 配置验证清单

部署前检查：

### 硬约束检查（必须）
- [ ] 数据集使用标准父数据集
- [ ] 父数据集已存在
- [ ] 数据集路径格式正确

### 基础配置检查
- [ ] quota设置合理
- [ ] compression选择适当
- [ ] recordsize匹配工作负载
- [ ] mountpoint路径正确
- [ ] host_path与mountpoint一致
- [ ] uid/gid正确
- [ ] mode权限适当

## 故障排查

### 数据集创建失败

```bash
# 检查父数据集是否存在
zfs list | grep <parent-dataset>

# 手动创建父数据集
sudo zfs create data_pool/containers/default

# 检查ZFS池状态
zpool status
```

### 挂载失败

```bash
# 检查数据集是否存在
zfs list | grep <service>

# 检查挂载状态
zfs get mounted <dataset>

# 手动挂载
sudo zfs mount <dataset>

# 检查挂载点
mount | grep <service>
```

### 权限问题

```bash
# 检查目录权限
ls -la /var/lib/containers/services/<service>/

# 手动设置权限
sudo chown -R <uid>:<gid> /var/lib/containers/services/<service>/<volume>
sudo chmod <mode> /var/lib/containers/services/<service>/<volume>
```

### 配额问题

```bash
# 检查配额使用情况
zfs get quota,used,available <dataset>

# 调整配额
sudo zfs set quota=20G <dataset>
```

## Deployment

Volumes are automatically deployed via GitOps when pushed to the main branch. For manual deployment:

```bash
./scripts/gitops/deploy_service.sh <service>
```

See [GitOps documentation](gitops.md) for details.

## 参考资源

- [ZFS属性参考](https://openzfs.github.io/openzfs-docs/man/7/zfsprops.7.html)
- [ZFS最佳实践](https://openzfs.github.io/openzfs-docs/Performance%20and%20Tuning/Workload%20Tuning.html)
- [ZFS管理指南](https://openzfs.github.io/openzfs-docs/Getting%20Started/index.html)
