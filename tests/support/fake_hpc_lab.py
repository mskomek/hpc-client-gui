"""Run a disposable fake HPC login node for hands-on GUI testing.

    python tests/support/fake_hpc_lab.py [--port 2222] [--mfa CODE] [--write-profile]

The server listens on 127.0.0.1 only. It serves SFTP from a throwaway
folder, answers Slurm commands with fixtures, and answers the reviewed
``showquota --json`` quota backend. It is not a TRUBA imitation: TRUBA
publishes no quota command format. ``--write-profile`` adds a
"fake-hpc-lab" profile (quota enabled) to the current user's GUI config.
Stop with Ctrl+C.
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
import time
from pathlib import Path

_TESTS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_TESTS), str(_TESTS.parent / "src")]

from support.mock_ssh_server import (  # noqa: E402
    MOCK_PASSWORD, MOCK_USERNAME, MockSSHServer, _MockShell,
)

_QUOTA = (_TESTS / "fixtures/quota/nersc/showquota.json").read_text(encoding="utf-8")


def lab_profile(port: int) -> dict:
    return {
        "name": "fake-hpc-lab", "host": "127.0.0.1", "port": port,
        "username": MOCK_USERNAME, "key_path": "", "host_key_policy": "accept-new",
        "provider_template": {"profile_id": "fake-hpc-lab", "quota_sources": [
            {"id": "scratch", "enabled": True, "consent": True, "scope": "user",
             "subject_template": "{user}", "backend_id": "nersc-showquota-json",
             "command_template": "showquota --json"}]},
    }


def _install_quota_responder() -> None:
    original = _MockShell.respond

    def respond(shell, command):
        if command == "showquota --json":
            return 0, _QUOTA, ""
        return original(shell, command)

    _MockShell.respond = respond


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=2222)
    parser.add_argument("--mfa", default=None, help="require this keyboard-interactive code")
    parser.add_argument("--write-profile", action="store_true")
    args = parser.parse_args(argv)
    _install_quota_responder()
    root = Path(tempfile.mkdtemp(prefix="fake-hpc-lab-"))
    (root / "README.txt").write_text("fake HPC lab home\n", encoding="utf-8")
    (root / "job.sh").write_text("#!/bin/bash\n#SBATCH -J lab\necho lab\n", encoding="utf-8")
    try:
        with MockSSHServer(root, port=args.port, keyboard_interactive_response=args.mfa) as server:
            if args.write_profile:
                from hpc_gui.config import storage
                storage.upsert_profile(lab_profile(server.port))
            print(f"fake HPC lab: ssh {MOCK_USERNAME}@127.0.0.1 -p {server.port}")
            print(f"password: {MOCK_PASSWORD}" + (f"   MFA code: {args.mfa}" if args.mfa else ""))
            print(f"remote root: {root}")
            print("profile written" if args.write_profile else "use --write-profile to add the GUI profile")
            print("Ctrl+C to stop", flush=True)
            while True:
                time.sleep(1)
    except KeyboardInterrupt:
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
