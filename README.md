# Shopify Harness

这套工具帮助开发者和编码代理维护 Shopify 主题。它能按模板中的实例定位 section，指导跨主题迁移、页面验收和性能分析，并校验 Git 变更。可在本地完成安装和检查。运行环境为 macOS 或 Linux、Git 和 Python 3.7+。主题包含 Node 测试时需要支持 `node --test` 的 Node.js，运行 Theme Check 时需要安装 Shopify CLI。

## 给现有主题接入通用版

以下示例假设当前位于 harness 根目录，主题 Git 仓库是同级的 `../my-theme`，其根目录有 `layout/theme.liquid`。也可直接传主题绝对路径。

```sh
./sync-to-theme.py --profile generic --dry-run ../my-theme
./sync-to-theme.py --profile generic ../my-theme
```

1. 在主题自己的 `AGENTS.md` 中加入一行。已有规则可原样保留，缺少入口时可新建。

   ```md
   处理 Shopify 主题任务时，先读取仓库根目录的 .agents/shopify-harness.md，并遵循本主题的具体约定。
   ```

2. 使用 Claude Code 的团队，在主题的 `CLAUDE.md` 中加入 `@AGENTS.md`。要让这些技能出现在 Claude Code 的项目技能目录中，在主题根目录执行一次以下命令。逐个创建链接可以保留团队已有的其他技能；遇到同名技能时先比较两份内容。

   ```sh
   mkdir -p .claude/skills
   for skill in section-port shopify-debug shopify-performance shopify-commit-message shopify-page-review; do
     entry=".claude/skills/$skill"
     if [ -e "$entry" ] || [ -L "$entry" ]; then
       printf '保留已有路径 %s\n' "$entry"
       continue
     fi
     ln -s "../../.agents/skills/$skill" "$entry"
   done
   ```

3. 检查主题 Git diff 和新文件。把公共清单中的文件、`.agents/shopify-harness.lock.json`、入口改动和选用的技能链接一起纳入团队版本控制。若主题原来忽略了 `.agents/`，先调整该主题的忽略范围，使这些文件可以提交。第二位开发者克隆主题后即可使用。

在主题根目录尝试定位一个真实组件。将路径和名称替换为该主题的 JSON 模板和编辑器标签。输出按模板顺序列出实例 ID、类型和禁用状态。选定实例后，可以要求代理用 `section-port` 迁移它，核对目标主题的 block、snippet、翻译和店铺资源。

```sh
python3 .agents/skills/section-port/scripts/extract_section.py templates/index.json --editor-name 'Hero' --list
python3 .agents/scripts/verify-changes.py
```

## 可选安装 Codex 多 Agent 协作

首次启用时给原命令加 `--agents codex`，沿用项目已有的 `--profile`、`--mode` 和站点选择。下面以单个 EcoFlow 主题为例。先看只读预检，确认目标和差异后再安装，最后用原命令复查。

```sh
./check-themes.py --agents codex --verbose ../ecoflow-tech
./sync-to-theme.py --agents codex --dry-run ../ecoflow-tech
./sync-to-theme.py --agents codex ../ecoflow-tech
./check-themes.py ../ecoflow-tech
```

通用版可先运行 `./sync-to-theme.py --profile generic --agents codex --json ../my-theme`。单主题 `--json` 也是只读预检。安装时去掉 `--json`。未启用的主题继续使用原清单。单独存在的本地配置不会触发安装。

**启用后请用新版同步器继续执行原命令。** 新版脚本根据基线中三个受管 TOML 的摘要保留模块，检查和升级时可以省略 `--agents codex`。请勿混用不支持该选项的旧版同步器，它可能把入口还原为基础规则，并从基线中移除 `.codex/` 文件摘要。

