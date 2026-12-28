#!/usr/bin/env python3

import argparse
import base64
import fnmatch
import glob
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable, Iterable, NamedTuple, Optional

DEFAULT_EXCLUDES = (
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
    ".nox",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "dist",
    "build",
    "target",
    "coverage",
    ".structure-icons",
    ".idea",
    ".vscode",
)


OUTPUT_FORMATS = ("png", "svg", "pdf", "jpg", "dot", "md", "mmd")
MERMAID_SPECIAL_CHARS = frozenset("#%&<>\"[]{}|\\`")
# Default limits of Mermaid 12.4.1.
MERMAID_MAX_EDGES = 500
MERMAID_MAX_CHARACTERS = 50_000
# The PNG is a single image, 980 px wide and 26 px per row: about 190 MB at this limit.
PNG_MAX_ROWS = 2500


LOCALES_PATH = Path(__file__).resolve().parent.parent / "assets" / "locales.json"
REFERENCE_LANGUAGE = "en"


def load_texts(language: Optional[str] = None) -> dict[str, str]:
    """Return the fixed diagram texts for a language, or for the default one."""
    try:
        locales = json.loads(LOCALES_PATH.read_text(encoding="utf-8"))
        languages = locales["languages"]
        reference = languages[REFERENCE_LANGUAGE]
        language = language or locales["default"]
        texts = languages.get(language)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ValueError(f"cannot read languages from {LOCALES_PATH}: {exc}") from exc
    if texts is None:
        raise ValueError(
            f"unknown language '{language}'. Available: {', '.join(languages)}. "
            f"Add others to {LOCALES_PATH}."
        )
    for key, reference_text in reference.items():
        text = texts.get(key) if isinstance(texts, dict) else None
        if not isinstance(text, str) or not text.strip() or not text.isprintable():
            raise ValueError(f"language '{language}': missing or invalid text '{key}'.")
        for placeholder in (
            "{name}",
            "{names}",
            "{source}",
            "{count}",
            "{protocol}",
            "{published}",
            "{target}",
        ):
            if placeholder in reference_text and placeholder not in text:
                raise ValueError(
                    f"language '{language}': '{key}' must contain {placeholder}."
                )
    return texts


def omitted_notice(texts: dict[str, str], count: int) -> str:
    return texts["omitted_files"].replace("{count}", str(count))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a project directory and file structure diagram."
    )
    parser.add_argument(
        "--root",
        default=".",
        help="Project directory to inspect. Defaults to the current directory.",
    )
    parser.add_argument(
        "--output",
        default="project-structure",
        help="Output path without extension, or an output filename. Only a final "
        "format extension is removed; other dots stay in the name.",
    )
    parser.add_argument(
        "--format",
        default="all",
        choices=("all", *OUTPUT_FORMATS),
        help="Diagram output format. Defaults to all.",
    )
    parser.add_argument(
        "--max-depth",
        type=int,
        default=None,
        help="Maximum directory depth to include. The root is depth 0.",
    )
    parser.add_argument(
        "--max-nodes",
        type=int,
        default=0,
        help="Maximum number of file nodes to add. Use 0 for unlimited.",
    )
    parser.add_argument(
        "--include-dotfiles",
        action="store_true",
        help="Include hidden files and directories.",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        help="Additional fnmatch pattern to exclude. Repeat this option as needed.",
    )
    parser.add_argument(
        "--include-dir",
        action="append",
        default=[],
        help="Include only this directory and its descendants. Repeat for multiple directories.",
    )
    parser.add_argument(
        "--icon-dir",
        default=None,
        help="Directory containing VS Code Modern Theme SVG icons.",
    )
    parser.add_argument(
        "--lang",
        default=None,
        help="Language of the diagram texts. Defaults to the one in assets/locales.json.",
    )
    return parser.parse_args()


def is_excluded(path: Path, root: Path, extra_patterns: Iterable[str]) -> bool:
    name = path.name
    if name in DEFAULT_EXCLUDES:
        return True

    try:
        relative = path.relative_to(root).as_posix()
    except ValueError:
        relative = name

    patterns = tuple(extra_patterns)
    return any(
        fnmatch.fnmatch(name, pattern)
        or fnmatch.fnmatch(relative, pattern)
        or fnmatch.fnmatch("/" + relative, pattern)
        for pattern in patterns
    )


