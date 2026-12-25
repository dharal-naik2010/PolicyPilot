# PolicyPilot eval: star-v1

Model `gemini-3.5-flash-lite`, 8 cases.

| Metric | Value |
|---|---|
| Decision accuracy | **8/8 (100%)** |
| Citation recall (must-cite clauses found) | 86% |
| Grounded citations (cited clause was retrieved) | 100% |
| Payout exact match | 50% |
| Avg LLM calls / case | 3.1 |
| Avg tokens / case | 9,980 |
| Avg latency / case | 14s |

| Case | Expected | Got | Must cite | Cited | Tokens |
|---|---|---|---|---|---|
| star-01 | reject | ✅ reject | p10 | p10 | 6,980 |
| star-02 | approve | ✅ approve | p10 | p10 | 14,630 |
| star-03 | reject | ✅ reject | p10 | p10 | 7,134 |
| star-04 | approve | ✅ approve | p10 | p10, p13 | 10,380 |
| star-05 | reject | ✅ reject | p10 | p10 | 7,341 |
| star-06 | reject | ✅ reject | p11 | p11 | 4,360 |
| star-07 | approve | ✅ approve | p8 | p5 | 19,826 |
| star-08 | needs_more_info | ✅ needs_more_info |  | p10 | 9,192 |
