# PolicyPilot eval: v2-coverage-prompt

Model `gemini-3.5-flash-lite`, 25 cases.

| Metric | Value |
|---|---|
| Decision accuracy | **24/25 (96%)** |
| Citation recall (must-cite clauses found) | 96% |
| Grounded citations (cited clause was retrieved) | 100% |
| Payout exact match | 100% |
| Avg LLM calls / case | 3.3 |
| Avg tokens / case | 8,565 |
| Avg latency / case | 9s |

| Case | Expected | Got | Must cite | Cited | Tokens |
|---|---|---|---|---|---|
| spec-01 | reject | ✅ reject | 5.1.2 | 5.1.2 | 8,960 |
| spec-02 | approve | ✅ approve | 5.1.2 | 5.1.2 | 5,813 |
| spec-03 | reject | ✅ reject | 5.1.2 | 5.1.2 | 7,776 |
| spec-04 | approve | ✅ approve | 5.1.2 | 5.1.2 | 9,636 |
| spec-05 | reject | ✅ reject | 5.1.2 | 5.1.2 | 8,816 |
| spec-06 | approve | ✅ approve | 5.1.2 | 5.1.2 | 8,439 |
| spec-07 | approve | ✅ approve | 5.1.2 | 5.1.2, 5.1.3 | 12,069 |
| spec-08 | reject | ✅ reject | 5.1.2 | 5.1.2 | 10,946 |
| init-01 | reject | ✅ reject | 5.1.3 | 5.1.3 | 7,933 |
| init-02 | approve | ✅ approve | 5.1.3 | 2.1.36, 5.1.3 | 9,315 |
| init-03 | approve | ✅ approve | 5.1.3 | 5.1.3 | 7,896 |
| init-04 | approve | ✅ approve |  | 5.1.3 | 8,635 |
| ped-01 | reject | ✅ reject | 5.1.1 | 5.1.1 | 10,678 |
| ped-02 | approve | ✅ approve | 5.1.1 | 5.1.1 | 7,765 |
| ped-03 | approve | ✅ approve | 5.1.1 | 5.1.1 | 10,503 |
| excl-01 | reject | ✅ reject | 5.1.7 | 5.1.7 | 3,731 |
| excl-02 | reject | ✅ reject | 5.1.13 | 5.1.13 | 3,847 |
| excl-03 | reject | ✅ reject | 5.1.15 | 5.1.15 | 3,148 |
| excl-04 | reject | ❌ None | 5.1.16 |  | 26,143 |
| excl-05 | reject | ✅ reject | 5.1.8 | 5.1.8 | 4,161 |
| excl-06 | reject | ✅ reject | 5.1.11 | 5.1.11 | 3,273 |
| excl-07 | reject | ✅ reject | 5.2.4 | 5.2.4 | 8,471 |
| excl-08 | approve | ✅ approve | 5.2.4 | 5.1.3, 5.2.4 | 8,812 |
| info-01 | needs_more_info | ✅ needs_more_info |  | 5.1.1, 5.1.2 | 5,261 |
| info-02 | needs_more_info | ✅ needs_more_info | 5.1.2 | 5.1.2 | 12,103 |
