# Policy documents

PDFs are not committed (they are the insurers' documents). Download them here:

| File | Insurer / product | Source |
|---|---|---|
| `ReAssure30_Policy_Wordings.pdf` | Niva Bupa ReAssure 3.0 | https://transactions.nivabupa.com/pages/doc/policy_wording/ReAssure30_Policy_Wordings.pdf |
| `01-FHO-Insurance-policy-wordings.pdf` | Star Health Family Health Optima (V.19/2023) | https://www.idfcfirstbank.com/content/dam/idfcfirstbank/pdf/insurance/01-FHO-Insurance-policy-wordings.pdf |

Then index them:

```bash
python -m policypilot.ingest data/*.pdf
```
