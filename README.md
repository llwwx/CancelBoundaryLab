# CancelBoundaryLab

**Locate side effects committed after a cancellation acknowledgement.**

![Actual fixture results](assets/demo.svg)

[中文说明](README.zh-CN.md) · [Input examples](examples/) · [Tests](tests/) · [License](LICENSE)

## Why

Replay each task's monotonic event sequence and enforce start, optional cancel request, acknowledgement, effect commits, and completion. Distinguish effects between request and acknowledgement from effects after acknowledgement; report in-flight work rather than claiming rollback.

## Quick start

Python 3.11+, no runtime dependencies, GPU, API keys, or network calls.

```bash
python -m pip install .
cancelboundarylab examples/clean.json
cancelboundarylab examples/flagged.json --json
```

Or run without installing: `python cancelboundarylab.py examples/clean.json`.

## Input contract

events globally ordered by strictly increasing seq; each {task,kind=start/cancel_request/cancel_ack/effect/finish}; effect requires unique effect_id per task. allow_inflight boolean optional. See [clean](examples/clean.json) and [flagged](examples/flagged.json).
The analysis API returns a JSON-serializable report with `schema_version`, `ok`, `summary`, and `details`.

```python
import json
from pathlib import Path
from cancelboundarylab import analyze

path = Path("examples/clean.json")
result = analyze(json.loads(path.read_text(encoding="utf-8")), path.parent)
print(result["summary"])
```

## Real outputs (synthetic inputs)

### Clean fixture

```text
events: 4
violations: 0
during_cancel: 1
late_effects: 0
inflight: 0
exit: 0
```
### Flagged fixture

```text
events: 4
violations: 1
during_cancel: 0
late_effects: 1
inflight: 0
exit: 1
```


Exit codes: **0** means policy passed, **1** means valid input flagged a policy failure, **2** means invalid input.
Use `--json` for automation; reports are also committed in `examples/`.

## Limits

Only observes committed effects in complete trustworthy logs. Effects before acknowledgement are not automatically rolled back. Acknowledgement is an explicit guarantee against subsequent commits in this declared protocol.

## Development

```bash
python -m unittest discover -s tests -v
python -m pip install build
python -m build
```

The workflow tests Linux, Windows, and macOS after installing a built wheel. See [CONTRIBUTING](CONTRIBUTING.md).
No remote services or physical devices are required. Licensed 0BSD.

## Related work

Python's [asyncio cancellation](https://docs.python.org/3/library/asyncio-task.html) operates on coroutine control flow. This checker specifically tests the declared effect-commit boundary; cancelling a task alone does not establish that a remote side effect was rolled back.
