# Traefik Routes Configuration

## Overview

Route files define how Traefik routes external traffic to internal services. Each service should have its route configuration in `<service>/routes/*.yaml`.

## File Format

Routes use Traefik's dynamic configuration YAML format with HTTP routers and services.

## Basic Structure

```yaml
http:
  routers:
    <router-name>:
      rule: "Host(`<domain>`)"
      entryPoints:
        - web
        - websecure
      service: <service-name>
      tls: true

  services:
    <service-name>:
      loadBalancer:
        servers:
          - url: "http://<container-name>:<port>"
```

## Key Fields

- **rule**: Domain-based routing rule (e.g., `Host(`gitea.guan810.uno`)`)
- **entryPoints**: HTTP entry points (`web` for :80, `websecure` for :443)
- **service**: Links router to backend service
- **tls**: Enable HTTPS (set to `true`)
- **url**: Internal service URL using container name from nas.network

## Example

```yaml
http:
  routers:
    gitea:
      rule: "Host(`gitea.guan810.uno`)"
      entryPoints:
        - web
        - websecure
      service: gitea
      tls: true

  services:
    gitea:
      loadBalancer:
        servers:
          - url: "http://gitea:3000"
```

## Deployment

Run `scripts/ensure_routes.sh <service>` to sync routes to Traefik's dynamic config directory.
