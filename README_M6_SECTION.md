## M6 — Evaluation

Run the supplied benchmark against the deployed backend:

```bash
python backend/scripts/evaluate_intents.py --base-url https://twiggy-genie-9afh.onrender.com --limit 40
```

The evaluator runs the 40 provided sample intents using a fresh evaluation token and isolated conversation per case. It reports task success rate, constraint violations, average MCP tool calls, average latency, token usage, and estimated Groq inference cost. The detailed per-intent report is saved to `backend/reports/m6_evaluation.json`.

See [`M6_EVALUATION.md`](M6_EVALUATION.md) for methodology and cost assumptions. Add measured benchmark numbers to this README only after running the evaluator; do not substitute unexecuted estimates.
