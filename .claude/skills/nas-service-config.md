---
name: nas-service-config
description: NAS服务配置核心指南 - 硬约束、配置流程和参考文档
version: 2.0.0
---

# NAS服务配置指南

本指南提供NAS服务配置的核心指导。详细配置说明请参考专门的文档。

## ⚠️ 硬约束（必须遵守）

配置任何服务时，必须遵守以下硬约束：

### 1. 域名约束
- **所有路由的Host后缀必须为 `guan810.uno`**
- ✅ 正确: `Host(\`memos.guan810.uno\`)`
- ❌ 错误: `Host(\`memos.example.com\`)`

### 2. TLS约束
- **所有路由必须启用TLS（HTTPS）**
- 必须配置 `tls: true`
- 必须使用 `websecure` entryPoint

### 3. ZFS数据集约束
- **所有数据集必须使用标准父数据集**
- 标准父数据集：
  - `data_pool/containers/configs` - 配置文件
  - `data_pool/containers/databases` - 数据库数据
  - `data_pool/containers/default` - 通用服务数据（默认选择）
  - `data_pool/containers/logs` - 日志文件
  - `naspool/containers/media` - 媒体文件
  - `scratch_pool/containers/cache` - 缓存和临时数据
- ✅ 正确: `data_pool/containers/default/memos/data`
- ❌ 错误: `tank/services/memos/data`

### 4. 端口暴露约束
- **禁止直接暴露HTTP/HTTPS端口**
- **所有HTTP/HTTPS流量必须通过Traefik暴露**
- ❌ 错误: `PublishPort=8080:8080`
- ✅ 正确: 不配置PublishPort，通过Traefik路由访问
- ✅ 例外: 非HTTP协议可以暴露（如SSH: `PublishPort=2222:22`）

## 服务配置三要素

每个服务包含三个部分的配置：

### 1. Quadlet服务定义（必需）

**文件位置**: `<service>/<service>.container` 或 `<service>/<service>.pod`

**最小示例**:
```ini
[Unit]
Description=My Service
After=network-online.target
# 如果使用ZFS卷，必须添加以下依赖
Wants=nas-volumes@<service>.service
After=nas-volumes@<service>.service

[Container]
Image=myimage:latest
Network=nas.network
Volume=/var/lib/containers/services/myservice/data:/data:Z

[Service]
Restart=always

[Install]
WantedBy=default.target
```

**关键要求**:
- `Network=nas.network` - 必须使用nas网络
- `Volume=<path>:Z` - Z标志用于SELinux
- **如果配置了ZFS卷** - 必须添加 `Wants=nas-volumes@<service>.service` 和 `After=nas-volumes@<service>.service`
- 不要暴露HTTP/HTTPS端口

### 2. ZFS卷配置（可选但推荐）

**文件位置**: `<service>/volumes/<name>.toml`

**最小示例**:
```toml
[meta]
dataset = "data_pool/containers/default/<service>/<volume>"
enabled = true

[zfs]
quota = "10G"
compression = "lz4"
atime = "off"
mountpoint = "/var/lib/containers/services/<service>/<volume>"

[mount]
host_path = "/var/lib/containers/services/<service>/<volume>"
uid = "1000"
gid = "1000"
mode = "755"
```

**详细配置**: 参见 [volumes.md](../docs/volumes.md)

### 3. Traefik路由配置（可选）

**文件位置**: `<service>/routes/<name>.yaml`

**最小示例**:
```yaml
http:
  routers:
    <service>:
      rule: "Host(`<service>.guan810.uno`)"
      service: <service>
      entryPoints:
        - websecure
      tls:
        certResolver: letsencrypt

  services:
    <service>:
      loadBalancer:
        servers:
          - url: "http://<service>:<port>"
```

**详细配置**: 参见 [routes.md](../docs/routes.md)

## 配置流程

### GitOps流程（推荐）

**步骤1-4: 创建配置文件**

```bash
cd /opt/nas/infra
mkdir -p <service>/{routes,volumes}

# 创建Quadlet容器定义
cat > <service>/<service>.container << 'EOF'
[Unit]
Description=My Service
After=network-online.target
Wants=nas-volumes@<service>.service
After=nas-volumes@<service>.service

[Container]
Image=myimage:latest
Network=nas.network
Volume=/var/lib/containers/services/<service>/data:/data:Z

[Service]
Restart=always

[Install]
WantedBy=default.target
EOF

# 创建ZFS卷配置（参考 volumes.md）
# 创建路由配置（参考 routes.md）
```

