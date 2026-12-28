# Keeping diagrams updated

`scripts/refresh_diagrams.py` refreshes the diagrams that a script can draw, builds the code graph again, marks the handwritten diagrams as outdated and can keep one Engram note. It needs only the standard library. All of this is a Skill guideline.

It keeps its state outside the project, in one folder for each project: `<user cache>/system-diagram-agent/<16 characters of the SHA-256 of the real project root>/`. The user cache is `XDG_CACHE_HOME`, else `~/.cache`; on Windows, `LOCALAPPDATA`. A repository therefore cannot bring a prepared state, the work tree stays clean, and another clone or worktree starts without records.

## Recording a diagram

Run this after you draw or redraw a saved diagram. It writes or replaces the entry as up to date:

```bash
python "<skill>/scripts/refresh_diagrams.py" --root . --record erd \
  -- generate_erd.py --input=db/schema.sql
python "<skill>/scripts/refresh_diagrams.py" --root . --record order-flow \
  --source src/orders
```

- `--record` takes the name of the saved file without its extension. It matches `[A-Za-z0-9][A-Za-z0-9._-]{0,99}` and does not end in a format extension: `.png`, `.svg`, `.pdf`, `.jpg`, `.dot`, `.md` or `.mmd`, in any case.
- `--source` is a file or folder that the diagram shows, relative to `--root`; repeat it as needed. The paths of `--input` and `--classes` are always sources. Package and class diagrams and handwritten diagrams need at least one `--source`; for package and class, the class folders. `generate_project_structure.py` and `build_graph.py` take no `--source`: their sources are the tree and the class folders.
- After `--`, give the script and the options that draw the diagram again, each as `--name=value`, without abbreviations. Leave out `--output`, `--format`, `--lang`, `--root`, `--graph` and `--jqassistant`: the refresh sets them. A handwritten diagram has no command.
- Every source must be inside the project and exist.
- A project records one `build_graph.py` diagram, because all of them would share the cache graph.

| Script | Options |
|---|---|
| `generate_project_structure.py` | `--max-depth`, `--max-nodes`, `--include-dotfiles`, `--exclude`, `--include-dir` (relative, without `..`) |
| `generate_context_diagram.py`, `generate_model_diagram.py`, `generate_compose_diagram.py` | `--input` |
| `generate_erd.py` | `--input` (one or more), `--schema`, `--exclude-table`, `--columns` |
| `build_graph.py` | `--classes` (one or more), `--module-depth`, `--exclude` |
| `generate_package_diagram.py` | `--package`, `--depth`, `--exclude` |
| `generate_class_diagram.py` | `--package`, `--class`, `--methods` |

`--forget <name>` removes an entry.

## Refreshing

```bash
python "<skill>/scripts/refresh_diagrams.py" --root .
```

It hashes the sources of each entry and saves each entry as soon as it is done. When a source changed:

| Diagram | What happens |
|---|---|
| Structure, ERD | The script runs again |
| Context, model and Compose | The script runs again only if its `--input` JSON changed. If another source changed, the diagram is marked as outdated: the agent writes a new model and records it. A missing Compose JSON alone is not a change |
| Code graph | It is built again when a class folder changed, and the package and class diagrams are then drawn again |
| Package and class without a new graph | Marked as outdated |
| Handwritten | Marked as outdated. It is up to date again if its sources return to the recorded content |

By hand, the report also lists the diagrams that earlier runs could not draw; redraw those. With `--hook`, it only says what changed in that run, and what a run that died before its report had marked; it says nothing when there is nothing new.

The output folder is not part of a source folder: what is written there does not change the hash of the sources. With `"output_dir": "."` this does not apply: a diagram written to the root counts as a change of a source folder that is the root, so give narrower `--source` folders or another output folder.

The files are written to `output_dir` of `.system-diagram-agent.json`, in its formats and language. Without a valid `output_dir`, nothing is written. The structure and context diagrams write `svg`, `png`, `pdf`, `mmd` and `md`; the others write `mmd` and `md`, and the report names the formats that were not written.

When a script fails or times out, some formats may already be written, so the diagram stays outdated until a whole run draws it, also if its sources return to what they were.

A diagram that could not be drawn has one of these reasons: `sources-changed`, `script-failed`, `timeout`, `missing-source`, `missing-jqassistant`, `no-output-dir` or `limit`. After `script-failed` or `timeout`, the script is not run again while the sources are those of the failed attempt, unless the graph is built again or the diagram is recorded again.

Record a Compose diagram before you delete its JSON, and give the Compose files as `--source`.

If the saved state is not valid, it is moved to `state.json.bad`, the report says so and nothing is tracked until the diagrams are recorded again.

## Registering the hook

The interpreter must be outside the project, never that of its virtual environment, because the repository controls it. To get its absolute path, run `python3 -c "import sys; print(sys.executable)"` outside any virtual environment. For images, that interpreter needs the packages of `requirements.txt`.

When the skill is installed inside the project, say in question 4 that the hook runs a file of the project after each task, so a later change of that file changes what runs.

Only in Claude Code, and only after the user said yes. Merge this into `.claude/settings.local.json` of the project and keep every other key and hook:

```json
{"hooks": {"Stop": [{"hooks": [{"type": "command", "async": true,
  "command": "<absolute path of the Python that runs the scripts>",
  "args": ["<skill>/scripts/refresh_diagrams.py", "--root", "${CLAUDE_PROJECT_DIR}", "--hook", "--memory", "engram"]}]}]}}
```

Put `"--memory", "engram"` in `args` only if the user accepted Engram. In a Git repository, if `git check-ignore .claude/settings.local.json` does not match the file, say so; do not edit `.gitignore`. To turn the hook off, remove only this entry.

An `async` hook runs in the background after each task. What it reports with `--hook` reaches Claude on the next turn; tell the user what was refreshed and what is outdated.

## Engram

With `--memory engram`, a run that changed the state of a diagram saves one note with `engram save`, topic `system-diagram-agent/diagrams`, so the same note is updated. Engram chooses the project of the note with its own detection (`.engram/config.json`, Git remote or folder name), so two folders with the same name can share it. An `engram` or `jqassistant` executable inside the project is never run.

## Code graph

The graph is kept in `graph/` of the cache folder, separate from any graph you built with `build_graph.py --graph`. jQAssistant must be in `PATH`. Its first scan downloads plugins to `~/.jqassistant`. See `code-graph.md`.

## Limits

- Tested on Linux with Claude Code only, not on Windows. Other agents have no hook: run the refresh by hand.
- One run hashes at most 20000 files and folders and 200 MB of sources; a source shared by several diagrams counts once. A source over the limit marks only the diagrams that use it. A script has 120 seconds and `build_graph.py` has 30 minutes.
- A path longer than 80 characters, or with other characters than letters, digits, `.`, `_`, `/` and `-`, is counted and not shown.
- Links are not followed and only regular files are read. Below a source folder, the default exclusions of the structure diagram apply, except below a class folder.
- At the end of a `claude -p` session, a refresh that is still running is stopped.
- The hash of the structure diagram covers only the names that it draws.

## Sources

- Hooks of Claude Code: https://code.claude.com/docs/en/hooks
