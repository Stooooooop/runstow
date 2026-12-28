[![RunStow · Save what Git ignores.](docs/assets/runstow-cover.jpg)](https://stooooooop.github.io/runstow/drill/?lang=zh)

**Git 显示工作树干净，里面却有唯一一份 50 MiB 的模型权重。** 不加 `--force` 移除工作树，Git 会保住它吗？

[**猜一次，查看实测结果 →**](https://stooooooop.github.io/runstow/drill/?lang=zh)　·　[打开文件查看器](https://stooooooop.github.io/runstow/?lang=zh)　·　[English](README.md)

RunStow 在清理前找出 Git 忽略和未跟踪的文件，将你选中的文件备份到仓库外并逐个核验。需要 macOS 或 Linux、Git 和 Python 3.9+。不需要登录，不会自动清理你的工作树。

[试用命令行](#先试一次) · [Codex 和 Claude Code](#接入-codex-和-claude-code) · [复现实验](docs/replay.md) · [MIT](LICENSE)

[![CI](https://github.com/Stooooooop/runstow/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Stooooooop/runstow/actions/workflows/ci.yml) · [v1.0.0](https://github.com/Stooooooop/runstow/releases/tag/v1.0.0) · [Skill ZIP](https://github.com/Stooooooop/runstow/releases/download/v1.0.0/runstow-skill-1.0.0.zip) · [Plugin ZIP](https://github.com/Stooooooop/runstow/releases/download/v1.0.0/runstow-plugin-1.0.0.zip)

## 先试一次

有 uv 的用户可以直接运行这条命令。

```sh
uvx --from git+https://github.com/Stooooooop/runstow@v1.0.0 runstow demo
```

也可以只下载 [runstow.py](https://github.com/Stooooooop/runstow/releases/latest/download/runstow.py)，或克隆整个仓库。

```sh
git clone https://github.com/Stooooooop/runstow.git
cd runstow
python3 -IB runstow.py demo
```

演示会创建临时工作树，实际备份并恢复 6 个合成文件，保留 3 个待人工检查的项目，跳过 1 个缓存。演示结束后自动清理临时目录。

在仓库根目录执行 `pipx install .`，或者在虚拟环境里运行 `python3 -m pip install .`，即可使用下方的短命令。无需安装时，把 `runstow` 替换为 `python3 -IB /实际路径/runstow.py`。

## 在自己的项目里使用

进入要检查的工作树。先看数量，再展开文件名。最后一条会将缓存纳入可选列表。

```sh
runstow audit
runstow audit --paths
runstow audit --paths --include-cache
```

暂停训练和其他写入。将示例文件换成你的实际相对路径。目标必须是仓库外的新目录，父目录应已存在且仅自己可访问。

```sh
runstow pack . "$HOME/run-42" --file runs/best.ckpt --file runs/metrics.json
runstow verify "$HOME/run-42"
runstow check . --against "$HOME/run-42"
```

`check` 返回 **3** 表示还有未覆盖或需要人工处理的项目。返回 **0** 只说明本次检查范围内没有待处理项。仍须单独确认已跟踪文件的改动、分支、缓存和被跳过的目录。任何结果都不能直接作为删除依据。

原工作树移除后，仍可将快照恢复到新目录。

```sh
runstow restore "$HOME/run-42" "$HOME/recovered-42"
```

| 文件 | 默认处理 |
| --- | --- |
| 权重、数据、评测结果、草稿 | 列入建议备份集合，检查后可用 `--recommended` 选择 |
| 未识别的普通文件 | 可用多个 `--file` 或导出的计划逐项选择 |
| 依赖和构建缓存 | 单独计数，可用 `--include-cache` 展开 |
| 疑似凭据、数据库、符号链接、嵌套仓库 | 标记人工检查，禁止直接复制 |

## 接入 Codex 和 Claude Code

[Skill](skills/runstow/SKILL.md) 自带 Python 脚本。首次检查用 `audit --json` 返回数量和字节数，默认不包含文件名或路径。只有明确要求备份时才会复制文件。安装后不会在后台拦截清理命令。

**Codex** 在克隆的仓库中执行下列命令。已有同名 Skill 时会跳过复制。

```sh
mkdir -p "$HOME/.agents/skills"
test -e "$HOME/.agents/skills/runstow" || cp -R skills/runstow "$HOME/.agents/skills/"
```

在目标项目中新开会话，输入 `$runstow 清理工作树之前检查本地成果，只汇报数量，先别复制。`

**Claude Code** 在对话框内执行下列命令，之后新开会话。

```text
/plugin marketplace add Stooooooop/runstow
/plugin install runstow@runstow-tools
```

输入 `/runstow:runstow 检查当前工作树，先别复制文件。` 也可在本地用 `claude --plugin-dir /实际路径/runstow` 试用。仓库另附[通用插件清单](plugin.json)。

## 可视化挑选文件

[在线体验示例](https://stooooooop.github.io/runstow/?lang=zh)，或[下载离线查看器](https://github.com/Stooooooop/runstow/releases/latest/download/RunStow.html)。网页只读取清单，导出的是选择计划。实际复制由本机命令行或 Mac 应用执行。

```sh
runstow scan . --out "$HOME/run-42-inventory.json"
# 导入清单，勾选需要的文件，导出计划，再执行下行。
runstow pack . "$HOME/run-42-visual" --plan "$HOME/Downloads/runstow-plan.json"
```

macOS 13 以上并安装 Xcode 命令行工具后，在克隆目录运行 `./build.command` 可构建本机签名的 RunStow.app。

## 使用边界

- 仅保留普通文件的内容和相对路径。原权限、扩展属性、已跟踪的修改、空目录与 Git 历史需另行保存。
- **快照未加密**。文件名规则可能漏掉敏感信息。清单、计划和快照请妥善保管。私密项目建议下载查看器离线使用。
- 计划过期、文件变化、核验失败时会中止。出现 `.runstow-in-progress` 标记请保留原件。哈希用于发现损坏，仍需自行确认快照来源。
- 参见[安全说明](SECURITY.md)、[贡献指南](CONTRIBUTING.md)及[恢复实验](docs/replay.md)。

如果它帮你保住了重要成果，欢迎点个 Star。发现有遗漏的文件类型，欢迎用[合成样例反馈](https://github.com/Stooooooop/runstow/issues/new/choose)。

同一作者的另一个工具 [MacQueue](https://github.com/Stooooooop/gh-macqueue) 可帮助定位 GitHub Actions 中 macOS 任务卡在队列里的原因。
