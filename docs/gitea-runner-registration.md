# Gitea Runner注册和配置指南

## 问题诊断

错误信息：`unregistered runner` 表示Runner没有正确注册到Gitea。

## 正确的配置方法

Gitea Runner有两种配置方式：

### 方式1: 使用配置文件（推荐）

**步骤1: 手动注册Runner**

```bash
# 进入Runner数据目录
cd /var/lib/containers/services/gitea/runner

# 使用podman exec进入gitea容器获取注册令牌
# 或在Gitea界面：仓库设置 -> Actions -> Runners -> 添加Runner

# 手动注册（在宿主机上）
podman run --rm -it \
  -v /var/lib/containers/services/gitea/runner:/data \
  gitea/act_runner:latest \
  register \
  --instance http://gitea.guan810.uno \
  --token <从Gitea获取的注册令牌> \
  --name nas-runner \
  --labels ubuntu-latest:docker://node:16-bullseye
```

这会在 `/var/lib/containers/services/gitea/runner/.runner` 文件中生成配置。

**步骤2: 修改Quadlet配置**

移除环境变量，让Runner使用配置文件：

```ini
[Unit]
Description=Gitea Actions Runner
After=network-online.target gitea.service podman.socket
Requires=podman.socket
Requires=nas-volumes@gitea.service
After=nas-volumes@gitea.service

[Container]
Image=docker.io/gitea/act_runner:latest
Pod=gitea.pod
ContainerName=gitea-runner

# 持久化数据（包含.runner配置文件）
Volume=/var/lib/containers/services/gitea/runner:/data:Z

# Podman socket
Volume=/run/podman/podman.sock:/var/run/docker.sock

# 设备和权限
AddDevice=/dev/fuse
SecurityLabelDisable=true

# 不需要环境变量，使用配置文件
# 移除所有GITEA_*环境变量

[Service]
Restart=always

[Install]
WantedBy=default.target
```

### 方式2: 使用环境变量（需要正确的token）

如果要使用环境变量方式，需要：

1. **获取正确的注册令牌**：
   - 在Gitea界面：仓库设置 -> Actions -> Runners
   - 点击"添加Runner"
   - 复制显示的注册令牌（每次都不同）

2. **使用正确的环境变量**：

```ini
[Container]
# 使用GITEA_RUNNER_REGISTER_TOKEN（注意是REGISTER不是REGISTRATION）
Environment=GITEA_INSTANCE_URL=http://localhost:3000
Environment=GITEA_RUNNER_REGISTER_TOKEN=<新的令牌>
Environment=GITEA_RUNNER_NAME=nas-runner
Environment=GITEA_RUNNER_LABELS=ubuntu-latest:docker://node:16-bullseye
```

**注意**：环境变量方式每次重启都会尝试重新注册，可能导致问题。

## 推荐配置（使用配置文件）

```ini
[Unit]
Requires=nas-volumes@gitea.service
After=nas-volumes@gitea.service
Description=Gitea Actions Runner
After=network-online.target gitea.service podman.socket
Wants=network-online.target
Requires=podman.socket

RequiresMountsFor=/var/lib/containers/services/gitea/runner

[Container]
Image=docker.io/gitea/act_runner:latest
Pod=gitea.pod
ContainerName=gitea-runner

# 持久化数据（包含.runner配置）
Volume=/var/lib/containers/services/gitea/runner:/data:Z

# Podman socket
Volume=/run/podman/podman.sock:/var/run/docker.sock

# 设备和权限
AddDevice=/dev/fuse
SecurityLabelDisable=true

[Service]
Restart=always
RestartSec=10s
StartLimitIntervalSec=5min
StartLimitBurst=10

[Install]
WantedBy=default.target
```

## 完整配置步骤

### 1. 停止当前Runner

```bash
systemctl stop gitea-runner
```

### 2. 清理旧数据

```bash
rm -rf /var/lib/containers/services/gitea/runner/*
```

### 3. 获取注册令牌

在Gitea界面：
- 进入仓库
- 设置 -> Actions -> Runners
- 点击"添加Runner"
- 复制注册令牌

### 4. 注册Runner

```bash
podman run --rm -it \
  -v /var/lib/containers/services/gitea/runner:/data \
  gitea/act_runner:latest \
  register \
  --instance http://gitea.guan810.uno \
  --token <注册令牌> \
  --name nas-runner \
  --labels ubuntu-latest:docker://node:16-bullseye,ubuntu-22.04:docker://node:16-bullseye
```

### 5. 验证配置文件

```bash
ls -la /var/lib/containers/services/gitea/runner/.runner
cat /var/lib/containers/services/gitea/runner/.runner
```

应该看到包含runner ID和token的配置。

### 6. 更新Quadlet配置

移除所有 `GITEA_*` 环境变量。

### 7. 重新加载并启动

```bash
sudo systemctl daemon-reload
systemctl start gitea-runner
systemctl status gitea-runner
```

### 8. 验证注册

在Gitea界面查看Runners列表，应该看到 `nas-runner` 显示为在线。

## 故障排查

### Runner一直重启

检查日志：
```bash
journalctl -u gitea-runner -f
```

如果看到 `unregistered runner`，说明配置文件不存在或无效。

### 配置文件权限问题

```bash
# 检查权限
ls -la /var/lib/containers/services/gitea/runner/

# 修复权限（如果需要）
chown -R 1000:1000 /var/lib/containers/services/gitea/runner/
```

### 无法连接到Gitea

如果使用Pod内的localhost:3000无法连接，尝试使用完整URL：

```bash
podman run --rm -it \
  -v /var/lib/containers/services/gitea/runner:/data \
  --network nas.network \
  gitea/act_runner:latest \
  register \
  --instance http://gitea:3000 \
  --token <令牌>
```

## 参考

- [Gitea Actions Runner文档](https://docs.gitea.io/en-us/actions/act-runner/)
- [act_runner GitHub](https://gitea.com/gitea/act_runner)
