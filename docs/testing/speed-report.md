# Speed test results

Run on **2026-12-08 05:32 UTC** against `http://localhost:8014` with `backend/scripts/speed_check.py`.
Setup: availability from `rdap`, prices from Porkbun, NameSilo, Dynadot, database `ok`. Times include the full HTTP round trip.

| What | Requests | Average | Median | 95th percentile | Slowest |
|---|---|---|---|---|---|
| New search (fresh registry lookup) | 20 | 547 ms | 505 ms | 658 ms | 2,127 ms |
| Repeat search (cached availability) | 20 | 29 ms | 29 ms | 33 ms | 34 ms |
| 10 searches at the same time (each) | 10 | 1,290 ms | 1,188 ms | 2,040 ms | 2,040 ms |
| Suggestions, first time (ai) | 3 | 6,090 ms | 6,008 ms | 6,388 ms | 6,388 ms |
| Suggestions, repeated (cached) | 3 | 17 ms | 16 ms | 20 ms | 20 ms |
| Price history | 10 | 10 ms | 10 ms | 14 ms | 14 ms |

The 10 simultaneous searches all finished within **2,043 ms** in total.

## How to read this

- **New search** includes the live registry lookup (RDAP) over the internet; registrar prices come from lists already in memory.
- **Repeat search** is answered from the 5-minute availability cache, which is what most repeat visits hit.
- **Suggestions, first time** includes the AI call plus availability checks for each idea; the result is cached for an hour.
- The 95th percentile means 95 out of 100 requests were at least this fast.
