#!/usr/bin/env python3
"""Hermetic coverage for fed_sessions.sh attach-command output."""

from __future__ import annotations

import json
import os
import re
import shlex
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "fed_sessions.sh"


FAKE_TMUX = r"""#!/usr/bin/env python3
import json
import os
import subprocess
import sys
from pathlib import Path

state_path = Path(os.environ["FAKE_TMUX_STATE"])
state = json.loads(state_path.read_text())

def save():
    state_path.write_text(json.dumps(state, indent=2, sort_keys=True))

def target(args):
    for i, arg in enumerate(args):
        if arg == "-t" and i + 1 < len(args):
            return args[i + 1]
    return None

def session(name):
    return state.setdefault("sessions", {}).setdefault(name, {"options": {}})

cmd = sys.argv[1] if len(sys.argv) > 1 else ""
args = sys.argv[2:]

if cmd in ("attach", "attach-session"):
    sentinel = os.environ.get("FAKE_TMUX_ATTACH_SENTINEL")
    if sentinel:
        Path(sentinel).write_text("attached\n")
    sys.exit(0)

if cmd == "start-server":
    sys.exit(0)

if cmd == "has-session":
    name = target(args)
    sys.exit(0 if name in state.get("sessions", {}) else 1)

if cmd == "new-session":
    name = None
    for i, arg in enumerate(args):
        if arg == "-s" and i + 1 < len(args):
            name = args[i + 1]
            break
    if not name or name in state.get("sessions", {}):
        sys.exit(1)
    state.setdefault("sessions", {})[name] = {"options": {}, "pane": "", "keys": []}
    state.setdefault("new_sessions", []).append(name)
    save()
    sys.exit(0)

if cmd == "set-option":
    name = target(args)
    key = args[-2]
    value = args[-1]
    session(name).setdefault("options", {})[key] = value
    save()
    sys.exit(0)

if cmd == "show-options":
    name = target(args)
    key = args[-1]
    value = state.get("sessions", {}).get(name, {}).get("options", {}).get(key, "")
    if value:
        print(value)
    sys.exit(0)

if cmd == "send-keys":
    name = target(args)
    keys = [arg for arg in args if arg not in ("-t", name)]
    session(name).setdefault("keys", []).extend(keys)
    save()
    if os.environ.get("FAKE_TMUX_EXECUTE_KEYS") == "1" and keys:
        completed = subprocess.run(["bash", "-c", keys[0]], check=False)
        sys.exit(completed.returncode)
    sys.exit(0)

if cmd == "display-message":
    name = target(args)
    attached = state.get("sessions", {}).get(name, {}).get("attached", 0)
    print(attached)
    sys.exit(0)

if cmd == "capture-pane":
    name = target(args)
    print(state.get("sessions", {}).get(name, {}).get("pane", ""))
    sys.exit(0)

if cmd == "list-sessions":
    for name in state.get("sessions", {}):
        print(name)
    sys.exit(0)

if cmd == "resize-window":
    sys.exit(0)

print(f"unexpected tmux command: {cmd}", file=sys.stderr)
sys.exit(2)
"""


DEFAULT_CMDS = {
    "claude": "IS_SANDBOX=1 claude --dangerously-skip-permissions",
    "codex": "codex --dangerously-bypass-approvals-and-sandbox",
    "hermes": "hermes --cli --yolo",
}

STRUCTURED_ENV_VARS = {
    "FED_CLAUDE_MODEL",
    "FED_CLAUDE_EFFORT",
    "FED_CODEX_MODEL",
    "FED_CODEX_EFFORT",
    "FED_HERMES_MODEL",
    "FED_HERMES_PROVIDER",
}
COMMAND_ENV_VARS = {
    "FED_CLAUDE_CMD",
    "FED_CODEX_CMD",
    "FED_HERMES_CMD",
}


def managed(agent: str) -> dict:
    return {
        "options": {
            "@federate_agent": agent,
            "@federate_ns": "fedtest",
            "@federate_root": "/repo",
            "@federate_cmd": DEFAULT_CMDS[agent],
        },
        "pane": "",
        "keys": [],
        "attached": 0,
    }