- [协作规则](agents/workflow.md)追加到 EcoFlow 的根 `AGENTS.md`。通用版追加到 `.agents/shopify-harness.md`，保留团队根入口，须按上文引用公共规则。
- 主线程担任架构师，使用 `.codex/config.toml`。两个原生子角色由 `.codex/agents/developer.toml` 和 `reviewer.toml` 定义。三者模型均为 `gpt-6.3-astra`，推理强度依次为 `high`、`high`、`xhigh`。最多并发两个子线程。普通任务默认单线程，复杂任务先只读评审方案，再由唯一开发者实施，停写后交全新审查员终审。角色不可用时明确报告。
- 模块不增加操作权限。原有保护路径、第三方授权、只读任务和发布限制都继续生效。local 模式要求新增路径被 Git 忽略且未跟踪。team 模式要求受管文件及基线可共享，需将三个 TOML 一起纳入版本控制。脚本不改忽略规则。
- 首次启用时，若缺少 `docs/experiments.md`，会把[空模板](agents/templates/experiments.md)纳入同轮预检和创建。该文件由主题维护，不记入基线。已有记录原样保留，之后删除也不会补建。
- 配置冲突会在写入前阻止整次安装。请按下方的“更新与冲突处理”核对生成结果，保留本地定制并确认合并方案。若目标已与生成结果一致，可仅更新基线，此时预检会显示 `pending` 为空且 `baseline_changed` 为 `true`。

## 组件定位与变更影响

在已接入的主题根目录执行下列命令。只想了解某个组件时可直接查询，脚本会按需建索引。

```sh
python3 .agents/scripts/build-theme-index.py
python3 .agents/scripts/find-usages.py pdp-text-with-image
python3 .agents/scripts/find-usages.py snippets/ef-viewport-image.liquid --json
python3 .agents/scripts/analyze-impact.py
python3 .agents/scripts/analyze-impact.py --staged
python3 .agents/scripts/analyze-impact.py --base origin/main --json
```

三个命令都支持 `--root ../ecoflow-tech`，可从 Harness 根目录直接只读分析主题。默认显示有数量限制的摘要，`--json` 输出完整数据。索引使用 Git 跟踪文件及未被忽略的新文件。多次查询时可在主题外保存一份索引，目标文件必须尚不存在。

```sh
index_dir=$(mktemp -d)
python3 .agents/scripts/build-theme-index.py --output "$index_dir/theme.json"
python3 .agents/scripts/find-usages.py sections/pdp-text-with-image.liquid --index "$index_dir/theme.json"
```

- 索引记录模板、布局、section group、section、block、snippet 和资产的静态引用。索引文件包含路径及实例信息，请留在本机。复用前检查文件清单和解析源文件的内容摘要，发生变化时重新建索引。
- 查询支持 section 类型或仓库相对路径。实例位置从 1 开始，按模板 `order` 计算，保留禁用项。模板按文件去重，市场覆盖模板单独计数。引用路径展示一条最短链路。
- 影响分析默认合并暂存、未暂存和未跟踪的改动。使用 `--staged` 只比较 HEAD 与暂存快照，使用 `--base REV` 比较共同祖先与工作树。删除和重命名会保留旧调用路径。回归建议优先覆盖模板类别、多实例和禁用配置，`examples_by_change` 单独给出各变更的启用路径示例。
- 启用路径表示静态引用链未被配置禁用。条件分支、运行时拼接、同名局部 block、应用注入、商品模板分配等仍需人工核对。解析提示、疑似缺失引用与索引外改动都需要进一步确认。没有关联模板不能证明没有影响。发布前继续执行变更校验和必要的预览验收。

## EcoFlow 原有工作区

保留原来的命令，在 harness 根目录运行。默认选择 `ecoflow`，向目标主题同步公共文件、EcoFlow 的根说明、策略和历史案例。

```sh
./sync-to-theme.py --dry-run ../ecoflow-tech
./sync-to-theme.py ../ecoflow-tech
```

此模式沿用主题忽略 `AGENTS.md`、`CLAUDE.md`、`.agents/` 和 `.tmp/` 的约定，拒绝改写已被 Git 跟踪或未被忽略的路径。基线仍在 `.tmp/shopify-harness-sync.json`，旧版基线可以继续使用。若这些文件只用于本地代理，沿用主题现有的 `.shopifyignore` 发布设置。

### 选择站点差异

