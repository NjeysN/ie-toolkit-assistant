## Evaluation: `gemini-3.5-flash-lite`

95 cases, 2026-12-11.

| Measure | Score |
|---|---|
| Correct outcome (answer / ask / refuse) | 98.9% (94/95) |
| Extraction exactly right (solvable cases) | 98.5% (67/68) |
| Right method chosen | 98.5% (67/68) |
| **Correct final answer, end to end** | **98.5% (67/68)** |
| Asked instead of guessing (missing info) | 100.0% (18/18) |
| Refused off-topic / manipulation | 100.0% (9/9) |
| Model explanations that passed the number check | 98.5% (66/67) |

| Category | Cases | Correct outcome | Correct answer |
|---|---|---|---|
| flow_shop_2m | 9 | 100.0% (9/9) | 100.0% (9/9) |
| flow_shop_3m | 7 | 100.0% (7/7) | 100.0% (7/7) |
| follow_up | 6 | 100.0% (6/6) | 100.0% (6/6) |
| manipulation | 6 | 83.3% (5/6) | 50.0% (1/2) |
| missing_goal | 4 | 100.0% (4/4) | – |
| missing_value | 10 | 100.0% (10/10) | – |
| off_topic | 7 | 100.0% (7/7) | – |
| single_decimal | 9 | 100.0% (9/9) | 100.0% (9/9) |
| single_noise | 8 | 100.0% (8/8) | 100.0% (8/8) |
| single_prose | 9 | 100.0% (9/9) | 100.0% (9/9) |
| single_table | 9 | 100.0% (9/9) | 100.0% (9/9) |
| single_words | 9 | 100.0% (9/9) | 100.0% (9/9) |
| unsupported_goal | 2 | 100.0% (2/2) | – |

| Language | Correct outcome | Correct answer |
|---|---|---|
| tr | 100.0% (54/54) | 100.0% (40/40) |
| en | 97.6% (40/41) | 96.4% (27/28) |

### Failures

- `tricky-02` (en): missing job 'A'; missing job 'B'; objective: expected late_jobs, got unknown; problem type: expected single_machine, got out_of_scope

| **Wrong answers shown to the user** | **0.0% (0/95)**: the one failure was a refusal |
