<div align="center">

<img src="assets/banner.zh-CN.svg" alt="CancelBoundaryLab · 任务 a 请求取消后，任务 b 先启动，a 才确认" width="100%">

**检查取消事件轨迹，找出取消后的迟到副作用和超过全局序号期限的确认。**

[English](README.md) · **简体中文** · [持续集成](https://github.com/llwwx/CancelBoundaryLab/actions/workflows/ci.yml)

[快速开始](#快速开始) · [集成示例](#集成示例) · [输入与输出](#输入与输出) · [命令行参考](#命令行参考) · [开发验证](#开发验证)

</div>

没有迟到副作用的日志也可能隐藏取消延迟。必须把其他任务的事件纳入**同一序号轴**，才能判断确认是否及时。

## 一分钟上手 · 取消确认到得太晚

任务 A 在序号 1 请求取消，任务 B 在 2 启动，A 在 3 才确认。设置 `max_ack_gap: 1` 时，即使 A 没有越界副作用，确认间隔也已超限。

在仓库根目录使用 Python 3.11+，无需安装。

```bash
python cancelboundarylab.py examples/ack_deadline.json --json
```

[完整输入](examples/ack_deadline.json) · [完整报告](examples/ack_deadline.report.json) · 退出码 `1` · `details.ack_windows`

```json
[{"task": "a", "request_seq": 1, "observed_seq": 3, "gap": 2, "outcome": "acknowledged"}]
```

`max_ack_gap` 是允许的最大序号差（0 至 10¹² 的整数，含边界）。其他任务和跳过的序号都计入，不能据此推算实际耗时。没有确认就结束会单独报错。未决请求以最后观测到的序号计算间隔。`allow_inflight` 允许任务未结束，仍会检查超时。省略该字段时保留原副作用边界检查。

<img src="assets/demo.zh-CN.svg" alt="ack_deadline.json 的终端结果及退出码 1" width="100%">

## 为什么用 CancelBoundaryLab

- 取消请求与写入同时发生。
- 确认取消后仍有提交。
- 同一任务重复使用副作用编号。

<img src="assets/concept.zh-CN.svg" alt="任务 a 请求取消后，任务 b 先启动，a 才确认" width="100%">

期限计量单位是序号。此处 `3 − 1 = 2`，超过 `max_ack_gap: 1`。收到确认和按时收到确认是两项不同的检查。

## 快速开始

在仓库根目录使用 **Python 3.11 或更高版本** 即可运行，只需标准库。

```bash
python cancelboundarylab.py examples/clean.json
python -m pip install .
cancelboundarylab examples/clean.json --json
```

下一条命令预期返回退出码 1。查看报告即可定位触发复核的原因。

```bash
cancelboundarylab examples/flagged.json
```

## 工作原理

按全局事件顺序从 `start` 开始回放每个任务。`cancel_request` 之后、`cancel_ack` 之前提交的副作用单独记录。确认或 `finish` 之后再提交属于违规。到日志结尾还在运行或等待确认的任务列为进行中。

## 集成示例

### 只改一处，验证判定边界

在内存中修改通过检查的样例，观察判定如何改变。原文件保持不变。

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

预期摘要

```json
{
  "events": 4,
  "violations": 1,
  "during_cancel": 1,
  "late_effects": 0,
  "inflight": 1
}
```

### 持续集成检查

安装后可在流水线中运行通过样例并保存 JSON 报告。将输入路径换成自己的文件即可执行相同检查。

```bash
cancelboundarylab examples/clean.json --json > report.json
```

## 输入与输出

`events` 列表不得为空。全局序号 `seq` 为 0 至 10¹² 的严格递增整数，`task` 为非空字符串。`kind` 可取 `start`、`cancel_request`、`cancel_ack`、`effect` 或 `finish`。每个 `effect` 需有任务内唯一的非空字符串 `effect_id`。默认存在进行中的任务就会失败，可用 `allow_inflight` 设为 `true` 放宽此项限制。

下表列出 [clean.json](examples/clean.json) 和 [flagged.json](examples/flagged.json) 的字段。括号内为集合大小，横线表示该样例未提供此字段。

| 输入字段 | clean | flagged |
| --- | --- | --- |
| `events` | 数组 (4) | 数组 (4) |

报告包含版本 `schema_version`、布尔判定 `ok`、摘要 `summary` 和明细 `details`。以下为两份样例的实测摘要。

| 摘要字段 | clean | flagged |
| --- | --- | --- |
| `events` | `4` | `4` |
| `violations` | `0` | `1` |
| `during_cancel` | `1` | `0` |
| `late_effects` | `0` | `1` |
| `inflight` | `0` | `0` |

[clean.report.json](examples/clean.report.json) · [flagged.report.json](examples/flagged.report.json)

## 命令行参考

```text
cancelboundarylab [-h] [--version] [--json] input
```

使用 `--json` 输出结构化报告，`--version` 查看版本，`-h` 显示帮助。

| 退出码 | 含义 |
| ---: | --- |
| 0 | 输入通过了所配置的检查。 |
| 1 | 输入有效，检查结果需要复核。请查看 `details`。 |
| 2 | 命令或输入有误。请查看标准错误流后再试。 |

## 适用范围与限制

检查依赖完整可信的提交日志，并假定协议明确承诺确认后不再提交。之前的副作用可能保留，工具不会执行回滚。

## 相关机制

Python 的 [asyncio 取消机制](https://docs.python.org/3/library/asyncio-task.html) 影响协程控制流。仅凭任务被取消，无法判断远端写入是否已回滚。

## 开发验证

<img src="assets/badges.zh-CN.svg" alt="Python 3.11+，零运行依赖，版本 0.1.0，Ruff 0.17.8，0BSD" height="22">

仓库的[工作流](.github/workflows/ci.yml)覆盖 Linux、Windows、macOS 和 Python 3.11、3.12。可在干净的环境中从仓库根目录用 Bash 复核。

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

[测试](tests/) · [贡献指南](CONTRIBUTING.md) · [更新记录](CHANGELOG.md)

## 许可证

[Zero-Clause BSD (0BSD)](LICENSE)
