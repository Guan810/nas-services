# GitOps 部署指南

本项目使用GitOps方式自动化部署NAS服务。

## 架构概述

- **CI/CD平台**: Gitea + Gitea Actions Runner
- **部署方式**: 基于Git推送自动触发
- **部署范围**: 除gitea、traefik、base外的所有服务
- **部署内容**: ZFS卷、Traefik路由、Podman Quadlet服务

## 工作流程

1. 开发者推送代码到main/master分支
2. Gitea Actions检测变更的服务目录
3. 自动排除gitea、traefik、base目录（避免自举问题）
4. 并行部署所有变更的服务
5. 每个服务独立部署，失败不影响其他服务

## 自动部署触发条件

当以下文件发生变更时，会触发对应服务的部署：

- `<service>/*.container` - Quadlet容器定义
- `<service>/*.pod` - Quadlet Pod定义
- `<service>/routes/*.yaml` - Traefik路由配置
- `<service>/routes/*.yml` - Traefik路由配置
- `<service>/volumes/*.toml` - ZFS卷配置

## 部署脚本

### `scripts/gitops/deploy_service.py`

主要的GitOps部署脚本，使用Python编写，具有以下特性：

#### 功能特性

1. **声明式部署**: 基于配置文件的幂等部署
2. **三阶段部署**:
   - 阶段1: ZFS卷管理（创建、更新属性、挂载、权限）
   - 阶段2: Traefik路由配置同步
   - 阶段3: Quadlet服务文件部署
3. **健壮的错误处理**:
   - 每个阶段独立执行，失败时给出明确原因
   - 详细的日志记录
   - 父数据集检查
   - 文件存在性验证
4. **安全特性**:
   - 所有操作需要root权限
   - 文件权限自动设置
   - 配置文件验证

#### 使用方法

```bash
# 基本用法
./scripts/gitops/deploy_service.sh <service_name>

# 示例
./scripts/gitops/deploy_service.sh memos
./scripts/gitops/deploy_service.sh silverbullet

# 模拟运行（不实际执行）
./scripts/gitops/deploy_service.sh --dry-run gatus

# 详细输出
./scripts/gitops/deploy_service.sh -v stalwart

# 查看帮助
./scripts/gitops/deploy_service.py --help
```

#### 错误处理

脚本会在以下情况给出明确错误信息：

1. **服务目录不存在**
   ```
   错误: 服务目录不存在: /opt/nas/infra/xxx
   ```

2. **父ZFS数据集不存在**
   ```
   父数据集 'tank/services' 不存在。
   请先创建: zfs create tank/services
   ```

3. **配置文件格式错误**
   ```
   加载配置失败 xxx.toml: <具体错误>
   ```

4. **权限不足**
   ```
   错误: Failed to obtain sudo
   ```

5. **阶段失败汇总**
   ```
   ✗ 部署失败: memos (2/3 阶段成功)
   ```

## Gitea Actions配置

### 工作流文件

`.gitea/workflows/deploy.yml` - 主部署工作流

#### 工作流特性

1. **智能变更检测**: 只部署实际变更的服务
2. **并行部署**: 多个服务同时部署，提高效率
3. **失败隔离**: 单个服务失败不影响其他服务
4. **自举保护**: 自动排除gitea、traefik、base

#### 触发条件

- 推送到main或master分支
- 变更包含服务相关文件

#### 排除规则

以下目录的变更不会触发部署：
- `gitea/` - Gitea自身（避免自举）
- `traefik/` - Traefik网关（避免自举）
- `base/` - 基础设施（避免自举）
- `scripts/` - 脚本目录
- `docs/` - 文档目录
- `.git/` - Git元数据

## 部署原则

### 幂等性

所有部署操作都是幂等的：
- ZFS属性只在需要时更新
- 路由文件只在变更时复制
- 服务文件总是同步到最新状态

### 声明式

配置即状态：
- TOML文件定义ZFS卷的期望状态
- YAML文件定义路由的期望状态
- .container/.pod文件定义服务的期望状态

### 不可变性

- 不依赖运行时状态
- 不假设文件存在
- 所有配置来自Git仓库

## 手动部署

如果需要手动部署服务（例如调试）：

```bash
# 部署单个服务
cd /opt/nas/infra
./scripts/gitops/deploy_service.sh memos

# 模拟运行查看将执行的操作
./scripts/gitops/deploy_service.sh --dry-run memos

# 详细模式查看所有日志
./scripts/gitops/deploy_service.sh -v memos
```

## 服务结构要求

每个服务目录应包含：

```
<service>/
├── <service>.container      # Quadlet容器定义（必需）
├── <service>.pod           # Quadlet Pod定义（可选）
├── routes/                 # Traefik路由配置（可选）
│   └── *.yaml
└── volumes/                # ZFS卷配置（可选）
    └── *.toml
```

## 故障排查

### 查看部署日志

在Gitea Actions界面查看工作流运行日志。

### 手动验证

```bash
# 检查ZFS数据集
zfs list | grep <service>

# 检查Traefik路由
ls -la /var/lib/containers/services/traefik/config/dynamic/

# 检查Quadlet服务
ls -la /etc/containers/systemd/<service>.*

# 检查systemd状态
systemctl status <service>
```

### 常见问题

1. **服务未启动**
   - 检查ZFS卷是否正确挂载
   - 检查服务文件是否正确部署
   - 运行 `systemctl daemon-reload`

2. **路由不生效**
   - 检查YAML文件是否复制到Traefik配置目录
   - 检查Traefik日志: `podman logs traefik`

3. **权限问题**
   - 确保脚本以root权限运行
   - 检查ZFS卷的uid/gid配置

## 安全考虑

1. **Runner权限**: Gitea Runner需要sudo权限执行部署脚本
2. **代码审查**: 所有变更应经过审查后再合并到main分支
3. **回滚**: 使用Git revert回滚变更，触发重新部署
4. **敏感信息**: 不要在配置文件中存储密码等敏感信息

## 未来改进

- [ ] 添加部署前验证（配置文件语法检查）
- [ ] 添加部署后健康检查
- [ ] 支持金丝雀部署
- [ ] 集成通知（部署成功/失败通知）
- [ ] 添加回滚机制
- [ ] 支持多环境部署（dev/staging/prod）