def normalize_include_dir(raw_pattern: str, root: Path) -> str:
    """Return the pattern relative to root, or "" if it is empty or outside root."""
    pattern = raw_pattern.strip()
    if not pattern:
        return ""
    try:
        candidate = Path(pattern).expanduser()
    except RuntimeError:  # no such user: "~name" is a literal relative name
        candidate = Path(pattern)
    if not candidate.is_absolute():
        return pattern.removeprefix("./").strip("/")
    try:
        # Resolve only down to the root: a link below it must stay a link, as in
        # the relative form.
        candidate = Path(os.path.abspath(candidate))
        real_root = root.resolve()
        for ancestor in (*reversed(candidate.parents), candidate):
            if ancestor.resolve() == real_root:
                return candidate.relative_to(ancestor).as_posix()
    except (OSError, RuntimeError):  # a link loop, or an unreadable path
        pass
    return ""


def matches_pattern(relative: str, pattern: str) -> bool:
    # Literal first: a real name such as "[id]" is also an fnmatch class.
    return relative == pattern or fnmatch.fnmatch(relative, pattern)


def is_directory_included(path: Path, root: Path, include_dirs: Iterable[str]) -> bool:
    patterns = tuple(
        filter(None, (normalize_include_dir(raw, root) for raw in include_dirs))
    )
    if not patterns:
        return True

    try:
        relative = path.relative_to(root).as_posix()
    except ValueError:
        return False

    if relative == ".":
        return not patterns

    for pattern in patterns:
        if matches_pattern(relative, pattern):
            return True
        if relative.startswith(pattern.rstrip("/") + "/"):
            return True
        if pattern.startswith(relative + "/"):
            return True
    return False


def table_cell(text: str) -> str:
    """Escape a text for a Markdown cell, heading or line, kept on one line."""
    text = html.escape(" ".join(text.splitlines()), quote=False).replace("\\", "\\\\")
    for char in "|[]`":
        text = text.replace(char, "\\" + char)
    # A backslash inside a bare URL is shown and breaks the link; odd parts are URLs.
    parts = re.split(r"((?:https?://|www\.)\S+)", text)
    for index in range(0, len(parts), 2):
        for char in "_*~":
            parts[index] = parts[index].replace(char, "\\" + char)
    text = "".join(parts)
    # At the start of a line or list item, "#" opens a heading.
    return re.sub(r"^(\s*)#", r"\1\\#", text)


def markdown_table(columns: list[str], rows: list[tuple]) -> str:
    lines = [f"| {' | '.join(table_cell(column) for column in columns)} |"]
    lines.append("|" + "---|" * len(columns))
    for row in rows:
        cells = (table_cell(display_text(cell)) for cell in row)
        lines.append(f"| {' | '.join(cells)} |")
    return "\n".join(lines) + "\n"


def add_extension(path: Path, extension: str) -> Path:
    """Append the extension to the whole name, keeping any dot already in it."""
    return path.with_name(f"{path.name}.{extension}")


def resolve_argument(value: str, option: str) -> Path:
    """Return the absolute path of an argument, or raise ValueError."""
    try:
        return Path(value).expanduser().resolve()
    except (OSError, RuntimeError) as exc:  # no such "~user", or a link loop
        raise ValueError(f"{option} cannot be resolved: {value}") from exc


def check_output(output: str) -> None:
    """Reject an output that is empty or names a directory."""
    # os.path keeps a final "/" or "/.", which Path would drop.
    bare_home = os.sep not in output and os.path.expanduser(output) != output
    if os.path.basename(output) in ("", ".", "..") or bare_home:
        raise ValueError(f"--output needs a file name, not '{output}'.")
    try:
        Path(output).expanduser()
    except RuntimeError as exc:  # no such "~user"
        raise ValueError(f"--output cannot be resolved: {output}") from exc


def safe_output(output: str, root: Path) -> Path:
    output_path = Path(output).expanduser()
    if not output_path.is_absolute():
        output_path = root / output_path

    if output_path.suffix[1:].lower() in OUTPUT_FORMATS:
        output_path = output_path.with_suffix("")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    return output_path


# C0, DEL, C1 and two noncharacters: most of them make an SVG invalid.
CONTROL_CHARACTERS = dict.fromkeys(
    (*range(32), *range(127, 160), 0xFFFE, 0xFFFF), "\ufffd"
)


def display_text(text: str) -> str:
    """Replace non-UTF-8 bytes and control characters of a name with U+FFFD."""
    # Only U+DC80 to U+DCFF stand for a byte; other lone surrogates cannot be encoded.
    text = re.sub("[\ud800-\udc7f\udd00-\udfff]", "\ufffd", text)
    decoded = text.encode("utf-8", "surrogateescape").decode("utf-8", "replace")
    return decoded.translate(CONTROL_CHARACTERS)


