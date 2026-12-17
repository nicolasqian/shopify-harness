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
- `/pages/subscribe` 的 `custom-modal-section-assets.liquid` 通过 `section_index` 入参选择加载方式。沿用该接口时逐层核对调用方是否传值。[render](https://shopify.dev/docs/api/liquid/tags/render) 隔离调用方创建的局部变量，section 内的 snippet 仍可访问 `section` 对象。[section.index](https://shopify.dev/docs/api/liquid/objects/section) 从各自位置的 1 开始，在编辑器、静态 section 和 Section Rendering API 中会返回 `nil`。先单独处理编辑器，再核对无索引时的加载方式。
- 迁出 `{% stylesheet %}` 时核对相对 `url(../assets/...)` 的解析基准。内联后会按文档基准地址解析，曾出现 404。保留可正确解析的外链 CSS，或显式生成资产 URL 后核对实际请求。
- 首屏同步条件混合 `or` 和 `and` 时按 Liquid 从右向左的求值顺序核对。复杂判断可用 `{% liquid %}` 分支显式设置布尔值。
- 这批预览样本中，预览工具栏及注入内容使 HTML 传输增加约 54–93 KB，TBT 上升，103 Early Hints 还受正式主题缓存影响。后续按实际响应复核。预览可看功能、DOM、请求和相对变化，正式站收益在发布后复测。
