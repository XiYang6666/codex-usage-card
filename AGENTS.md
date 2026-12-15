# codex-usage-card 开发指南

这是一个按 Git 仓库统计本机 Codex 用量的命令行工具。它读取本地会话日志，在终端显示统计结果或生成 SVG 卡片。用户可安装本地 pre-commit 钩子，在提交时自动更新卡片。工具不会修改 README。

## 代码结构

源码位于 `src/codex_usage_card/`。从命令行入口 `cli.main()` 开始，按改动类型定位代码。

- `cli.py` 解析参数、定位仓库根目录、管理 Git 配置和钩子，负责写入与暂存卡片。
- `collector.py` 的 `collect(home, root)` 返回模型用量、各类 token 总量、每日用量和有效会话数。修改返回值时同步检查 `stats` 和 `render(*data)`。
- `renderer.py` 将汇总数据渲染为 SVG。调整布局时修改这里，默认输出文件 `assets/codex-usage.svg` 由程序生成。

## 开发与验证

使用 Git、Python 3.9+ 和 uv。保持运行时仅依赖 Python 标准库。Ruff 配置见 `pyproject.toml`，目标版本为 Python 3.9，行宽为 88。

在仓库根目录运行以下检查。

```sh
uv run ruff check .
uv run ruff format --check .
uv run python -m unittest discover -s tests -v
```

行为变更应在 `tests/test_codex_usage.py` 补充回归测试。复用 `UsageTest` 的临时 Git 仓库、隔离的 `CODEX_HOME` 和模拟 JSONL 日志，避免读写个人会话或修改开发仓库的钩子。命令参数或默认行为变化时同步更新 `README.md`。

## 修改时的注意事项

### 用量统计与展示

- 同时扫描 `CODEX_HOME`（默认 `~/.codex`）下的 `sessions/` 和 `archived_sessions/`。按会话初始工作目录匹配仓库及其子目录，跳过尚未写完的末行。
- 按会话 ID 合并记录，按时间顺序只累加超过历史最高总量的增量，归入当时的模型。分叉会话继承的历史记录只用于建立基线，避免重复统计。
- 缓存输入和推理输出分别包含在输入和输出中，不能重复相加。趋势图以最后一次计入用量的 UTC 日期为终点，展示 30 天。
- 卡片仅展示汇总信息和模型标识。测试数据使用虚构内容，避免将真实日志、对话或本机路径写入仓库。

### 文件与 Git 钩子

- 输出必须是仓库内的相对 `.svg` 路径。保留对 `..`、`.git`、符号链接和越界路径的校验。
- `init -o` 和 `install -o` 将路径保存到本地 Git 配置 `codex-usage-card.output`。临时预览可用 `uv run codex-usage-card generate -o preview.svg`，不会更改配置或暂存文件。
- 没有匹配数据时保留已有卡片。`init` 和 `hook` 遇到卡片有未暂存改动时跳过更新。只有 `hook` 会暂存卡片，出错时应阻止提交。
- 保留其他工具的钩子和自定义 `core.hooksPath`。卸载时只移除与当前安装生成内容一致的钩子。

## Git 提交规范

本仓库的每个提交都必须在提交消息末尾包含以下署名，且署名区与前文之间须留一个空行。

```text
Co-authored-by: Codex <codex@openai.com>
```

修改已有提交时，保留其他共同作者的署名，并确保上述署名只出现一次。
