#!/usr/bin/env python3
"""Keep the saved diagrams of a project up to date, meant for a background hook.

The state lives in the user cache, never in the project. A repository can be
hostile: only the scripts of this folder, jQAssistant and engram are started,
and only fixed words, diagram names and plain paths are printed or saved.
See references/keeping-diagrams-updated.md.
"""

import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Iterator, Optional

from generate_project_structure import (
    OUTPUT_FORMATS,
    collect_rows,
    display_text,
    generated_file_patterns,
    is_excluded,
    load_texts,
    resolve_argument,
)

SCRIPTS_DIR = Path(__file__).resolve().parent
CONFIG_NAME = ".system-diagram-agent.json"
TOPIC = "system-diagram-agent/diagrams"
STRUCTURE = "generate_project_structure.py"
GRAPH = "build_graph.py"
GRAPH_USERS = ("generate_package_diagram.py", "generate_class_diagram.py")
# Their JSON input is written by the agent or by docker compose.
JSON_SCRIPTS = (
    "generate_context_diagram.py",
    "generate_model_diagram.py",
    "generate_compose_diagram.py",
)
# Option kinds: "value", "flag", "source" (a file or folder that is hashed).
OPTIONS = {
    STRUCTURE: {
        "--max-depth": "value",
        "--max-nodes": "value",
        "--include-dotfiles": "flag",
        "--exclude": "value",
        "--include-dir": "value",
    },
    **{script: {"--input": "source"} for script in JSON_SCRIPTS},
    "generate_erd.py": {
        "--input": "source",
        "--schema": "value",
        "--exclude-table": "value",
        "--columns": "value",
    },
    GRAPH: {"--classes": "source", "--module-depth": "value", "--exclude": "value"},
    GRAPH_USERS[0]: {"--package": "value", "--depth": "value", "--exclude": "value"},
    GRAPH_USERS[1]: {"--package": "value", "--class": "value", "--methods": "flag"},
}
REQUIRED = {GRAPH: "--classes", "generate_erd.py": "--input"}
REQUIRED.update(dict.fromkeys(JSON_SCRIPTS, "--input"))
IMAGE_SCRIPTS = (STRUCTURE, "generate_context_diagram.py")
CONFIG_FORMATS = ("md", "mmd", "svg", "png", "pdf")
NAME_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
PLAIN_PATTERN = re.compile(r"[A-Za-z0-9._/-]{1,80}")
MISSING = "missing"
REASONS = (
    "sources-changed",
    "script-failed",
    "timeout",
    "missing-source",
    "missing-jqassistant",
    "no-output-dir",
    "limit",
)
COMPOSE = "generate_compose_diagram.py"
BAD_STATE = (
    "The saved state was not valid: it was moved to state.json.bad and no diagram "
    "is tracked until it is recorded again."
)
NOT_TOLD = " The user has not been told."
TEXT_LIMIT = 2000
MAX_FILES = 20_000
MAX_BYTES = 200 * 1024 * 1024
SCRIPT_TIMEOUT = 120
GRAPH_TIMEOUT = 30 * 60
ENGRAM_TIMEOUT = 30


class LimitReached(Exception):
    pass


@dataclass
class Budget:
    """Files, folders and bytes of sources that one run may still hash."""

    files: int = field(default_factory=lambda: MAX_FILES)
    size: int = field(default_factory=lambda: MAX_BYTES)

    def take(self, files: int, size: int = 0) -> None:
        self.files -= files
        self.size -= size
        if self.files < 0 or self.size < 0:
            raise LimitReached


@dataclass
class Run:
    root: Path
    folder: Path
    env: dict
    # Language, formats and output_dir as written, read once.
    config: tuple
    budget: Budget = field(default_factory=Budget)
    # Hash of each source, None when it is over the limit.
    hashes: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)
    graph_built: bool = False


