---
name: nas-service-config
description: NAS服务配置完整指南 - 介绍如何配置Quadlet容器、ZFS卷和Traefik路由
version: 1.0.0
---

# NAS服务配置指南

本指南介绍如何为NAS基础设施配置新服务或更新现有服务。

## ⚠️ 硬约束（必须遵守）

在配置服务时，必须遵守以下硬约束：

### 1. 域名约束
- **所有路由的Host后缀必须为 `guan810.uno`**
- ✅ 正确: `Host(\`memos.guan810.uno\`)`
- ✅ 正确: `Host(\`app.guan810.uno\`)`
- ❌ 错误: `Host(\`memos.example.com\`)`
- ❌ 错误: `Host(\`app.local\`)`

### 2. TLS约束
- **所有路由必须启用TLS（HTTPS）**
- 必须配置 `tls.certResolver: letsencrypt`
- ✅ 正确示例:
  ```yaml
  http:
    routers:
      myservice:
        rule: "Host(`myservice.guan810.uno`)"
        entryPoints:
          - websecure
        tls:
          certResolver: letsencrypt
  ```

### 3. ZFS数据集约束
- **所有数据集必须使用标准父数据集**
- 标准父数据集列表:
  1. `data_pool/containers/configs` - 配置文件
  2. `data_pool/containers/databases` - 数据库数据
  3. `data_pool/containers/default` - 通用服务数据
  4. `data_pool/containers/logs` - 日志文件
  5. `naspool/containers/media` - 媒体文件
  6. `scratch_pool/containers/cache` - 缓存和临时数据

- ✅ 正确: `data_pool/containers/default/memos/data`
- ✅ 正确: `data_pool/containers/databases/postgres/data`
- ❌ 错误: `tank/services/memos/data` (不使用标准父数据集)
- ❌ 错误: `data_pool/memos/data` (缺少containers层级)

- **选择原则**: 除非数据明确属于特定类别，否则使用 `default`

### 4. 端口暴露约束
- **禁止直接暴露HTTP/HTTPS端口**
- **所有HTTP/HTTPS流量必须通过Traefik暴露**
- ❌ 错误: `PublishPort=8080:8080` (HTTP端口)
- ❌ 错误: `PublishPort=443:443` (HTTPS端口)
- ✅ 正确: 不配置PublishPort，通过Traefik路由访问
- ✅ 例外: 非HTTP协议可以暴露端口（如SSH: `PublishPort=2222:22`）

## 服务配置三要素

每个服务可以包含以下三个部分的配置：

### 1. Quadlet服务定义（必需）

**文件位置**: `<service>/<service>.container` 或 `<service>/<service>.pod`

**Quadlet容器示例**:
```ini
[Unit]
Description=Memos - 轻量级笔记服务
After=network-online.target
Wants=network-online.target

[Container]
Image=ghcr.io/usememos/memos:latest
Network=nas.network

# 环境变量
Environment=MEMOS_MODE=prod
Environment=MEMOS_PORT=5230

# 卷挂载
Volume=/var/lib/containers/services/memos/data:/var/opt/memos:Z

# 健康检查
HealthCmd=curl -f http://localhost:5230/ || exit 1
HealthInterval=30s
HealthTimeout=10s
HealthRetries=3

[Service]
Restart=always
TimeoutStartSec=900

[Install]
WantedBy=default.target
```

**Quadlet Pod示例** (多容器服务):
```ini
# gitea/gitea.pod
[Unit]
Description=Gitea Pod
After=network-online.target

[Pod]
Network=nas.network
PublishPort=2222:2222

[Install]
WantedBy=default.target
```

```ini
# gitea/gitea.container
[Unit]
Description=Gitea Service
After=gitea-pod.service

[Container]
Image=gitea/gitea:latest
Pod=gitea.pod
Volume=/var/lib/containers/services/gitea/data:/data:Z

[Service]
Restart=always

[Install]
WantedBy=default.target
```

**关键配置项**:
- `Network=nas.network` - 必须使用nas网络
- `Volume=<host_path>:<container_path>:Z` - Z标志用于SELinux
- `Restart=always` - 自动重启策略
- `HealthCmd` - 健康检查命令（推荐）

### 2. ZFS卷配置（可选但推荐）

**文件位置**: `<service>/volumes/<name>.toml`

**完整示例**:
```toml
# memos/volumes/data.toml
[meta]
dataset = "data_pool/containers/default/memos/data"
enabled = true
description = "Memos数据存储"

[zfs]
# 配额限制
quota = "10G"

# 压缩算法 (lz4, gzip, zstd, off)
compression = "lz4"

# 访问时间更新 (on, off)
atime = "off"

# 挂载点
mountpoint = "/var/lib/containers/services/memos/data"

# 是否可挂载 (on, off, noauto)
canmount = "on"

# 记录大小 (适合数据库: 8K-16K, 大文件: 128K-1M)
recordsize = "128K"

# 主缓存 (all, none, metadata)
primarycache = "all"

# 日志偏好 (latency, throughput)
logbias = "latency"

[mount]
# 主机路径（与zfs.mountpoint一致）
host_path = "/var/lib/containers/services/memos/data"

# 所有者UID
uid = "1000"

# 所有者GID
gid = "1000"

# 权限模式
mode = "755"
```

