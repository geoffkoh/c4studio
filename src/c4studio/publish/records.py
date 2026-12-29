"""Records from the project folder: requirements and the like (PP-308).

A ``records`` section reads one of three sources, named by its ``source``:

- **a folder of Markdown files**, each opening with a YAML header between
  ``---`` lines, the way Jekyll, Hugo and Obsidian write them. The header
  gives ``id``, ``title``, ``status`` and ``elements``; the text after it
  is the record's body, in Markdown. Read recursively, files and folders
  starting with ``.`` left out, and sorted by id so ``REQ-2`` comes before
  ``REQ-10``;
- **a CSV file** with the columns ``id,title,status,elements,description``
  (``elements`` separated by ``;``), as Jira or DOORS export them, kept
  in the file's order;
- **a JSON or YAML file** with a list of ``records``, in the words CALM
  uses for a node: ``unique-id``, ``record-type``, ``name``,
  ``description``, ``status``, ``elements`` and ``metadata`` (PP-418).
  CALM has no such file of its own. Kept in the file's order.

Any other header key or column is shown on the record's page as a
property. A record's ``elements`` are element ids — DSL identifiers, or
CALM ``unique-id``s — and link the record and those elements' pages both
ways. Every mistake is a ``TemplateError`` naming the file and the place.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from c4studio.publish.yamlfile import (
    Fields,
    TemplateError,
    load_yaml,
    load_yaml_file,
)

#: The header keys and columns a record understands; any other is a property.
KNOWN_FIELDS = ("id", "title", "status", "elements", "description")

#: The Markdown suffixes a records folder is read for.
MARKDOWN_SUFFIXES = (".md", ".markdown")

#: The keys of one record in a JSON or YAML file, in CALM's words.
DOCUMENT_FIELDS = (
    "unique-id",
    "record-type",
    "name",
    "description",
    "status",
    "elements",
    "metadata",
)

_DOCUMENT_SUFFIXES = (".json", ".yaml", ".yml")

_FENCE = re.compile(r"^(---|\.\.\.)\s*$")


@dataclass(frozen=True)
class Record:
    """One record.

    Attributes:
        id: Its id, such as ``REQ-012``.
        title: Its title; its id when it has none.
        status: Its status, or empty.
        elements: The ids of the elements it concerns, as written.
        kind: What sort of record it is, such as ``assumption``, or empty.
        description: Its short text, which ``body`` opens with, or empty.
        body: Its text, as Markdown.
        properties: Every other header key or column, with its value as
            text, in the order written.
        folder: The folder of the file it was read from, which its images
            and links start from.
        filename: The Markdown file that is this record alone, or empty.
        origin: Where it was read, for messages: a file, or a CSV row.
    """

    id: str
    title: str
    status: str = ""
    elements: tuple[str, ...] = ()
    kind: str = ""
    description: str = ""
    body: str = ""
    properties: tuple[tuple[str, str], ...] = ()
    folder: str = ""
    filename: str = ""
    origin: str = ""


def load_records(source: Path) -> list[Record]:
    """Read the records at ``source``: a folder of Markdown, a CSV, or a
    JSON or YAML file.

    Raises:
        TemplateError: ``source`` is neither, or a record cannot be read
            as written, or two records share an id.
    """
    if source.is_dir():
        records = sorted(
            (_markdown_record(path) for path in _markdown_files(source)),
            key=lambda record: _natural(record.id),
        )
    elif source.is_file() and source.suffix.lower() == ".csv":
        records = _csv_records(source)
    elif source.is_file() and source.suffix.lower() in _DOCUMENT_SUFFIXES:
        records = _document_records(source)
    else:
        raise TemplateError(
            f"{source}: records come from a folder of Markdown files, "
            "or a .csv, .json or .yaml file"
        )
    seen: dict[str, Record] = {}
    for record in records:
        key = record.id.casefold()
        if key in seen:
            raise TemplateError(
                f'{record.origin}: id "{record.id}" is also used by '
                f"{seen[key].origin}; each record needs its own"
            )
        seen[key] = record
    return records


def _markdown_files(folder: Path) -> list[Path]:
    return sorted(
        path
        for path in folder.rglob("*")
        if path.is_file()
        and path.suffix.lower() in MARKDOWN_SUFFIXES
        and not any(part.startswith(".") for part in path.relative_to(folder).parts)
    )


def split_header(text: str, origin: str) -> tuple[str, str]:
    """Split a Markdown file into its YAML header and its body.

    Raises:
        TemplateError: The file does not open with a ``---`` line, or the
            header is never closed.
    """
    lines = text.lstrip("﻿").splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        raise TemplateError(
            f"{origin}: no YAML header; a record opens with a --- line, "
            "its fields, and another --- line"
        )
    for end in range(1, len(lines)):
        if _FENCE.match(lines[end]):
            return "".join(lines[1:end]), "".join(lines[end + 1 :])
    raise TemplateError(f"{origin}: the YAML header is never closed with ---")


def _markdown_record(path: Path) -> Record:
    origin = str(path)
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise TemplateError(f"{origin}: cannot be read: {exc}") from None
    header_text, body = split_header(text, origin)
    fields = Fields(origin)
    header = load_yaml(header_text, origin)
    if header is None:
        header = {}
    if not isinstance(header, dict):
        raise fields.error("header", "must be a mapping of fields")
    for key in header:
        if not isinstance(key, str):
            raise fields.error(str(key), "a field name must be text")
    elements: tuple[str, ...] = ()
    if header.get("elements") is not None:
        raw = header["elements"]
        if isinstance(raw, str):
            elements = _split(raw, ",")
        else:
            elements = tuple(
                fields.text(item, f"elements[{i}]")
                for i, item in enumerate(fields.sequence(raw, "elements"))
            )
    record_id = fields.text(header["id"], "id") if "id" in header else path.stem.strip()
    body_text = body.strip("\n")
    description = ""
    if header.get("description") is not None:
        description = fields.text(header["description"], "description")
        body_text = f"{description}\n\n{body_text}" if body_text else description
    return Record(
        id=record_id,
        title=_optional(fields, header, "title") or record_id,
        status=_optional(fields, header, "status"),
        elements=elements,
        description=description,
        body=body_text,
        properties=tuple(
            (key, display(value))
            for key, value in header.items()
            if key not in KNOWN_FIELDS and value is not None
        ),
        folder=str(path.parent),
        filename=path.name,
        origin=origin,
    )


def _optional(fields: Fields, header: dict[str, Any], key: str) -> str:
    value = header.get(key)
    return "" if value is None else fields.text(value, key)


def display(value: Any) -> str:
    """A header value as text: a list joined by commas, a date in ISO
    form, ``true``/``false`` as written."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, dt.date | dt.datetime):
        return value.isoformat()
    if isinstance(value, list):
        return ", ".join(display(item) for item in value)
    if isinstance(value, dict):
        return ", ".join(f"{k}: {display(v)}" for k, v in value.items())
    return str(value)


