# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
import csv
import io
import json
import re

from genlayer import *


COMPONENT = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}")
LABEL = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_. -]{0,47}")


def _read_csv(text: str, fields: list[str]) -> tuple:
    reader = csv.reader(io.StringIO(text), strict=True)
    header = next(reader, [])
    if not 3 <= len(header) <= 24 or len(set(header)) != len(header) or any(field not in header for field in fields):
        raise ValueError("Unexpected CSV header")
    indices = [header.index(field) for field in fields]
    values = {}
    for i, row in enumerate(reader, 1):
        if i > 400 or len(row) != len(header):
            raise ValueError("Unexpected CSV dimensions")
        group, category, quantity = (row[index].strip() for index in indices)
        if not LABEL.fullmatch(group) or not LABEL.fullmatch(category) or not re.fullmatch(r"[0-9]{1,7}", quantity):
            raise ValueError("Invalid cell record")
        key = (group, category)
        values[key] = values.get(key, 0) + int(quantity)
    rows = sorted({row for row, _ in values})
    cols = sorted({col for _, col in values})
    if not 2 <= len(rows) <= 5 or not 2 <= len(cols) <= 5 or len(values) != len(rows) * len(cols):
        raise ValueError("Expected a complete rectangle with two to five labels per axis")
    if not 1 <= sum(values.values()) <= 1_000_000:
        raise ValueError("Unsupported table total")
    return rows, cols, [values[row, col] for row in rows for col in cols]


def _acquire(url: str, fields: list[str]) -> tuple:
    response = gl.nondet.web.get(url)
    if response.status != 200:
        raise gl.vm.UserError("Committed CSV unavailable")
    try:
        if len(response.body) > 100_000:
            raise ValueError("Oversize CSV")
        return _read_csv(response.body.decode("utf-8-sig"), fields)
    except (ValueError, csv.Error):
        raise gl.vm.UserError("Expected a complete public contingency table")


def _margins(cells: list, width: int) -> tuple:
    return ([sum(cells[start:start + width]) for start in range(0, len(cells), width)],
            [sum(cells[col::width]) for col in range(width)])


def _evidence(table: tuple, url: str, fields: list[str], mask: int, target: int) -> dict:
    rows, cols, cells = table
    if mask >= (1 << len(cells)) or target >= len(cells) or not mask & (1 << target):
        raise gl.vm.UserError("Select a withheld cell inside the table")
    row_totals, column_totals = _margins(cells, len(cols))
    return {"url": url, "fields": fields, "rows": rows, "columns": cols, "hidden_mask": mask, "target": target,
            "row_totals": row_totals, "column_totals": column_totals,
            "visible": [None if mask & (1 << i) else value for i, value in enumerate(cells)]}


def _arcs(cells: list, width: int, mask: int, target: int, total: int):
    height = len(cells) // width
    for i, value in enumerate(cells):
        if i == target or not mask & (1 << i):
            continue
        r, c = divmod(i, width)
        column = height + c
        if value < total:
            yield (r, column, i, 1, total - value)
        if value > 0:
            yield (column, r, i, -1, value)


def _endpoints(size: int, width: int, target: int, maximize: bool) -> tuple:
    row, column = divmod(target, width)
    column += size // width
    return (column, row) if maximize else (row, column)


def _augmenting_path(arcs: list, start: int, end: int) -> list:
    parents = {start: None}
    queue = [start]
    for node in queue:
        if node == end:
            path = []
            while node != start:
                edge = parents[node]
                path.append(edge)
                node = edge[0]
            return path
        for edge in arcs:
            src, dst, _, _, _ = edge
            if src == node and dst not in parents:
                parents[dst] = edge
                queue.append(dst)
    return []


def _complete(evidence: dict) -> list:
    width, height = len(evidence["columns"]), len(evidence["rows"])
    start, end = height + width, height + width + 1
    total = sum(evidence["row_totals"])
    cells = [0 if value is None else value for value in evidence["visible"]]
    public_rows, public_cols = _margins(cells, width)
    row_left = [margin - visible for margin, visible in zip(evidence["row_totals"], public_rows)]
    col_left = [margin - visible for margin, visible in zip(evidence["column_totals"], public_cols)]
    while any(row_left):
        arcs = list(_arcs(cells, width, evidence["hidden_mask"], -1, total))
        arcs.extend((start, row, -1, 0, capacity) for row, capacity in enumerate(row_left) if capacity > 0)
        arcs.extend((height + col, end, -1, 0, capacity) for col, capacity in enumerate(col_left) if capacity > 0)
        path = _augmenting_path(arcs, start, end)
        if not path:
            raise gl.vm.UserError("Published counts admit no completion")
        flow = min(edge[4] for edge in path)
        row_left[path[-1][1]] -= flow
        col_left[path[0][0] - height] -= flow
        for _, _, index, direction, _ in path[1:-1]:
            cells[index] += direction * flow
    return cells