def refuse_links(paths: Iterable[Path]) -> None:
    """Raise for a link, or for something like a FIFO, where a file is written."""
    for path in paths:
        if path.is_symlink():
            raise RuntimeError(
                f"{display_text(str(path))} is a symbolic link; remove it or choose "
                "another path."
            )
        # Opening a FIFO to write it would wait forever.
        if path.exists() and not (path.is_file() or path.is_dir()):
            raise RuntimeError(
                f"{display_text(str(path))} is not a regular file; remove it or "
                "choose another path."
            )


class Row(NamedTuple):
    depth: int
    name: str
    is_directory: bool
    path: Path
    parent: Optional[Path]


def collect_rows(
    root: Path,
    include_dotfiles: bool,
    extra_patterns: Iterable[str],
    max_depth: Optional[int],
    max_nodes: int,
    include_dirs: Iterable[str] = (),
    tick: Callable[[], None] = lambda: None,
) -> tuple[list[Row], int]:
    """Return the drawn rows in preorder and the number of files found.

    tick is called for every entry listed; it can raise to stop the walk.
    """
    rows: list[Row] = []
    file_count = 0

    def visit(directory: Path, depth: int) -> None:
        nonlocal file_count

        if max_depth is not None and depth > max_depth:
            return

        parent = directory.parent if directory != root else None
        name = display_text(directory.name or str(directory))
        rows.append(Row(depth, name, True, directory, parent))
        try:
            entries = sorted(
                (tick() or entry for entry in directory.iterdir()),
                key=lambda item: (not item.is_dir(), item.name.lower()),
            )
        except PermissionError:
            return

        for entry in entries:
            if is_excluded(entry, root, extra_patterns):
                continue
            if not include_dotfiles and entry.name.startswith("."):
                continue
            if entry.is_symlink():
                continue
            if not is_directory_included(
                entry if entry.is_dir() else entry.parent,
                root,
                include_dirs,
            ):
                continue

            if entry.is_dir():
                visit(entry, depth + 1)
            elif entry.is_file():
                if max_depth is not None and depth + 1 > max_depth:
                    continue
                file_count += 1
                if max_nodes == 0 or file_count <= max_nodes:
                    name = display_text(entry.name)
                    rows.append(Row(depth + 1, name, False, entry, entry.parent))

    visit(root, 0)
    return rows, file_count


def prepare_icon_cache(source_dir: Path, cache_dir: Path) -> Path:
    if not source_dir.is_dir():
        return source_dir

    # The cache is inside the analyzed tree by default, so nothing in it is trusted.
    if cache_dir.is_symlink():
        raise RuntimeError(
            f"{display_text(str(cache_dir))} is a symbolic link; remove it."
        )
    cache_dir.mkdir(parents=True, exist_ok=True)
    try:
        import cairosvg
    except ImportError as exc:
        raise RuntimeError(
            "Missing dependency 'CairoSVG'. Install it with "
            "`python -m pip install cairosvg`."
        ) from exc

    used_icons = (
        "folder",
        "file",
        "gradle",
        "java",
        "kotlin",
        "markdown",
        "html",
        "json",
        "xml",
        "yml",
        "python",
        "javascript",
        "typescript",
        "css",
        "db",
        "shell",
        "powershell",
        "docker",
        "config",
        "settings",
        "makefile",
        "image",
        "pdf",
        "zip",
        "go2",
        "rust",
        "c",
        "cpp",
        "svg",
        "graphql",
    )
    for icon_name in used_icons:
        svg = source_dir / f"{icon_name}.svg"
        png = cache_dir / f"{icon_name}.png"
        if png.is_dir() and not png.is_symlink():
            raise RuntimeError(f"{display_text(str(png))} is a directory; remove it.")
        if not svg.exists():
            png.unlink(missing_ok=True)
            continue
        # A new file that then takes the name: a link there is replaced, not
        # followed, and a failure never leaves half a PNG.
        handle, partial_name = tempfile.mkstemp(suffix=".tmp", dir=cache_dir)
        partial = Path(partial_name)
        try:
            # A file object: CairoSVG cannot open a path that is not UTF-8.
            with os.fdopen(handle, "wb") as stream:
                cairosvg.svg2png(
                    bytestring=svg.read_bytes(),
                    write_to=stream,
                    output_width=32,
                    output_height=32,
                )
            partial.chmod(0o644)
            partial.replace(png)
        except Exception as exc:
            partial.unlink(missing_ok=True)
            png.unlink(missing_ok=True)
            print(
                f"Warning: icon '{icon_name}' could not be converted: {exc}",
                file=sys.stderr,
            )
    return cache_dir


