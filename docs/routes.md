# Traefik Routes Configuration

## ⚠️ 硬约束

配置路由时必须遵守：

1. **域名约束**: 所有Host必须使用 `*.guan810.uno` 格式
2. **TLS约束**: 所有路由必须启用TLS，配置 `tls.certResolver: letsencrypt`
3. **端口约束**: 禁止直接暴露HTTP/HTTPS端口，所有流量必须通过Traefik

## Overview

Route files define how Traefik routes external traffic to internal services. Each service should have its route configuration in `<service>/routes/*.yaml`.

## File Format

Routes use Traefik's dynamic configuration YAML format with HTTP routers and services.

## Basic Structure

```yaml
http:
  routers:
    <router-name>:
      rule: "Host(`<service>.guan810.uno`)"
      entryPoints:
        - websecure
      service: <service-name>
      tls:
        certResolver: letsencrypt

  services:
    <service-name>:
      loadBalancer:
        servers:
          - url: "http://<container-name>:<port>"
```

## Key Fields

- **rule**: Domain-based routing rule
  - ⚠️ 必须使用 `*.guan810.uno` 域名
  - 示例: `Host(\`memos.guan810.uno\`)`
  - 支持逻辑运算: `Host(\`app.guan810.uno\`) && PathPrefix(\`/api\`)`
  
- **entryPoints**: HTTP entry points
  - 使用 `websecure` (HTTPS :443)
  - 可选添加 `web` (HTTP :80) 用于重定向
  
- **service**: Links router to backend service
  - 引用下方定义的service名称
  
- **tls**: Enable HTTPS
  - ⚠️ 必须设置 `certResolver: letsencrypt`
  - 可选配置多域名证书
  
- **url**: Internal service URL
  - 格式: `http://<container-name>:<port>`
  - 使用nas.network内的容器名称

## 配置示例

### 基础HTTP服务

```yaml
http:
  routers:
    memos:
      rule: "Host(`memos.guan810.uno`)"
      service: memos
      entryPoints:
        - websecure
      tls:
        certResolver: letsencrypt

  services:
    memos:
      loadBalancer:
        servers:
          - url: "http://memos:5230"
```

### WebSocket支持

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

### 多域名配置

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

  services:
    app:
      loadBalancer:
        servers:
          - url: "http://app:8080"
```

### 路径前缀处理

```yaml
http:
  routers:
    api:
      rule: "Host(`api.guan810.uno`) && PathPrefix(`/v1`)"
      service: api
      entryPoints:
        - websecure
      middlewares:
        - api-stripprefix
      tls:
        certResolver: letsencrypt

  services:
    api:
      loadBalancer:
        servers:
          - url: "http://api:8080"

  middlewares:
    api-stripprefix:
      stripPrefix:
        prefixes:
          - "/v1"
```

### 基础认证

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

  services:
    admin:
      loadBalancer:
        servers:
          - url: "http://admin:8080"

  middlewares:
    admin-auth:
      basicAuth:
        users:
          - "admin:$apr1$H6uskkkW$IgXLP6ewTrSuBkTrqE8wj/"
```

### 自定义响应头

```yaml
http:
  routers:
    app:
      rule: "Host(`app.guan810.uno`)"
      service: app
      entryPoints:
        - websecure
      middlewares:
        - app-headers
      tls:
        certResolver: letsencrypt

  services:
    app:
      loadBalancer:
        servers:
          - url: "http://app:8080"

  middlewares:
    app-headers:
      headers:
        customResponseHeaders:
          X-Frame-Options: "SAMEORIGIN"
          X-Content-Type-Options: "nosniff"
          X-XSS-Protection: "1; mode=block"
```

### 健康检查

```yaml
http:
  services:
    app:
      loadBalancer:
        servers:
          - url: "http://app:8080"
        healthCheck:
          path: "/health"
          interval: "30s"
          timeout: "5s"
```

## 常见中间件

### CORS配置

```yaml
middlewares:
  cors:
    headers:
      accessControlAllowMethods:
        - GET
        - POST
        - PUT
        - DELETE
      accessControlAllowOriginList:
        - "https://app.guan810.uno"
      accessControlMaxAge: 100
      addVaryHeader: true
```

### 速率限制

```yaml
middlewares:
  rate-limit:
    rateLimit:
      average: 100
      burst: 50
```

### 重定向

```yaml
middlewares:
  redirect-https:
    redirectScheme:
      scheme: https
      permanent: true
```

## 配置验证清单

部署前检查：

### 硬约束检查（必须）
- [ ] 域名使用 `*.guan810.uno` 格式
- [ ] 配置了 `tls.certResolver: letsencrypt`
- [ ] 使用 `websecure` entryPoint
- [ ] 没有在Quadlet中暴露HTTP/HTTPS端口

### 基础配置检查
- [ ] rule语法正确
- [ ] service名称匹配
- [ ] 容器名称正确（与Quadlet定义一致）
- [ ] 端口号正确
- [ ] 中间件配置正确（如果使用）

## 故障排查

### 路由不生效

```bash
# 检查路由文件是否复制
ls -la /var/lib/containers/services/traefik/config/dynamic/

# 查看Traefik日志
podman logs traefik | grep <service>

# 测试路由规则
curl -H "Host: <service>.guan810.uno" http://localhost/
```

### 证书问题

```bash
# 查看Traefik日志中的ACME错误
podman logs traefik | grep -i acme

# 检查域名DNS解析
dig <service>.guan810.uno
```

### 服务无法访问

```bash
# 检查容器是否运行
podman ps | grep <service>

# 检查容器网络
podman inspect <service> | grep -A 10 Networks

# 测试容器内部端口
podman exec traefik curl http://<service>:<port>
```

## Deployment

Routes are automatically deployed via GitOps when pushed to the main branch. For manual deployment:

```bash
./scripts/gitops/deploy_service.sh <service>
```

See [GitOps documentation](gitops.md) for details.

## 参考资源

- [Traefik路由文档](https://doc.traefik.io/traefik/routing/routers/)
- [Traefik中间件文档](https://doc.traefik.io/traefik/middlewares/overview/)
- [Let's Encrypt配置](https://doc.traefik.io/traefik/https/acme/)