EcoFlow 模式只分发一份站点配置到 `.agents/shopify-harness-store.json`。选择顺序如下。

1. 本次命令显式指定的 `--store`，取值为 [stores](profiles/ecoflow/stores) 中的文件名去掉 `.json`。
2. 主题根目录名与站点配置名完全匹配时自动选择，例如 `ecoflow-tech` 对应 US。
3. 自定义目录沿用上次同步且摘要仍匹配的站点配置。首次接入没有匹配项时使用 `default`，沿用品牌默认设置。

例如德国主题的工作区名为 `de-preview` 时，可先检查站点选择和同步差异。

```sh
./check-themes.py --store ecoflow-germany --verbose ../de-preview
./sync-to-theme.py --store ecoflow-germany --dry-run ../de-preview
```

这里的 `--store` 只选择本地配置，不连接店铺。批量检查逐个自动识别，显式指定站点时仅允许传一个主题。通用模式不分发站点配置。

新增站点时在 `profiles/ecoflow/stores/` 添加同名 JSON，`store` 与文件名一致。只记录有证据的差异。可选的 `entrypoints`、`references` 和 `tests` 是仓库相对路径提示，使用前按当前分支核实。配置不会自动执行命令或修改保护策略。品牌别名的额外类型放在 `extra_variants`，键与 [品牌别名](profiles/ecoflow/section-aliases.json) 一致。

在已同步的源主题中运行提取脚本。默认仍按主类型查找，`--include-variants` 同时包含品牌和本站变体，去重后按模板顺序计入禁用实例。跨站搬运时先确认源主题实例 ID。

### 排查异常与查阅历史案例

出现显示异常、交互失效、变体加购问题或编辑器重载故障时，使用 [shopify-debug](.agents/skills/shopify-debug/SKILL.md) 排查。仅需页面验收时用 `shopify-page-review`，研究性能指标时用 `shopify-performance`。

EcoFlow 主题中原有的 `.agents/skills/shopify-performance/references/ecoflow-lessons.md` 保留为[历史案例索引](profiles/ecoflow/ecoflow-lessons.md)。按症状打开相应专题，历史实验的范围和样本数不作为新任务的默认要求。

## 批量查看本地接入状态

在 Harness 根目录执行 `./check-themes.py`，默认扫描同级目录中包含 `.git` 和 `layout/theme.liquid` 的 `ecoflow-*` 工作区。也可直接指定一个或多个主题。

```sh
./check-themes.py --verbose ../ecoflow-tech ../ecoflow-uk
./check-themes.py --json
./check-themes.py --profile generic ../my-theme
```

检查器逐个调用 `sync-to-theme.py --dry-run --json`，只比较当前工作区的分发清单、主题文件和同步基线，不访问店铺。单主题的 `--json` 隐含只读预检，冲突记录在 `status` 和 `conflicts` 字段中。批量命令的退出码为 0 表示全部已同步，1 表示有主题待处理，2 表示参数错误或未找到主题。

| 状态 | 处理方式 |
|---|---|
| 已同步 `current` | 文件和基线均匹配当前清单 |
| 可首次安装 `install` | 没有基线，预检通过 |
| 待更新 `update` | 核对待复制路径，也可能仅需刷新基线 |
| 受阻 `blocked` | 用 `--verbose` 查看忽略规则、被跟踪路径或本地副本差异 |
| 检查失败 `error` | 核对主题路径、安装模式、基线格式及 Git 错误 |

## 更新与冲突处理

使用团队选定的 harness 版本，在同一模式下先运行 `--dry-run`，再正式同步。通用版把内容摘要和执行权限保存到可随仓库提交的 lock 文件，EcoFlow 版将其留在工作区。只读预览会检查整份清单。目标副本已被本地编辑或删除、首次接入时遇到不同内容，都会在复制前报告冲突。相同版本重复安装应显示需要复制 0 项。

启用 Codex 时，请将本地文件与同步器生成的内容比较，避免把以下自动生成的差异误判为本地修改。

