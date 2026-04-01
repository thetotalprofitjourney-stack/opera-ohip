# Block Reservations in Daily Summary: Data Fidelity Analysis

## Endpoints Compared

| Endpoint | Module | Purpose |
|---|---|---|
| `POST /rsv/async/v1/externalSystems/{extSystemCode}/hotels/{hotelId}/reservations/dailySummary` | RSV Async | Retrieve reservation daily summaries (includes block-originated reservations) |
| `GET /blk/v1/blocks/{blockId}/statistics` | BLK | Retrieve detailed block statistics by date and room type |

## Key Finding

**Block reservations in the dailySummary are flattened into individual reservation records.** The dailySummary does NOT faithfully reproduce the block-level detail available in block/statistics. Each "picked up" block reservation appears as a standard reservation entry, losing the block's inventory, contract, and occupancy-based rate structure.

## Field-by-Field Comparison

### Room Type and Room Count

| Concept | `dailySummary` (per reservation) | `block/statistics` (per room type per date) |
|---|---|---|
| Room type | `roomType` (assigned type, string) | `roomType` (allotment-level type, string) |
| Booked room type | `bookedRoomType` (originally booked type) | Not applicable - block defines allotment grid |
| Room type charged | `roomTypeCharged` (type used for billing) | Not applicable |
| Room number | `room` (specific room assigned) | Not applicable - works with `inventory` count |
| Number of rooms | `noOfRooms` (per reservation, typically 1) | `inventory` (total rooms allocated to block per type/date) |

**Impact:** The dailySummary shows which room type was assigned to each individual reservation, but provides no visibility into the block's total room allocation grid. A block with 50 rooms across 3 types appears as up to 50 individual reservation records, each with its own `roomType` and `noOfRooms` (usually 1).

### Rate Information

| Concept | `dailySummary` | `block/statistics` |
|---|---|---|
| Rate code | `rateCode` (string) | Not present at statistics level |
| Rate amount | `rateAmount` (single scalar number) | `rate.onePerson`, `rate.twoPerson`, `rate.threePerson`, `rate.fourPerson` (occupancy-based breakdown) |
| Average rate | Not present | `averageRate` (number) |
| Currency | `rateAmountCurrency` (ISO code) | Not present in statistics |

**Impact:** Block statistics provide rate breakdowns by occupancy (1-4 persons), which is critical for group pricing. The dailySummary collapses this into a single `rateAmount` per reservation, losing the occupancy-based rate grid.

### Revenue

| Concept | `dailySummary` | `block/statistics` |
|---|---|---|
| Room revenue | `roomRevenue` | Available via `Roomrevenue` statisticType |
| F&B revenue | `fbRevenue` | Not broken out |
| Other revenue | `otherRevenue` | Not broken out |
| Total revenue | `totalRevenue` | Available via `Totalrevenue` statisticType |
| Package revenue | `packageRevenue` | Not present |
| Tax | `tax` | Not present |
| Aggregated revenue | Not present | `revenue` (single aggregated field per room type) |

**Impact:** Revenue detail is actually richer in dailySummary (6 categories vs 1 aggregated). However, block statistics provide revenue aggregated at the room-type level per date, while dailySummary only has per-reservation revenue.

### Guest/Occupancy Information

| Concept | `dailySummary` | `block/statistics` |
|---|---|---|
| Adults | `adults` (per reservation) | Not at this level |
| Children | `children` (per reservation) | Not at this level |
| Persons | Not present | `persons` (aggregated per room type) |

### Block-Specific Statistics (ABSENT from dailySummary)

Block statistics supports 13 statistic types via `statisticType` enum:

| Statistic Type | Description | Present in dailySummary? |
|---|---|---|
| `Contract` | Contracted room allocation | No |
| `Initial` | Initial room allocation | No |
| `Actual` | Actual current allocation | No |
| `Pickup` | Rooms picked up (reserved) | No |
| `Available` | Rooms still available in block | No |
| `Change` | Changes from original allocation | No |
| `Rates` | Rate information | No |
| `Totalavailable` | Total available across types | No |
| `Tentativereservations` | Tentative/unconfirmed reservations | No |
| `Pickuppersons` | Person count for pickups | No |
| `Roomrevenue` | Room revenue by type | No |
| `Totalrevenue` | Total revenue by type | No |
| `Avgroomrate` | Average room rate by type | No |

**Impact:** The entire block lifecycle (contract vs initial vs actual vs pickup vs available) is invisible in the dailySummary. There is no way to determine pickup ratios, remaining availability, or contract compliance from dailySummary data alone.

## What IS Preserved

The `dailySummary` response includes `blockCode` (string, max 20 chars) at the reservation level (`reservationDailySummaryType`), which identifies that a reservation originated from a block. Additionally, `groupId` and `groupName` are available as identifiers.

## Reconciliation Approach

To get a complete picture of block performance, you must cross-reference both endpoints:

1. **From dailySummary:** Extract all reservations where `blockCode` is populated.
2. **From block/statistics:** Use the block ID with `statisticsInstructions` = `[Contract, Initial, Actual, Pickup, Available, Rates]` to get the full block grid.
3. **Cross-reference:** Match `roomType` values between both responses to compare pickup vs allocation.

### Limitations of Cross-Referencing

- The `roomType` in dailySummary reflects the **assigned** room type (which may differ from the originally blocked type if upgrades occurred). Use `bookedRoomType` for better matching.
- `noOfRooms` in dailySummary is per-reservation, while `inventory` in block/statistics is the total block allocation per type.
- Rate amounts in dailySummary are flattened (single amount) vs occupancy-based in block statistics.

## Schema References

- Daily Summary Type: `rsvasync.json` -> `dailySummaryType` (line 2924)
- Reservation Daily Summary Type: `rsvasync.json` -> `reservationDailySummaryType` (line 2632)
- Block Statistics: `blk.json` -> `blockStatistics` (line 54075)
- Block Room Statistics: `blk.json` -> `blockRoomStatisticsType` (line 54165)
- Block Statistics Info: `blk.json` -> `blockStatisticsInfoType` (line 54179)
- Statistics Types Enum: `blk.json` -> `statisticsType` (line 54214)
