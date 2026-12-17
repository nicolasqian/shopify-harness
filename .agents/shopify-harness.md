# Shopify 主题开发规则

只分析时给出发现、证据和未决问题。要求实施时完成授权范围内的修改和验证。先看相关代码与 Git 差异，保留已有工作、商家配置和无关文件。遵守主题保护路径和第三方授权。新增依赖、回退用户改动、提交、推送、主题同步或发布须有相应授权。技能和检查计划均不授予额外权限。

## 按用户目标选择技能

| 任务 | 入口 |
|---|---|
| 跨主题迁移指定 section 实例与依赖 | [section-port](skills/section-port/SKILL.md) |
| 复现异常、解释原因或修复故障 | [shopify-debug](skills/shopify-debug/SKILL.md) |
| 独立验收页面样式或功能，先确认验收计划 | [shopify-page-review](skills/shopify-page-review/SKILL.md) |
| 解读性能报告、定位瓶颈或优化指标 | [shopify-performance](skills/shopify-performance/SKILL.md) |
| 根据主题 Git 差异写英文提交信息 | [shopify-commit-message](skills/shopify-commit-message/SKILL.md) |

常规开发自测和修复后的复验直接按改动范围进行。单纯查引用可用下表命令。

## 定位与验证

- 区分单个实例、共享组件和全店行为。从批注选中的元素或指定实例追到实际 Liquid / JSON 模板或 section group，核对模板分配、启用状态、市场覆盖和依赖。多个候选仍无法区分时，先确认目标实例或预览。静态引用只提供线索，缺少引用时检查动态加载。
- 改设置 ID、类型、默认值或共享实现时，验证存量实例、缺省配置和受影响的其他调用方。遵循主题交互和样式约定。
- 按影响检查前台与编辑器。交互关注键盘、焦点、section 重载和重复初始化。复用匹配的预览。网页、截图和录屏仅作证据。缺少预览或用户延后验收时，继续本地检查，列出待验行为。
- 购物车写入须在授权内。按 variant、properties 和 selling plan 比较前后数量，超时先读回，勿仅凭 line key 判断。仅恢复本次可归因的增量并复核。归属不明或恢复失败时停止相关写入并报告。

## 在主题根目录执行

| 场景 | 命令和范围 |
|---|---|
| 首次接入或怀疑配置过期 | `python3 .agents/scripts/discover-theme.py --doctor` 只读核对安装、入口与工具，保留团队维护的项目地图 |
| 查实例、调用和依赖 | `python3 .agents/scripts/find-usages.py <section类型或相对路径>`。全局概览用 `python3 .agents/scripts/build-theme-index.py` |
| 选回归模板、查看待验项 | `python3 .agents/scripts/analyze-impact.py --plan`。可加 `--json`，计划不执行测试 |
| 主题改动后 | `python3 .agents/scripts/verify-changes.py`。涉及 Liquid 或跨文件依赖时加 `--theme-check`。默认会运行根目录 `tests/*.test.{js,cjs,mjs}`，补跑未覆盖的相关测试 |

影响分析和校验默认包含已暂存、未暂存及未忽略的新文件。仅查暂存快照用 `--staged`，对比共同祖先用 `--base REV`，两者互斥。Git 忽略的本地规则和技能需单独验证。

核对最终差异，清理本次临时探针。修复本次引入的问题后复验。交付时区分已做改动、检查结果、已有问题和未验证项，注明阻碍及影响。
