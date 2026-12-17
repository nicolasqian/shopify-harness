---
name: shopify-commit-message
description: 根据 Shopify 主题的 Git 差异生成英文 Conventional Commit 标题或提交说明。仅写文案，不执行提交。
---

# Shopify 主题提交说明

仅生成文案时只读，不暂存、提交或推送。用户指定范围、语言或格式时按其要求。默认使用本主题的英文 Conventional Commits 约定。

## 确定证据范围

- 在目标仓库查看 `git status --short`。用户未指定范围时，有暂存内容就只读 `git diff --cached`，包括同一文件只暂存一部分的情况。
- 没有暂存内容时查看 `git diff`，另核对相关未跟踪文件。先看文件名，按需读安全的文本，避开密钥、凭据和二进制内容。
- 仅描述差异能证明的行为。范围内没有改动时返回 `No changes to commit.`。读取失败或无法判断用途时说明缺口。

## 默认输出

只返回可直接粘贴的纯文本，不加引号、代码围栏或解释。通常只写一行英文祈使句，格式为 `type(scope)!: description`，其中 `(scope)` 和 `!` 可选。整行尽量不超过 72 字符，末尾不加句号。

类型从 `feat`、`fix`、`docs`、`style`、`refactor`、`perf`、`test`、`build`、`ci`、`chore`、`revert` 中选最符合主旨的一项。范围有助于定位时用小写，如 `fix(product): preserve the selected variant on refresh`。仅在有意破坏接口或设置兼容性时用 `!`。

多项独立变化无法用标题说清时，保留一个总标题，空一行后用 `- ` 逐条说明。每条完整占一行，使用真实换行。
