# PolicyPilot eval: v3-forced-exit

Model `gemini-3.5-flash-lite`, 25 cases.

| Metric | Value |
|---|---|
| Decision accuracy | **25/25 (100%)** |
| Citation recall (must-cite clauses found) | 100% |
| Grounded citations (cited clause was retrieved) | 100% |
| Payout exact match | 100% |
| Avg LLM calls / case | 2.9 |
| Avg tokens / case | 8,180 |
| Avg latency / case | 9s |

| Case | Expected | Got | Must cite | Cited | Tokens |
|---|---|---|---|---|---|
| spec-01 | reject | ✅ reject | 5.1.2 | 5.1.2 | 10,111 |
| spec-02 | approve | ✅ approve | 5.1.2 | 5.1.2 | 7,527 |
| spec-03 | reject | ✅ reject | 5.1.2 | 5.1.2 | 9,162 |
| spec-04 | approve | ✅ approve | 5.1.2 | 4.2.1, 5.1.2 | 7,367 |
| spec-05 | reject | ✅ reject | 5.1.2 | 5.1.2 | 5,300 |
| spec-06 | approve | ✅ approve | 5.1.2 | 2.1.36, 5.1.2 | 8,895 |
| spec-07 | approve | ✅ approve | 5.1.2 | 5.1.2, 5.1.3 | 8,239 |
| spec-08 | reject | ✅ reject | 5.1.2 | 5.1.2 | 5,571 |
| init-01 | reject | ✅ reject | 5.1.3 | 5.1.3 | 7,627 |
| init-02 | approve | ✅ approve | 5.1.3 | 5.1.3 | 5,969 |
| init-03 | approve | ✅ approve | 5.1.3 | 5.1.3 | 6,166 |
| init-04 | approve | ✅ approve |  | 5.1.1, 5.1.2, 5.1.3 | 8,191 |
| ped-01 | reject | ✅ reject | 5.1.1 | 5.1.1 | 9,644 |
| ped-02 | approve | ✅ approve | 5.1.1 | 5.1.1 | 9,550 |
| ped-03 | approve | ✅ approve | 5.1.1 | 5.1.1 | 8,556 |
| excl-01 | reject | ✅ reject | 5.1.7 | 5.1.7 | 3,781 |
| excl-02 | reject | ✅ reject | 5.1.13 | 5.1.13 | 3,169 |
| excl-03 | reject | ✅ reject | 5.1.15 | 5.1.15 | 3,433 |
| excl-04 | reject | ✅ reject | 5.1.16 | 5.1.16 | 44,530 |
| excl-05 | reject | ✅ reject | 5.1.8 | 5.1.8 | 2,704 |
| excl-06 | reject | ✅ reject | 5.1.11 | 5.1.11 | 4,280 |
| excl-07 | reject | ✅ reject | 5.2.4 | 5.2.4 | 3,219 |
| excl-08 | approve | ✅ approve | 5.2.4 | 5.2.4 | 3,562 |
| info-01 | needs_more_info | ✅ needs_more_info |  | 5.1.2 | 3,507 |
| info-02 | needs_more_info | ✅ needs_more_info | 5.1.2 | 5.1.2 | 14,432 |
