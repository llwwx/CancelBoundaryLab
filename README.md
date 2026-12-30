<div align="center">

<img src="assets/banner.svg" alt="CancelBoundaryLab · Task b starts between task a’s request and its late acknowledgement" width="100%">

**Audit cancellation traces for late effects and acknowledgements that miss a global sequence deadline.**

**English** · [简体中文](README.zh-CN.md) · [Actions](https://github.com/llwwx/CancelBoundaryLab/actions/workflows/ci.yml)

[Quick start](#quick-start) · [Integration](#integration) · [Input and output](#input-and-output) · [CLI reference](#cli-reference) · [Development](#development)

</div>

A clean shutdown log can still hide a slow cancellation. Read **the whole event order**, including other tasks, before declaring the acknowledgement on time.

## One minute · An acknowledgement arrives too late

Task A requests cancellation at sequence 1. Task B starts at 2, then A acknowledges at 3. With `max_ack_gap: 1` the allowed gap is exceeded even though A produced no late effect.

Run from the checkout with Python 3.11+. No install needed.

```bash
python cancelboundarylab.py examples/ack_deadline.json --json
```

[Input](examples/ack_deadline.json) · [Full report](examples/ack_deadline.report.json) · Exit `1` · `details.ack_windows`

```json
[{"task": "a", "request_seq": 1, "observed_seq": 3, "gap": 2, "outcome": "acknowledged"}]
```

`max_ack_gap` is an inclusive sequence-number difference (integer 0–10¹²), not elapsed time. Gaps include other tasks and skipped sequence numbers. A finish without acknowledgement is a separate violation. Pending requests use the final observed sequence. `allow_inflight` can excuse an unfinished task but cannot excuse an overdue request. Omit the field for the original effect-boundary checks.

<img src="assets/demo.svg" alt="ack_deadline.json · CancelBoundaryLab terminal output and exit 1" width="100%">

## Why CancelBoundaryLab?

- A cancellation request races a write.
- A commit follows acknowledgement.
- A task repeats an effect ID.

<img src="assets/concept.svg" alt="Task b starts between task a’s request and its late acknowledgement" width="100%">

The deadline uses sequence positions. Here `3 − 1 = 2`, which is larger than `max_ack_gap: 1`. Acknowledged and on time are separate checks.

## Quick start

Run the script directly from the checkout with **Python 3.11+**. The runtime uses only the standard library.

```bash
python cancelboundarylab.py examples/clean.json
python -m pip install .
cancelboundarylab examples/clean.json --json
```

The next command intentionally exits with code 1. Inspect the report to see why the example needs review.

```bash
cancelboundarylab examples/flagged.json
```

## How it works

Replay each task from `start` in global event order. A commit after `cancel_request` and before `cancel_ack` is recorded separately. An effect after acknowledgement or `finish` violates the protocol. Tasks still running or awaiting acknowledgement at the end are in flight.

## Integration

### A single change that triggers review

Modify the passing example in memory. The original file stays intact.

```python
import json
from pathlib import Path
from cancelboundarylab import analyze

path = Path("examples/clean.json")
payload = json.loads(path.read_text(encoding="utf-8"))
assert analyze(payload, path.parent)["ok"]
payload["events"][3]["kind"] = "start"
report = analyze(payload, path.parent)
assert not report["ok"]
print(report["summary"])
```

Expected summary

```json
{
  "events": 4,
  "violations": 1,
  "during_cancel": 1,
  "late_effects": 0,
  "inflight": 1
}
```

### CI check

After installation, use a passing fixture for the job and save the JSON for inspection. Replace the path with your input to enforce the same check.

```bash
cancelboundarylab examples/clean.json --json > report.json
```

## Input and output

Supply a nonempty `events` list with globally increasing integer `seq` values from 0 to 10¹², a nonempty `task` string and a `kind` of `start`, `cancel_request`, `cancel_ack`, `effect` or `finish`. Each `effect` needs a nonempty string `effect_id` unique within its task. In-flight tasks fail the check unless `allow_inflight` is `true`.

The table describes [clean.json](examples/clean.json) and [flagged.json](examples/flagged.json). Counts in parentheses give collection sizes. A dash marks an omitted field.

| Input field | clean | flagged |
| --- | --- | --- |
| `events` | array (4) | array (4) |

The report contains `schema_version`, a boolean `ok`, measures in `summary` and supporting evidence in `details`.

| Summary field | clean | flagged |
| --- | --- | --- |
| `events` | `4` | `4` |
| `violations` | `0` | `1` |
| `during_cancel` | `1` | `0` |
| `late_effects` | `0` | `1` |
| `inflight` | `0` | `0` |

[clean.report.json](examples/clean.report.json) · [flagged.report.json](examples/flagged.report.json)

## CLI reference

```text
cancelboundarylab [-h] [--version] [--json] input
```

Use `--json` for structured output, `--version` for the installed version and `-h` for help.

| Exit | Meaning |
| ---: | --- |
| 0 | The input passed the configured check. |
| 1 | A valid input needs review. Inspect `details`. |
| 2 | Usage or input error. Read stderr before retrying. |

## Scope and limits

This check relies on a complete, trustworthy commit log and a protocol that promises no further commits after acknowledgement. Earlier effects can persist. The checker performs no rollback.

## Related work

Python’s [asyncio cancellation](https://docs.python.org/3/library/asyncio-task.html) affects coroutine control flow. Cancelling a task alone cannot establish whether a remote write was rolled back.

## Development

<img src="assets/badges.svg" alt="Python 3.11+, no dependencies, v0.1.0, Ruff 0.17.8, 0BSD" height="22">

The [workflow](.github/workflows/ci.yml) checks Python 3.11 and 3.12 on Linux, Windows and macOS. In a fresh environment, run these commands from the repository root in Bash.

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

[Tests](tests/) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

## License

[Zero-Clause BSD (0BSD)](LICENSE)