- EcoFlow 在 `profiles/ecoflow/AGENTS.md` 后追加 [协作规则](agents/workflow.md)。通用版在 `.agents/shopify-harness.md` 后追加同一段规则，并将实验记录链接改为 `../docs/experiments.md`。
- [角色模板](agents/codex)中的 `{{prefix}}` 会替换为站点前缀。角色描述在 `ecoflow-tech` 以 `EcoFlow US Shopify` 开头，其他 EcoFlow 站点以 `EcoFlow Shopify` 开头，通用版以 `Shopify` 开头。

未启用 Codex 时可直接比较源文件和目标路径。例如在 Harness 根目录核对 EcoFlow 入口。

```sh
git diff --no-index -- profiles/ecoflow/AGENTS.md ../ecoflow-tech/AGENTS.md
```

先保留本地定制，再把公共改进或 EcoFlow 专属改进合并到对应来源。对没有基线的旧工作区，确认合并结果后，使目标内容和执行位与预期生成结果一致，再重跑原命令。同步中断后可用原命令重试。移出清单的旧文件保留在主题中，由主题团队决定是否清理。

## 校验范围

| 命令或选项 | 检查内容 |
|---|---|
| `python3 .agents/scripts/verify-changes.py` | 检查已暂存、未暂存及新增文件。保护规则覆盖删除和重命名两端。主题配置、模板、section group、locale 支持注释和尾逗号；其他 JSON 使用严格语法。 |
| `--staged` | 从 Git index 读取文件。需要 Node 测试或 Theme Check 时导出完整暂存快照，复用本机已安装的根 `node_modules`。 |
| `--base origin/main` | 在本地比较当前工作树与目标分支的差异，以目标分支和 HEAD 的共同祖先为基准。运行前先获取目标分支及其历史。 |
| `--theme-check` | 有主题文件或 Theme Check 配置变更时，以完整主题运行 Shopify CLI。报告变更文件上的诊断；若未改文件报错，按需对照 Git 基线，保留未改调用方上的新增错误，汇总历史错误。CLI 执行异常会使校验失败。 |
| `--skip-tests` | 跳过主题根 `tests/` 下的 `*.test.js`、`*.test.cjs`、`*.test.mjs`。其他测试入口由主题团队维护。 |

变更的 JSON 模板和 section group 会检查 `order`、嵌套 `block_order` 与实例 ID 的对应关系，包括重复、遗漏和无效引用。静态 block 不参与排序。市场模板先合并同目录的单层父模板。删除或重命名 section 文件时，校验器还会查找未修改模板中残留的引用。

