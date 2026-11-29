#!/usr/bin/env python3
"""Validate a disposable complete example, optionally compile; never upload.

Usage: python tools/validate_example.py [--compile]
Requires ESPHome on PATH (or run from its virtual environment).
Real secrets/captures are never read. Temporary files are outside the repository.
"""
import argparse
import base64
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import yaml


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compile', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix='mev300-validation-') as directory:
        work = Path(directory)
        for folder in ('examples', 'packages'):
            (work / folder).mkdir()
            for file in (root / folder).glob('*.yaml'):
                if file.name != 'secrets.yaml':
                    shutil.copy2(file, work / folder / file.name)
        secrets = yaml.safe_load((work / 'examples/secrets.example.yaml').read_text())
        secrets.update(api_encryption_key=base64.b64encode(os.urandom(32)).decode(),
                       ota_password='disposable-build-only-password',
                       wifi_ssid='disposable-build-only-network',
                       wifi_password='disposable-build-only-password')
        secret_path = work / 'examples/secrets.yaml'
        secret_path.touch(mode=0o600)
        secret_path.write_text(yaml.safe_dump(secrets))
        command = [shutil.which('esphome') or 'esphome',
                   'compile' if args.compile else 'config',
                   str(work / 'examples/t-embed-cc1101.yaml')]
        # Bound downloads/build time; no upload/run/log command is ever invoked.
        result = subprocess.run(command, timeout=540, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
        if args.compile:
            print(result.stdout)
        else:
            # config prints resolved secrets: do not expose disposable keys either.
            for line in result.stdout.splitlines():
                if line.startswith(('INFO', 'WARNING', 'ERROR')):
                    print(line)
            if result.returncode:
                print(result.stdout)
        raise SystemExit(result.returncode)

if __name__ == '__main__':
    main()
