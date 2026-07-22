#!/usr/bin/env python3
"""Registry and lifecycle helper for Federate peer agents."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
REGISTRY_PATH = SKILL_DIR / "agents" / "peers.json"


def load_registry(path=REGISTRY_PATH):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError("could not load peer registry %s: %s" % (path, exc))
    if data.get("version") != 1:
        raise ValueError("unsupported peer registry version")
    if not isinstance(data.get("peers"), dict) or not isinstance(data.get("presets"), dict):
        raise ValueError("peer registry must contain peers and presets objects")
    return data


def get_peer(registry, peer_id):
    try:
        peer = registry["peers"][peer_id]
    except KeyError:
        raise ValueError("unknown peer %r" % peer_id)
    if not isinstance(peer, dict):
        raise ValueError("peer %r must be an object" % peer_id)
    return peer


def resolve_peers(registry, preset="default", selected=None):
    if selected is not None:
        peer_ids = list(selected)
    else:
        try:
            peer_ids = list(registry["presets"][preset])
        except KeyError:
            raise ValueError("unknown peer preset %r" % preset)
    seen = set()
    resolved = []
    for peer_id in peer_ids:
        get_peer(registry, peer_id)
        if peer_id not in seen:
            seen.add(peer_id)
            resolved.append(peer_id)
    return resolved


def read_dotenv_value(path, key):
    path = Path(path)
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        name, separator, value = line.partition("=")
        if not separator or name.strip() != key:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        return value
    return None


def _dotenv_render(key, value):
    if "\n" in value or "\r" in value:
        raise ValueError("secret values may not contain newlines")
    if re.fullmatch(r"[A-Za-z0-9_./:+-]+", value):
        return "%s=%s" % (key, value)
    return "%s=%s" % (key, json.dumps(value))


def upsert_dotenv_secret(path, key, value):
    if not value:
        raise ValueError("secret value is empty")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        lines = []
    key_pattern = re.compile(r"^\s*(?:export\s+)?%s\s*=" % re.escape(key))
    kept = [line for line in lines if not key_pattern.match(line)]
    kept.append(_dotenv_render(key, value))
    content = "\n".join(kept) + "\n"

    file_descriptor, temporary_name = tempfile.mkstemp(prefix=".env.", dir=str(path.parent))
    try:
        os.fchmod(file_descriptor, 0o600)
        with os.fdopen(file_descriptor, "w", encoding="utf-8") as handle:
            handle.write(content)
        os.replace(temporary_name, str(path))
        os.chmod(str(path), 0o600)
    except Exception:
        try:
            os.close(file_descriptor)
        except OSError:
            pass
        try:
            os.unlink(temporary_name)
        except OSError:
            pass
        raise


def hermes_home():
    return Path(os.environ.get("HERMES_HOME", str(Path.home() / ".hermes"))).expanduser()


def run_checked(command):
    result = subprocess.run(command, text=True, capture_output=True, check=False)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "command failed").strip()
        raise ValueError("command failed (%s): %s" % (" ".join(command), detail))
    return result


def credential_for_setup(peer, env_file, target_env):
    key = peer.get("credential_env")
    if not key:
        return None, None
    if env_file is not None:
        value = read_dotenv_value(env_file, key)
        if not value:
            raise ValueError("%s was not found in env file %s" % (key, env_file))
        return key, value
    value = os.environ.get(key) or read_dotenv_value(target_env, key)
    if not value:
        raise ValueError(
            "%s is required; export it or pass --env-file without putting the key on the command line"
            % key
        )
    return key, value


def peer_prompt_paths(peer):
    prompt = peer.get("prompt")
    if not isinstance(prompt, str) or not prompt:
        raise ValueError("peer is missing a prompt path")
    knowledge = peer.get("knowledge", [])
    if not isinstance(knowledge, list) or not all(
        isinstance(path, str) and path for path in knowledge
    ):
        raise ValueError("peer knowledge must be a list of paths")
    return [SKILL_DIR / prompt] + [SKILL_DIR / path for path in knowledge]


def compose_peer_prompt(peer):
    parts = []
    for source in peer_prompt_paths(peer):
        if not source.is_file():
            raise ValueError("peer prompt or knowledge not found: %s" % source)
        parts.append(source.read_bytes().rstrip())
    return b"\n\n---\n\n".join(parts) + b"\n"


def write_private_prompt(content, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=".SOUL.", dir=str(destination.parent))
    try:
        with os.fdopen(descriptor, "wb") as target:
            target.write(content)
        os.chmod(temporary_name, 0o644)
        os.replace(temporary_name, str(destination))
    except Exception:
        try:
            os.close(descriptor)
        except OSError:
            pass
        try:
            os.unlink(temporary_name)
        except OSError:
            pass
        raise


def setup_peer(peer_id, peer, env_file=None):
    if peer.get("runtime") != "hermes-profile":
        raise ValueError("peer %r does not require managed setup" % peer_id)
    hermes = shutil.which("hermes")
    if not hermes:
        raise ValueError("hermes executable not found; install Hermes before setting up %s" % peer_id)

    profile = peer.get("profile")
    if not profile:
        raise ValueError("peer %r is missing a Hermes profile" % peer_id)
    profile_home = hermes_home() / "profiles" / profile
    target_env = profile_home / ".env"
    credential_key, credential_value = credential_for_setup(peer, env_file, target_env)

    show = subprocess.run(
        [hermes, "profile", "show", profile],
        text=True,
        capture_output=True,
        check=False,
    )
    if show.returncode != 0:
        command = [hermes, "profile", "create", profile, "--no-skills"]
        description = peer.get("description")
        if description:
            command.extend(["--description", description])
        run_checked(command)

    profile_home.mkdir(parents=True, exist_ok=True)
    if credential_key:
        upsert_dotenv_secret(target_env, credential_key, credential_value)

    prompt_content = compose_peer_prompt(peer)
    write_private_prompt(prompt_content, profile_home / "SOUL.md")

    configuration = [
        ("model.provider", peer.get("provider")),
        ("model.default", peer.get("model")),
        ("model.context_length", peer.get("context_length")),
        ("agent.reasoning_effort", peer.get("reasoning_effort")),
    ]
    for key, value in configuration:
        if value is not None:
            run_checked([hermes, "-p", profile, "config", "set", key, str(value)])

    if not shutil.which(peer.get("executable", peer_id)):
        run_checked([hermes, "profile", "alias", profile, "--name", peer_id])

    print("SETUP %s" % peer_id)
    print("PROFILE %s" % profile_home)
    print("MODEL %s/%s" % (peer.get("provider"), peer.get("model")))
    if credential_key:
        print("CREDENTIAL %s configured" % credential_key)
    return 0


def doctor_peer(peer_id, peer):
    if peer.get("runtime") != "hermes-profile":
        raise ValueError("peer %r does not have a managed profile to diagnose" % peer_id)
    problems = []
    hermes = shutil.which("hermes")
    if not hermes:
        problems.append("hermes executable is missing")
    executable = peer.get("executable", peer_id)
    if not shutil.which(executable):
        problems.append("peer executable %r is missing" % executable)

    profile = peer.get("profile")
    profile_home = hermes_home() / "profiles" / profile
    if hermes:
        show = subprocess.run(
            [hermes, "profile", "show", profile],
            text=True,
            capture_output=True,
            check=False,
        )
        if show.returncode != 0:
            problems.append("Hermes profile %r is missing" % profile)
        else:
            details = (show.stdout or "") + (show.stderr or "")
            expected_model = peer.get("model")
            expected_provider = peer.get("provider")
            if expected_model and expected_model not in details:
                problems.append("profile model is not %s" % expected_model)
            if expected_provider and expected_provider not in details:
                problems.append("profile provider is not %s" % expected_provider)

    prompt_target = profile_home / "SOUL.md"
    try:
        prompt_content = compose_peer_prompt(peer)
    except ValueError as exc:
        problems.append(str(exc))
    else:
        if not prompt_target.is_file():
            problems.append("specialist prompt and knowledge are missing")
        elif prompt_content != prompt_target.read_bytes():
            problems.append("specialist prompt differs from the registered prompt and knowledge")

    credential_key = peer.get("credential_env")
    if credential_key and not (
        read_dotenv_value(profile_home / ".env", credential_key)
        or os.environ.get(credential_key)
    ):
        problems.append("%s is not configured for the profile" % credential_key)

    if problems:
        raise ValueError("doctor failed for %s: %s" % (peer_id, "; ".join(problems)))
    print("OK %s" % peer_id)
    print("PROFILE %s" % profile_home)
    print("MODEL %s/%s" % (peer.get("provider"), peer.get("model")))
    print("PROMPT + %d knowledge pack(s) registered" % len(peer.get("knowledge", [])))
    if credential_key:
        print("CREDENTIAL %s configured" % credential_key)
    return 0


def remove_peer(peer_id, peer, confirmed=False):
    if not confirmed:
        raise ValueError("remove is destructive; rerun with --yes to delete the managed profile")
    if peer.get("runtime") != "hermes-profile":
        raise ValueError("peer %r does not have a managed profile to remove" % peer_id)
    hermes = shutil.which("hermes")
    if not hermes:
        raise ValueError("hermes executable not found")
    profile = peer.get("profile")
    show = subprocess.run(
        [hermes, "profile", "show", profile],
        text=True,
        capture_output=True,
        check=False,
    )
    if show.returncode != 0:
        print("ABSENT %s" % peer_id)
        return 0
    run_checked([hermes, "profile", "delete", "-y", profile])
    print("REMOVED %s" % peer_id)
    return 0


def emit_field(peer, field):
    if field not in peer:
        return 1
    value = peer[field]
    if isinstance(value, bool):
        print("true" if value else "false")
    elif isinstance(value, (dict, list)):
        print(json.dumps(value, separators=(",", ":")))
    else:
        print(value)
    return 0


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    resolve = subparsers.add_parser("resolve", help="resolve a named peer preset")
    resolve.add_argument("--preset", default="default")

    field = subparsers.add_parser("field", help="print one registry field")
    field.add_argument("peer")
    field.add_argument("name")

    subparsers.add_parser("list", help="list configured peers and presets")

    setup = subparsers.add_parser("setup", help="set up a managed specialist peer")
    setup.add_argument("peer")
    setup.add_argument("--env-file", type=Path)

    doctor = subparsers.add_parser("doctor", help="validate a managed specialist peer")
    doctor.add_argument("peer")

    remove = subparsers.add_parser("remove", help="remove a managed specialist profile")
    remove.add_argument("peer")
    remove.add_argument("--yes", action="store_true")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        registry = load_registry()
        if args.command == "resolve":
            for peer_id in resolve_peers(registry, preset=args.preset):
                print(peer_id)
            return 0
        if args.command == "field":
            return emit_field(get_peer(registry, args.peer), args.name)
        if args.command == "list":
            preset_members = {
                peer: sorted(name for name, members in registry["presets"].items() if peer in members)
                for peer in registry["peers"]
            }
            for peer_id, peer in registry["peers"].items():
                print("%s\t%s\t%s" % (
                    peer_id,
                    peer.get("display_name", peer_id),
                    ",".join(preset_members[peer_id]) or "-",
                ))
            return 0
        if args.command == "setup":
            return setup_peer(
                args.peer,
                get_peer(registry, args.peer),
                env_file=args.env_file,
            )
        if args.command == "doctor":
            return doctor_peer(args.peer, get_peer(registry, args.peer))
        if args.command == "remove":
            return remove_peer(
                args.peer,
                get_peer(registry, args.peer),
                confirmed=args.yes,
            )
    except ValueError as exc:
        parser.error(str(exc))
    return 2


if __name__ == "__main__":
    sys.exit(main())
