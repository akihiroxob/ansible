"""Check an independent public-key SSH login without modifying the controller."""

import argparse
from pathlib import Path
import re
import subprocess
import sys


def build_command(host, port, user, identity_file, connect_timeout):
    return [
        "ssh",
        "-F", "/dev/null",
        "-T",
        "-v",
        "-S", "none",
        "-o", "ControlMaster=no",
        "-o", "ControlPersist=no",
        "-o", "BatchMode=yes",
        "-o", "PreferredAuthentications=publickey",
        "-o", "PubkeyAuthentication=yes",
        "-o", "PasswordAuthentication=no",
        "-o", "KbdInteractiveAuthentication=no",
        "-o", "IdentitiesOnly=yes",
        "-o", "StrictHostKeyChecking=yes",
        "-o", "UpdateHostKeys=no",
        "-o", f"ConnectTimeout={connect_timeout}",
        "-p", str(port),
        "-l", user,
        "-i", str(Path(identity_file).expanduser()),
        "--", host, "id -un",
    ]


def verify_login(command, expected_user, timeout, require_server_key_only=False):
    result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0:
        raise RuntimeError(f"Fresh public-key SSH login failed: {result.stderr.strip()}")
    if result.stdout.strip() != expected_user:
        raise RuntimeError("SSH login returned an unexpected remote user or command output")
    if require_server_key_only:
        offered = re.findall(r"Authentications that can continue: ([^\r\n]+)", result.stderr)
        if not offered or any(methods.strip() != "publickey" for methods in offered):
            raise RuntimeError("Live SSH server did not offer exclusively public-key authentication")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True)
    parser.add_argument("--port", type=int, default=22)
    parser.add_argument("--user", required=True)
    parser.add_argument("--identity-file", required=True)
    parser.add_argument("--connect-timeout", type=int, default=10)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--server-policy", choices=("any", "key-only"), default="any")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or min(args.connect_timeout, args.timeout) <= 0:
        parser.error("Port and timeouts must be valid positive values")
    if not Path(args.identity_file).expanduser().is_file():
        parser.error("The controller private key file does not exist")
    try:
        verify_login(build_command(
            args.host, args.port, args.user, args.identity_file, args.connect_timeout
        ), args.user, args.timeout, args.server_policy == "key-only")
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        print(str(error), file=sys.stderr)
        return 1
    print("Fresh public-key-only SSH login verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
