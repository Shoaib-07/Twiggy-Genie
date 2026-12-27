# M6 — End-to-end intent evaluation

The evaluator in `backend/scripts/evaluate_intents.py` runs the supplied `dataset/intents.json` cases against the deployed API. It creates a fresh `/api/eval/token` user and isolated conversation for each case, then calls the authenticated `/api/chat` endpoint. It does not send an order-confirmation message, so the benchmark does not intentionally place orders.

## Run

From the repository root:

```powershell
python backend/scripts/evaluate_intents.py --base-url https://twiggy-genie-9afh.onrender.com --limit 40
```

The JSON report is written to `backend/reports/m6_evaluation.json`. It contains per-intent outcomes and the aggregate metrics:
- Task success rate
- Constraint violations (diet, allergens, budget, closed restaurants, and accidental order placement)
- Average MCP tool calls
- Average end-to-end latency
- Prompt/completion/total tokens
- Estimated Groq inference cost

The script defaults to all 40 provided intents; `--limit 25` runs the minimum required subset. Use `--limit 40` for the full benchmark.

## Cost calculation

The backend exposes Groq token usage from each model call in the chat response. The evaluator estimates inference cost from token usage. Default rates are USD $0.33 / 1M input tokens and $0.71 / 1M output tokens for `openai/gpt-oss-120b`, based on the [Groq supported models pricing page](https://console.groq.com/docs/models). The estimate treats all input as uncached and excludes hosting, database, and network costs. Override rates with `GROQ_INPUT_USD_PER_MILLION` and `GROQ_OUTPUT_USD_PER_MILLION` if Groq pricing changes.

## Reporting results

Run the evaluator before adding benchmark numbers to the main README. Copy the actual values from `backend/reports/m6_evaluation.json`; do not report unexecuted or estimated task-success results as measured results. Keep the JSON report with the submission as reproducible evidence.

## Evaluation notes

- Each intent uses a new test profile, so diet/allergen settings do not leak between cases.
- Conversations are isolated with unique thread IDs.
- The evaluator verifies successful `add_to_cart` operations against the dataset's dish and restaurant records.
- A case is marked successful only when its applicable expected conditions are verified and no hard constraint violation is detected.
- Cost is an estimate based on returned token usage and published token rates, not a provider invoice.