def cache_folder(root: Path) -> Path:
    variable = "LOCALAPPDATA" if os.name == "nt" else "XDG_CACHE_HOME"
    base = os.environ.get(variable, "")
    cache = Path(base) if os.path.isabs(base) else Path.home() / ".cache"
    key = hashlib.sha256(os.fsencode(root)).hexdigest()[:16]
    return cache / "system-diagram-agent" / key


def is_inside(path: str, root: Path) -> bool:
    return Path(os.path.realpath(path)).is_relative_to(root)


def safe_environment(root: Path) -> dict:
    """Drop PATH entries that a repository controls, also for grandchildren."""
    entries = [
        entry
        for entry in os.environ.get("PATH", "").split(os.pathsep)
        if os.path.isabs(entry) and not is_inside(entry, root)
    ]
    return {**os.environ, "PATH": os.pathsep.join(entries)}


def find_tool(name: str, run: Run) -> Optional[str]:
    found = shutil.which(name, path=run.env["PATH"])
    if found is None or is_inside(found, run.root):
        return None
    return found


@contextlib.contextmanager
def os_lock(path: Path, blocking: bool) -> Iterator[bool]:
    """Hold an OS lock that the system releases when the process dies."""
    with path.open("a+b") as file:
        try:
            unlock = lock_file(file, blocking)
        except OSError:
            if blocking:
                raise
            yield False
            return
        try:
            yield True
        finally:
            unlock()


