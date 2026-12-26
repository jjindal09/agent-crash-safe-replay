# Agent crash-safe replay

An original synthetic workflow experiment demonstrating approval-bound, idempotent local execution and recovery after an intentionally injected crash. The durable SQLite ledger records one simulated action, and replay returns the same receipt. Changed approval and key conflicts are rejected.

## Reproduce

Python 3.10+ and the standard library only.

```bash
python agent_replay.py --test
python agent_replay.py > results.json
```

Seven offline tests passed in the published experiment. The code only simulates actions; no external action, transaction, live model call, real client data or production credentials are included. Production safety and concurrency are not established by this fixture.

Source, design and limitations: [The agent crashed after the action. Now what?](https://jayantjindal.com/articles/deep-agent-replay).

This portfolio reference implementation is provided for viewing and evaluation; no additional reuse license is granted here.
