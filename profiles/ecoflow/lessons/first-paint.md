# 首屏图片与阻塞样式

[返回历史案例索引](../ecoflow-lessons.md)

## 图片、样式与首图

- 非首屏图片懒加载得到直接请求收益：U01 远端图文区首图前请求 3→1，U02 说明 Tab 5→0，U03 独立远端图 1→0。需要滚动/Tab 后实际显示，不应为这些动作附加全站购买流程回归。
- U03 全轮播懒加载曾使远端请求 8→1，但最后一张切换等待过长，候选撤回。减少初始请求不能以损害首次切换体验为代价。
- 主图减小、CSS 内联、布局子集、已有 preload 移位和多种 U03 图片 preload 候选已有失败记录。特别是布局子集引发晚期 LCP 回退。没有新机制或环境解释时不重复。
- 新的三个区块 CSS 提前发现与失败的主图 preload 移位不是同一机制。U01/U03 针对产品和模板提前发现 `cust-product-template.css`、`component-rating.css`、`install-services.css`，确认每个样式仍只有一个请求，完成时间提前。LCP 样本范围重叠，因此可陈述直接样式收益，不能承诺同幅度正式站提速。
- U03 的 900/1240 图片双请求在该样式候选前后仍出现，不能标为解决。preload 判断要匹配实际 `currentSrc`、变体媒体和实际请求，不只比较标签里的 fallback `src`。
- U01/U02 的绘制时间与 ConsentManager 同步脚本、theme.css 较晚完成者相关。时间线是定位线索，不足以证明唯一因果；第三方时机调整移交业务确认。

## 全站阻塞样式拆解与 2026-11 黑五专项

- 当时的 EcoFlow 样本观察到渲染阻塞的 `compiled_assets/styles.css` 与 HTTP 103 Early Hints。拆解时发现 `product-card-carousel` 的覆盖规则也被首页 `hp-senario-cards` 使用，需要在对应的共享或首屏样式中保留。复查其他页面时，按其实际渲染树、响应头和样式依赖判断。[Shopify 样式按页分发说明](https://shopify.dev/changelog/posts/automatic-css-subsetting-for-stylesheet-tags)
- `{% render 'snippet' %}` 会隔离父级 `section` 上下文：切勿在 snippet 内部直接写 `section.index` 判断首屏同步加载，必须由调用方显式传入 `section_index: section.index`（已在 `/pages/subscribe` 的 `custom-modal-section-assets.liquid` 验证）。
- 原 `{% stylesheet %}` 中含相对路径 `url(../assets/...)` 的规则，迁移为外链 `assets/*.css` 时与原编译包处于同级路径可正常解析；若改为内联 `<style>` 则会按页面路径解析导致图片 404，含相对 `url(...)` 的样式必须外链化。
- 判断 `section.index` 的首屏同步条件时，避免把 `or` 和 `and` 混写在同一行，统一使用 `{%- liquid -%}` 显式赋值布尔变量（Liquid 按从右向左结合求值）。
- Shopify 预览模式（`preview_theme_id` / preview cookie）会额外增加约 `54–93 KB` HTML 传输体积、注入 Preview Bar（推高 TBT），且 Cloudflare 边缘 `103 Early Hints` 仍按线上正式主题缓存。预览链接仅适合验证功能、DOM、请求消除，真实 FCP / LCP / TBT 收益须在发布后的正式 URL 复测确认。
