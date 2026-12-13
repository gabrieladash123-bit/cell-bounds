import json
import re

import pytest


COMMIT = "a" * 40
URL = f"https://raw.githubusercontent.com/team/counts/{COMMIT}/sample.csv"
FIELDS = ["Row", "Col", "Freq"]
CELLS = [4, 1, 2, 1, 5, 2, 3, 2, 1]
ROWS = [f"{chr(65 + i // 3)},{i % 3},{value}" for i, value in enumerate(CELLS)]
MASK = 91  # The top-left block and the first cell in the third row.
CYCLE = 371  # A single six-edge cycle with no hidden 2-by-2 block.


@pytest.fixture
def contract(direct_deploy):
    return direct_deploy("contracts/cell_bounds.py", "team/counts", COMMIT, "sample.csv", FIELDS,
                         sdk_version="v0.2.16")


def supply(vm, rows):
    vm.clear_mocks()
    payload = "Row,Col,Freq\n" + "\n".join(rows) + "\n"
    vm.mock_web(re.escape(URL), {"status": 200, "body": payload.encode()})


def test_interval_and_disclosed_count(direct_vm, contract, direct_bob):
    supply(direct_vm, ROWS)
    with direct_vm.prank(direct_bob):
        result = contract.audit(MASK, 0)
    assert result["lower"]["value"] == 0 and result["upper"]["value"] == 5
    assert result["evidence"]["visible"][:3] == [None, None, 2]
    assert direct_vm.run_validator() is True
    unique = contract.audit(MASK, 6)
    assert unique["lower"]["value"] == unique["upper"]["value"] == 3
    assert direct_vm.run_validator() is True
    assert contract.classify(MASK, 0, 5) == {"possible": True, "uniquely_determined": False}
    assert contract.classify(MASK, 0, 6) == {"possible": False, "uniquely_determined": False}
    assert contract.classify(MASK, 6, 3) == {"possible": True, "uniquely_determined": True}
    direct_vm.clear_mocks()
    assert contract.audit(MASK, 0) == contract.get_audit(MASK, 0) == result


def test_longer_cycle_and_false_bound_rejection(direct_vm, contract):
    supply(direct_vm, ROWS)
    result = contract.audit(CYCLE, 0)
    assert [result[side]["value"] for side in ("lower", "upper")] == [3, 5]
    assert direct_vm.run_validator() is True
    middle = {"value": 4, "cells": CELLS}
    assert direct_vm.run_validator(leader_result=json.dumps({**result, "upper": middle})) is False
    broken = {**result["upper"], "cells": [*result["upper"]["cells"][:-1], 99]}
    assert direct_vm.run_validator(leader_result=json.dumps({**result, "upper": broken})) is False


def test_independent_fetch_uses_normalized_margins_and_visible_cells(direct_vm, contract):
    supply(direct_vm, ROWS)
    contract.audit(MASK, 0)
    supply(direct_vm, reversed(ROWS))
    assert direct_vm.run_validator() is True
    supply(direct_vm, [*ROWS[:-1], "C,2,2"])
    assert direct_vm.run_validator() is False


@pytest.mark.parametrize("rows", [ROWS[:-1], [*ROWS, "A,0,-1"], [*ROWS, "A,0,9999999"]])
def test_rejects_invalid_source(direct_vm, contract, rows):
    supply(direct_vm, rows)
    with direct_vm.expect_revert("Expected a complete public contingency table"):
        contract.audit(MASK, 0)
    assert contract.get_audit(MASK, 0) is None


def test_rejects_masks_outside_source_shape(direct_vm, contract):
    supply(direct_vm, ROWS)
    with direct_vm.expect_revert("Select a withheld cell inside the table"):
        contract.audit(1 << 12, 12)
    with direct_vm.expect_revert("Select a withheld cell inside the table"):
        contract.audit(MASK, 2)
