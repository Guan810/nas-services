# GitOps配置指南

本指南介绍如何配置和使用GitOps自动化部署系统。

## 前置条件

### 1. Gitea服务运行正常

```bash
# 检查Gitea服务状态
systemctl status gitea

# 访问Gitea界面
# https://gitea.guan810.uno
```

### 2. Gitea Runner已安装并运行

**Runner应该安装在宿主机上，而不是容器中。**

```bash
# 检查Runner状态
systemctl status gitea-runner

# 查看Runner日志
journalctl -u gitea-runner -f
```

**安装Runner（如果还没有）**:

```bash
# 下载act_runner
wget https://dl.gitea.com/act_runner/latest/act_runner-linux-amd64 -O /usr/local/bin/act_runner
chmod +x /usr/local/bin/act_runner

# 注册Runner
act_runner register \
  --instance https://gitea.guan810.uno \
  --token <从Gitea获取的注册令牌> \
  --name nas-runner \
  --labels ubuntu-latest:docker://node:16-bullseye

# 创建systemd服务
cat > /etc/systemd/system/gitea-runner.service << 'EOF'
[Unit]
Description=Gitea Actions Runner
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/var/lib/gitea-runner
ExecStart=/usr/local/bin/act_runner daemon
Restart=always
RestartSec=10s

[Install]
WantedBy=multi-user.target
EOF

# 创建工作目录
mkdir -p /var/lib/gitea-runner

# 启动服务
systemctl daemon-reload
systemctl enable gitea-runner
systemctl start gitea-runner
```

### 3. Runner配置了sudo权限

Runner需要sudo权限来执行部署脚本。

## 配置步骤

### 步骤1: 在Gitea中启用Actions

1. 登录Gitea管理界面
2. 进入 **站点管理** -> **配置管理**
3. 找到 **Actions** 部分
4. 确保 `ENABLED = true`

或编辑 `/var/lib/containers/services/gitea/data/gitea/conf/app.ini`:

```ini
[actions]
ENABLED = true
DEFAULT_ACTIONS_URL = https://github.com
```

重启Gitea:
```bash
systemctl restart gitea
```

### 步骤2: 注册Runner到仓库

#### 方式1: 仓库级Runner（推荐）

1. 进入仓库 **设置** -> **Actions** -> **Runners**
2. 点击 **添加Runner**
3. 复制注册令牌
4. 在NAS上注册Runner:

```bash
# 进入Runner配置目录
cd /var/lib/containers/services/gitea/runner

# 注册Runner
sudo gitea-runner register \
  --instance https://gitea.guan810.uno \
  --token <注册令牌> \
  --name nas-runner \
  --labels ubuntu-latest:docker://node:16-bullseye
```

#### 方式2: 全局Runner

1. 进入Gitea **站点管理** -> **Actions** -> **Runners**
2. 点击 **创建新的Runner**
3. 按照提示注册

### 步骤3: 配置Runner的sudo权限

**注意：Runner运行在宿主机上，需要配置sudo权限。**

编辑sudoers文件:

```bash
sudo visudo -f /etc/sudoers.d/gitea-runner
```

添加以下内容:

```
# Gitea Runner需要sudo权限执行部署脚本
root ALL=(ALL) NOPASSWD: /usr/bin/python3 /opt/nas/infra/scripts/gitops/deploy_service.py
root ALL=(ALL) NOPASSWD: /usr/bin/systemctl daemon-reload
root ALL=(ALL) NOPASSWD: /usr/bin/zfs
root ALL=(ALL) NOPASSWD: /usr/bin/cp
root ALL=(ALL) NOPASSWD: /usr/bin/chown
root ALL=(ALL) NOPASSWD: /usr/bin/chmod
```

**注意**：由于Runner以root身份运行，实际上已经有所有权限。上述配置主要用于明确记录需要的权限。

### 步骤4: 验证工作流文件

工作流文件已存在于 `.gitea/workflows/deploy.yml`，内容如下：

```yaml
name: Deploy Services
on:
  push:
    branches:
      - main
      - master

jobs:
  detect-changes:
    runs-on: ubuntu-latest
    outputs:
      services: ${{ steps.detect.outputs.services }}
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 2
      
      - name: Detect changed services
        id: detect
        run: |
          # 检测变更的服务
          CHANGED_FILES=$(git diff --name-only ${{ github.event.before }} ${{ github.sha }})
          
          # 提取服务目录，排除 gitea、traefik、base
          SERVICES=$(echo "$CHANGED_FILES" | \
            grep -E '^[^/]+/(.*\.(container|pod|yaml|yml|toml)|routes/|volumes/)' | \
            cut -d'/' -f1 | \
            grep -v -E '^(gitea|traefik|base|scripts|docs|\.git)$' | \
            sort -u | \
            jq -R -s -c 'split("\n") | map(select(length > 0))')
          
          echo "services=$SERVICES" >> $GITHUB_OUTPUT

  deploy:
    needs: detect-changes
    if: needs.detect-changes.outputs.services != '[]'
    runs-on: ubuntu-latest
    strategy:
      matrix:
        service: ${{ fromJson(needs.detect-changes.outputs.services) }}
      fail-fast: false
    steps:
      - uses: actions/checkout@v4
      
      - name: Deploy ${{ matrix.service }}
        run: |
          ./scripts/gitops/deploy_service.sh "${{ matrix.service }}"
```

### 步骤5: 推送代码到Gitea

