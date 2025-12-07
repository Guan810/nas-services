#!/usr/bin/env python3
import argparse
import os
import subprocess
import sys
import tomllib
from pathlib import Path


ZFS_PROPS = ['quota', 'compression', 'atime', 'mountpoint', 'canmount', 'recordsize', 'primarycache', 'logbias']

def run(cmd, check=True):
    return subprocess.run(cmd, capture_output=True, text=True, check=check)

def dataset_exists(dataset):
    return run(['zfs', 'list', '-H', dataset], check=False).returncode == 0

def get_zfs_props(dataset, props):
    result = run(['zfs', 'get', '-H', '-o', 'property,value', ','.join(props), dataset])
    current = {}
    for line in result.stdout.strip().split('\n'):
        if line:
            prop, val = line.split('\t', 1)
            current[prop] = val if val != '-' else None
    return current

def load_toml_files(folder):
    volumes_dir = Path(folder) / 'volumes'
    if not volumes_dir.exists():
        return []
    configs = []
    for f in sorted(volumes_dir.glob('*.toml')):
        with open(f, 'rb') as fp:
            cfg = tomllib.load(fp)
        if cfg.get('meta', {}).get('enabled', True):
            configs.append((f.name, cfg))
    return configs

def compute_changes(configs):
    changes = []
    for name, cfg in configs:
        dataset = cfg['meta']['dataset']
        desired = {k: str(v) for k, v in cfg.get('zfs', {}).items() if k in ZFS_PROPS}
        mount_cfg = cfg.get('mount', {})

        if dataset_exists(dataset):
            current = get_zfs_props(dataset, list(desired.keys()))
            diff = {k: (current.get(k), v) for k, v in desired.items() if current.get(k) != v}
            if diff:
                changes.append({'name': name, 'dataset': dataset, 'action': 'MODIFY', 'diff': diff, 'mount': mount_cfg})
        else:
            diff = {k: (None, v) for k, v in desired.items()}
            changes.append({'name': name, 'dataset': dataset, 'action': 'CREATE', 'diff': diff, 'mount': mount_cfg})
    return changes

def display_changes(changes):
    if not changes:
        print("No changes needed.")
        return
    for c in changes:
        print(f"\n=== {c['name']} ===")
        print(f"Dataset: {c['dataset']}")
        print(f"Status: {c['action']}")
        print(f"\n  {'Property':<15} {'Current':<15} {'Desired':<15}")
        print(f"  {'-'*15} {'-'*15} {'-'*15}")
        for prop, (cur, des) in c['diff'].items():
            print(f"  {prop:<15} {str(cur or '-'):<15} {des:<15}")

def apply_changes(changes):
    for c in changes:
        dataset = c['dataset']
        if c['action'] == 'CREATE':
            parent = '/'.join(dataset.split('/')[:-1])
            if parent and not dataset_exists(parent):
                print(f"Error: Parent dataset '{parent}' does not exist.")
                print(f"Please create it first: zfs create {parent}")
                sys.exit(1)
            opts = []
            for k, (_, v) in c['diff'].items():
                opts.extend(['-o', f'{k}={v}'])
            print(f"Creating {dataset}...")
            run(['zfs', 'create'] + opts + [dataset])
        else:
            for prop, (_, val) in c['diff'].items():
                print(f"Setting {prop}={val} on {dataset}...")
                run(['zfs', 'set', f'{prop}={val}', dataset])

        # Mount if canmount=noauto
        if c['diff'].get('canmount', (None, None))[1] == 'noauto' or c['action'] == 'CREATE':
            run(['zfs', 'mount', dataset], check=False)

        # Set permissions
        mount = c.get('mount', {})
        if mount.get('host_path'):
            path = mount['host_path']
            if mount.get('uid') and mount.get('gid'):
                run(['chown', f"{mount['uid']}:{mount['gid']}", path], check=False)
            if mount.get('mode'):
                run(['chmod', mount['mode'], path], check=False)

def main():
    parser = argparse.ArgumentParser(description='Ensure ZFS volumes from TOML configs')
    parser.add_argument('folder', help='Service folder containing volumes/ directory')
    parser.add_argument('-y', '--yes', action='store_true', help='Skip confirmation')
    args = parser.parse_args()

    configs = load_toml_files(args.folder)
    if not configs:
        print(f"No TOML files found in {args.folder}/volumes/")
        sys.exit(1)

    changes = compute_changes(configs)
    display_changes(changes)

    if not changes:
        sys.exit(0)

    if not args.yes:
        resp = input("\nApply changes? [y/N] ")
        if resp.lower() != 'y':
            print("Aborted.")
            sys.exit(0)

    apply_changes(changes)
    print("\nDone.")

if __name__ == '__main__':
    main()