**ZFS属性说明**:

| 属性 | 说明 | 推荐值 |
|------|------|--------|
| `quota` | 存储配额 | 根据需求设置 |
| `compression` | 压缩算法 | `lz4` (性能好) |
| `atime` | 访问时间 | `off` (提升性能) |
| `recordsize` | 记录大小 | 数据库:`16K`, 大文件:`1M` |
| `primarycache` | 缓存策略 | `all` (默认) |
| `logbias` | 日志偏好 | `latency` (低延迟) |

**禁用卷配置**:
```toml
[meta]
dataset = "data_pool/containers/default/old-service/data"
enabled = false  # 设置为false跳过此卷
```

### 3. Traefik路由配置（可选）

**文件位置**: `<service>/routes/<name>.yaml`

**HTTP服务示例**:
```yaml
# memos/routes/memos.yaml
http:
  routers:
    memos:
      rule: "Host(`memos.guan810.uno`)"
      service: memos
      entryPoints:
        - websecure
      tls:
        certResolver: letsencrypt
      middlewares:
        - memos-headers

  services:
    memos:
      loadBalancer:
        servers:
          - url: "http://memos:5230"
        healthCheck:
          path: "/"
          interval: "30s"
          timeout: "5s"

  middlewares:
    memos-headers:
      headers:
        customResponseHeaders:
          X-Frame-Options: "SAMEORIGIN"
          X-Content-Type-Options: "nosniff"
```

**WebSocket支持示例**:
```yaml
http:
  routers:
    app-ws:
      rule: "Host(`app.guan810.uno`) && PathPrefix(`/ws`)"
      service: app-ws
      entryPoints:
        - websecure
      tls:
        certResolver: letsencrypt

  services:
    app-ws:
      loadBalancer:
        servers:
          - url: "http://app:8080"
```

**多域名示例**:
```yaml
http:
  routers:
    app-main:
      rule: "Host(`app.guan810.uno`) || Host(`app2.guan810.uno`)"
      service: app
      entryPoints:
        - websecure
      tls:
        certResolver: letsencrypt
        domains:
          - main: "app.guan810.uno"
            sans:
              - "app2.guan810.uno"
```

**路径前缀示例**:
```yaml
http:
  routers:
    api:
      rule: "Host(`api.guan810.uno`) && PathPrefix(`/api`)"
      service: api
      entryPoints:
        - websecure
      middlewares:
        - api-stripprefix
      tls:
        certResolver: letsencrypt

  middlewares:
    api-stripprefix:
      stripPrefix:
        prefixes:
          - "/api"
```

**认证中间件示例**:
```yaml
http:
  routers:
    admin:
      rule: "Host(`admin.guan810.uno`)"
      service: admin
      entryPoints:
        - websecure
      middlewares:
        - admin-auth
      tls:
        certResolver: letsencrypt

  middlewares:
    admin-auth:
      basicAuth:
        users:
          - "admin:$apr1$H6uskkkW$IgXLP6ewTrSuBkTrqE8wj/"
```

## 完整服务配置流程

### 步骤1: 创建服务目录结构

```bash
cd /opt/nas/infra
mkdir -p myservice/{routes,volumes}
```

### 步骤2: 创建Quadlet容器定义

```bash
cat > myservice/myservice.container << 'EOF'
[Unit]
Description=My Service
After=network-online.target

[Container]
Image=myimage:latest
Network=nas.network
Volume=/var/lib/containers/services/myservice/data:/data:Z
Environment=APP_ENV=production

[Service]
Restart=always

[Install]
WantedBy=default.target
EOF
```

### 步骤3: 创建ZFS卷配置（可选）

```bash
cat > myservice/volumes/data.toml << 'EOF'
[meta]
dataset = "data_pool/containers/default/myservice/data"
enabled = true

[zfs]
quota = "20G"
compression = "lz4"
atime = "off"
mountpoint = "/var/lib/containers/services/myservice/data"

[mount]
host_path = "/var/lib/containers/services/myservice/data"
uid = "1000"
gid = "1000"
mode = "755"
EOF
```

### 步骤4: 创建路由配置（可选）

```bash
cat > myservice/routes/myservice.yaml << 'EOF'
http:
  routers:
    myservice:
      rule: "Host(`myservice.guan810.uno`)"
      service: myservice
      entryPoints:
        - websecure
      tls:
        certResolver: letsencrypt

  services:
    myservice:
      loadBalancer:
        servers:
          - url: "http://myservice:8080"
EOF
```

### 步骤5: 测试配置

```bash
# 模拟部署
./scripts/gitops/deploy_service.sh --dry-run myservice

# 实际部署
./scripts/gitops/deploy_service.sh myservice
```

### 步骤6: 启动服务

```bash
# 启动服务
sudo systemctl start myservice

# 查看状态
sudo systemctl status myservice

# 查看日志
sudo journalctl -u myservice -f

# 查看容器日志
sudo podman logs myservice
```

### 步骤7: 提交到Git

