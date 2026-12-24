# PolicyPilot eval: full

Model `gemini-3.5-flash-lite`, 25 cases.

| Metric | Value |
|---|---|
| Decision accuracy | **21/25 (84%)** |
| Citation recall (must-cite clauses found) | 100% |
| Grounded citations (cited clause was retrieved) | 100% |
| Payout exact match | 100% |
| Avg LLM calls / case | 3.3 |
| Avg tokens / case | 7,647 |
| Avg latency / case | 8s |

| Case | Expected | Got | Must cite | Cited | Tokens |
|---|---|---|---|---|---|
| spec-01 | reject | ✅ reject | 5.1.2 | 5.1.2 | 10,271 |
| spec-02 | approve | ✅ approve | 5.1.2 | 5.1.2 | 7,385 |
| spec-03 | reject | ✅ reject | 5.1.2 | 5.1.2 | 5,378 |
| spec-04 | approve | ✅ approve | 5.1.2 | 5.1.2 | 7,625 |
| spec-05 | reject | ✅ reject | 5.1.2 | 5.1.2 | 9,461 |
| spec-06 | approve | ✅ approve | 5.1.2 | 5.1.2 | 9,284 |
| spec-07 | approve | ✅ approve | 5.1.2 | 5.1.2, 5.1.3 | 12,799 |
| spec-08 | reject | ✅ reject | 5.1.2 | 5.1.2 | 10,334 |
| init-01 | reject | ✅ reject | 5.1.3 | 5.1.3 | 4,828 |
| init-02 | approve | ❌ needs_more_info | 5.1.3 | 5.1.3 | 7,124 |
| init-03 | approve | ❌ needs_more_info | 5.1.3 | 5.1.3 | 7,371 |
| init-04 | approve | ✅ approve |  | 4.2, 5.1.3 | 11,170 |
| ped-01 | reject | ✅ reject | 5.1.1 | 5.1.1 | 9,112 |
| ped-02 | approve | ✅ approve | 5.1.1 | 5.1.1 | 12,914 |
| ped-03 | approve | ❌ needs_more_info | 5.1.1 | 5.1.1 | 7,976 |
| excl-01 | reject | ✅ reject | 5.1.7 | 5.1.7 | 2,997 |
| excl-02 | reject | ✅ reject | 5.1.13 | 5.1.13 | 3,715 |
| excl-03 | reject | ✅ reject | 5.1.15 | 5.1.15 | 3,069 |
| excl-04 | reject | ✅ reject | 5.1.16 | 5.1.16 | 17,914 |
| excl-05 | reject | ✅ reject | 5.1.8 | 5.1.8 | 2,655 |
| excl-06 | reject | ✅ reject | 5.1.11 | 5.1.11 | 2,808 |
| excl-07 | reject | ✅ reject | 5.2.4 | 5.2.4 | 2,986 |
| excl-08 | approve | ❌ needs_more_info | 5.2.4 | 5.1.3, 5.2.4 | 6,874 |
| info-01 | needs_more_info | ✅ needs_more_info |  | 5.1.2 | 6,381 |
| info-02 | needs_more_info | ✅ needs_more_info | 5.1.2 | 5.1.2 | 8,747 |
