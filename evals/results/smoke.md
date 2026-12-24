# PolicyPilot eval: smoke

Model `gemini-3.5-flash-lite`, 3 cases.

| Metric | Value |
|---|---|
| Decision accuracy | **3/3 (100%)** |
| Citation recall (must-cite clauses found) | 100% |
| Grounded citations (cited clause was retrieved) | 100% |
| Payout exact match | 100% |
| Avg LLM calls / case | 3.3 |
| Avg tokens / case | 7,532 |
| Avg latency / case | 6s |

| Case | Expected | Got | Must cite | Cited | Tokens |
|---|---|---|---|---|---|
| spec-01 | reject | ✅ reject | 5.1.2 | 5.1.2 | 7,829 |
| spec-02 | approve | ✅ approve | 5.1.2 | 5.1.2 | 9,867 |
| init-01 | reject | ✅ reject | 5.1.3 | 5.1.3 | 4,899 |
