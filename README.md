# NAS Infrastructure

基于ZFS、Podman Quadlet和Traefik的声明式服务部署基础设施。

## 系统架构

- **操作系统**: Fedora 43
- **存储**: ZFS
- **容器运行时**: Podman + Quadlet
- **网关**: Traefik (10.100.0.0/16)
- **CI/CD**: Gitea + Gitea Actions

## 核心特性

- ✅ 声明式配置 - 所有配置存储在Git中
- ✅ 幂等部署 - 可重复执行，结果一致
- ✅ GitOps自动化 - 推送代码自动部署
- ✅ ZFS存储管理 - 自动创建和配置数据集
- ✅ 路由自动配置 - Traefik动态路由
- ✅ 健壮的错误处理 - 明确的错误信息和日志

## 项目结构

```
infra/
├── base/                      # 基础设施服务定义
│   └── nas.network           # Podman网络配置
├── scripts/
│   └── gitops/               # GitOps部署脚本
│       ├── deploy_service.py # 主部署脚本
│       ├── deploy_service.sh # Shell包装器
│       └── test_deploy.sh    # 测试脚本
├── .gitea/
│   └── workflows/
│       └── deploy.yml        # Gitea Actions工作流
├── <service>/                # 服务目录
│   ├── <service>.container   # Quadlet容器定义
│   ├── <service>.pod         # Quadlet Pod定义（可选）
│   ├── routes/               # Traefik路由配置
│   │   └── *.yaml
│   └── volumes/              # ZFS卷配置
│       └── *.toml
└── docs/                     # 文档
    ├── gitops.md            # GitOps详细文档
    ├── routes.md            # 路由配置说明
    └── volumes.md           # 卷配置说明
```

## 快速开始

### 1. 部署服务

**自动部署（推荐）**:
```bash
# 修改服务配置
vim memos/memos.container

# 提交并推送
git add memos/
git commit -m "更新memos配置"
git push origin main
```

**手动部署**:
```bash
# 部署单个服务
./scripts/gitops/deploy_service.sh memos

# 模拟运行
./scripts/gitops/deploy_service.sh --dry-run memos

# 详细输出
./scripts/gitops/deploy_service.sh -v memos
```

### 2. 验证部署

```bash
# 检查服务状态
systemctl status <service>

# 检查ZFS卷
zfs list | grep <service>

# 检查路由
ls /var/lib/containers/services/traefik/config/dynamic/
```

## GitOps工作流

1. **变更检测**: 自动检测变更的服务目录
2. **排除规则**: 自动排除gitea、traefik、base（避免自举）
3. **并行部署**: 多个服务同时部署
4. **三阶段部署**:
   - 阶段1: ZFS卷管理
   - 阶段2: Traefik路由配置
   - 阶段3: Quadlet服务部署

## 服务配置

### Quadlet容器定义

```ini
# <service>/<service>.container
[Unit]
Description=My Service
After=network-online.target

[Container]
Image=myimage:latest
Network=nas.network
Volume=/path/to/data:/data:Z

[Service]
Restart=always

[Install]
WantedBy=default.target
```

### ZFS卷配置

```toml
# <service>/volumes/data.toml
[meta]
dataset = "tank/services/<service>/data"
enabled = true

[zfs]
quota = "10G"
compression = "lz4"
atime = "off"
mountpoint = "/var/lib/containers/services/<service>/data"

[mount]
host_path = "/var/lib/containers/services/<service>/data"
uid = "1000"
gid = "1000"
mode = "755"
```

### Traefik路由配置

```yaml
# <service>/routes/<service>.yaml
http:
  routers:
    <service>:
      rule: "Host(`<service>.example.com`)"
      service: <service>
      entryPoints:
        - websecure
      tls:
        certResolver: letsencrypt

  services:
    <service>:
      loadBalancer:
        servers:
          - url: "http://<service>:8080"
```

## 部署脚本特性

### 错误处理

脚本会在以下情况给出明确错误:

- ❌ 服务目录不存在
- ❌ 父ZFS数据集不存在
- ❌ 配置文件格式错误
- ❌ 权限不足
- ❌ 命令执行失败

### 日志记录

```bash
# 标准输出
[memos] INFO: 开始部署服务: memos
[memos] INFO: === 阶段1: 部署ZFS卷 ===
[memos] INFO: 创建数据集: tank/services/memos/data
[memos] INFO: 卷部署完成，应用了 1 个变更

# 详细模式 (-v)
[memos] DEBUG: 执行命令: zfs create -o quota=10G tank/services/memos/data
[memos] DEBUG: 输出: ...
```

### 幂等性

所有操作都是幂等的:
- ZFS属性只在需要时更新
- 路由文件只在变更时复制
- 服务文件总是同步到最新状态

## 测试

```bash
# 运行测试套件
./scripts/gitops/test_deploy.sh

# 预期输出
=== GitOps部署脚本测试 ===
测试 1: 部署脚本存在
✓ 通过
...
所有测试通过！
```

## 现有服务

- **gitea**: Git服务器和CI/CD（排除自动部署）
- **traefik**: 反向代理网关（排除自动部署）
- **memos**: 笔记服务
- **gatus**: 监控服务
- **silverbullet**: 知识库
- **stalwart**: 邮件服务
- **rustfs**: 文件服务
- **openlist**: 列表服务

## 文档

- **[GitOps配置指南](docs/gitops-setup.md)** - 如何配置GitOps自动化部署
- [GitOps部署指南](docs/gitops.md) - 完整的GitOps文档
- [路由配置](docs/routes.md) - Traefik路由配置说明
- [卷配置](docs/volumes.md) - ZFS卷配置说明

## 故障排查

### 部署失败

```bash
# 查看详细日志
./scripts/gitops/deploy_service.sh -v <service>

# 检查Gitea Actions日志
# 访问 Gitea -> Actions -> 查看运行日志
```

### 服务未启动

```bash
# 查看服务状态
systemctl status <service>

# 查看日志
journalctl -u <service> -f

# 查看容器日志
podman logs <service>
```

### ZFS问题

```bash
# 检查数据集
zfs list

# 手动挂载
sudo zfs mount <dataset>

# 检查权限
ls -la /var/lib/containers/services/<service>/
```

## 最佳实践

1. **小步提交** - 每次只修改一个服务
2. **使用分支** - 通过PR进行变更
3. **先测试** - 使用`--dry-run`模式
4. **监控部署** - 在Gitea Actions查看进度
5. **保持简洁** - 只配置必要的选项

## 开发

### 添加新服务

```bash
# 1. 创建服务目录
mkdir -p <service>/{routes,volumes}

# 2. 创建配置文件
# - <service>.container (必需)
# - routes/*.yaml (可选)
# - volumes/*.toml (可选)

# 3. 提交并推送
git add <service>/
git commit -m "添加<service>服务"
git push origin main
```

### 更新现有服务

```bash
# 1. 修改配置
vim <service>/<service>.container

# 2. 提交并推送
git add <service>/
git commit -m "更新<service>配置"
git push origin main
```

## 技术栈

- **ZFS** - 企业级文件系统
- **Podman** - 无守护进程容器运行时
- **Quadlet** - Systemd集成的容器管理
- **Traefik** - 现代化反向代理
- **Gitea** - 轻量级Git服务
- **Python 3** - 部署脚本语言

## 许可证

本项目配置文件和脚本采用MIT许可证。

## 贡献

欢迎提交Issue和Pull Request！