class FedSessionsAttachTests(unittest.TestCase):
    def run_sessions(
        self,
        *agents: str,
        executables: tuple[str, ...] = ("claude", "codex", "hermes"),
        state: dict | None = None,
        eval_stdout: bool = False,
        execute_keys: bool = False,
        env_overrides: dict[str, str] | None = None,
    ):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            state_path = tmp / "state.json"
            state_path.write_text(json.dumps(state or {"sessions": {}}))
            fake_bin = tmp / "bin"
            fake_bin.mkdir()
            fake_tmux = fake_bin / "tmux"
            fake_tmux.write_text(FAKE_TMUX)
            fake_tmux.chmod(fake_tmux.stat().st_mode | stat.S_IXUSR)
            for exe in executables:
                path = fake_bin / exe
                path.write_text("#!/usr/bin/env bash\nexit 0\n")
                path.chmod(path.stat().st_mode | stat.S_IXUSR)

            sentinel = tmp / "attached"
            env = os.environ.copy()
            for name in STRUCTURED_ENV_VARS | COMMAND_ENV_VARS:
                env.pop(name, None)
            env.update(
                {
                    "FAKE_TMUX_STATE": str(state_path),
                    "FAKE_TMUX_ATTACH_SENTINEL": str(sentinel),
                    "PATH": f"{fake_bin}{os.pathsep}/usr/bin:/bin:/usr/sbin:/sbin",
                    "FED_NS": "fedtest",
                    "FED_NS_ROOT": "/repo",
                }
            )
            if execute_keys:
                env["FAKE_TMUX_EXECUTE_KEYS"] = "1"
            if env_overrides:
                env.update(env_overrides)

            proc = subprocess.run(
                [str(SCRIPT), *agents],
                cwd=ROOT,
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            eval_proc = None
            if eval_stdout:
                eval_proc = subprocess.run(
                    ["bash", "-c", 'eval "$(cat)"'],
                    input=proc.stdout,
                    cwd=ROOT,
                    env=env,
                    text=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=False,
                )
            final_state = json.loads(state_path.read_text())
            return proc, final_state, eval_proc, sentinel.exists()

    def launched_command(self, state: dict, agent: str) -> str:
        matches = [
            session
            for session in state["sessions"].values()
            if session.get("options", {}).get("@federate_agent") == agent
            and session.get("keys")
        ]
        self.assertEqual(len(matches), 1, (agent, state))
        self.assertEqual(matches[0]["keys"][-1], "Enter")
        return matches[0]["keys"][0]

    def assignments(self, stdout: str) -> dict[str, str]:
        values = {}
        for line in stdout.splitlines():
            self.assertRegex(line, r"^[A-Za-z_][A-Za-z0-9_]*=", line)
            key, value = line.split("=", 1)
            values[key] = value
        return values

    def shell_value(self, value: str) -> str:
        parsed = shlex.split(value)
        self.assertEqual(len(parsed), 1, value)
        return parsed[0]

    def assert_attaches_match(self, values: dict[str, str], *agents: str):
        lines = list(values)
        for agent in agents:
            upper = agent.upper().replace("-", "_")
            session_key = f"{upper}_SESSION"
            attach_key = f"{upper}_ATTACH_CMD"
            self.assertIn(session_key, values)
            self.assertIn(attach_key, values)
            self.assertEqual(lines.index(attach_key), lines.index(session_key) + 1)
            self.assertEqual(
                self.shell_value(values[attach_key]),
                f"tmux attach-session -r -t {values[session_key]}",
            )

    def test_created_sessions_emit_eval_safe_attach_commands(self):
        proc, _state, eval_proc, attached = self.run_sessions(
            "claude",
            "codex",
            "hermes",
            eval_stdout=True,
        )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIsNotNone(eval_proc)
        self.assertEqual(eval_proc.returncode, 0, eval_proc.stderr)
        self.assertFalse(attached, "eval of stdout must not invoke tmux attach")
        self.assertIsNone(re.search(r"^tmux attach", proc.stdout, re.MULTILINE))
        values = self.assignments(proc.stdout)
        self.assert_attaches_match(values, "claude", "codex", "hermes")
        for agent in ("claude", "codex", "hermes"):
            self.assertIn(
                f"#   tmux attach-session -r -t {values[f'{agent.upper()}_SESSION']}",
                proc.stderr,
            )
        self.assertIn("# Attach commands to watch peers", proc.stderr)

    def test_ux_preset_adds_profile_backed_kimi_peer(self):
        proc, state, eval_proc, attached = self.run_sessions(
            executables=("claude", "codex", "hermes", "kimi-ux"),
            eval_stdout=True,
            env_overrides={"FED_PRESET": "ux"},
        )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIsNotNone(eval_proc)
        self.assertEqual(eval_proc.returncode, 0, eval_proc.stderr)
        self.assertFalse(attached)
        values = self.assignments(proc.stdout)
        self.assert_attaches_match(values, "claude", "codex", "hermes", "kimi-ux")
        self.assertEqual(
            self.launched_command(state, "kimi-ux"),
            "kimi-ux --cli --yolo",
        )

    def test_default_peer_set_does_not_include_optional_kimi_peer(self):
        proc, _state, _eval_proc, _attached = self.run_sessions(
            executables=("claude", "codex", "hermes", "kimi-ux"),
        )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        values = self.assignments(proc.stdout)
        self.assertNotIn("KIMI_UX_SESSION", values)

    def test_unknown_explicit_peer_fails_before_tmux_creation(self):
        proc, state, _eval_proc, _attached = self.run_sessions(
            "not-real",
            "claude",
        )

        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("unknown peer", proc.stderr)
        self.assertEqual(state["sessions"], {})

    def test_skipped_agent_gets_no_session_or_attach_command(self):
        proc, _state, _eval_proc, _attached = self.run_sessions(
            "claude",
            "codex",
            "hermes",
            executables=("claude", "codex"),
        )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        values = self.assignments(proc.stdout)
        self.assert_attaches_match(values, "claude", "codex")
        self.assertNotIn("HERMES_SESSION", values)
        self.assertNotIn("HERMES_ATTACH_CMD", values)
        self.assertNotIn("#   tmux attach-session -r -t fed-fedtest-hermes-", proc.stderr)

    def test_reused_sessions_emit_attach_commands_without_relaunch(self):
        state = {
            "sessions": {
                "fed-fedtest-claude-0": managed("claude"),
                "fed-fedtest-codex-0": managed("codex"),
            }
        }
        proc, final_state, _eval_proc, _attached = self.run_sessions(
            "claude",
            "codex",
            state=state,
        )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        values = self.assignments(proc.stdout)
        self.assert_attaches_match(values, "claude", "codex")
        self.assertEqual(final_state.get("new_sessions", []), [])
        self.assertEqual(final_state["sessions"]["fed-fedtest-claude-0"].get("keys", []), [])
        self.assertEqual(final_state["sessions"]["fed-fedtest-codex-0"].get("keys", []), [])

    def test_unset_structured_values_preserve_default_commands_exactly(self):
        proc, state, _eval_proc, _attached = self.run_sessions(
            "claude", "codex", "hermes"
        )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        for agent, expected in DEFAULT_CMDS.items():
            command = self.launched_command(state, agent)
            self.assertEqual(command, expected)
            session = next(
                value
                for value in state["sessions"].values()
                if value.get("options", {}).get("@federate_agent") == agent
            )
            self.assertEqual(session["options"]["@federate_cmd"], expected)

    def test_structured_values_build_each_agent_command(self):
        env = {
            "FED_CLAUDE_MODEL": "claude best",
            "FED_CLAUDE_EFFORT": "max",
            "FED_CODEX_MODEL": "gpt-5.6-codex",
            "FED_CODEX_EFFORT": "ultra",
            "FED_HERMES_MODEL": "hermes-4",
            "FED_HERMES_PROVIDER": "open router",
        }
        proc, state, _eval_proc, _attached = self.run_sessions(
            "claude", "codex", "hermes", env_overrides=env
        )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(
            shlex.split(self.launched_command(state, "claude")),
            [
                "IS_SANDBOX=1",
                "claude",
                "--dangerously-skip-permissions",
                "--model",
                "claude best",
                "--effort",
                "max",
            ],
        )
        self.assertEqual(
            shlex.split(self.launched_command(state, "codex")),
            [
                "codex",
                "--dangerously-bypass-approvals-and-sandbox",
                "-m",
                "gpt-5.6-codex",
                "-c",
                'model_reasoning_effort="ultra"',
            ],
        )
        self.assertEqual(
            shlex.split(self.launched_command(state, "hermes")),
            [
                "hermes",
                "--cli",
                "--yolo",
                "-m",
                "hermes-4",
                "--provider",
                "open router",
            ],
        )

    def test_full_command_overrides_are_opaque_and_total(self):
        overrides = {
            "claude": "env SPECIAL=1 claude-wrapper --existing 'literal value'",
            "codex": "codex-wrapper --existing \"literal value\"",
            "hermes": "hermes-wrapper --existing\\ value",
        }
        env = {
            "FED_CLAUDE_CMD": overrides["claude"],
            "FED_CODEX_CMD": overrides["codex"],
            "FED_HERMES_CMD": overrides["hermes"],
            "FED_CLAUDE_MODEL": "ignored\ninvalid",
            "FED_CLAUDE_EFFORT": "ignored",
            "FED_CODEX_MODEL": "ignored",
            "FED_CODEX_EFFORT": "ignored\tinvalid",
            "FED_HERMES_MODEL": "ignored",
            "FED_HERMES_PROVIDER": "ignored\x7finvalid",
        }
        proc, state, _eval_proc, _attached = self.run_sessions(
            "claude", "codex", "hermes", env_overrides=env
        )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        for agent, expected in overrides.items():
            self.assertEqual(self.launched_command(state, agent), expected)
            self.assertNotIn("ignored", self.launched_command(state, agent))

    def test_hostile_printable_values_are_single_arguments_and_not_executed(self):
        hostile = "quoted ' \" $(touch \"$FAKE_TMUX_ATTACH_SENTINEL\") ; `touch nope` $HOME \\ end"
        effort = 'ultra "quoted" \\ $(touch "$FAKE_TMUX_ATTACH_SENTINEL")'
        env = {
            "FED_CLAUDE_MODEL": hostile,
            "FED_CLAUDE_EFFORT": hostile,
            "FED_CODEX_MODEL": hostile,
            "FED_CODEX_EFFORT": effort,
            "FED_HERMES_MODEL": hostile,
            "FED_HERMES_PROVIDER": hostile,
        }
        proc, state, _eval_proc, attack_executed = self.run_sessions(
            "claude",
            "codex",
            "hermes",
            execute_keys=True,
            env_overrides=env,
        )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse(attack_executed, "structured values must not execute in the peer shell")
        claude_args = shlex.split(self.launched_command(state, "claude"))
        self.assertEqual(claude_args[-4:], ["--model", hostile, "--effort", hostile])
        codex_args = shlex.split(self.launched_command(state, "codex"))
        self.assertEqual(codex_args[-4:-2], ["-m", hostile])
        escaped_effort = effort.replace("\\", "\\\\").replace('"', '\\"')
        self.assertEqual(
            codex_args[-2:],
            ["-c", f'model_reasoning_effort="{escaped_effort}"'],
        )
        hermes_args = shlex.split(self.launched_command(state, "hermes"))
        self.assertEqual(hermes_args[-4:], ["-m", hostile, "--provider", hostile])

    def test_control_characters_in_structured_values_are_rejected(self):
        agent_for_var = {
            "FED_CLAUDE_MODEL": "claude",
            "FED_CLAUDE_EFFORT": "claude",
            "FED_CODEX_MODEL": "codex",
            "FED_CODEX_EFFORT": "codex",
            "FED_HERMES_MODEL": "hermes",
            "FED_HERMES_PROVIDER": "hermes",
        }
        cases = [(name, "before\nafter") for name in sorted(STRUCTURED_ENV_VARS)]
        cases.extend(
            [
                ("FED_CLAUDE_MODEL", "before\tafter"),
                ("FED_CODEX_EFFORT", "before\x7fafter"),
            ]
        )
        for name, value in cases:
            with self.subTest(name=name, value=repr(value)):
                agent = agent_for_var[name]
                proc, state, _eval_proc, _attached = self.run_sessions(
                    agent, "claude" if agent != "claude" else "codex", env_overrides={name: value}
                )
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn(
                    f"ERROR: {name} must not contain control characters", proc.stderr
                )
                self.assignments(proc.stdout)
                self.assertEqual(state["sessions"], {})

    def test_model_change_prevents_managed_session_reuse(self):
        model_vars = {
            "claude": "FED_CLAUDE_MODEL",
            "codex": "FED_CODEX_MODEL",
            "hermes": "FED_HERMES_MODEL",
        }
        for changed_agent, model_var in model_vars.items():
            with self.subTest(agent=changed_agent):
                state = {
                    "sessions": {
                        f"fed-fedtest-{agent}-0": managed(agent)
                        for agent in ("claude", "codex", "hermes")
                    }
                }
                proc, final_state, _eval_proc, _attached = self.run_sessions(
                    "claude",
                    "codex",
                    "hermes",
                    state=state,
                    env_overrides={model_var: "new model"},
                )

                self.assertEqual(proc.returncode, 0, proc.stderr)
                old_name = f"fed-fedtest-{changed_agent}-0"
                new_name = f"fed-fedtest-{changed_agent}-1"
                self.assertEqual(final_state["sessions"][old_name]["keys"], [])
                self.assertIn(new_name, final_state["sessions"])
                self.assertIn("new model", final_state["sessions"][new_name]["options"]["@federate_cmd"])
                self.assertIn(
                    f"IGNORED {old_name}: managed session command changed",
                    proc.stderr,
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
