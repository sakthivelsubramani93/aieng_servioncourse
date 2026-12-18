# Metric sanity check (embedder `hash`)

Question: *How many days of annual leave do full-time employees get?*  | context given: employee_handbook.md > Annual leave

| case | answer | faithfulness | fact recall | relevancy | what we expect |
|---|---|---|---|---|---|
| good: exact | Full-time employees receive 25 days of paid annual leave per calendar year [1]. | 1.00 | 1.00 | 0.58 | high faithfulness, facts found |
| good: paraphrased | Staff in full-time roles are entitled to 25 working days off every year [1]. | 0.00 | 1.00 | 0.29 | should still be faithful (known weak spot: lexical overlap) |
| wrong number | Full-time employees receive 30 days of paid annual leave per calendar year [1]. | 0.00 | 0.00 | 0.58 | faithfulness must drop, facts missing |
| invented extra claim | Full-time employees receive 25 days of paid annual leave per calendar year [1]. Unused days can be paid out in cash at year end. | 0.50 | 1.00 | 0.47 | faithfulness 0.5 (second claim unsupported) |
| fully invented | Employees get unlimited vacation and can take it whenever they like. | 0.00 | 0.00 | 0.12 | faithfulness 0 |
| true but not in context | Core working hours are 10:00 to 16:00 local time [1]. | 0.00 | 0.00 | 0.10 | faithfulness 0: true in the KB, but the context given did not contain it (faithfulness is about the context, not the world); facts missing, relevancy low |
| false refusal | I can't find this in the provided documents. | n/a | 0.00 | n/a | facts missing (0), no faithfulness score |

Read it like a test report: rows where the number does NOT match the expectation show a blind spot of that metric.