def mermaid_label(label: str) -> str:
    # Mermaid decodes "#91;"; with the HTML form "&#91;" it also shows the "&".
    encoded = "".join(
        f"#{ord(char)};" if char in MERMAID_SPECIAL_CHARS else char
        for char in label.replace("\n", " ")
    )
    # "$$...$$" is drawn as math and swallows lines. A flowchart decodes "#36;"
    # before it looks for it, so the pair is split with a zero-width space.
    encoded = re.sub(r"\$(?=\$)", "$#8203;", encoded)
    # "fa:fa-car" is replaced by an icon; the same space splits it.
    return re.sub(r"(fa[bklrs]?):(?=fa-)", r"\1:#8203;", encoded)


def explorer_icon(path: Path, directory: bool, icon_dir: Path) -> Path:
    if directory:
        icon = icon_dir / "folder.png"
    else:
        suffix = path.suffix.lower()
        names = {
            ".gradle": "gradle.png",
            ".groovy": "gradle.png",
            ".java": "java.png",
            ".kt": "kotlin.png",
            ".kts": "kotlin.png",
            ".md": "markdown.png",
            ".html": "html.png",
            ".json": "json.png",
            ".xml": "xml.png",
            ".yaml": "yml.png",
            ".yml": "yml.png",
            ".properties": "config.png",
            ".conf": "config.png",
            ".ini": "settings.png",
            ".toml": "config.png",
            ".py": "python.png",
            ".pyi": "python.png",
            ".js": "javascript.png",
            ".mjs": "javascript.png",
            ".ts": "typescript.png",
            ".css": "css.png",
            ".sql": "db.png",
            ".proto": "graphql.png",
            ".sh": "shell.png",
            ".ps1": "powershell.png",
            ".dockerfile": "docker.png",
            ".png": "image.png",
            ".jpg": "image.png",
            ".jpeg": "image.png",
            ".gif": "image.png",
            ".webp": "image.png",
            ".svg": "svg.png",
            ".pdf": "pdf.png",
            ".zip": "zip.png",
            ".jar": "zip.png",
            ".tar": "zip.png",
            ".gz": "zip.png",
            ".go": "go2.png",
            ".rs": "rust.png",
            ".c": "c.png",
            ".h": "c.png",
            ".cpp": "cpp.png",
            ".hpp": "cpp.png",
        }
        icon_name = names.get(suffix)
        lower_name = path.name.lower()
        if lower_name in ("dockerfile", "dockerfile.gradle") or lower_name.startswith(
            "docker-compose"
        ):
            icon_name = "docker.png"
        elif lower_name in ("cmakelists.txt", "makefile", "justfile"):
            icon_name = "makefile.png"
        icon = icon_dir / (icon_name or "file.png")

    if icon.exists():
        return icon
    return icon_dir / ("folder.png" if directory else "file.png")