```bash
git add myservice/
git commit -m "添加myservice服务"
git push origin main
```

## 常见配置场景

### 场景1: 数据库服务

```ini
# postgres/postgres.container
[Container]
Image=postgres:16-alpine
Network=nas.network
Volume=/var/lib/containers/services/postgres/data:/var/lib/postgresql/data:Z
Environment=POSTGRES_PASSWORD_FILE=/run/secrets/db_password
Secret=db_password,type=env
```

```toml
# postgres/volumes/data.toml
[zfs]
quota = "50G"
compression = "lz4"
recordsize = "16K"  # 适合数据库
atime = "off"
logbias = "latency"  # 低延迟

[meta]
dataset = "data_pool/containers/databases/postgres/data"
```

### 场景2: 文件存储服务

```toml
# fileserver/volumes/storage.toml
[meta]
dataset = "naspool/containers/media/fileserver/storage"

[zfs]
quota = "500G"
compression = "zstd"  # 更高压缩率
recordsize = "1M"     # 适合大文件
atime = "off"
primarycache = "metadata"  # 只缓存元数据
```

### 场景3: 缓存服务

```ini
# redis/redis.container
[Container]
Image=redis:7-alpine
Network=nas.network
Volume=/var/lib/containers/services/redis/data:/data:Z
# 注意：Redis不需要暴露端口，通过nas.network内部访问
```

```toml
# redis/volumes/data.toml
[meta]
dataset = "scratch_pool/containers/cache/redis/data"

[zfs]
quota = "5G"
compression = "lz4"
recordsize = "8K"   # 适合小对象
atime = "off"
logbias = "latency"
```

### 场景4: 多容器服务（Pod）

```ini
# app/app.pod
[Pod]
Network=nas.network
```

```ini
# app/app-web.container
[Container]
Image=app-web:latest
Pod=app.pod
Volume=/var/lib/containers/services/app/web:/data:Z
```

```ini
# app/app-worker.container
[Container]
Image=app-worker:latest
Pod=app.pod
Volume=/var/lib/containers/services/app/worker:/data:Z
```

## 配置验证清单

部署前检查：

### 硬约束检查（必须）
- [ ] 路由域名使用 `*.guan810.uno` 格式
- [ ] 所有路由启用TLS（`tls.certResolver: letsencrypt`）
- [ ] ZFS数据集使用标准父数据集
- [ ] 没有直接暴露HTTP/HTTPS端口（80/443/8080等）

### 基础配置检查
- [ ] Quadlet文件语法正确
- [ ] 网络设置为 `nas.network`
- [ ] 卷路径使用 `:Z` 标志
- [ ] ZFS数据集路径正确
- [ ] 父数据集已存在
- [ ] UID/GID正确设置
- [ ] 健康检查配置（推荐）
- [ ] 资源限制设置（推荐）

## 故障排查

### 服务无法启动

```bash
# 检查服务状态
systemctl status <service>

# 查看详细日志
journalctl -u <service> -n 100 --no-pager

# 检查容器状态
podman ps -a | grep <service>

# 手动运行容器测试
podman run --rm -it <image> /bin/sh
```

### ZFS卷问题

```bash
# 检查数据集
zfs list | grep <service>

# 检查挂载
zfs get mounted <dataset>

# 手动挂载
sudo zfs mount <dataset>

# 检查权限
ls -la /var/lib/containers/services/<service>/
```

### 路由不生效

```bash
# 检查路由文件
ls -la /var/lib/containers/services/traefik/config/dynamic/

# 查看Traefik日志
podman logs traefik | grep <service>

# 测试路由规则
curl -H "Host: <service>.example.com" http://localhost/
```

## 最佳实践

1. **遵守硬约束（必须）**
   - 所有域名必须使用 `*.guan810.uno`
   - 所有路由必须启用TLS
   - ZFS数据集必须使用标准父数据集
   - HTTP/HTTPS流量必须通过Traefik，不直接暴露端口

2. **命名规范**
   - 服务名使用小写字母和连字符
   - 文件名与服务名一致
   - ZFS数据集遵循 `<pool>/containers/<category>/<service>/<volume>` 格式

3. **安全性**
   - 使用 `:Z` 标志处理SELinux
   - 不在配置中硬编码密码
   - 使用Podman secrets管理敏感信息
   - 配置健康检查

4. **性能优化**
   - 根据工作负载选择合适的recordsize
   - 数据库服务关闭atime
   - 使用lz4压缩平衡性能和空间
   - 配置合适的资源限制

5. **可维护性**
   - 添加清晰的Description
   - 使用有意义的环境变量名
   - 在TOML中添加description字段
   - 保持配置简洁

6. **监控**
   - 配置健康检查
   - 设置合理的重启策略
   - 使用Gatus监控服务可用性

## 参考资源

- [Podman Quadlet文档](https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html)
- [ZFS属性参考](https://openzfs.github.io/openzfs-docs/man/7/zfsprops.7.html)
- [Traefik路由配置](https://doc.traefik.io/traefik/routing/routers/)
- [项目README](../README.md)
- [GitOps文档](../docs/gitops.md)
