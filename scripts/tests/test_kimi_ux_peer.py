#!/usr/bin/env python3
"""Coverage for the registry-backed Kimi UX specialist peer."""

from __future__ import annotations

import importlib.util
import json
import os
import sqlite3
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
AGENT_SCRIPT = ROOT / "scripts" / "fed_agent.py"
READ_SCRIPT = ROOT / "scripts" / "fed_read.py"
INSTALLER = ROOT / "install.sh"
REGISTRY = ROOT / "agents" / "peers.json"
KNOWLEDGE = ROOT / "agents" / "knowledge" / "marketta-product-design.md"


def load_agent_module():
    spec = importlib.util.spec_from_file_location("fed_agent", AGENT_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RegistryContractTests(unittest.TestCase):
    def test_ux_preset_registers_openrouter_kimi_k3_specialist(self):
        module = load_agent_module()
        registry = module.load_registry(REGISTRY)
        peer = module.get_peer(registry, "kimi-ux")

        self.assertEqual(
            module.resolve_peers(registry, preset="ux"),
            ["claude", "codex", "hermes", "kimi-ux"],
        )
        self.assertEqual(peer["runtime"], "hermes-profile")
        self.assertEqual(peer["reader"], "hermes")
        self.assertEqual(peer["profile"], "kimi-ux")
        self.assertEqual(peer["provider"], "openrouter")
        self.assertEqual(peer["model"], "moonshotai/kimi-k3")
        self.assertEqual(
            peer["knowledge"],
            ["agents/knowledge/marketta-product-design.md"],
        )
        self.assertFalse(peer["default"])

    def test_composed_soul_contains_core_role_and_marketta_manual(self):
        module = load_agent_module()
        peer = module.get_peer(module.load_registry(REGISTRY), "kimi-ux")

        prompt = module.compose_peer_prompt(peer).decode("utf-8")

        for required in (
            "Federated UX/UI Design Specialist",
            "Marketta Product Design Field Manual",
            "Owner Hub",
            "Operator console",
            "Client website",
            "headline fully legible within 900ms",
            "Never infer required validation",
            "Internal does not mean desktop-only",
        ):
            with self.subTest(required=required):
                self.assertIn(required, prompt)

    def test_knowledge_pack_carries_surface_gates_and_k3_riders(self):
        text = KNOWLEDGE.read_text(encoding="utf-8")

        for required in (
            "Is my marketing working?",
            "What do I do this week?",
            "tired operator at 2am",
            "whoa before they read a word",
            "null and zero",
            "WCAG 2.2 AA",
            "Muse",
            "Halo",
            "Flux",
            "Proof",
            "Mason",
            "targeted iteration",
        ):
            with self.subTest(required=required):
                self.assertIn(required, text)


class SetupLifecycleTests(unittest.TestCase):
    def make_fake_bin(self, root: Path) -> Path:
        fake_bin = root / "bin"
        fake_bin.mkdir()
        hermes = fake_bin / "hermes"
        hermes.write_text(
            """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$FAKE_HERMES_LOG"
if [ "$1 $2" = "profile show" ]; then
  profile="$3"
  if [ ! -d "$HERMES_HOME/profiles/$profile" ]; then exit 1; fi
  printf 'Profile: %s\\nModel:   moonshotai/kimi-k3 (openrouter)\\n' "$profile"
  exit 0
fi
if [ "$1 $2" = "profile create" ]; then
  mkdir -p "$HERMES_HOME/profiles/$3"
  exit 0
fi
if [ "$1 $2" = "profile alias" ]; then exit 0; fi
if [ "$1" = "-p" ] && [ "$3 $4" = "config set" ]; then exit 0; fi
exit 0
""",
            encoding="utf-8",
        )
        hermes.chmod(hermes.stat().st_mode | stat.S_IXUSR)
        alias = fake_bin / "kimi-ux"
        alias.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
        alias.chmod(alias.stat().st_mode | stat.S_IXUSR)
        return fake_bin

    def test_setup_writes_private_key_and_composed_soul_without_leaking_secret(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fake_bin = self.make_fake_bin(root)
            source_env = root / "source.env"
            secret = "synthetic-openrouter-secret"
            source_env.write_text(f"OPENROUTER_API_KEY={secret}\n", encoding="utf-8")
            env = dict(os.environ)
            env.update(
                {
                    "PATH": f"{fake_bin}{os.pathsep}{env['PATH']}",
                    "HERMES_HOME": str(root / ".hermes"),
                    "FAKE_HERMES_LOG": str(root / "hermes.log"),
                }
            )
            env.pop("OPENROUTER_API_KEY", None)

            result = subprocess.run(
                [sys.executable, str(AGENT_SCRIPT), "setup", "kimi-ux", "--env-file", str(source_env)],
                cwd=ROOT,
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            profile = root / ".hermes" / "profiles" / "kimi-ux"
            target_env = profile / ".env"
            module = load_agent_module()
            peer = module.get_peer(module.load_registry(REGISTRY), "kimi-ux")

            self.assertEqual(target_env.stat().st_mode & 0o777, 0o600)
            self.assertEqual(
                module.read_dotenv_value(target_env, "OPENROUTER_API_KEY"),
                secret,
            )
            self.assertEqual((profile / "SOUL.md").read_bytes(), module.compose_peer_prompt(peer))
            self.assertNotIn(secret, result.stdout + result.stderr + (root / "hermes.log").read_text())

            doctor = subprocess.run(
                [sys.executable, str(AGENT_SCRIPT), "doctor", "kimi-ux"],
                cwd=ROOT,
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(doctor.returncode, 0, doctor.stderr)


class ProfileReadTests(unittest.TestCase):
    def make_db(self, path: Path, nonce: str, reply: str):
        path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(path)
        con.execute(
            "CREATE TABLE messages (id INTEGER PRIMARY KEY, session_id TEXT, role TEXT, content TEXT, active INTEGER)"
        )
        con.executemany(
            "INSERT INTO messages VALUES (?, ?, ?, ?, ?)",
            [
                (1, "s1", "user", f"[[{nonce}]]\nbrief\n[[{nonce}]]", 1),
                (2, "s1", "assistant", reply, 1),
            ],
        )
        con.commit()
        con.close()

    def test_kimi_reader_uses_only_its_exact_profile_database(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            nonce = "FED-cafebabe-1111-2222-3333-cafebabecafe"
            self.make_db(home / ".hermes" / "state.db", nonce, "WRONG")
            profile_db = home / ".hermes" / "profiles" / "kimi-ux" / "state.db"
            self.make_db(profile_db, nonce, "RIGHT")
            receipts = home / "receipts"
            env = dict(os.environ, HOME=str(home))
            env.pop("HERMES_HOME", None)
            env.pop("FED_HERMES_STATE_DB", None)

            result = subprocess.run(
                [
                    sys.executable,
                    str(READ_SCRIPT),
                    "kimi-ux",
                    "--nonce",
                    nonce,
                    "--receipt-dir",
                    str(receipts),
                ],
                cwd=ROOT,
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "RIGHT")
            self.assertIn(str(profile_db), result.stderr)
            receipt = json.loads((receipts / "receipt_kimi-ux.json").read_text())
            self.assertEqual(receipt["agent"], "kimi-ux")
            self.assertEqual(receipt["source_path"], str(profile_db))


class InstallerPayloadTests(unittest.TestCase):
    def test_installer_copies_registry_lifecycle_and_knowledge_payload(self):
        with tempfile.TemporaryDirectory() as td:
            destination = Path(td) / "federate"
            env = dict(os.environ, FEDERATE_DEST=str(destination))
            result = subprocess.run(
                ["bash", str(INSTALLER)],
                cwd=ROOT,
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            for relative in (
                "agents/peers.json",
                "agents/prompts/kimi-ux.md",
                "agents/knowledge/marketta-product-design.md",
                "scripts/fed_agent.py",
                "scripts/tests/test_kimi_ux_peer.py",
            ):
                with self.subTest(relative=relative):
                    self.assertTrue((destination / relative).is_file())


if __name__ == "__main__":
    unittest.main(verbosity=2)
