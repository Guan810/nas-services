#!/usr/bin/env python3
"""
GitOps部署脚本 - 用于自动化部署NAS服务
处理ZFS卷、Traefik路由和Podman Quadlet服务部署
"""

import argparse
import json
import logging
import os
import subprocess
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Python 3.11+ 使用内置的 tomllib，旧版本使用 tomli
try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib


class DeploymentPhase(Enum):
    """部署阶段枚举"""

    VOLUMES = "volumes"
    ROUTES = "routes"
    SERVICE = "service"


@dataclass
class DeploymentResult:
    """部署结果"""

    phase: DeploymentPhase
    success: bool
    message: str
    details: Optional[str] = None


class Logger:
    """日志记录器"""

    def __init__(self, service_name: str, verbose: bool = False):
        self.service_name = service_name
        self.verbose = verbose
        self._setup_logging()

    def _setup_logging(self):
        """设置日志"""
        level = logging.DEBUG if self.verbose else logging.INFO
        logging.basicConfig(
            level=level, format=f"[{self.service_name}] %(levelname)s: %(message)s"
        )
        self.logger = logging.getLogger(self.service_name)

    def info(self, msg: str):
        self.logger.info(msg)

    def error(self, msg: str):
        self.logger.error(msg)

    def warning(self, msg: str):
        self.logger.warning(msg)

    def debug(self, msg: str):
        self.logger.debug(msg)


class CommandExecutor:
    """命令执行器"""

    def __init__(self, logger: Logger, dry_run: bool = False):
        self.logger = logger
        self.dry_run = dry_run

    def run(
        self, cmd: List[str], check: bool = True, capture_output: bool = True
    ) -> subprocess.CompletedProcess:
        """执行命令"""
        cmd_str = " ".join(cmd)
        self.logger.debug(f"执行命令: {cmd_str}")

        if self.dry_run:
            self.logger.info(f"[DRY RUN] 将执行: {cmd_str}")
            return subprocess.CompletedProcess(cmd, 0, "", "")

        try:
            result = subprocess.run(
                cmd, capture_output=capture_output, text=True, check=check
            )
            if result.stdout:
                self.logger.debug(f"输出: {result.stdout.strip()}")
            return result
        except subprocess.CalledProcessError as e:
            self.logger.error(f"命令执行失败: {cmd_str}")
            self.logger.error(f"返回码: {e.returncode}")
            if e.stdout:
                self.logger.error(f"标准输出: {e.stdout}")
            if e.stderr:
                self.logger.error(f"标准错误: {e.stderr}")
            raise