```bash
cd /opt/nas/infra

# 添加Gitea远程仓库（如果还没有）
git remote add origin https://gitea.guan810.uno/<username>/infra.git

# 推送代码
git push -u origin main
```

### 步骤6: 测试GitOps部署

创建一个测试服务来验证GitOps:

```bash
# 创建测试服务
mkdir -p test-service

cat > test-service/test-service.container << 'EOF'
[Unit]
Description=Test Service
After=network-online.target

[Container]
Image=nginx:alpine
Network=nas.network

[Service]
Restart=always

[Install]
WantedBy=default.target
EOF

# 提交并推送
git add test-service/
git commit -m "test: 添加测试服务"
git push origin main
```

### 步骤7: 查看部署结果

1. **在Gitea界面查看**:
   - 进入仓库
   - 点击 **Actions** 标签
   - 查看最新的工作流运行
   - 点击查看详细日志

2. **在命令行查看**:
   ```bash
   # 查看服务状态
   systemctl status test-service
   
   # 查看部署日志
   journalctl -u test-service -n 50
   ```

## 工作流程说明

### 自动触发条件

当推送到main或master分支时，如果以下文件发生变更，会触发部署：

- `<service>/*.container` - Quadlet容器定义
- `<service>/*.pod` - Quadlet Pod定义
- `<service>/routes/*.yaml` - Traefik路由配置
- `<service>/routes/*.yml` - Traefik路由配置
- `<service>/volumes/*.toml` - ZFS卷配置

### 排除规则

以下目录的变更不会触发部署（避免自举）：

- `gitea/` - Gitea自身
- `traefik/` - Traefik网关
- `base/` - 基础设施
- `scripts/` - 脚本目录
- `docs/` - 文档目录
- `.git/` - Git元数据

### 部署流程

1. **检测变更**: 分析提交中变更的文件
2. **识别服务**: 提取变更的服务目录
3. **并行部署**: 同时部署多个服务
4. **三阶段部署**:
   - 阶段1: ZFS卷管理
   - 阶段2: Traefik路由配置
   - 阶段3: Quadlet服务部署
5. **重载systemd**: 执行 `systemctl daemon-reload`

## 故障排查

### Runner未运行

```bash
# 检查Runner状态
systemctl status gitea-runner

# 启动Runner
systemctl start gitea-runner

# 查看Runner日志
journalctl -u gitea-runner -f
```

### Actions未触发

1. 检查Gitea Actions是否启用
2. 检查Runner是否注册成功
3. 检查工作流文件语法是否正确
4. 查看仓库的Actions标签页

### 部署失败

1. **查看Actions日志**:
   - Gitea界面 -> Actions -> 点击失败的运行
   - 查看详细错误信息

2. **常见错误**:
   
   **权限不足**:
   ```
   Error: Failed to obtain sudo
   ```
   解决: 配置Runner的sudo权限（见步骤3）

   **父数据集不存在**:
   ```
   父数据集 'data_pool/containers/default' 不存在
   ```
   解决: 手动创建父数据集
   ```bash
   sudo zfs create data_pool/containers/default
   ```

   **脚本不存在**:
   ```
   ./scripts/gitops/deploy_service.sh: No such file or directory
   ```
   解决: 确保脚本已提交到仓库并有执行权限

3. **手动测试部署**:
   ```bash
   # 在NAS上手动执行部署脚本
   cd /opt/nas/infra
   ./scripts/gitops/deploy_service.sh --dry-run <service>
   ./scripts/gitops/deploy_service.sh <service>
   ```

### Runner权限问题

如果Runner无法执行sudo命令:

```bash
# 测试sudo权限
sudo -u gitea-runner sudo -l

# 应该看到允许的命令列表
```

## 日常使用

### 添加新服务

```bash
# 1. 创建服务配置
mkdir -p myservice/{routes,volumes}
# 创建 .container, routes/*.yaml, volumes/*.toml

# 2. 提交并推送
git add myservice/
git commit -m "feat: 添加myservice服务"
git push origin main

# 3. 在Gitea查看部署进度
# 4. 验证部署结果
systemctl status myservice
```

### 更新现有服务

```bash
# 1. 修改配置
vim memos/memos.container

# 2. 提交并推送
git add memos/
git commit -m "fix: 更新memos配置"
git push origin main

# 3. GitOps自动部署
```

### 回滚变更

```bash
# 1. 回滚到上一个提交
git revert HEAD
git push origin main

# 2. GitOps会自动部署回滚后的配置
```

## 安全建议

1. **限制Runner权限**: 只授予必要的sudo命令
2. **代码审查**: 所有变更通过Pull Request审查
3. **保护分支**: 设置main分支为受保护分支
4. **敏感信息**: 不要在配置文件中存储密码
5. **监控日志**: 定期检查Actions运行日志

## 高级配置

### 添加通知

在工作流中添加通知步骤:

```yaml
- name: Notify on failure
  if: failure()
  run: |
    curl -X POST https://notify.example.com/webhook \
      -d "Deployment failed for ${{ matrix.service }}"
```

### 添加健康检查

```yaml
- name: Health check
  run: |
    sleep 10
    systemctl is-active ${{ matrix.service }}
```

### 多环境支持

创建不同的工作流文件:
- `.gitea/workflows/deploy-dev.yml` - 开发环境
- `.gitea/workflows/deploy-prod.yml` - 生产环境

## 参考资源

- [Gitea Actions文档](https://docs.gitea.io/en-us/actions/)
- [项目README](../README.md)
- [GitOps详细文档](gitops.md)