def build_explorer_diagram(
    rows: list[Row],
    file_count: int,
    output_path: Path,
    output_format: str,
    icon_dir: Path,
    texts: Optional[dict[str, str]] = None,
) -> tuple[int, int, bool]:
    texts = texts or load_texts()
    root_name = rows[0].name
    rendered_nodes = sum(not row.is_directory for row in rows)
    structure_title = texts["structure_title"].replace("{name}", root_name)
    truncated = file_count > rendered_nodes

    if output_format in ("svg", "png", "pdf", "md", "mmd"):
        row_height = 26
        indent = 22
        left = 18
        width = 980
        height = max(row_height * 3, row_height * (len(rows) + 2))
        if output_format == "svg":
            row_positions: dict[Path, tuple[int, int]] = {}
            icon_definitions: dict[str, str] = {}
            svg_lines = [
                '<?xml version="1.0" encoding="UTF-8"?>',
                f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
                '<rect width="100%" height="100%" fill="#FFFFFF"/>',
                '<rect x="0" y="0" width="100%" height="40" fill="#F6F8FA"/>',
                f'<text x="18" y="26" font-family="Sans-Serif" font-size="13" font-weight="700" fill="#24292F">{html.escape(texts["explorer_header"])}</text>',
            ]

            for index, (depth, name, is_directory, path, parent) in enumerate(rows):
                y = 58 + index * row_height
                x = left + depth * indent
                row_positions[path] = (x, y)
                icon = explorer_icon(path, is_directory, icon_dir)
                svg_lines.append(f'<g transform="translate({x} {y - 16})">')
                if icon.exists():
                    icon_id = f"icon-{icon.stem}"
                    if icon_id not in icon_definitions:
                        encoded = base64.b64encode(icon.read_bytes()).decode("ascii")
                        icon_definitions[icon_id] = (
                            f'<image id="{icon_id}" width="16" height="16" '
                            f'xlink:href="data:image/png;base64,{encoded}"/>'
                        )
                    svg_lines.append(f'<use xlink:href="#{icon_id}" x="18" y="2"/>')
                svg_lines.extend(
                    [
                        f'<text x="40" y="15" font-family="Sans-Serif" font-size="13" fill="#24292F">{html.escape(name)}</text>',
                        "</g>",
                    ]
                )

                if parent is not None:
                    parent_position = row_positions.get(parent)
                    if parent_position is not None:
                        parent_x, parent_y = parent_position
                        svg_lines.extend(
                            [
                                f'<path d="M {parent_x + 34} {parent_y - 3} '
                                f'V {y - 3} H {x + 18}" '
                                'fill="none" stroke="#CBD5E1" stroke-width="1"/>'
                            ]
                        )

            if truncated:
                y = 58 + len(rows) * row_height
                svg_lines.append(
                    f'<text x="{left}" y="{y}" font-family="Sans-Serif" font-size="12" fill="#CF222E">'
                    f'{html.escape(omitted_notice(texts, file_count - rendered_nodes))}</text>'
                )

            svg_lines.append("</svg>")
            if icon_definitions:
                # Right after the opening <svg> tag.
                svg_lines[2:2] = ["<defs>", *icon_definitions.values(), "</defs>"]
            svg_file = add_extension(output_path, "svg")
            svg_file.write_text("\n".join(svg_lines), encoding="utf-8")

        if output_format in ("mmd", "md"):
            mermaid_lines = ["flowchart TB", f'  R["{mermaid_label(root_name)}"]']
            # Rows are in preorder, so a parent gets its id before its children.
            mermaid_node_ids: dict[Path, str] = {rows[0].path: "R"}
            for index, row in enumerate(rows[1:], 1):
                node_id = mermaid_node_ids[row.path] = f"N{index}"
                label = f'"{mermaid_label(row.name)}"'
                shape = f"[/{label}/]" if row.is_directory else f"[{label}]"
                mermaid_lines.append(f"  {mermaid_node_ids[row.parent]} --> {node_id}{shape}")
            # Counted before the omitted notice, which is a node without an edge.
            edges = len(mermaid_lines) - 2
            if truncated:
                notice = omitted_notice(texts, file_count - rendered_nodes)
                mermaid_lines.append(f'  omitted["{mermaid_label(notice)}"]')
                mermaid_lines.append("  style omitted stroke-dasharray: 5 5")
            mermaid_text = "\n".join(mermaid_lines)
            # Mermaid counts UTF-16 units, including the final newline.
            characters = len(mermaid_text.encode("utf-16-le")) // 2 + 1
            over_mermaid_limit = (
                edges > MERMAID_MAX_EDGES or characters > MERMAID_MAX_CHARACTERS
            )
            if over_mermaid_limit:
                print(
                    f"Warning: {display_text(str(add_extension(output_path, output_format)))}: "
                    f"{edges} edges, {characters} characters. Mermaid 12.4.1 draws at most "
                    f"{MERMAID_MAX_EDGES} edges and {MERMAID_MAX_CHARACTERS} characters "
                    "by default; other versions or the host page may allow more. Reduce "
                    "the tree with --max-depth, --include-dir, --exclude or --max-nodes "
                    "(files only), or use --format svg.",
                    file=sys.stderr,
                )

        if output_format == "png":
            try:
                from PIL import Image, ImageDraw, ImageFont
            except ImportError as exc:
                raise RuntimeError(
                    "Missing dependency 'Pillow'. Install it with "
                    "`python -m pip install Pillow`."
                ) from exc

            image = Image.new("RGB", (width, height), (255, 255, 255))
            draw = ImageDraw.Draw(image)
            try:
                font = ImageFont.truetype("DejaVuSans.ttf", 13)
                bold_font = ImageFont.truetype("DejaVuSans-Bold.ttf", 13)
                header_font = ImageFont.truetype("DejaVuSans-Bold.ttf", 13)
            except OSError:
                font = ImageFont.load_default()
                bold_font = font
                header_font = font

            draw.rectangle((0, 0, width, height), fill=(255, 255, 255))
            draw.rectangle((0, 0, width, 40), fill=(246, 248, 250))
            draw.text((18, 12), texts["explorer_header"], fill=(36, 41, 47), font=header_font)

            row_positions = {}
            for index, (depth, name, is_directory, path, parent) in enumerate(rows):
                y = 58 + index * row_height
                x = left + depth * indent
                row_positions[path] = (x, y)
                if parent in row_positions:
                    parent_x, parent_y = row_positions[parent]
                    draw.line(
                        (parent_x + 34, parent_y - 3, parent_x + 34, y - 3, x + 18, y - 3),
                        fill=(203, 213, 225),
                        width=1,
                    )
                icon = explorer_icon(path, is_directory, icon_dir)
                if icon.exists():
                    icon_image = Image.open(icon, formats=["PNG"]).convert("RGBA")
                    icon_image.thumbnail((16, 16), Image.Resampling.LANCZOS)
                    image.paste(
                        icon_image.convert("RGB"),
                        (x + 18, y - 16),
                        icon_image.getchannel("A"),
                    )
                draw.text(
                    (x + 40, y - 19),
                    name,
                    fill=(36, 41, 47),
                    font=bold_font if is_directory else font,
                )

            if truncated:
                y = 58 + len(rows) * row_height
                draw.text(
                    (left, y - 19),
                    omitted_notice(texts, file_count - rendered_nodes),
                    fill=(36, 41, 47),
                    font=font,
                )

            image.save(add_extension(output_path, "png"), format="PNG")
        if output_format == "pdf":
            try:
                from PIL import Image, ImageDraw, ImageFont
            except ImportError as exc:
                raise RuntimeError(
                    "Missing dependency 'Pillow'. Install it with "
                    "`python -m pip install Pillow`."
                ) from exc

            try:
                font = ImageFont.truetype("DejaVuSans.ttf", 13)
                bold_font = ImageFont.truetype("DejaVuSans-Bold.ttf", 13)
                header_font = ImageFont.truetype("DejaVuSans-Bold.ttf", 13)
            except OSError:
                font = ImageFont.load_default()
                bold_font = font
                header_font = font

            rows_per_page = 300
            pdf_pages = []
            for page_start in range(0, len(rows), rows_per_page):
                page_rows = rows[page_start:page_start + rows_per_page]
                continuation_paths = []
                page_paths = {row.path for row in page_rows}
                for _, _, _, _, parent in page_rows:
                    if parent is not None and parent not in page_paths:
                        if parent not in continuation_paths:
                            continuation_paths.append(parent)

                continuation_count = len(continuation_paths)
                page_height = 58 + (len(page_rows) + continuation_count) * row_height + 20
                page = Image.new("RGB", (width, page_height), (255, 255, 255))
                draw = ImageDraw.Draw(page)
                draw.rectangle((0, 0, width, 40), fill=(246, 248, 250))
                draw.text((18, 12), texts["explorer_header"], fill=(36, 41, 47), font=header_font)

                continuation_positions = {}
                for continuation_index, parent in enumerate(continuation_paths):
                    parent_row = next(
                        (
                            row
                            for row in rows
                            if row[3] == parent
                        ),
                        None,
                    )
                    if parent_row is None:
                        continue
                    parent_depth, parent_name, _, _, _ = parent_row
                    y = 58 + continuation_index * row_height
                    x = left + parent_depth * indent
                    continuation_positions[parent] = (x, y)
                    draw.text(
                        (x + 40, y - 19),
                        texts["continues_from"].replace("{name}", parent_name),
                        fill=(87, 96, 106),
                        font=bold_font,
                    )

                local_paths = {
                    path: (depth, index)
                    for index, (depth, name, is_directory, path, parent) in enumerate(
                        page_rows
                    )
                }
                for index, (depth, name, is_directory, path, parent) in enumerate(page_rows):
                    y = 58 + (continuation_count + index) * row_height
                    x = left + depth * indent
                    if parent is not None and parent in local_paths:
                        parent_depth, parent_index = local_paths[parent]
                        parent_x = left + parent_depth * indent
                        parent_y = 58 + (continuation_count + parent_index) * row_height
                        draw.line(
                            (
                                parent_x + 34,
                                parent_y - 3,
                                parent_x + 34,
                                y - 3,
                                x + 18,
                                y - 3,
                            ),
                            fill=(203, 213, 225),
                            width=1,
                        )
                    elif parent is not None and parent in continuation_positions:
                        parent_x, parent_y = continuation_positions[parent]
                        draw.line(
                            (
                                parent_x + 34,
                                parent_y - 3,
                                parent_x + 34,
                                y - 3,
                                x + 18,
                                y - 3,
                            ),
                            fill=(203, 213, 225),
                            width=1,
                        )
                    icon = explorer_icon(path, is_directory, icon_dir)
                    if icon.exists():
                        icon_image = Image.open(icon, formats=["PNG"]).convert("RGBA")
                        icon_image.thumbnail((16, 16), Image.Resampling.LANCZOS)
                        page.paste(
                            icon_image.convert("RGB"),
                            (x + 18, y - 16),
                            icon_image.getchannel("A"),
                        )
                    draw.text(
                        (x + 40, y - 19),
                        name,
                        fill=(36, 41, 47),
                        font=bold_font if is_directory else font,
                    )

                pdf_pages.append(page)

            if not pdf_pages:
                pdf_pages = [Image.new("RGB", (width, 58), (255, 255, 255))]
            if truncated:
                draw_last = ImageDraw.Draw(pdf_pages[-1])
                draw_last.text(
                    (18, pdf_pages[-1].height - 24),
                    omitted_notice(texts, file_count - rendered_nodes),
                    fill=(207, 34, 46),
                    font=font,
                )
            pdf_pages[0].save(
                add_extension(output_path, "pdf"),
                format="PDF",
                # Pillow takes the title from the file name, which may not be UTF-8.
                title=display_text(output_path.name),
                save_all=True,
                append_images=pdf_pages[1:],
            )
        if output_format == "mmd":
            add_extension(output_path, "mmd").write_text(
                mermaid_text + "\n",
                encoding="utf-8",
            )
        if output_format == "md":
            notices = []
            if over_mermaid_limit:
                # Mermaid will not draw the diagram, so repeat what its node says.
                if truncated:
                    notices.append(omitted_notice(texts, file_count - rendered_nodes))
                notices.append(texts["mermaid_limit"])
            add_extension(output_path, "md").write_text(
                f"# {table_cell(structure_title)}\n\n```mermaid\n"
                + mermaid_text
                + "\n```"
                + "".join(f"\n\n> {table_cell(notice)}" for notice in notices)
                + ("\n" if notices else ""),
                encoding="utf-8",
            )
        return file_count, rendered_nodes, truncated

    dot = shutil.which("dot")
    if dot is None:
        raise RuntimeError(
            "Missing Graphviz executable 'dot'. Install Graphviz and ensure it is "
            "available in PATH."
        )

    lines = [
        "digraph ProjectStructure {",
        '  graph [rankdir="LR", bgcolor="white", pad="0.35", nodesep="0.18", ranksep="0.25"];',
        '  node [shape="plaintext", fontname="Sans-Serif", fontsize="12"];',
        '  edge [color="#CBD5E1", arrowsize="0.65"];',
    ]
    node_ids: dict[Path, str] = {}

    def escape_dot_label(label: str) -> str:
        return html.escape(label, quote=True)

    def icon_reference(icon: Path) -> str:
        try:
            relative = icon.relative_to(output_path.parent)
            return "./" + relative.as_posix()
        except ValueError:
            return str(icon)

    for index, (_, name, is_directory, path, parent) in enumerate(rows, 1):
        current_id = node_ids[path] = f"n{index}"
        icon = explorer_icon(path, is_directory, icon_dir)
        text = escape_dot_label(name)
        image = (
            f'<IMG SRC="{html.escape(icon_reference(icon), quote=True)}"/>'
            if icon.exists()
            else ""
        )
        label = (
            f'<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="0" CELLPADDING="2">'
            f'<TR><TD FIXEDSIZE="TRUE" WIDTH="18" HEIGHT="18">'
            f'{image}</TD>'
            f'<TD ALIGN="LEFT">{f"<B>{text}</B>" if is_directory else text}</TD></TR></TABLE>'
        )
        lines.append(f'  {current_id} [label=< {label} >];')
        if parent is not None:
            lines.append(f"  {node_ids[parent]} -> {current_id};")

    if truncated:
        lines.append(
            '  omitted [shape="box", style="rounded,dashed", '
            'fontname="Sans-Serif", fontsize="11", '
            # A backslash starts an escape in a quoted DOT string.
            f'label="{escape_dot_label(omitted_notice(texts, file_count - rendered_nodes).replace(chr(92), chr(92) * 2))}"];'
        )

    lines.append("}")
    dot_source = "\n".join(lines) + "\n"
    dot_file = add_extension(output_path, "dot")
    dot_file.write_text(dot_source, encoding="utf-8")

    if output_format != "dot":
        try:
            completed = subprocess.run(
                [dot, f"-T{output_format}", "-o", str(add_extension(output_path, output_format)), str(dot_file)],
                capture_output=True,
                text=True,
                check=False,
                cwd=str(output_path.parent),
                timeout=300,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("Graphviz timed out after 300 seconds") from exc
        if completed.returncode != 0:
            raise RuntimeError(completed.stderr.strip() or "Graphviz failed")

    return file_count, rendered_nodes, truncated


def generated_file_patterns(
    output_path: Path, formats: Iterable[str], root: Path
) -> list[str]:
    """Exclusion patterns for the files this run writes inside root."""
    output = output_path.parent.resolve() / output_path.name
    if not output.is_relative_to(root):
        return []
    # JPG is converted from a DOT source that stays on disk.
    suffixes = {*formats, *(("dot",) if "jpg" in formats else ())}
    return [
        "/" + glob.escape(add_extension(output, suffix).relative_to(root).as_posix())
        for suffix in sorted(suffixes)
    ]


def main() -> int:
    args = parse_args()
    try:
        root = resolve_argument(args.root, "--root")
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if not root.exists():
        print(f"Error: root directory does not exist: {root}", file=sys.stderr)
        return 2
    if not root.is_dir():
        print(f"Error: root is not a directory: {root}", file=sys.stderr)
        return 2
    if args.max_depth is not None and args.max_depth < 0:
        print("Error: --max-depth cannot be negative.", file=sys.stderr)
        return 2
    if args.max_nodes < 0:
        print("Error: --max-nodes cannot be negative.", file=sys.stderr)
        return 2

    icon_dir = Path(__file__).resolve().parent.parent / "assets" / "icons"
    if args.icon_dir:
        try:
            icon_dir = resolve_argument(args.icon_dir, "--icon-dir")
            usable = icon_dir.is_dir()
        except (OSError, ValueError):
            usable = False
        if not usable:
            print(
                f"Error: --icon-dir is not a directory: {args.icon_dir}",
                file=sys.stderr,
            )
            return 2

    try:
        check_output(args.output)
        texts = load_texts(args.lang)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    try:
        output_path = safe_output(args.output, root)
        formats = (
            ("svg", "png", "pdf", "mmd", "md")
            if args.format == "all"
            else (args.format,)
        )
        exclude = [*args.exclude, *generated_file_patterns(output_path, formats, root)]
        rows, file_count = collect_rows(
            root,
            args.include_dotfiles,
            exclude,
            args.max_depth,
            args.max_nodes,
            tuple(args.include_dir),
        )
        drawn = [
            row.path.relative_to(root).as_posix() for row in rows[1:] if row.is_directory
        ]
        for value in args.include_dir:
            pattern = normalize_include_dir(value, root)
            # "app/*" or "app/**" also draws the files of "app" when it has no directories.
            forms = (pattern, re.sub(r"/\*+$", "", pattern))
            if not any(matches_pattern(path, form) for path in drawn for form in forms):
                print(
                    f"Error: --include-dir '{value}' draws no directory: it does not "
                    f"exist under {root}, or it is excluded, hidden or deeper than "
                    "--max-depth.",
                    file=sys.stderr,
                )
                return 2
        if "png" in formats and len(rows) > PNG_MAX_ROWS:
            problem = (
                f"{len(rows)} rows, and the PNG limit is {PNG_MAX_ROWS}. Use "
                "--format svg, or reduce the tree with --max-depth, --include-dir, "
                "--exclude or --max-nodes (files only)."
            )
            if args.format == "png":
                raise RuntimeError(f"cannot draw {problem}")
            print(
                f"Warning: PNG skipped: {problem} An existing PNG file is not updated.",
                file=sys.stderr,
            )
            formats = tuple(name for name in formats if name != "png")
        # JPG is converted from a DOT source that is written too.
        written = [*formats, *(("dot",) if "jpg" in formats else ())]
        refuse_links(add_extension(output_path, name) for name in written)
        # Once for all formats, so that each conversion warning is printed once.
        if set(formats) - {"md", "mmd"}:
            icon_dir = prepare_icon_cache(
                icon_dir, output_path.parent / ".structure-icons"
            )
        for output_format in formats:
            _, rendered_nodes, truncated = build_explorer_diagram(
                rows=rows,
                file_count=file_count,
                output_path=output_path,
                output_format=output_format,
                icon_dir=icon_dir,
                texts=texts,
            )
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Error while generating diagram: {exc}", file=sys.stderr)
        return 1

    for output_format in formats:
        output_file = add_extension(output_path, output_format)
        print(f"Generated diagram: {display_text(str(output_file))}")

    print(f"Scanned files: {file_count}")
    print(f"Rendered file nodes: {rendered_nodes}")
    if truncated:
        print(
            f"Note: {file_count - rendered_nodes} additional files were omitted.",
            file=sys.stderr,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