class ZFSVolumeManager:
    """ZFS卷管理器"""

    ZFS_PROPS = [
        "quota",
        "compression",
        "atime",
        "mountpoint",
        "canmount",
        "recordsize",
        "primarycache",
        "logbias",
    ]

    def __init__(self, executor: CommandExecutor, logger: Logger):
        self.executor = executor
        self.logger = logger

    def dataset_exists(self, dataset: str) -> bool:
        """检查数据集是否存在"""
        result = self.executor.run(["zfs", "list", "-H", dataset], check=False)
        return result.returncode == 0

    def get_zfs_props(self, dataset: str, props: List[str]) -> Dict[str, Optional[str]]:
        """获取ZFS属性"""
        result = self.executor.run(
            ["zfs", "get", "-H", "-o", "property,value", ",".join(props), dataset]
        )
        current = {}
        for line in result.stdout.strip().split("\n"):
            if line:
                prop, val = line.split("\t", 1)
                current[prop] = val if val != "-" else None
        return current

    def is_mounted(self, dataset: str) -> bool:
        """检查数据集是否已挂载"""
        result = self.executor.run(
            ["zfs", "get", "-H", "-o", "value", "mounted", dataset], check=False
        )
        return result.returncode == 0 and result.stdout.strip() == "yes"

    def load_volume_configs(self, service_dir: Path) -> List[Tuple[str, dict]]:
        """加载卷配置"""
        volumes_dir = service_dir / "volumes"
        if not volumes_dir.exists():
            self.logger.info("未找到volumes目录，跳过卷管理")
            return []

        configs = []
        for toml_file in sorted(volumes_dir.glob("*.toml")):
            try:
                with open(toml_file, "rb") as f:
                    cfg = tomllib.load(f)

                if cfg.get("meta", {}).get("enabled", True):
                    configs.append((toml_file.name, cfg))
                    self.logger.debug(f"加载配置: {toml_file.name}")
                else:
                    self.logger.info(f"跳过已禁用的配置: {toml_file.name}")
            except Exception as e:
                self.logger.error(f"加载配置失败 {toml_file.name}: {e}")
                raise

        return configs

    def create_dataset(self, dataset: str, props: Dict[str, str]):
        """创建数据集"""
        parent = "/".join(dataset.split("/")[:-1])
        if parent and not self.dataset_exists(parent):
            raise RuntimeError(
                f"父数据集 '{parent}' 不存在。\n请先创建: zfs create {parent}"
            )

        opts = []
        for k, v in props.items():
            opts.extend(["-o", f"{k}={v}"])

        self.logger.info(f"创建数据集: {dataset}")
        self.executor.run(["zfs", "create"] + opts + [dataset])

    def set_property(self, dataset: str, prop: str, value: str):
        """设置属性"""
        self.logger.info(f"设置 {dataset} 的 {prop}={value}")
        self.executor.run(["zfs", "set", f"{prop}={value}", dataset])

    def mount_dataset(self, dataset: str):
        """挂载数据集"""
        self.logger.info(f"挂载数据集: {dataset}")
        result = self.executor.run(["zfs", "mount", dataset], check=False)
        if result.returncode != 0:
            self.logger.warning(f"挂载失败: {result.stderr.strip()}")

    def set_permissions(self, mount_cfg: dict):
        """设置权限"""
        host_path = mount_cfg.get("host_path")
        if not host_path:
            return

        uid = mount_cfg.get("uid")
        gid = mount_cfg.get("gid")
        mode = mount_cfg.get("mode")

        if uid and gid:
            self.logger.info(f"设置所有权 {uid}:{gid} 于 {host_path}")
            self.executor.run(["chown", "-R", f"{uid}:{gid}", host_path])

        if mode:
            self.logger.info(f"设置权限 {mode} 于 {host_path}")
            self.executor.run(["chmod", mode, host_path])

    def deploy(self, service_dir: Path) -> DeploymentResult:
        """部署卷"""
        try:
            configs = self.load_volume_configs(service_dir)
            if not configs:
                return DeploymentResult(
                    phase=DeploymentPhase.VOLUMES, success=True, message="无需处理卷"
                )

            # 检查并应用变更
            changes_applied = 0
            for name, cfg in configs:
                dataset = cfg["meta"]["dataset"]
                desired = {
                    k: str(v)
                    for k, v in cfg.get("zfs", {}).items()
                    if k in self.ZFS_PROPS
                }

                if self.dataset_exists(dataset):
                    # 更新属性
                    current = self.get_zfs_props(dataset, list(desired.keys()))
                    for prop, val in desired.items():
                        if current.get(prop) != val:
                            self.set_property(dataset, prop, val)
                            changes_applied += 1
                else:
                    # 创建数据集
                    self.create_dataset(dataset, desired)
                    changes_applied += 1

                # 确保挂载
                if not self.is_mounted(dataset):
                    self.mount_dataset(dataset)

                # 设置权限
                mount_cfg = cfg.get("mount", {})
                if mount_cfg:
                    self.set_permissions(mount_cfg)

            return DeploymentResult(
                phase=DeploymentPhase.VOLUMES,
                success=True,
                message=f"卷部署完成，应用了 {changes_applied} 个变更",
            )

        except Exception as e:
            return DeploymentResult(
                phase=DeploymentPhase.VOLUMES,
                success=False,
                message="卷部署失败",
                details=str(e),
            )


