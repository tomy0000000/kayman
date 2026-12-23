#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Print a markdown list of direct dependency version changes between a base ref and HEAD."""

import re
import subprocess
import sys
import tomllib

import yaml


def git_show(ref: str, path: str) -> str:
    result = subprocess.run(
        ["git", "show", f"{ref}:{path}"], check=False, capture_output=True, text=True
    )
    return result.stdout if result.returncode == 0 else ""


def git_show_dir(ref: str, path: str) -> str:
    # `git show` on a directory prints a two-line header, then one name per line.
    names = git_show(ref, path).splitlines()[2:]
    return "\n".join(git_show(ref, f"{path}/{name}") for name in names)


def uv_versions(text: str) -> dict[str, str]:
    if not text:
        return {}
    packages = tomllib.loads(text).get("package", [])
    versions = {p["name"]: p["version"] for p in packages if "version" in p}
    root = next(p for p in packages if p.get("source", {}).get("virtual") == ".")
    direct = [d["name"] for d in root.get("dependencies", [])]
    for group in root.get("dev-dependencies", {}).values():
        direct += [d["name"] for d in group]
    return {name: versions[name] for name in direct if name in versions}


def pnpm_versions(text: str) -> dict[str, str]:
    versions = {}
    for doc in yaml.safe_load_all(text):
        importer = (doc or {}).get("importers", {}).get(".", {})
        for kind in ("dependencies", "devDependencies", "optionalDependencies"):
            for name, spec in (importer.get(kind) or {}).items():
                versions[name] = str(spec["version"]).split("(")[0]
    return versions


def go_versions(text: str) -> dict[str, str]:
    versions = {}
    in_block = False
    for line in text.splitlines():
        line = line.strip()
        if line == "require (":
            in_block = True
            continue
        if in_block and line == ")":
            in_block = False
            continue
        match = re.match(r"^(?:require\s+)?(\S+)\s+(v\S+)(.*)$", line)
        if (
            match
            and (in_block or line.startswith("require "))
            and "// indirect" not in match[3]
        ):
            versions[match[1]] = match[2]
    return versions


def action_versions(text: str) -> dict[str, str]:
    return dict(re.findall(r"^\s*(?:-\s+)?uses:\s*([^\s@]+)@(\S+)", text, re.MULTILINE))


def major(version: str) -> str:
    return version.lstrip("v").split(".")[0]


ECOSYSTEMS = [
    ("Backend", "backend/uv.lock", uv_versions),
    ("Frontend", "frontend/pnpm-lock.yaml", pnpm_versions),
    ("Icon", "icon/pnpm-lock.yaml", pnpm_versions),
    ("CLI", "cli/go.mod", go_versions),
    ("GitHub Actions", ".github/workflows", action_versions),
]


def main() -> None:
    base = sys.argv[1] if len(sys.argv) > 1 else "origin/develop"
    for label, path, parse in ECOSYSTEMS:
        read = git_show_dir if parse is action_versions else git_show
        old, new = parse(read(base, path)), parse(read("HEAD", path))
        rows = []
        for name in sorted(old.keys() | new.keys()):
            before, after = old.get(name, "—"), new.get(name, "—")
            if before == after:
                continue
            is_major = name in old and name in new and major(before) != major(after)
            rows.append(
                f"| `{name}` | {before} | {after} | {'yes' if is_major else ''} |"
            )
        if rows:
            print(
                f"### {label}\n\n| Package | From | To | Major |\n| --- | --- | --- | --- |"
            )
            print("\n".join(rows) + "\n")


if __name__ == "__main__":
    main()
