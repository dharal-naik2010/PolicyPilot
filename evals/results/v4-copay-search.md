# PolicyPilot eval: v4-copay-search

Model `gemini-3.5-flash-lite`, 25 cases.

| Metric | Value |
|---|---|
| Decision accuracy | **24/25 (96%)** |
| Citation recall (must-cite clauses found) | 100% |
| Grounded citations (cited clause was retrieved) | 100% |
| Payout exact match | 100% |
| Avg LLM calls / case | 3.2 |
| Avg tokens / case | 9,006 |
| Avg latency / case | 8s |

**Drift vs `v3-forced-exit`** (gemini-3.5-flash-lite): accuracy 100% → 96%. Regressions: info-02. Fixed: none.

| Case | Expected | Got | Must cite | Cited | Tokens |
|---|---|---|---|---|---|
| spec-01 | reject | ✅ reject | 5.1.2 | 5.1.2 | 8,765 |
| spec-02 | approve | ✅ approve | 5.1.2 | 5.1.2 | 8,852 |
| spec-03 | reject | ✅ reject | 5.1.2 | 5.1.2 | 8,819 |
| spec-04 | approve | ✅ approve | 5.1.2 | 5.1.2 | 9,106 |
| spec-05 | reject | ✅ reject | 5.1.2 | 5.1.2 | 9,120 |
| spec-06 | approve | ✅ approve | 5.1.2 | 5.1.2 | 9,608 |
| spec-07 | approve | ✅ approve | 5.1.2 | 5.1.2, 5.1.3 | 6,404 |
| spec-08 | reject | ✅ reject | 5.1.2 | 5.1.2 | 10,349 |
| init-01 | reject | ✅ reject | 5.1.3 | 5.1.3 | 7,638 |
| init-02 | approve | ✅ approve | 5.1.3 | 5.1.3, 6.1.13 | 13,372 |
| init-03 | approve | ✅ approve | 5.1.3 | 4.2.1, 5.1.3 | 10,998 |
| init-04 | approve | ✅ approve |  | 5.1.1, 5.1.2, 5.1.3 | 20,093 |
| ped-01 | reject | ✅ reject | 5.1.1 | 5.1.1 | 10,419 |
| ped-02 | approve | ✅ approve | 5.1.1 | 5.1.1 | 17,004 |
| ped-03 | approve | ✅ approve | 5.1.1 | 5.1.1 | 8,051 |
| excl-01 | reject | ✅ reject | 5.1.7 | 5.1.7 | 3,394 |
| excl-02 | reject | ✅ reject | 5.1.13 | 5.1.13 | 3,261 |
| excl-03 | reject | ✅ reject | 5.1.15 | 5.1.15 | 3,766 |
| excl-04 | reject | ✅ reject | 5.1.16 | 5.1.16 | 24,068 |
| excl-05 | reject | ✅ reject | 5.1.8 | 5.1.8 | 4,192 |
| excl-06 | reject | ✅ reject | 5.1.11 | 5.1.11 | 3,060 |
| excl-07 | reject | ✅ reject | 5.2.4 | 2.1.11, 5.2.4 | 7,794 |
| excl-08 | approve | ✅ approve | 5.2.4 | 5.1.3, 5.2.4 | 4,022 |
| info-01 | needs_more_info | ✅ needs_more_info |  | 5.1.2 | 3,702 |
| info-02 | needs_more_info | ❌ reject | 5.1.2 | 5.1.2 | 9,292 |
