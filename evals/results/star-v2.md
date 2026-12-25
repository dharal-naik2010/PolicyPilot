# PolicyPilot eval: star-v2

Model `gemini-3.5-flash-lite`, 8 cases.

| Metric | Value |
|---|---|
| Decision accuracy | **8/8 (100%)** |
| Citation recall (must-cite clauses found) | 100% |
| Grounded citations (cited clause was retrieved) | 100% |
| Payout exact match | 100% |
| Avg LLM calls / case | 3.0 |
| Avg tokens / case | 14,445 |
| Avg latency / case | 8s |

| Case | Expected | Got | Must cite | Cited | Tokens |
|---|---|---|---|---|---|
| star-01 | reject | ✅ reject | p10 | p10 | 14,984 |
| star-02 | approve | ✅ approve | p10 | p10 | 14,802 |
| star-03 | reject | ✅ reject | p10 | p10 | 7,398 |
| star-04 | approve | ✅ approve | p10 | p10, p13 | 22,836 |
| star-05 | reject | ✅ reject | p10 | p10 | 18,189 |
| star-06 | reject | ✅ reject | p11 | p11 | 4,451 |
| star-07 | approve | ✅ approve | p8 | p10, p8 | 22,217 |
| star-08 | needs_more_info | ✅ needs_more_info |  | p10 | 10,682 |
