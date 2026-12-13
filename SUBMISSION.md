# CellBounds

**Category** · Intelligent Contracts

CellBounds proves which integer counts remain possible for a withheld cell in a proposed aggregate-table release. It finds exact bounds and publishes a feasible completion at each endpoint. Matching endpoints identify when the visible counts and totals fully reveal the withheld value.

The leader and validators independently fetch the public CSV and reconstruct the proposed publication. The leader finds extrema by moving counts along cycles of withheld cells. Validators verify each completion and check that the residual network has no improving path. They approve the result only when the source evidence, feasibility, and both optimality checks agree.

[Source, method and StudioNet demonstration](README.md)
