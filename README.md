# codex-usage-card

从本机 Codex 会话生成项目用量 SVG。需要 Git 和 Python 3.9+，读取压缩日志需要 Python 3.14+ 的标准库模块 `compression.zstd`。运行时无第三方 Python 依赖。

![Codex usage](assets/codex-usage.svg)

在工具源码目录执行 `uv tool install --editable .` 或 `pipx install --editable .`。安装后保留源码目录。

在目标 Git 仓库运行 `codex-usage-card init`。这会安装本地 pre-commit 钩子，有数据时生成 `assets/codex-usage.svg`。工具不会创建或修改 README。没有数据时，等有日志后再次运行 init。每次克隆后需重新安装钩子。

## 自定义 SVG 保存位置

用 `-o` 或 `--output` 指定相对于仓库根目录的 `.svg` 文件路径，缺少的目录会自动创建。

```sh
codex-usage-card init -o docs/images/usage.svg
```

`init` 和 `install` 会将路径记在当前仓库的本地 Git 配置 `codex-usage-card.output` 中，后续生成和提交都沿用该路径。重新克隆后需再次设置。要恢复默认位置，运行 `codex-usage-card init -o assets/codex-usage.svg`。

切换位置时，建议直接运行 `init -o 新路径.svg`。旧 SVG 文件会保留。`install` 只设置钩子和路径。

临时导出可运行 `codex-usage-card generate -o preview.svg`，不会改变仓库设置或暂存文件。

## codex-usage-card 子命令

- `stats` 在终端查看总量与模型分布。
- `generate` 刷新卡片，不暂存。
- `install` 仅安装钩子。已有其他钩子或自定义 core.hooksPath 时，请在现有流程中调用 `codex-usage-card hook`。
- `hook` 在提交前刷新并暂存 SVG，遇到未暂存的卡片改动时跳过。错误会阻止提交。
- `uninstall` 只移除当前安装生成的钩子，保留卡片。卸载工具或移动源码目录前，先在各接入仓库执行此命令。

## 开发检查

在源码目录运行以下命令检查代码、格式和功能。

```sh
uv run ruff check .
uv run ruff format --check .
uv run python -m unittest discover -s tests -v
```

## 统计范围

读取 `CODEX_HOME`（默认 `~/.codex`）中的 `sessions/` 和 `archived_sessions/`，同时扫描 `.jsonl` 和 `.jsonl.zst`。如果缺少解压支持或解压失败，工具会报错并保留已有卡片，提交钩子也会中止本次提交。

按初始工作目录匹配仓库及其子目录。仅统计有用量记录的会话，按会话 ID 合并普通和压缩日志，按时间将累计值新增部分归入当时的模型。相同模型的路由前缀会合并。日期为最后一条计入统计的 UTC 用量日期，柱状图覆盖截至该日的 30 天。

缓存输入和推理输出分别是输入和输出的子项。卡片只包含汇总信息和模型标识。首次发布前请检查模型名称是否适合公开。换机、移动仓库、清理历史、使用其他工作树或切换提交者都可能导致统计减少。多人项目建议只在一台统计机上安装。
