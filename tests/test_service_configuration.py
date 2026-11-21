"""Render the actual role variables and shared unit without contacting a host."""

from pathlib import Path
import unittest

from ansible.parsing.dataloader import DataLoader
from ansible.template import Templar
import yaml


ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return yaml.safe_load((ROOT / path).read_text())


def render_service(component, overrides=None):
    variables = load("roles/compass_service/defaults/main.yml")
    variables.update(load(f"roles/compass_{component}/defaults/main.yml"))
    variables.update(overrides or {})
    deployment = load(f"roles/compass_{component}/tasks/deploy.yml")
    variables.update(deployment[-1]["vars"])
    templar = Templar(loader=DataLoader(), variables=variables)
    config = templar.template(variables["compass_service_config"])
    unit = templar.template(
        (ROOT / "roles/compass_service/templates/compass.service.j2").read_text()
    )
    return config, unit


class ServiceConfigurationTest(unittest.TestCase):
    def test_orchestrator_keeps_existing_paths_and_config(self):
        workspace = {"workspaceId": "workspace-1", "tokenEnv": "RUNTIME_TOKEN"}
        config, unit = render_service(
            "orchestrator",
            {"compass_orchestrator_config": {"workspaces": [workspace], "roles": {}}},
        )
        self.assertEqual(config["workspaces"], [workspace])
        self.assertEqual(config["stateDir"], "/home/compass/.local/state/compass-orchestrator")
        self.assertIn("User=compass\n", unit)
        self.assertIn("/home/compass/compass/orchestrator/src/main.ts", unit)
        self.assertIn("--config /home/compass/.config/compass/orchestrator.json", unit)
        self.assertNotIn("ralph", unit)

    def test_ralph_separates_working_repository_from_runtime(self):
        roles = {
            "worker": {"tokenEnv": "WORKER_TOKEN", "agentProvider": "claude"},
            "reviewer": {"tokenEnv": "REVIEWER_TOKEN", "agentProvider": "codex"},
        }
        config, unit = render_service(
            "ralph", {"compass_ralph_config": {"projectId": "project-1", "roles": roles}}
        )
        self.assertEqual(config["roles"], roles)
        self.assertEqual(config["projectRoot"], "/home/compass-ralph/projects/project")
        self.assertEqual(config["serverUrl"], "https://compass.akihiro-ob.workers.dev")
        self.assertIn("WorkingDirectory=/home/compass-ralph/projects/project\n", unit)
        self.assertIn("/home/compass-ralph/compass/ralph/bin/ralph run auto", unit)
        self.assertIn("KillMode=mixed\n", unit)
        self.assertNotIn("tsx", unit)
        self.assertNotIn("WORKER_TOKEN", unit)

    def test_custom_ralph_paths_mode_and_stop_timeout(self):
        config, unit = render_service(
            "ralph",
            {
                "compass_ralph_user": "runner",
                "compass_ralph_home": "/srv/runner",
                "compass_ralph_project_root": "/srv/work/project",
                "compass_ralph_mode": "worker",
                "compass_ralph_stop_timeout": 7200,
                "compass_ralph_config": {"projectRoot": "/ignored", "projectId": "p1"},
            },
        )
        self.assertEqual(config["projectRoot"], "/srv/work/project")
        self.assertIn("User=runner\n", unit)
        self.assertIn("/srv/runner/compass/ralph/bin/ralph run worker", unit)
        self.assertIn("TimeoutStopSec=7200\n", unit)

    def test_custom_orchestrator_settings_survive_shared_role(self):
        config, unit = render_service(
            "orchestrator",
            {
                "compass_orchestrator_user": "direction",
                "compass_orchestrator_home": "/srv/direction",
                "compass_orchestrator_source": "/srv/source/compass",
                "compass_orchestrator_server_url": "https://example.test",
                "compass_orchestrator_config": {"maxConcurrent": 4},
            },
        )
        self.assertEqual(config["maxConcurrent"], 4)
        self.assertEqual(config["serverUrl"], "https://example.test")
        self.assertIn("WorkingDirectory=/srv/source/compass\n", unit)
        self.assertIn("User=direction\n", unit)


if __name__ == "__main__":
    unittest.main()
