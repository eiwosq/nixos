#!/usr/bin/env python3
"""Persistent per-application Sway floating rules, managed from Vicinae."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any, Iterator

TRANSIENT_TYPES = {
    "dialog", "utility", "toolbar", "splash", "tooltip", "notification",
    "menu", "dropdown_menu", "popup_menu", "combo", "dnd",
}
ACTIONS = ("Always tile", "Always float", "Reset to default")


def state_home() -> Path:
    base = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
    path = base / "sway"
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def rules_path() -> Path:
    return state_home() / "window-rules.json"


def load_rules() -> dict[str, Any]:
    try:
        data = json.loads(rules_path().read_text(encoding="utf-8"))
        if data.get("version") == 1 and isinstance(data.get("rules"), dict):
            return data
    except (OSError, ValueError, TypeError):
        pass
    return {"version": 1, "rules": {}}


def save_rules(data: dict[str, Any]) -> None:
    path = rules_path()
    temporary = path.with_suffix(".json.tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    os.chmod(path, 0o600)


def swaymsg(*args: str, check: bool = True) -> str:
    result = subprocess.run(
        ["swaymsg", *args],
        check=False,
        capture_output=True,
        text=True,
        timeout=5,
    )
    if check and result.returncode:
        raise RuntimeError(result.stderr.strip() or f"swaymsg exited {result.returncode}")
    return result.stdout.strip()


def get_tree() -> dict[str, Any]:
    return json.loads(swaymsg("-t", "get_tree", "-r"))


def walk(node: dict[str, Any]) -> Iterator[dict[str, Any]]:
    yield node
    for child in node.get("nodes", []) + node.get("floating_nodes", []):
        if isinstance(child, dict):
            yield from walk(child)


def focused_container(tree: dict[str, Any]) -> dict[str, Any] | None:
    return next((node for node in walk(tree) if node.get("focused")), None)


def identity(
    container: dict[str, Any], *, include_instance: bool = False
) -> tuple[str, dict[str, str]] | None:
    app_id = container.get("app_id")
    if isinstance(app_id, str) and app_id.strip():
        return "wayland:" + app_id, {"kind": "wayland", "app_id": app_id}

    properties = container.get("window_properties") or {}
    klass = properties.get("class")
    instance = properties.get("instance") or ""
    if isinstance(klass, str) and klass.strip():
        key = "xwayland:" + klass
        descriptor = {"kind": "xwayland", "class": klass}
        if include_instance and str(instance).strip():
            instance = str(instance)
            key += ":" + instance
            descriptor["instance"] = instance
        return key, descriptor
    return None


def needs_instance_disambiguation(
    tree: dict[str, Any], container: dict[str, Any]
) -> bool:
    matched = identity(container)
    if not matched or matched[1]["kind"] != "xwayland":
        return False
    properties = container.get("window_properties") or {}
    current_instance = str(properties.get("instance") or "").strip()
    if not current_instance:
        return False
    klass = matched[1]["class"]
    instances = set()
    for candidate in walk(tree):
        if not eligible(candidate):
            continue
        candidate_properties = candidate.get("window_properties") or {}
        if candidate_properties.get("class") == klass:
            instance = str(candidate_properties.get("instance") or "").strip()
            if instance:
                instances.add(instance)
    return len(instances) > 1


def matching_rule(
    container: dict[str, Any], rules: dict[str, Any]
) -> dict[str, Any] | None:
    specific = identity(container, include_instance=True)
    if specific:
        rule = rules.get(specific[0])
        if isinstance(rule, dict):
            return rule
    base = identity(container)
    if base:
        rule = rules.get(base[0])
        if isinstance(rule, dict):
            return rule
    return None


def is_transient(container: dict[str, Any]) -> bool:
    properties = container.get("window_properties") or {}
    window_type = container.get("window_type") or properties.get("window_type")
    if isinstance(window_type, list):
        types = {str(item).lower() for item in window_type}
    elif window_type:
        types = {str(window_type).lower()}
    else:
        types = set()
    role = str(properties.get("role") or container.get("role") or "").lower()
    return (
        bool(types & TRANSIENT_TYPES)
        or bool(properties.get("transient_for") or container.get("transient_for"))
        or any(value in role for value in ("dialog", "popup", "pop-up", "tooltip", "notification"))
    )


def eligible(container: dict[str, Any]) -> bool:
    return (
        container.get("type") == "con"
        and container.get("id") is not None
        and identity(container) is not None
        and not is_transient(container)
    )


def apply(container_id: int, mode: str) -> None:
    if mode not in {"tile", "float"}:
        raise ValueError(f"unsupported window mode: {mode}")
    command = "enable" if mode == "float" else "disable"
    swaymsg("-q", f"[con_id={int(container_id)}] floating {command}")


def store_rule(
    container: dict[str, Any], action: str, *, include_instance: bool = False
) -> str:
    matched = identity(container, include_instance=include_instance)
    if not matched:
        raise RuntimeError("The focused window has no stable app_id or XWayland class")
    key, descriptor = matched
    with (state_home() / "window-rules.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = load_rules()
        if action == "Always tile":
            data["rules"][key] = {"mode": "tile", "identity": descriptor}
            save_rules(data)
            mode = "tile"
        elif action == "Always float":
            data["rules"][key] = {"mode": "float", "identity": descriptor}
            save_rules(data)
            mode = "float"
        elif action == "Reset to default":
            data["rules"].pop(key, None)
            save_rules(data)
            mode = "tile"
        else:
            raise ValueError("unknown window behavior action")
    apply(int(container["id"]), mode)
    return f"{descriptor['kind']} {descriptor.get('app_id') or descriptor.get('class')} → {mode}"


def menu() -> int:
    tree = get_tree()
    container = focused_container(tree)
    if container is None or not eligible(container):
        print("Focused container is not a normal application window", file=sys.stderr)
        return 2
    include_instance = needs_instance_disambiguation(tree, container)
    matched = identity(container, include_instance=include_instance)
    assert matched is not None
    _, descriptor = matched
    if descriptor["kind"] == "wayland":
        title = descriptor["app_id"]
    else:
        title = descriptor["class"]
        if descriptor.get("instance"):
            title += " (" + descriptor["instance"] + ")"
    result = subprocess.run(
        ["vicinae", "dmenu", "--placeholder", "Window behavior: " + title],
        input="\n".join(ACTIONS) + "\n",
        capture_output=True,
        text=True,
        check=False,
        timeout=300,
    )
    action = result.stdout.strip()
    if result.returncode or action not in ACTIONS:
        return 0
    print(store_rule(container, action, include_instance=include_instance))
    return 0


def apply_event(container: dict[str, Any]) -> None:
    if not eligible(container):
        return
    rule = matching_rule(container, load_rules()["rules"])
    if rule is None:
        return
    mode = rule.get("mode")
    if mode in {"tile", "float"}:
        try:
            apply(int(container["id"]), mode)
        except (OSError, RuntimeError, ValueError) as error:
            print(f"window rule: {error}", file=sys.stderr)


def watch() -> int:
    process = subprocess.Popen(
        ["swaymsg", "-m", "-t", "subscribe", '["window"]'],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        bufsize=1,
    )
    assert process.stdout is not None
    try:
        for line in process.stdout:
            try:
                event = json.loads(line)
                if event.get("change") == "new" and isinstance(event.get("container"), dict):
                    apply_event(event["container"])
            except (ValueError, OSError, RuntimeError, TypeError) as error:
                print(f"window rule event: {error}", file=sys.stderr)
    finally:
        process.terminate()
        process.wait(timeout=3)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["menu", "watch", "list"])
    args = parser.parse_args()
    if args.action == "menu":
        return menu()
    if args.action == "watch":
        return watch()
    print(json.dumps(load_rules(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