def _extreme(initial: list, width: int, mask: int, target: int, maximize: bool) -> dict:
    cells = initial.copy()
    total = sum(cells)
    start, end = _endpoints(len(cells), width, target, maximize)
    while True:
        room = total - cells[target] if maximize else cells[target]
        if not room:
            break
        path = _augmenting_path(list(_arcs(cells, width, mask, target, total)), start, end)
        if not path:
            break
        flow = min(room, min(edge[4] for edge in path))
        for _, _, index, direction, _ in path:
            cells[index] += direction * flow
        cells[target] += flow if maximize else -flow
    return {"value": cells[target], "cells": cells}


def _verify_extreme(claim, evidence: dict, maximize: bool) -> bool:
    if not isinstance(claim, dict) or set(claim) != {"value", "cells"}:
        return False
    value, cells = claim["value"], claim["cells"]
    visible, target = evidence["visible"], evidence["target"]
    if (type(value) is not int or not isinstance(cells, list) or len(cells) != len(visible)
            or any(type(amount) is not int or amount < 0 for amount in cells) or cells[target] != value):
        return False
    if any(public is not None and public != amount for public, amount in zip(visible, cells)):
        return False
    width = len(evidence["columns"])
    if _margins(cells, width) != (evidence["row_totals"], evidence["column_totals"]):
        return False
    total = sum(evidence["row_totals"])
    if value == (total if maximize else 0):
        return True

    # The reachable vertices form a cut. An improving circulation must cross it.
    start, end = _endpoints(len(cells), width, target, maximize)
    arcs = list(_arcs(cells, width, evidence["hidden_mask"], target, total))
    seen = {start}
    for _ in range(len(evidence["rows"]) + width - 1):
        next_seen = seen | {dst for src, dst, *_ in arcs if src in seen}
        if next_seen == seen:
            break
        seen = next_seen
    return end not in seen


class CellBounds(gl.Contract):
    url: str
    fields: str
    audits: TreeMap[str, str]

    def __init__(self, repository: str, commit: str, path: str, fields: list[str]):
        parts = repository.split("/")
        if len(parts) != 2 or any(not COMPONENT.fullmatch(part) for part in parts) or not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise gl.vm.UserError("Expected owner/repository and a pinned Git commit")
        if len(path) > 160 or not path.endswith(".csv") or any(not COMPONENT.fullmatch(part) for part in path.split("/")):
            raise gl.vm.UserError("Expected a relative CSV path")
        if len(fields) != 3 or len(set(fields)) != 3 or any(not LABEL.fullmatch(field) for field in fields):
            raise gl.vm.UserError("Expected row, column and count fields")
        self.url = f"https://raw.githubusercontent.com/{repository}/{commit}/{path}"
        self.fields = json.dumps(fields)

    @gl.public.view
    def get_audit(self, hidden_mask: u32, target: u8) -> dict | None:
        key = f"{int(hidden_mask)}:{int(target)}"
        return json.loads(self.audits[key]) if key in self.audits else None

    @gl.public.write
    def audit(self, hidden_mask: u32, target: u8) -> dict:
        mask, cell = int(hidden_mask), int(target)
        if mask >= 1 << 25 or cell >= 25 or not mask & (1 << cell):
            raise gl.vm.UserError("Select a withheld cell inside the table")
        key = f"{mask}:{cell}"
        if key in self.audits:
            return json.loads(self.audits[key])
        url, fields = self.url, json.loads(self.fields)

        def leader():
            table = _acquire(url, fields)
            evidence = _evidence(table, url, fields, mask, cell)
            width = len(table[1])
            initial = _complete(evidence)
            return json.dumps({"evidence": evidence,
                               "lower": _extreme(initial, width, mask, cell, False),
                               "upper": _extreme(initial, width, mask, cell, True)})

        def validator(outcome):
            if not isinstance(outcome, gl.vm.Return) or not isinstance(outcome.calldata, str):
                return False
            try:
                table = _acquire(url, fields)
                expected = _evidence(table, url, fields, mask, cell)
                claim = json.loads(outcome.calldata)
            except (gl.vm.UserError, ValueError):
                return False
            if not isinstance(claim, dict) or set(claim) != {"evidence", "lower", "upper"}:
                return False
            return (json.dumps(claim["evidence"], sort_keys=True) == json.dumps(expected, sort_keys=True)
                    and _verify_extreme(claim["lower"], expected, False)
                    and _verify_extreme(claim["upper"], expected, True))

        result = gl.vm.run_nondet_unsafe(leader, validator)
        self.audits[key] = result
        return json.loads(result)

    @gl.public.view
    def classify(self, hidden_mask: u32, target: u8, value: u32) -> dict:
        audit = self.get_audit(hidden_mask, target)
        if audit is None:
            raise gl.vm.UserError("Unknown audit")
        low, high = audit["lower"]["value"], audit["upper"]["value"]
        return {"possible": low <= int(value) <= high, "uniquely_determined": low == high}