class TraefikRouteManager:
    """Traefik路由管理器"""

    TARGET_DIR = Path("/var/lib/containers/services/traefik/config/dynamic")

    def __init__(self, executor: CommandExecutor, logger: Logger):
        self.executor = executor
        self.logger = logger

    def ensure_target_dir(self):
        """确保目标目录存在"""
        if not self.TARGET_DIR.exists():
            self.logger.info(f"创建目标目录: {self.TARGET_DIR}")
            self.TARGET_DIR.mkdir(parents=True, exist_ok=True)

        # 设置权限
        self.executor.run(["chown", "root:root", str(self.TARGET_DIR)])
        self.executor.run(["chmod", "755", str(self.TARGET_DIR)])

    def deploy(self, service_dir: Path) -> DeploymentResult:
        """部署路由"""
        try:
            routes_dir = service_dir / "routes"
            if not routes_dir.exists():
                self.logger.info("未找到routes目录，跳过路由配置")
                return DeploymentResult(
                    phase=DeploymentPhase.ROUTES, success=True, message="无需处理路由"
                )

            self.ensure_target_dir()

            # 复制路由文件
            copied = 0
            for yaml_file in routes_dir.glob("*.yaml"):
                target = self.TARGET_DIR / yaml_file.name
                self.logger.info(f"复制路由配置: {yaml_file.name}")
                self.executor.run(["cp", str(yaml_file), str(target)])
                self.executor.run(["chown", "root:root", str(target)])
                self.executor.run(["chmod", "644", str(target)])
                copied += 1

            for yml_file in routes_dir.glob("*.yml"):
                target = self.TARGET_DIR / yml_file.name
                self.logger.info(f"复制路由配置: {yml_file.name}")
                self.executor.run(["cp", str(yml_file), str(target)])
                self.executor.run(["chown", "root:root", str(target)])
                self.executor.run(["chmod", "644", str(target)])
                copied += 1

            return DeploymentResult(
                phase=DeploymentPhase.ROUTES,
                success=True,
                message=f"路由部署完成，复制了 {copied} 个文件",
            )

        except Exception as e:
            return DeploymentResult(
                phase=DeploymentPhase.ROUTES,
                success=False,
                message="路由部署失败",
                details=str(e),
            )


class QuadletServiceManager:
    """Quadlet服务管理器"""

    SYSTEMD_DIR = Path("/etc/containers/systemd")
    SYSTEM_DIR = Path("/etc/systemd/system")
    INFRA_BASE = Path("/opt/nas/infra/base")

    def __init__(self, executor: CommandExecutor, logger: Logger):
        self.executor = executor
        self.logger = logger

    def ensure_infra_service(self, name: str):
        """确保基础设施服务存在"""
        source = self.INFRA_BASE / name
        target = self.SYSTEM_DIR / name

        if not source.exists():
            self.logger.debug(f"基础设施服务不存在: {name}")
            return

        if not target.exists() or not self._files_identical(source, target):
            self.logger.info(f"安装/更新基础设施服务: {name}")
            self.executor.run(["cp", str(source), str(target)])

    def _files_identical(self, file1: Path, file2: Path) -> bool:
        """检查两个文件是否相同"""
        result = self.executor.run(["diff", "-q", str(file1), str(file2)], check=False)
        return result.returncode == 0

    def deploy(self, service_dir: Path) -> DeploymentResult:
        """部署服务"""
        try:
            # 确保基础设施服务
            self.ensure_infra_service("nas-volumes@.service")

            # 查找服务文件
            service_files = list(service_dir.glob("*.pod")) + list(
                service_dir.glob("*.container")
            )

            if not service_files:
                self.logger.info("未找到.pod或.container文件，跳过服务部署")
                return DeploymentResult(
                    phase=DeploymentPhase.SERVICE, success=True, message="无需部署服务"
                )

            # 复制服务文件
            deployed = 0
            for service_file in service_files:
                target = self.SYSTEMD_DIR / service_file.name
                self.logger.info(f"部署服务文件: {service_file.name}")
                self.executor.run(["cp", str(service_file), str(target)])
                deployed += 1

            # 重新加载systemd
            self.logger.info("重新加载systemd守护进程")
            self.executor.run(["systemctl", "daemon-reload"])

            return DeploymentResult(
                phase=DeploymentPhase.SERVICE,
                success=True,
                message=f"服务部署完成，部署了 {deployed} 个文件",
            )

        except Exception as e:
            return DeploymentResult(
                phase=DeploymentPhase.SERVICE,
                success=False,
                message="服务部署失败",
                details=str(e),
            )


