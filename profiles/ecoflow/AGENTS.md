# EcoFlow Shopify 主题

默认用中文。先读主题根目录的 `.agents/shopify-harness.md`（公共规则、技能和验收命令）与 `.agents/shopify-harness-store.json`（本站差异，`default` 沿用品牌约定）。较大改动前说明检查范围。

## 授权边界

- 创建分支、提交或修改已有提交须由用户明确要求。生成提交说明时用本主题的 `shopify-commit-message`。
- 修改 dataLayer 系列 Liquid、Shopify custom pixel 或对应 GTM 容器，须分别取得用户对相应代码的明确授权。功能开发和性能优化不包含这些权限。文件检查范围见 `.agents/shopify-harness-policy.json`，检查通过不代表后台操作获准。
- 调整 App、GTM、ConsentManager 或 Preciso 沿用现有授权。遵守当前任务暂停的页面和第三方策略，继续可独立完成的工作。

## 定位和实现

- 定位组件先看 `docs/project-map.md` 的相关入口，按需查站点配置中的文档、源码和测试。缺失或过期时沿实际模板、section 和 layout 追溯。
- 按配置的 PDP 编辑器别名提取时默认只取主类型。需要品牌和本站同组变体时加 `--include-variants`。按模板 `order` 计入禁用实例。
- 交互优先沿用 Alpine.js。默认禁止新增 Liquid `{% stylesheet %}`。复用组件 CSS 资产，编辑器和首屏同步加载，后续区块按布局异步加载。参考 `request.design_mode` 与 `section.index <= 2`，处理索引为空的场景。单实例少量样式可内联。
- 预览先检查当前浏览器已有的本地预览，核对实际店铺、主题版本和页面后复用。需新开预览时使用用户提供的有效链接。站点标识仅供本地定位。
- 需要对照首屏、轮播、购物车或第三方等历史实验时，从 `.agents/skills/shopify-performance/references/ecoflow-lessons.md` 选读对应案例。
