"""Test independent SSH probes and server policy handling without remote access."""

import importlib.util
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from ansible.parsing.dataloader import DataLoader
from ansible.template import Templar
import yaml


ROOT = Path(__file__).resolve().parents[1]
FILES = ROOT / "roles/ssh_password_hardening/files"


def load_module(name):
    spec = importlib.util.spec_from_file_location(name, FILES / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PROBE = load_module("verify_ssh_key")
INSPECT = load_module("inspect_ssh_config")


class KeyProbeTest(unittest.TestCase):
    def test_probe_disables_multiplexing_and_password_fallback(self):
        command = PROBE.build_command("192.0.2.1", 2222, "runner", "/tmp/key", 10)
        self.assertEqual(command[command.index("-F") + 1], "/dev/null")
        self.assertEqual(command[command.index("-S") + 1], "none")
        for option in (
            "ControlMaster=no", "ControlPersist=no", "BatchMode=yes",
            "PreferredAuthentications=publickey", "PubkeyAuthentication=yes",
            "PasswordAuthentication=no", "KbdInteractiveAuthentication=no",
            "IdentitiesOnly=yes", "StrictHostKeyChecking=yes",
        ):
            self.assertIn(option, command)
        self.assertEqual(command[-3:], ["--", "192.0.2.1", "id -un"])

    def test_login_success_requires_the_expected_remote_user(self):
        with patch.object(PROBE.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, "runner\n", "")
            PROBE.verify_login(["ssh"], "runner", 30)
            self.assertEqual(run.call_args.kwargs["timeout"], 30)

    def test_failed_login_aborts(self):
        with patch.object(PROBE.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 255, "", "Permission denied")
            with self.assertRaisesRegex(RuntimeError, "Permission denied"):
                PROBE.verify_login(["ssh"], "runner", 30)

    def test_wrong_remote_user_aborts(self):
        with patch.object(PROBE.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, "root\n", "")
            with self.assertRaisesRegex(RuntimeError, "unexpected remote user"):
                PROBE.verify_login(["ssh"], "runner", 30)

    def test_timeout_is_not_treated_as_success(self):
        with patch.object(PROBE.subprocess, "run", side_effect=subprocess.TimeoutExpired("ssh", 30)):
            with self.assertRaises(subprocess.TimeoutExpired):
                PROBE.verify_login(["ssh"], "runner", 30)

    def test_post_reload_check_accepts_live_key_only_policy(self):
        with patch.object(PROBE.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess(
                [], 0, "runner\n", "debug1: Authentications that can continue: publickey\n"
            )
            PROBE.verify_login(["ssh"], "runner", 30, require_server_key_only=True)

    def test_post_reload_check_rejects_live_password_fallback(self):
        with patch.object(PROBE.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess(
                [], 0, "runner\n", "debug1: Authentications that can continue: publickey,password\n"
            )
            with self.assertRaisesRegex(RuntimeError, "exclusively public-key"):
                PROBE.verify_login(["ssh"], "runner", 30, require_server_key_only=True)

    def test_post_reload_check_requires_server_authentication_evidence(self):
        with patch.object(PROBE.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, "runner\n", "")
            with self.assertRaisesRegex(RuntimeError, "exclusively public-key"):
                PROBE.verify_login(["ssh"], "runner", 30, require_server_key_only=True)


class ConfigurationInspectionTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root / "sshd_config"

    def test_comments_and_plain_includes_are_accepted(self):
        self.config.write_text('Include "policy.conf" # optional comment\n# Match User root\n')
        (self.root / "policy.conf").write_text("PasswordAuthentication yes\n")
        INSPECT.inspect_config(self.config, self.root)

    def test_match_in_nested_wildcard_include_is_rejected(self):
        self.config.write_text("Include *.conf\n")
        (self.root / "policy.conf").write_text("Include nested/policy\n")
        (self.root / "nested").mkdir()
        (self.root / "nested/policy").write_text("Match User other\n PasswordAuthentication yes\n")
        with self.assertRaisesRegex(ValueError, "Conditional SSH policy"):
            INSPECT.inspect_config(self.config, self.root)

    def test_match_with_equals_separator_is_rejected(self):
        self.config.write_text("Match=User other\n")
        with self.assertRaisesRegex(ValueError, "Conditional SSH policy"):
            INSPECT.inspect_config(self.config, self.root)

    def test_recursive_include_aborts(self):
        self.config.write_text("Include sshd_config\n")
        with self.assertRaisesRegex(ValueError, "Recursive SSH Include"):
            INSPECT.inspect_config(self.config, self.root)

    @unittest.skipUnless(Path("/usr/sbin/sshd").exists() and shutil.which("ssh-keygen"), "OpenSSH tools required")
    def test_real_sshd_parser_accepts_policy_and_overrides_later_includes(self):
        host_key = self.root / "host_key"
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(host_key)],
            check=True, capture_output=True,
        )
        tasks = yaml.safe_load((ROOT / "roles/ssh_password_hardening/tasks/harden.yml").read_text())
        transaction = next(task for task in tasks if "rescue" in task)
        policy = transaction["block"][0]["ansible.builtin.blockinfile"]["block"]
        included = self.root / "cloud.conf"
        included.write_text("PasswordAuthentication yes\nKbdInteractiveAuthentication yes\n")
        self.config.write_text(policy + f"\nHostKey {host_key}\nInclude {included}\n")
        subprocess.run(["/usr/sbin/sshd", "-t", "-f", str(self.config)], check=True, capture_output=True)
        result = subprocess.run(
            ["/usr/sbin/sshd", "-T", "-f", str(self.config)],
            check=True, capture_output=True, text=True,
        )
        for expected in (
            "passwordauthentication no", "kbdinteractiveauthentication no",
            "pubkeyauthentication yes", "authenticationmethods publickey",
        ):
            self.assertIn(expected, result.stdout.splitlines())
        context_task = next(
            task for task in transaction["block"]
            if "-C" in task.get("ansible.builtin.command", {}).get("argv", [])
        )
        context = Templar(loader=DataLoader(), variables={
            "ansible_facts": {
                "user_id": "runner",
                "env": {"SSH_CONNECTION": "192.0.2.1 12345 192.0.2.2 22"},
            },
        }).template(context_task["ansible.builtin.command"]["argv"][-1])
        subprocess.run(
            ["/usr/sbin/sshd", "-T", "-f", str(self.config), "-C", context],
            check=True, capture_output=True,
        )


if __name__ == "__main__":
    unittest.main()