def lock_file(file, blocking: bool):
    """Lock an open file and return what unlocks it before it is closed."""
    if os.name != "nt":
        import fcntl

        fcntl.flock(file, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        return lambda: None  # closing releases it
    import msvcrt

    def apply(mode: int) -> None:
        file.seek(0)
        msvcrt.locking(file.fileno(), mode, 1)

    # LK_LOCK gives up after ten seconds, so a blocking lock tries several times.
    attempts = 6 if blocking else 1
    for attempt in range(1, attempts + 1):
        try:
            apply(msvcrt.LK_LOCK if blocking else msvcrt.LK_NBLCK)
            break
        except OSError:
            if attempt == attempts:
                raise
    return lambda: apply(msvcrt.LK_UNLCK)


def read_regular(path: Path, budget: Budget) -> Iterator[bytes]:
    """Yield the content of a regular file; never follow a link or wait on a FIFO."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    flags |= getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(path, flags), "rb") as file:
        if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
            raise OSError("not a regular file")
        while chunk := file.read(1 << 20):
            budget.take(0, len(chunk))
            yield chunk


def file_hash(path: Path, budget: Budget) -> str:
    digest = hashlib.sha256()
    for chunk in read_regular(path, budget):
        digest.update(chunk)
    return digest.hexdigest()


def is_junction(path) -> bool:
    # os.path.isjunction exists from Python 3.12; only Windows has junctions.
    return getattr(os.path, "isjunction", lambda _: False)(path)


def scan(folder: Path, budget: Budget) -> list:
    """Return the entries of a folder, stopping as soon as the limit is reached."""
    entries = []
    with os.scandir(folder) as listed:
        for entry in listed:
            budget.take(1)
            entries.append(entry)
    return sorted(entries, key=lambda entry: entry.name)


def tree_hash(folder: Path, budget: Budget, exclude: bool, skip: Optional[Path]) -> str:
    """Hash the folders and regular files below a folder, without the output folder."""
    digest = hashlib.sha256()
    pending = [folder]
    while pending:
        try:
            entries = scan(pending.pop(), budget)
        except FileNotFoundError:
            continue  # removed during the walk; another error makes it unreadable
        for entry in entries:
            path = Path(entry.path)
            if exclude and is_excluded(path, folder, ()):
                continue
            relative = os.fsencode(path.relative_to(folder).as_posix())
            try:
                if entry.is_dir(follow_symlinks=False) and not is_junction(path):
                    if path != skip:
                        digest.update(relative + b"/\0")
                        pending.append(path)
                elif entry.is_file(follow_symlinks=False):
                    content = file_hash(path, budget)
                    digest.update(relative + b"\0" + content.encode())
            except FileNotFoundError:
                continue
    return digest.hexdigest()


def hash_source(
    root: Path,
    source: str,
    budget: Budget,
    exclude: bool = True,
    skip: Optional[Path] = None,
) -> str:
    """Return the hash of a source, or MISSING if it cannot be read as recorded."""
    path = root / source
    try:
        if os.path.realpath(path) != str(path):
            return MISSING
        if stat.S_ISDIR(path.lstat().st_mode):
            return tree_hash(path, budget, exclude, skip)
        budget.take(1)
        return file_hash(path, budget)
    except (OSError, ValueError):
        return MISSING


def source_path(root: Path, value: str) -> str:
    """Return the real path of a source relative to root, or raise ValueError."""
    real = Path(os.path.realpath(root / value))
    if not real.is_relative_to(root):
        raise ValueError(f"source outside --root: {value}")
    if not (real.is_file() or real.is_dir()):
        raise ValueError(f"source is not a file or a folder: {value}")
    return real.relative_to(root).as_posix()


def parse_command(root: Path, tokens: list) -> tuple[list, list]:
    """Return the command to store and its source paths, or raise ValueError."""
    script, options = tokens[0], tokens[1:]
    if script not in OPTIONS:
        raise ValueError(f"not an accepted script: {script}")
    command, sources, names = [script], [], []
    for token in options:
        name, separator, value = token.partition("=")
        kind = OPTIONS[script].get(name)
        if kind is None or bool(separator) == (kind == "flag"):
            raise ValueError(f"not an accepted option of {script}: {token}")
        if kind != "flag" and not value:
            raise ValueError(f"empty value: {token}")
        if name == "--include-dir" and (os.path.isabs(value) or ".." in Path(value).parts):
            raise ValueError(f"--include-dir must be relative, without '..': {value}")
        if kind == "source":
            value = source_path(root, value)
            sources.append(value)
            token = f"{name}={value}"
        command.append(token)
        names.append(name)
    required = REQUIRED.get(script)
    if required and required not in names:
        raise ValueError(f"{script} needs {required}.")
    if script in JSON_SCRIPTS and names.count("--input") > 1:
        raise ValueError(f"{script} takes one --input.")
    return command, sources


def read_config(root: Path) -> tuple:
    """Return the language, the formats and the output_dir value of the project."""
    try:
        content = b"".join(read_regular(root / CONFIG_NAME, Budget(size=1 << 16)))
        config = json.loads(content)
    except (OSError, ValueError, RecursionError, LimitReached):
        config = {}
    if not isinstance(config, dict):
        config = {}
    lang = config.get("lang")
    try:
        load_texts(lang if isinstance(lang, str) else "")
    except ValueError:
        lang = None
    formats = config.get("format")
    formats = formats if isinstance(formats, list) else [formats]
    formats = list(dict.fromkeys(f for f in formats if f in CONFIG_FORMATS)) or ["md"]
    return lang if isinstance(lang, str) else None, formats, config.get("output_dir")


def output_folder(run: Run) -> Optional[Path]:
    """Return the real output folder, only while it is inside the project."""
    value = run.config[2]
    if not isinstance(value, str) or not value or "\0" in value:
        return None
    if os.path.isabs(value) or ".." in Path(value).parts:
        return None
    real = Path(os.path.realpath(run.root / value))
    return real if real.is_relative_to(run.root) else None


def options_of(command: list) -> list:
    """Split the options of a command into names and values."""
    return [token.partition("=")[::2] for token in command[1:]]


def script_of(entry: dict) -> Optional[str]:
    return (entry.get("command") or [None])[0]


def command_input(command: list) -> Optional[str]:
    return dict(options_of(command)).get("--input")


def charged(run: Run, compute) -> str:
    """Charge the run only for what fits, so that one big source starves no other."""
    budget = replace(run.budget)
    result = compute(budget)
    run.budget = budget
    return result


def source_hash(run: Run, source: str, exclude: bool) -> str:
    """Hash a source, once per run."""
    key = (source, exclude)
    if key not in run.hashes:
        skip = output_folder(run)
        try:
            run.hashes[key] = charged(
                run, lambda budget: hash_source(run.root, source, budget, exclude, skip)
            )
        except LimitReached:
            run.hashes[key] = None
    if run.hashes[key] is None:
        raise LimitReached
    return run.hashes[key]


def structure_hash(run: Run, name: str, command: list, budget: Budget) -> str:
    """Hash the names that the structure diagram of this entry would draw."""
    options: dict = {}
    for option, value in options_of(command):
        options.setdefault(option, []).append(value)
    output_dir = output_folder(run)
    exclude = options.get("--exclude", [])
    if output_dir:
        formats = run.config[1]
        exclude = exclude + generated_file_patterns(output_dir / name, formats, run.root)
    depth = options.get("--max-depth")
    try:
        rows, file_count = collect_rows(
            run.root,
            "--include-dotfiles" in options,
            exclude,
            int(depth[-1]) if depth else None,
            int(options.get("--max-nodes", [0])[-1]),
            options.get("--include-dir", []),
            tick=lambda: budget.take(1),
        )
    except (OSError, ValueError, RecursionError):
        return MISSING
    digest = hashlib.sha256(str(file_count).encode())
    for row in rows:
        relative = os.fsencode(row.path.relative_to(run.root).as_posix())
        digest.update(relative + (b"/\0" if row.is_directory else b"\0"))
    return digest.hexdigest()


def current_hashes(run: Run, entry: dict) -> dict:
    command = entry.get("command")
    script = script_of(entry)
    if script == STRUCTURE:
        name = entry["name"]
        return {
            ".": charged(run, lambda b: structure_hash(run, name, command, b))
        }
    current = {
        # Every folder below a class directory is a package: exclude nothing.
        source: source_hash(run, source, script != GRAPH)
        for source in entry["sources"]
    }
    if script == COMPOSE:
        # The skill deletes compose.json, so its absence alone is not a change.
        source = command_input(command)
        if current.get(source) == MISSING and source in entry["hashes"]:
            current[source] = entry["hashes"][source]
    return current


def kill_tree(process: subprocess.Popen) -> None:
    """Kill a child and everything it started."""
    if os.name == "nt":
        # By full path: Windows would search the current folder of this process.
        system = os.environ.get("SystemRoot", r"C:\Windows")
        taskkill = os.path.join(system, "System32", "taskkill.exe")
        with contextlib.suppress(OSError):
            subprocess.run(
                [taskkill, "/T", "/F", "/PID", str(process.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        process.kill()  # if taskkill failed
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)


def run_child(args: list, cwd: Path, env: dict, timeout: int) -> int:
    """Run a child without showing its output; on timeout kill its whole group."""
    process = subprocess.Popen(
        args,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=os.name != "nt",
    )
    try:
        return process.wait(timeout)
    except BaseException:  # also a timeout, SIGTERM and SIGHUP
        kill_tree(process)
        process.wait()
        raise


def script_arguments(run: Run, command: list) -> list:
    """Return the options of a stored command, or raise ValueError if now invalid."""
    checked, _ = parse_command(run.root, command)
    if checked != command:
        raise ValueError("a source is now behind a link")
    arguments, inputs = [], []
    for token, (name, value) in zip(command[1:], options_of(command)):
        if OPTIONS[command[0]][name] != "source":
            arguments.append(token)
        elif command[0] == "generate_erd.py":
            inputs.append(str(run.root / value))
        else:
            arguments.append(f"{name}={run.root / value}")
    # generate_erd.py takes all its inputs after one --input.
    return arguments + (["--input", *inputs] if inputs else [])


def run_script(run: Run, entry: dict, formats: list, output: Path) -> Optional[str]:
    """Write every format of a diagram; return the reason of a failure."""
    command = entry["command"]
    script = command[0]
    try:
        arguments = script_arguments(run, command)
    except ValueError:
        return "missing-source"
    if script == GRAPH:
        jqassistant = find_tool("jqassistant", run)
        if jqassistant is None:
            return "missing-jqassistant"
        arguments += [f"--root={run.root}", f"--jqassistant={jqassistant}"]
    elif script == STRUCTURE:
        arguments.append(f"--root={run.root}")
        for pattern in generated_file_patterns(output, formats, run.root):
            arguments.append(f"--exclude={pattern}")
    if script in (GRAPH, *GRAPH_USERS):
        arguments.append(f"--graph={run.folder / 'graph'}")
    if run.config[0]:
        arguments.append(f"--lang={run.config[0]}")
    timeout = GRAPH_TIMEOUT if script == GRAPH else SCRIPT_TIMEOUT
    for index, output_format in enumerate(formats):
        if output_folder(run) != output.parent:
            return "no-output-dir"
        extra = ["--skip-scan"] if script == GRAPH and index else []
        args = [sys.executable, str(SCRIPTS_DIR / script), *arguments, *extra]
        args += [f"--output={output}", f"--format={output_format}"]
        try:
            if run_child(args, run.folder, run.env, timeout) != 0:
                return "script-failed"
        except subprocess.TimeoutExpired:
            return "timeout"
        except OSError:
            return "script-failed"
    return None


def current_entry(entry: dict, hashes: dict) -> dict:
    """Return the entry as drawn from these hashes."""
    drawn = {k: v for k, v in entry.items() if k not in ("failed", "untold")}
    return {**drawn, "hashes": hashes, "outdated": False, "reason": ""}


def mark(entry: dict, reason: str) -> dict:
    return {**entry, "outdated": True, "reason": reason}


def redraw(run: Run, entry: dict, current: dict, skipped: set) -> tuple[dict, bool]:
    """Run the script of an entry; return the new entry and whether it was drawn."""
    script = script_of(entry)
    output_dir = output_folder(run)
    if output_dir is None:
        return mark(entry, "no-output-dir"), False
    configured = run.config[1]
    written = CONFIG_FORMATS if script in IMAGE_SCRIPTS else ("md", "mmd")
    formats = [name for name in configured if name in written]
    skipped.update(set(configured) - set(formats))
    if not formats:
        return mark(entry, "sources-changed"), False
    reason = run_script(run, entry, formats, output_dir / entry["name"])
    if reason in ("script-failed", "timeout"):
        failed = {"hashes": current, "reason": reason}
        # Some formats may be written: nothing counts as drawn until a whole run does.
        return {**mark(entry, reason), "hashes": {}, "failed": failed}, False
    if reason:
        return mark(entry, reason), False
    run.graph_built = run.graph_built or script == GRAPH
    return current_entry(entry, current), True


def changed_sources(entry: dict, current: dict) -> list:
    return [key for key in current if current[key] != entry["hashes"].get(key)]


def refresh_entry(run: Run, entry: dict, current: dict, skipped: set) -> tuple[dict, bool]:
    """Return the new state of an entry and whether its diagram was drawn."""
    script = script_of(entry)
    changed = changed_sources(entry, current)
    rebuilt = script in GRAPH_USERS and run.graph_built
    if not changed and not rebuilt:
        if entry["outdated"]:
            current_again = {k: v for k, v in entry.items() if k != "untold"}
            return {**current_again, "outdated": False, "reason": ""}, False
        return entry, False
    failed = entry.get("failed")
    if failed and failed["hashes"] == current and not rebuilt:
        return mark(entry, failed["reason"]), False
    if MISSING in current.values():
        return mark(entry, "missing-source"), False
    waits = (
        script in JSON_SCRIPTS and command_input(entry["command"]) not in changed
    ) or (script in GRAPH_USERS and not rebuilt)
    if script is None or waits:
        return mark(entry, "sources-changed"), False
    return redraw(run, entry, current, skipped)


def is_hashes(value) -> bool:
    return isinstance(value, dict) and all(isinstance(v, str) for v in value.values())


def is_words(value) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) and v for v in value)


def is_entry(entry) -> bool:
    if not isinstance(entry, dict):
        return False
    name, command, failed = map(entry.get, ("name", "command", "failed"))
    return (
        isinstance(name, str)
        and bool(NAME_PATTERN.fullmatch(name))
        and is_words(entry.get("sources"))
        and is_hashes(entry.get("hashes"))
        and isinstance(entry.get("outdated"), bool)
        and entry.get("reason") in ("", *REASONS)
        and (command is None or is_words(command) and command[:1] != [] and command[0] in OPTIONS)
        and (
            failed is None
            or isinstance(failed, dict)
            and is_hashes(failed.get("hashes"))
            and failed.get("reason") in REASONS
        )
    )


def load_state(folder: Path, notes: list) -> list:
    """Return the entries; set an invalid file aside. Call it under state.lock."""
    path = folder / "state.json"
    if not path.exists():
        return []
    try:
        diagrams = json.loads(path.read_bytes())["diagrams"]
        if not isinstance(diagrams, list) or not all(map(is_entry, diagrams)):
            raise ValueError("unexpected shape")
    except (ValueError, KeyError, TypeError, RecursionError):
        os.replace(path, folder / "state.json.bad")
        notes.append(BAD_STATE)
        return []
    return diagrams


def read_state(folder: Path, notes: list) -> list:
    with os_lock(folder / "state.lock", blocking=True):
        return load_state(folder, notes)


def update_state(folder: Path, change, notes: list) -> list:
    """Read the state again, change it and replace the file, under its own lock."""
    with os_lock(folder / "state.lock", blocking=True):
        for leftover in folder.glob("*.tmp"):  # of a killed process
            leftover.unlink(missing_ok=True)
        diagrams = change(load_state(folder, notes))
        handle, name = tempfile.mkstemp(suffix=".tmp", dir=folder)
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as file:
                json.dump({"diagrams": diagrams}, file)
            os.replace(name, folder / "state.json")
        finally:
            Path(name).unlink(missing_ok=True)
    return diagrams


def plain(text: str, fallback: str) -> str:
    return text if PLAIN_PATTERN.fullmatch(text) else fallback


def source_list(sources: list) -> str:
    shown = [source for source in sources if PLAIN_PATTERN.fullmatch(source)]
    other = len(sources) - len(shown)
    if other:
        shown.append(f"{other} other source{'s' if other > 1 else ''}")
    return ", ".join(shown)


def report_text(
    run: Run, refreshed: list, outdated: list, skipped: set, limit: int
) -> str:
    sentences = list(run.notes)
    if refreshed:
        sentences.append(f"Diagrams refreshed: {', '.join(refreshed)}.")
    if skipped:
        sentences.append(f"Formats not written: {', '.join(sorted(skipped))}.")
    if outdated:
        items = []
        for entry, changed in outdated:
            # The structure hash covers names, not the content of ".".
            detail = "" if script_of(entry) == STRUCTURE else source_list(changed)
            detail = f": {detail}" if detail else ""
            items.append(f"{entry['name']} ({entry['reason']}{detail})")
        sentences.append(f"Outdated, not redrawn: {'; '.join(items)}.")
    return " ".join(sentences)[:limit]


def save_memory(run: Run, diagrams: list) -> None:
    engram = find_tool("engram", run)
    if engram is None:
        return
    states = [
        f"{entry['name']} outdated ({entry['reason']})"
        if entry["outdated"]
        else f"{entry['name']} up to date"
        for entry in diagrams
    ]
    title = f"Diagrams of {plain(run.root.name, 'project')}"
    content = f"Diagrams: {'; '.join(states)}."[:TEXT_LIMIT]
    args = [engram, "save", title, content, "--topic", TOPIC]
    try:
        # From the root, because Engram detects the project from the folder.
        if run_child(args, run.root, run.env, ENGRAM_TIMEOUT) != 0:
            print("Warning: engram could not save the note.", file=sys.stderr)
    except (OSError, subprocess.TimeoutExpired):
        print("Warning: engram could not be run or timed out.", file=sys.stderr)


def run_order(entry: dict) -> int:
    """The graph first, its users next, the structure last: it lists the outputs."""
    return {GRAPH: 0, STRUCTURE: 2}.get(script_of(entry), 1)


def save_entry(run: Run, old: dict, new: dict, built: bool) -> None:
    """Save one entry at once; a new graph leaves its users without a drawing."""

    def apply(diagrams: list) -> list:
        # An entry recorded again or forgotten meanwhile is left as it is now.
        diagrams = [new if entry == old else entry for entry in diagrams]
        if built:
            diagrams = [
                {**entry, "hashes": {}} if script_of(entry) in GRAPH_USERS else entry
                for entry in diagrams
            ]
        return diagrams

    update_state(run.folder, apply, run.notes)


def refresh(run: Run, memory: bool, hook: bool) -> str:
    """Refresh every entry and return the report, empty when there is nothing."""
    skipped: set = set()
    refreshed, details, changed_state = [], {}, False
    order = sorted(read_state(run.folder, run.notes), key=run_order)
    for name in [entry["name"] for entry in order]:
        state = read_state(run.folder, run.notes)
        entry = next((e for e in state if e["name"] == name), None)
        if entry is None:
            continue
        # Recorded again meanwhile: its sources may have changed since they were
        # hashed. A new graph only empties hashes, which needs no new look.
        if entry not in order and entry["hashes"]:
            run.hashes.clear()
        built_before = run.graph_built
        try:
            current = current_hashes(run, entry)
        except LimitReached:
            current, new, drawn = {}, mark(entry, "limit"), False
        else:
            new, drawn = refresh_entry(run, entry, current, skipped)
        details[name] = changed_sources(entry, current)
        built = run.graph_built and not built_before
        if new["outdated"] and new != entry:
            new = {**new, "untold": True}  # until a report names it
        if new != entry or built:
            changed_state = changed_state or new != entry
            save_entry(run, entry, new, built)
        if drawn:
            refreshed.append(name)
    diagrams = read_state(run.folder, run.notes)
    if memory and changed_state:
        save_memory(run, diagrams)
    # The hook names what no report has named yet, also after a run that died.
    # By hand, every outdated diagram, so that it can be redrawn.
    wanted = "untold" if hook else "outdated"
    outdated = [(e, details.get(e["name"], [])) for e in diagrams if e.get(wanted)]
    limit = TEXT_LIMIT - (len(NOT_TOLD) if hook else 0)
    return report_text(run, refreshed, outdated, skipped, limit)


def mark_told(run: Run) -> None:
    """Forget what is untold, after the report was printed."""
    if any("untold" in e for e in read_state(run.folder, run.notes)):

        def apply(diagrams: list) -> list:
            return [{k: v for k, v in e.items() if k != "untold"} for e in diagrams]

        update_state(run.folder, apply, run.notes)


def record_sources(run: Run, script: Optional[str], given: list, inputs: list) -> list:
    """Return the sources of a new entry, or raise ValueError."""
    if script in (STRUCTURE, GRAPH):
        if given:
            raise ValueError(f"{script} takes no --source: its sources are fixed.")
        return ["."] if script == STRUCTURE else inputs
    given = [source_path(run.root, source) for source in given]
    keys = list(dict.fromkeys(given + inputs))
    if not keys:
        raise ValueError("--record needs at least one --source.")
    return keys


def record(run: Run, name: str, sources: list, tokens: list) -> None:
    if not NAME_PATTERN.fullmatch(name) or (
        "." in name and name.rpartition(".")[2].lower() in OUTPUT_FORMATS
    ):
        raise ValueError(f"not a diagram name, the stem of the saved file: {name}")
    command, inputs = parse_command(run.root, tokens) if tokens else (None, [])
    entry = {"name": name, "hashes": {}, "outdated": False, "reason": ""}
    if command:
        entry["command"] = command
    entry["sources"] = record_sources(run, script_of(entry), sources, inputs)
    try:
        entry["hashes"] = current_hashes(run, entry)
    except LimitReached as exc:
        raise RuntimeError("the sources are over the file or size limit.") from exc
    if MISSING in entry["hashes"].values():
        raise ValueError("a source or option of the command cannot be read.")

    def add(diagrams: list) -> list:
        others = [d for d in diagrams if d["name"] != name]
        graph = next((d["name"] for d in others if script_of(d) == GRAPH), None)
        if graph and script_of(entry) == GRAPH:
            raise ValueError(f"the code graph is already recorded as {graph}.")
        return others + [entry]

    update_state(run.folder, add, run.notes)


def forget(run: Run, name: str) -> None:
    def remove(diagrams: list) -> list:
        kept = [entry for entry in diagrams if entry["name"] != name]
        if len(kept) == len(diagrams):
            raise ValueError(f"no diagram with that name: {name}")
        return kept

    update_state(run.folder, remove, run.notes)


def parse_args(argv: list) -> argparse.Namespace:
    """Parse the options; the script command to record follows "--"."""
    end = argv.index("--") if "--" in argv else len(argv)
    parser = argparse.ArgumentParser(
        description="Keep the saved diagrams of a project up to date.",
        epilog="With --record, end with '-- <script.py> --option=value ...'.",
        allow_abbrev=False,
    )
    parser.add_argument("--root", required=True, help="Project directory.")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--record", metavar="NAME", help="The diagram was just drawn.")
    action.add_argument("--forget", metavar="NAME", help="Stop tracking a diagram.")
    parser.add_argument("--source", action="append", default=[], help="Repeatable.")
    parser.add_argument("--hook", action="store_true", help="Report as a Stop hook.")
    parser.add_argument("--memory", choices=("engram",), help="Keep a note of it.")
    args = parser.parse_args(argv[:end])
    args.command = argv[end + 1 :]
    if args.record is None and (args.source or end < len(argv)):
        parser.error("--source and a command need --record.")
    return args


def leave(number: int, _frame) -> None:
    """Leave through the exception handlers, which kill the running children."""
    raise SystemExit(128 + number)


def show(text: str, hook: bool) -> None:
    if text and hook:
        output = {"hookEventName": "Stop", "additionalContext": text + NOT_TOLD}
        print(json.dumps({"hookSpecificOutput": output}), flush=True)
    elif text:
        print(text, flush=True)


def act(run: Run, args: argparse.Namespace) -> None:
    if args.record is None and args.forget is None:
        with os_lock(run.folder / "lock", blocking=False) as locked:
            if locked:
                show(refresh(run, args.memory == "engram", args.hook), args.hook)
                mark_told(run)
        return
    try:
        if args.record is not None:
            record(run, args.record, args.source, args.command)
        else:
            forget(run, args.forget)
    finally:
        for note in run.notes:
            print(f"Warning: {note}", file=sys.stderr)


def main() -> int:
    args = parse_args(sys.argv[1:])
    for name in ("SIGTERM", "SIGHUP"):  # Windows has no SIGHUP
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), leave)
    if args.hook and not sys.stdin.isatty():
        sys.stdin.buffer.read()
    try:
        root = resolve_argument(args.root, "--root")
        if not root.is_dir():
            raise ValueError(f"--root is not a directory: {args.root}")
        folder = cache_folder(root)
        if args.record is None and args.forget is None:
            if not (folder / "state.json").is_file():
                return 0
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        folder.chmod(0o700)
        act(Run(root, folder, safe_environment(root), read_config(root)), args)
    except ValueError as exc:
        print(f"Error: {display_text(str(exc))}", file=sys.stderr)
        return 2
    except (OSError, RuntimeError, KeyError, TypeError) as exc:
        message = display_text(str(exc))
        print(f"Error while refreshing diagrams: {message}", file=sys.stderr)
        # A hook only fails for invalid arguments.
        return 0 if args.hook else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
