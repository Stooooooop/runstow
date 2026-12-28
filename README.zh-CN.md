[![RunStow · 清理工作树前，先保存 Git 忽略的文件。](docs/assets/runstow-cover.jpg)](https://stooooooop.github.io/runstow/drill/?lang=zh)

**Git 显示工作区干净，唯一一份模型权重却可能还在里面。** 清理 Git 工作树前，用 RunStow 找出被忽略或未跟踪的文件，把选中的内容复制到仓库外，再逐一核验。全程在本机运行。

[English](README.md) · [做一道 Git 小测](https://stooooooop.github.io/runstow/drill/?lang=zh) · [打开网页查看器](https://stooooooop.github.io/runstow/?lang=zh) · [下载发布包](https://github.com/Stooooooop/runstow/releases)

| 你想做什么 | 从这里开始 |
| --- | --- |
| 检查自己的项目 | 下载 [runstow.py][script]，按[前两步](#先试一次)操作 |
| 在网页里勾选文件 | [生成清单并导出计划](#可视化挑选文件) |
| 让智能体先检查 | [Codex 技能](#codex) · [Claude Code 插件](#claude-code) |
| 安装短命令或编译 Mac 应用 | [其他安装方式](#其他安装方式) |

**请在清理前运行。** RunStow 不会删除工作树，也不会阻止其他工具清理。恢复需要事先保存的副本。已跟踪的改动和 Git 历史请另外保存。

## 先试一次

**1. 用临时项目试跑。** 在装有 Git 和 Python 3.9+ 的 macOS 或 Linux 上，把 [runstow.py][script] 保存到下载目录，打开终端。以下示例都假设文件在 `$HOME/Downloads/runstow.py`。如果保存位置不同，请替换路径。无需克隆仓库或安装依赖包。

```sh
python3 -IB "$HOME/Downloads/runstow.py" demo
```

看到 **Restored 6 files** 和 **3 items still need review** 就是演示成功了。示例故意留了 3 项供检查。临时项目会自动清理，此时你自己的文件还没有备份。

**2. 检查自己的项目。** 在**准备清理的项目根目录**打开终端。先确认第一行输出的是目标项目，再执行第二行。`.` 代表当前目录，两条命令都只读。

```sh
git rev-parse --show-toplevel
python3 -IB "$HOME/Downloads/runstow.py" audit . --paths
```

查看 `ignored` 和 `untracked` 后面的文件。后续使用相对于工作树根目录的实际路径，含空格的路径要加引号。如果中文文件名显示为转义字符，可以改用[网页勾选](#可视化挑选文件)。

| 检查结果 | 操作 |
| --- | --- |
| `weight`、`data`、`result`、`draft` | 逐个选择，或在核对后用 `--recommended` 选中全部建议项。 |
| `other` | 手动选择。**建议数为 0 也可能有重要文件**，例如本地状态文件和 Git bundle。 |
| `cache` | 在检查命令末尾加 `--include-cache` 展开路径。 |
| 疑似凭据、数据库、链接、跳过的目录 | 另行检查和保存，RunStow 不会复制这些项目。 |

## 备份和恢复

**3. 选择文件并复制。** 暂停训练或智能体写入，留在刚才的项目目录。把两个示例路径换成上一步找到的文件。只备份一个就去掉第二个 `--file` 和对应路径。备份是**明文副本**，请在所有 Git 仓库之外的私有目录里使用一个新名字。

```sh
python3 -IB "$HOME/Downloads/runstow.py" pack . "$HOME/run-42" --file runs/best.ckpt --file runs/metrics.json
```

例如，要保存忽略的状态文件和迁移包，选择参数可以改成 `--file .local-state/task-base --file .local-state/transfer.bundle`。只填写确实存在的文件。成功后会生成 `$HOME/run-42/files/` 和 `$HOME/run-42/manifest.json`，原文件保留。

**4. 核验副本，再查遗漏。** 第一行回读副本并核对内容，第二行比较当前工作树和副本。两条命令使用同一个备份目录。

```sh
python3 -IB "$HOME/Downloads/runstow.py" verify "$HOME/run-42"
python3 -IB "$HOME/Downloads/runstow.py" check . --against "$HOME/run-42"
```

`"pending": []` 表示本次扫描范围内没有待处理项。退出码 **3** 表示仍有文件没备份、已经变化或需要人工检查。即使副本核验通过，也请另查已跟踪的改动、缓存和跳过的目录。不要仅凭这一步决定删除工作树。

**5. 清理前先试恢复。** 恢复目标必须是新目录。打开恢复出来的文件确认可用。以后即使原仓库不在了，保留完整的备份目录和工具仍可恢复。

```sh
python3 -IB "$HOME/Downloads/runstow.py" restore "$HOME/run-42" "$HOME/recovered-42"
```

## 可视化挑选文件

想用复选框选文件，可以用下面的流程替代第 3 步。把 [runstow.py][script] 保存到下载目录，在目标项目根目录执行以下命令。

```sh
python3 -IB "$HOME/Downloads/runstow.py" scan . --out "$HOME/run-42-inventory.json"
```

1. [打开查看器](https://stooooooop.github.io/runstow/?lang=zh) 或下载[离线 HTML][viewer]。私有项目建议用离线版。离线版内置的是 v1.0.0 的说明，操作命令请以本页为准。
2. 点击「导入清单」，选择用户主目录下的 `run-42-inventory.json`。确认示例名称已换成自己的项目，检查所有筛选页中勾选的文件。
3. 点击「预览备份计划」→「导出计划」。计划只记录路径和版本标识，**此时还没有复制文件**。
4. 回到同一个项目根目录，执行以下命令。若浏览器改了文件名或下载位置，请替换计划文件的路径。

```sh
python3 -IB "$HOME/Downloads/runstow.py" pack . "$HOME/run-42-visual" --plan "$HOME/Downloads/runstow-plan.json"
python3 -IB "$HOME/Downloads/runstow.py" verify "$HOME/run-42-visual"
python3 -IB "$HOME/Downloads/runstow.py" check . --against "$HOME/run-42-visual"
```

试恢复时，将第 5 步的备份目录换成 `"$HOME/run-42-visual"`。

## 接入 Codex 和 Claude Code

两种方式都自带脚本和[技能说明](skills/runstow/SKILL.md)。建议先让智能体只读检查，确认文件和目标位置后再单独要求备份。它们不会自动拦截清理操作。

### Codex

把 [Skill ZIP][skill] 保存到下载目录。解压后应能直接看到 `~/.agents/skills/runstow/SKILL.md` 和同级的 `scripts/`。首次安装可运行以下命令，已有同名目录时会跳过解压，无需克隆仓库。

```sh
mkdir -p "$HOME/.agents/skills"
test -e "$HOME/.agents/skills/runstow" || unzip -n "$HOME/Downloads/runstow-skill-1.0.0.zip" -d "$HOME/.agents/skills"
python3 -IB "$HOME/.agents/skills/runstow/scripts/runstow.py" demo
```

在目标项目里新开一个 Codex 会话，试着发送这句话。

```text
$runstow 清理前先检查当前工作树。只报告数量，不复制、不删除任何文件。
```

### Claude Code

在 **Claude Code 对话框里**逐条输入以下命令。

```text
/plugin marketplace add Stooooooop/runstow
/plugin install runstow@runstow-tools
```

新开一个会话，尝试下面的指令。

```text
/runstow:runstow 检查当前工作树。只报告数量，不复制、不删除任何文件。
```

也可以解压 [Plugin ZIP][plugin]，在自己的项目里执行 `claude --plugin-dir /path/to/extracted-folder`，路径指向包含 `plugin.json` 的解压目录。

## 其他安装方式

**安装短命令。** 如果已使用 uv，下载 [wheel 包][wheel] 后安装。若找不到 `runstow`，请检查 uv 输出的工具目录，或继续使用上面的单文件命令。执行 Python 或 uvx 演示不会自动安装短命令。

```sh
uv tool install "$HOME/Downloads/runstow-1.0.0-py3-none-any.whl"
runstow --version
runstow audit . --paths
```

**Mac 应用。** 在装有 Xcode 命令行工具的 macOS 13+ 上编译，打开本地签名的 `RunStow.app`，选择「打开工作树」切换到自己的项目。

```sh
git clone https://github.com/Stooooooop/runstow.git
cd runstow
./build.command
```

## 常见问题

| 现象 | 处理方法 |
| --- | --- |
| `can't open file` 或 `not a git repository` | 检查脚本文件名和保存位置，在目标项目目录打开终端。 |
| `Missing or invalid requested file` | 换掉示例文件名，使用从工作树根目录算起的真实相对路径。 |
| 目标已存在或在仓库内 | 在仓库外选一个新的私有位置，保留原来的备份。 |
| 计划被拒绝或清单有变化 | 暂停写入，换个文件名重新生成清单，重新勾选并导出新计划。 |
| 出现 `.runstow-in-progress` | 复制尚未完成。保留原文件，换新目录重试。 |

RunStow 保存文件内容和相对路径，不保留原始时间戳、权限、扩展属性和空目录。文件名规则可能漏掉敏感内容。请妥善保管清单、计划和备份，只恢复来源可信的副本。详见[安全边界](SECURITY.md)、[复现实验](docs/replay.md)、[贡献说明](CONTRIBUTING.md)和 [MIT 许可](LICENSE)。

如果它帮你保住了重要文件，欢迎点个 Star。遇到遗漏的文件类型，可以用[模拟数据反馈](https://github.com/Stooooooop/runstow/issues/new/choose)。

同一作者的 [MacQueue](https://github.com/Stooooooop/gh-macqueue) 可以排查 GitHub Actions 中一直排队的 macOS 任务。

[script]: https://github.com/Stooooooop/runstow/releases/download/v1.0.0/runstow.py
[viewer]: https://github.com/Stooooooop/runstow/releases/download/v1.0.0/RunStow.html
[skill]: https://github.com/Stooooooop/runstow/releases/download/v1.0.0/runstow-skill-1.0.0.zip
[plugin]: https://github.com/Stooooooop/runstow/releases/download/v1.0.0/runstow-plugin-1.0.0.zip
[wheel]: https://github.com/Stooooooop/runstow/releases/download/v1.0.0/runstow-1.0.0-py3-none-any.whl