**步骤5: 提交到Git**

```bash
git add <service>/
git commit -m "添加<service>服务"
git push origin main
```

**步骤6: 监控部署**

GitOps会自动部署，查看部署状态：
- 在Gitea界面查看Actions运行日志
- 或通过命令查看: `systemctl status <service>`

**步骤7: 验证部署**

```bash
# 检查服务状态
systemctl status <service>

# 检查ZFS卷
zfs list | grep <service>

# 检查路由（如果配置了）
curl -I https://<service>.guan810.uno
```

### 手动部署流程（调试用）

仅用于测试和调试，生产环境使用GitOps。

**步骤1-4: 创建配置文件**（同上）

**步骤5: 测试部署**

```bash
# 模拟部署
./scripts/gitops/deploy_service.sh --dry-run <service>

# 实际部署
./scripts/gitops/deploy_service.sh <service>
```

**步骤6: 启动服务**

```bash
sudo systemctl start <service>
sudo systemctl status <service>
```

**步骤7: 提交到Git**（可选）

```bash
git add <service>/
git commit -m "添加<service>服务"
git push origin main
```

## 配置验证清单

部署前必须检查：

### 硬约束检查（必须）
- [ ] 路由域名使用 `*.guan810.uno` 格式
- [ ] 所有路由启用TLS（`tls.certResolver: true`）
- [ ] ZFS数据集使用标准父数据集
- [ ] 没有直接暴露HTTP/HTTPS端口

### 基础配置检查
- [ ] Quadlet文件语法正确
- [ ] 网络设置为 `nas.network`
- [ ] 卷路径使用 `:Z` 标志
- [ ] **如果使用ZFS卷** - Quadlet中添加了 `Wants=nas-volumes@<service>.service`
- [ ] ZFS父数据集已存在
- [ ] UID/GID正确设置

## 常见场景快速参考

### 数据库服务
- 数据集: `data_pool/containers/databases/<service>/data`
- recordsize: `16K`
- 权限: `mode = "700"`

### 文件存储服务
- 数据集: `naspool/containers/media/<service>/storage`
- recordsize: `1M`
- compression: `zstd`

### 缓存服务
- 数据集: `scratch_pool/containers/cache/<service>/data`
- recordsize: `8K`
- 不需要暴露端口，通过nas.network内部访问

### 多容器服务（Pod）
- 创建 `<service>.pod` 文件
- 每个容器创建独立的 `.container` 文件
- 所有容器引用同一个Pod

## 详细配置文档

- **[routes.md](../docs/routes.md)** - Traefik路由配置完整指南
  - 硬约束说明
  - 配置示例（WebSocket、多域名、认证、中间件等）
  - 故障排查

- **[volumes.md](../docs/volumes.md)** - ZFS卷配置完整指南
  - 硬约束说明
  - 标准父数据集说明
  - ZFS属性选择指南
  - 配置示例（数据库、媒体、缓存等）
  - 故障排查

- **[gitops.md](../docs/gitops.md)** - GitOps部署指南
  - 自动部署流程
  - 手动部署方法
  - 错误处理

- **[README.md](../README.md)** - 项目主文档
  - 系统架构
  - 快速开始

## 故障排查

### 服务无法启动
```bash
systemctl status <service>
journalctl -u <service> -n 100
```

### ZFS卷问题
```bash
zfs list | grep <service>
ls -la /var/lib/containers/services/<service>/
```

### 路由不生效
```bash
ls /var/lib/containers/services/traefik/config/dynamic/
podman logs traefik | grep <service>
```

## 最佳实践

1. **遵守硬约束** - 所有配置必须符合硬约束
2. **使用default数据集** - 除非明确属于其他类别
3. **配置健康检查** - 在Quadlet中添加HealthCmd
4. **使用lz4压缩** - 平衡性能和空间
5. **关闭atime** - 提升性能
6. **先测试后提交** - 使用 `--dry-run` 模式

## 参考资源

- [Podman Quadlet文档](https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html)
- [ZFS文档](https://openzfs.github.io/openzfs-docs/)
- [Traefik文档](https://doc.traefik.io/traefik/)