class ServiceDeployer:
    """服务部署器"""

    def __init__(
        self,
        service_name: str,
        service_dir: Path,
        dry_run: bool = False,
        verbose: bool = False,
    ):
        self.service_name = service_name
        self.service_dir = service_dir
        self.logger = Logger(service_name, verbose)
        self.executor = CommandExecutor(self.logger, dry_run)

        self.volume_manager = ZFSVolumeManager(self.executor, self.logger)
        self.route_manager = TraefikRouteManager(self.executor, self.logger)
        self.service_manager = QuadletServiceManager(self.executor, self.logger)

    def validate_service_dir(self) -> bool:
        """验证服务目录"""
        if not self.service_dir.exists():
            self.logger.error(f"服务目录不存在: {self.service_dir}")
            return False

        if not self.service_dir.is_dir():
            self.logger.error(f"不是一个目录: {self.service_dir}")
            return False

        return True

    def deploy(self) -> bool:
        """执行部署"""
        self.logger.info(f"开始部署服务: {self.service_name}")

        if not self.validate_service_dir():
            return False

        results = []

        # 阶段1: 部署卷
        self.logger.info("=== 阶段1: 部署ZFS卷 ===")
        result = self.volume_manager.deploy(self.service_dir)
        results.append(result)
        self.logger.info(result.message)
        if not result.success:
            self.logger.error(f"详情: {result.details}")

        # 阶段2: 部署路由
        self.logger.info("=== 阶段2: 部署Traefik路由 ===")
        result = self.route_manager.deploy(self.service_dir)
        results.append(result)
        self.logger.info(result.message)
        if not result.success:
            self.logger.error(f"详情: {result.details}")

        # 阶段3: 部署服务
        self.logger.info("=== 阶段3: 部署Quadlet服务 ===")
        result = self.service_manager.deploy(self.service_dir)
        results.append(result)
        self.logger.info(result.message)
        if not result.success:
            self.logger.error(f"详情: {result.details}")

        # 汇总结果
        success_count = sum(1 for r in results if r.success)
        total_count = len(results)

        if success_count == total_count:
            self.logger.info(f"✓ 部署成功: {self.service_name}")
            return True
        else:
            self.logger.error(
                f"✗ 部署失败: {self.service_name} "
                f"({success_count}/{total_count} 阶段成功)"
            )
            return False


def main():
    parser = argparse.ArgumentParser(
        description="GitOps服务部署工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s memos                    # 部署memos服务
  %(prog)s --dry-run silverbullet   # 模拟部署silverbullet
  %(prog)s -v gatus                 # 详细模式部署gatus
        """,
    )
    parser.add_argument("service", help="要部署的服务名称（目录名）")
    parser.add_argument(
        "--dry-run", action="store_true", help="模拟运行，不实际执行命令"
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="详细输出")
    parser.add_argument(
        "--base-dir",
        type=Path,
        default=Path("/opt/nas/infra"),
        help="基础目录路径（默认: /opt/nas/infra）",
    )

    args = parser.parse_args()

    # 构建服务目录路径
    service_dir = args.base_dir / args.service

    # 创建部署器并执行
    deployer = ServiceDeployer(
        service_name=args.service,
        service_dir=service_dir,
        dry_run=args.dry_run,
        verbose=args.verbose,
    )

    success = deployer.deploy()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