校验器检查 section 文件是否存在，允许 Shopify 自动提供的 [apps](https://shopify.dev/docs/storefronts/themes/architecture/blocks/app-blocks) 和 [_blocks](https://shopify.dev/docs/storefronts/themes/architecture/blocks/ai-generated-theme-blocks) 包装区块。能读取 section schema 时，检查直接子 block 类型声明，遇到历史遗留的 section 设置键只发出警告。检查不覆盖所有设置值、动态主题 block 和店铺端 App 的可用性。

存在 EcoFlow 本地同步基线时，策略文件缺失或为空会阻断校验。基线已记录策略摘要时还会检查内容是否一致。旧基线没有该条目时仍可读取有效策略。遇到冲突先检查本地修改和同步预览，例外参数只适用于具体变更，无法跳过策略完整性检查。

通用版默认采用目标主题的样式组织方式。需要保护特定路径或限制新增 Liquid stylesheet 标签的团队，可以在主题根目录维护 `.agents/shopify-harness-policy.json`。通用安装器把该文件留给团队。两个可选字段及格式如下；路径按仓库相对路径匹配，忽略大小写。

```json
{
  "protected_paths": ["snippets/analytics*.liquid"],
  "forbid_new_stylesheet": true
}
```

EcoFlow 版自动安装自己的策略。已获授权的例外可分别使用 `--allow-protected` 和 `--allow-stylesheet`，校验输出会记录例外。后台 custom pixel 或 GTM 容器的授权由团队另行管理。

## 维护 harness

调整规则或技能后，可用 [代理行为评估](evals/README.md) 比较同一组任务在不同版本下的回答。评估只在 Harness 中维护，不随主题分发。

- `manifest.txt` 管理公共主题规则、脚本和技能，`profiles/ecoflow/manifest.txt` 追加专属文件，`agents/manifest.txt` 列出可选的 Codex 配置。清单支持“主题目标路径 => harness 源路径”。根 `AGENTS.md` 供本仓库维护者使用。
- 主题自己的项目地图、测试、店铺配置和原始性能报告在主题中维护。公共性能测量方法和 EcoFlow 案例分别分发。
- 提交前在 harness 根目录运行 `python3 -m unittest discover -s tests -v`。回归测试使用临时 Git 主题。要在本地运行完整套件，请确保 Node.js 和 Shopify CLI 都在 PATH 中。缺少其中一项时，对应测试会显示为跳过。

## 跨项目试点与迁移

品牌由 `--profile generic|ecoflow` 决定，文件管理方式由 `--mode local|team` 决定。`sync-to-theme.py` 与 `check-themes.py` 均接受以上参数。省略模式沿用旧行为，EcoFlow 默认 local，generic 默认 team。generic 请显式传目标目录。只在 EcoFlow 使用 `--store`。

| 组合 | 安装者管理的文件 | 基线 |
|---|---|---|
| generic local | 仅公共清单，目标须忽略所有受管路径 | .tmp/shopify-harness-generic.json |
| generic team | 公共清单，可与团队共享 | .agents/shopify-harness.lock.json |
| ecoflow local | 公共清单、品牌入口与站点配置，须忽略 | .tmp/shopify-harness-sync.json |
| ecoflow team | 两份清单均由团队纳入版本控制，包括根说明和策略 | .agents/shopify-harness.lock.json |

新项目先预检。已有安装请保留原参数，工具拒绝在原地混用基线。团队模式检查目标忽略规则及待提交文件，把全部受管文件和基线一起纳入版本控制。generic 保留已有团队规则，需在根 AGENTS.md 引用公共入口。以下命令从 Harness 根目录运行。

```sh
python3 sync-to-theme.py --profile generic --mode team --dry-run ../my-theme
python3 sync-to-theme.py --profile generic --mode team ../my-theme
python3 check-themes.py --profile generic --mode team ../my-theme
python3 .agents/scripts/discover-theme.py --root ../my-theme --doctor --json
python3 .agents/scripts/analyze-impact.py --root ../my-theme --plan
```

同步状态 current 只比较分发版本。doctor 另查本地受管文件摘要、Git 忽略、公共入口、测试环境、站点配置路径与模板可达性。错误退出 1，提示退出 0。普通发现与检查均不写入主题。地图列出默认模板与布局的静态依赖、技术栈线索、脚本名、测试、共享调用数量及待核实项。需要保留时将 JSON 输出到主题外，按当前分支重建。仅将业务约束和已核实的入口维护在目标项目 docs/project-map.md，避免跨站复制项目地图。

资源索引会追踪直接传给 snippet 的命名字面量及其直接 asset_url 或 asset_img_url 输出。复杂表达式、转发和跨层变量仍需人工追踪。市场模板提取默认合并父级，使用 --raw 仅看子模板显式配置。变更 section schema 后校验会检查未改 JSON 实例中被删除的直接 block 类型，设置 ID、类型和默认值变化提示人工复核。动态主题 block、嵌套设置和实际外观仍要另验。

影响分析的 --plan 可以结合 --base 或 --staged，输出的是待执行命令和风险提示。命令在目标主题根目录执行，不自动触发测试或页面操作。静态候选仍需核对 Liquid 分支及店铺模板分配。

### 维护流程

从试点问题提取最小失败场景。在 tests/test_portability.py 补上不同组件名、参数名和无品牌配置的回归，先确认可复现，再修改公共脚本。品牌约定放到 profiles/ecoflow，站点差异只改对应 stores 文件。先运行全套测试和目标项目 dry-run，再同步试点。同步后核对 doctor、代表性引用及验证计划，记录仍需人工确认的行为。通过后才在其他获授权项目逐一预检和推广。新增分发文件必须加入对应 manifest。
