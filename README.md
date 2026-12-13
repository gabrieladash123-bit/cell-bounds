# CellBounds

**Find out what published totals reveal about withheld table cells.**

[![GenVM checks](https://github.com/gabrieladash123-bit/cell-bounds/actions/workflows/checks.yml/badge.svg)](https://github.com/gabrieladash123-bit/cell-bounds/actions/workflows/checks.yml)

[Contract](contracts/cell_bounds.py) · [Tests](tests/direct) · [Submission](SUBMISSION.md)

[StudioNet contract](https://explorer-studio.genlayer.com/address/0x1a1DfFA82c4EeE3d7D601e81DcCB71b79A825a09) · [Finalized proof](proofs/studionet.json) · [Hosted verification](https://github.com/gabrieladash123-bit/cell-bounds/actions/runs/49148371883)

CellBounds audits a proposed publication of a public contingency table. The caller selects which cells to withhold and one cell to test. The contract establishes the smallest and largest integer counts compatible with the proposed release, including its row and column totals. An interval with equal endpoints shows the release determines the withheld count exactly.

```mermaid
flowchart LR
    C[Commit-pinned public CSV] --> L[Leader reconstructs the table and finds extreme completions]
    C --> V[Validators independently reconstruct the publication]
    L --> P[Validate totals, visible cells and residual reachability]
    V --> P
    P --> A[Publish the exact interval and both completions]
```

## What consensus verifies

Each node fetches the CSV directly and aggregates records by the configured row and column labels. The audit retains sorted labels, both sets of totals and the values that would remain visible under the proposed mask. The source is already public. The audit models what the proposed release alone implies. [Cell suppression guidance](https://www.abs.gov.au/statistics/understanding-statistics/data-confidentiality-guide/treating-aggregate-data)

The leader builds a feasible completion from the proposed release and improves the target by moving integer counts along cycles of withheld cells. A row-to-column residual edge allows an increase and a column-to-row edge allows a decrease. The target cell closes each cycle, so both sets of totals stay fixed. A cycle can span more than two rows or columns.

Validators independently fetch and normalize the source. They verify the proposed publication and both completion tables against the actual totals and visible cells. At each endpoint they look for an improving residual path, excluding the target cell itself. An unreachable endpoint gives a cut that rules out further improvement. Integer moves along residual paths also establish that each integer between the two bounds is feasible. [GenLayer nondeterminism](https://docs.genlayer.com/developers/intelligent-contracts/features/non-determinism)

| Method | Result |
| --- | --- |
| Constructor `(repository, commit, path, fields)` | Set a public GitHub source and row, column, count fields. |
| `audit(hidden_mask, target)` | Publish the exact interval and witness tables for a withheld cell. |
| `get_audit(hidden_mask, target)` | Read a finalized audit. |
| `classify(hidden_mask, target, value)` | Check whether a value is possible and whether the count is uniquely determined. |

Cell indices are zero-based and row-major over sorted labels. Bit `i` in the mask withholds cell `i`. Tables may have two to five labels per axis. Extra CSV columns can distinguish subgroups whose counts should be summed. Every row and column pair needs an explicit count, including zero when applicable.

## StudioNet demonstration

The demo aggregates the public `HairEyeColor` table over sex. The proposed release withholds five cells and shows both sets of totals. [R dataset documentation](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/HairEyeColor.html) · [Pinned CSV](https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/cc03c29690889dbe83089f5206e2422db8c3f71f/csv/datasets/HairEyeColor.csv)

| Withheld cell | Feasible interval | Publication determines its value |
| --- | ---: | --- |
| Black hair, blue eyes | 13–88 | No |
| Brown hair, blue eyes | 84–84 | Yes |

The independent replay enumerates all completions for this five-cell mask and compares the resulting intervals and classification checks with StudioNet.

| Finalized StudioNet transaction | Agree votes |
| --- | ---: |
| [Deploy](https://explorer-studio.genlayer.com/tx/0x044f6345772ec1ab27f9f75def80183ddd9fb1657f4a322bd710268ce299108a) | 3/5 |
| [Verify the 13–88 interval](https://explorer-studio.genlayer.com/tx/0xe8dc7a79b2d97b5c1d9f75a053600c82145d2257efa2d37fc5dc1d7050c0e96c) | 3/5 |
| [Verify the uniquely determined count](https://explorer-studio.genlayer.com/tx/0x32d4dcc6773e4f8b2bee610553ed926dcf612c93cd02a5ef751e697527a7513a) | 4/5 |

## Reproduce

```sh
python -m pip install -r requirements-dev.txt
genvm-lint download --version v0.2.16
genvm-lint check contracts/cell_bounds.py
python -m pytest tests/direct -q
npm ci
npm run preflight
npm run verify
```

`npm run verify` independently fetches the public table and checks the deployed source, three finalized receipts, two live audits and six classification queries. [GenVM lint and seven tests](https://github.com/gabrieladash123-bit/cell-bounds/actions/runs/49148146520)
