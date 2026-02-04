# Gitea Runner配置说明

## 关键配置点

### 1. Podman Socket访问

Gitea Runner需要访问宿主机的Podman socket来运行Actions中的容器。

**配置**:
```ini
# 依赖Podman socket服务
After=podman.socket
Requires=podman.socket

# 挂载socket（不使用:Z标签，避免SELinux问题）
Volume=/run/podman/podman.sock:/var/run/docker.sock
```

**注意事项**:
- 不要使用 `:Z` 标签，会导致SELinux权限问题
- 需要 `SecurityLabelDisable=true` 来禁用SELinux标签

### 2. 设备访问

Runner需要访问 `/dev/fuse` 来支持某些容器操作。

```ini
AddDevice=/dev/fuse
```

### 3. SELinux配置

由于需要访问宿主机资源，必须禁用SELinux标签：

```ini
SecurityLabelDisable=true
```

## 完整配置示例

```ini
[Unit]
Description=Gitea Actions Runner
After=network-online.target gitea.service podman.socket
Requires=podman.socket

[Container]
Image=docker.io/gitea/act_runner:latest
Pod=gitea.pod

# Podman socket（不使用:Z）
Volume=/run/podman/podman.sock:/var/run/docker.sock

# 设备访问
AddDevice=/dev/fuse

# 禁用SELinux标签
SecurityLabelDisable=true

[Service]
Restart=always
```

## 故障排查

### Runner无法启动容器

**错误**: `permission denied while trying to connect to the Docker daemon socket`

**解决**:
1. 确保 `podman.socket` 服务运行:
   ```bash
   systemctl status podman.socket
   systemctl start podman.socket
   ```

2. 检查socket文件存在:
   ```bash
   ls -la /run/podman/podman.sock
   ```

3. 确保没有使用 `:Z` 标签

### SELinux权限问题

**错误**: `SELinux is preventing access`

**解决**:
- 确保配置了 `SecurityLabelDisable=true`
- 或者配置SELinux策略允许访问

### 容器内无法运行容器

**错误**: `Cannot connect to Podman`

**解决**:
1. 确保 `AddDevice=/dev/fuse` 已配置
2. 检查Runner容器日志:
   ```bash
   podman logs gitea-runner
   ```

## 安全考虑

### 风险

Runner容器可以访问宿主机的Podman socket，意味着：
- 可以创建任意容器
- 可以访问宿主机资源
- 可以挂载宿主机目录

### 缓解措施

1. **限制Runner权限**: 在GitOps配置中限制Runner的sudo权限
2. **代码审查**: 所有工作流文件必须经过审查
3. **保护分支**: 设置main分支为受保护分支
4. **监控日志**: 定期检查Runner和Actions日志
5. **网络隔离**: Runner在Pod内，与其他服务隔离

## 参考资源

- [Gitea Actions文档](https://docs.gitea.io/en-us/actions/)
- [Podman socket文档](https://docs.podman.io/en/latest/markdown/podman-system-service.1.html)
- [Quadlet文档](https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html)