def _csv_records(path: Path) -> list[Record]:
    origin = str(path)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise TemplateError(f"{origin}: cannot be read: {exc}") from None
    reader = csv.reader(text.splitlines())
    try:
        rows = list(reader)
    except csv.Error as exc:
        raise TemplateError(
            f"{origin}, line {reader.line_num}: not valid CSV: {exc}"
        ) from None
    if not rows:
        raise TemplateError(f"{origin}: empty; the first row names the columns")
    columns = [column.strip() for column in rows[0]]
    lowered = [column.lower() for column in columns]
    if "id" not in lowered:
        raise TemplateError(
            f"{origin}: no id column (columns: {', '.join(KNOWN_FIELDS)}, "
            "and any others as properties)"
        )
    for i, column in enumerate(lowered):
        if not column:
            raise TemplateError(f"{origin}: column {i + 1} has no name")
        if lowered.index(column) != i:
            raise TemplateError(f'{origin}: column "{columns[i]}" appears twice')
    records: list[Record] = []
    for line, row in enumerate(rows[1:], start=2):
        if not any(cell.strip() for cell in row):
            continue
        place = f"{origin}, row {line}"
        if len(row) > len(columns):
            raise TemplateError(
                f"{place}: {len(row)} cells under {len(columns)} columns"
            )
        cells = {
            lowered[i]: (row[i].strip() if i < len(row) else "")
            for i in range(len(columns))
        }
        if not cells["id"]:
            raise TemplateError(f"{place}: the id is empty")
        records.append(
            Record(
                id=cells["id"],
                title=cells.get("title") or cells["id"],
                status=cells.get("status", ""),
                elements=_split(cells.get("elements", ""), ";"),
                description=cells.get("description", ""),
                body=cells.get("description", ""),
                properties=tuple(
                    (columns[i], cells[column])
                    for i, column in enumerate(lowered)
                    if column not in KNOWN_FIELDS and cells[column]
                ),
                folder=str(path.parent),
                origin=place,
            )
        )
    return records


def _document_records(path: Path) -> list[Record]:
    """The records of a JSON or YAML file: ``{"records": [...]}``."""
    origin = str(path)
    fields = Fields(origin)
    if path.suffix.lower() == ".json":
        try:
            document = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError) as exc:
            raise TemplateError(f"{origin}: cannot be read: {exc}") from None
        except json.JSONDecodeError as exc:
            raise TemplateError(
                f"{origin}, line {exc.lineno}: not valid JSON: {exc.msg}"
            ) from None
    else:
        document = load_yaml_file(path)
    top = fields.mapping(
        document, "", allowed=("$schema", "records"), required=("records",)
    )
    return [
        _document_record(fields, entry, f"records[{i}]")
        for i, entry in enumerate(fields.sequence(top["records"], "records"))
    ]


def _document_record(fields: Fields, value: Any, place: str) -> Record:
    entry = fields.mapping(
        value, place, allowed=DOCUMENT_FIELDS, required=("unique-id",)
    )

    def text(key: str) -> str:
        found = entry.get(key)
        return "" if found is None else fields.text(found, f"{place}.{key}")

    # As CALM's own metadata: an object, or a list of them.
    metadata = entry.get("metadata")
    parts = metadata if isinstance(metadata, list) else [metadata or {}]
    properties: dict[str, str] = {}
    for part in parts:
        if not isinstance(part, dict):
            raise fields.error(f"{place}.metadata", "must be a mapping of fields")
        properties |= {str(k): display(v) for k, v in part.items() if v is not None}
    record_id = fields.text(entry["unique-id"], f"{place}.unique-id")
    description = text("description")
    return Record(
        id=record_id,
        title=text("name") or record_id,
        status=text("status"),
        elements=fields.texts(entry["elements"], f"{place}.elements")
        if entry.get("elements") is not None
        else (),
        kind=text("record-type"),
        description=description,
        body=description,
        properties=tuple(properties.items()),
        folder=str(Path(fields.origin).parent),
        origin=f"{fields.origin}: {place}",
    )


def _split(text: str, separator: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in text.split(separator) if part.strip())


def _natural(text: str) -> list[tuple[int, int | str]]:
    """A sort key that orders the numbers in ``text`` by value."""
    return [
        (0, int(part)) if part.isdigit() else (1, part.casefold())
        for part in re.split(r"(\d+)", text)
        if part
    ]
