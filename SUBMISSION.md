# CellBounds

**Category** · Intelligent Contracts

CellBounds proves which integer counts remain possible for a withheld cell in a proposed aggregate-table release. It finds exact bounds and publishes a feasible completion at each endpoint. Matching endpoints identify when the visible counts and totals fully reveal the withheld value.

The leader and validators independently fetch the public CSV and reconstruct the proposed publication. The leader finds extrema by moving counts along cycles of withheld cells. Validators verify each completion and check that the residual network has no improving path. They approve the result only when the source evidence, feasibility, and both optimality checks agree.

The finalized demo uses the public `HairEyeColor` table. Under one five-cell mask, a withheld count can range from 13 to 88 and another is forced to exactly 84. Independent enumeration matched both onchain intervals and six live classification queries.

[Source and method](README.md) · [StudioNet contract](https://explorer-studio.genlayer.com/address/0x1a1DfFA82c4EeE3d7D601e81DcCB71b79A825a09) · [Interval receipt](https://explorer-studio.genlayer.com/tx/0xe8dc7a79b2d97b5c1d9f75a053600c82145d2257efa2d37fc5dc1d7050c0e96c) · [Unique-count receipt](https://explorer-studio.genlayer.com/tx/0x32d4dcc6773e4f8b2bee610553ed926dcf612c93cd02a5ef751e697527a7513a) · [Proof journal](proofs/studionet.json)
