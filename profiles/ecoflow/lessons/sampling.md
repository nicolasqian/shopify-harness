# 浏览器与采样排错

[返回历史案例索引](../ecoflow-lessons.md)

## 浏览器与采样陷阱

- 预览域名会变，主题同步可能停止。先验证源输出和实际 role；历史链接失效时找当前入口，不假设 localhost 端口，也不擅自发布。
- 在正式域名打开开发主题preview链接后，后续同域导航仍可能显示开发主题。每批记录实际Shopify.theme.id/role；域名相同不能证明是正式站，同一天预览与线上数字也不能拼成因果前后对照。
- Ego原生窗口曾显示用户GitHub旧内容，而任务页有DOM和网络却无paint。确认已有任务空间的实际显示，遵循浏览器skill在同一空间恢复，不通过创建新空间或操作用户GitHub来重测。该已定位环境问题不能自动解释后续每个NO_FCP。
- 全文档 load 可被第三方拖住。功能动作等待主题组件真正就绪；组件初始化前点击可能被后续重建覆盖。超时后检查当前状态，不盲目重试或重复采样。
- 活动页采集曾因等待document.readyState=complete而整批超时，Home Backup Sale的目标图片和9个商品卡控制器实际已就绪。不要把load超时写成404；核对HTTP、title、模板与目标组件。Outdoor Sale独立核实为404，按用户要求跳过；改等待条件后先验证一个样本，不直接再跑整批。
- 点击图片中央可能命中箭头容器。先检查命中元素或截图再换操作位置，不把一次错误定位当代码回退。
- DOM/变体变化后 snapshot ref 可能过期，重新观察后选目标。滚动锚点可能平滑移动而不改变 hash；验证目标位置，不使用错误断言。
- 实际布局视口曾变成 438×948、1560×3376，即使设置参数为 390×844，也必须检查 `innerWidth/innerHeight` 和可见状态。不以设备参数设定成功替代采样有效性。
- `DOMRect` 在采集器中曾序列化成 `{}`；要显式提取 x/y/width/height 等数值。没有字段就不能证明位置稳定；若它不影响候选判定，无需因此重跑整批。
- Lighthouse network records 的 rendererStartTime/networkEndTime 已是毫秒；注意 trace、CDP 时间戳与 performance 时间基准，避免再次乘 1000。改分析脚本时优先从已有 trace 重算，不重新访问页面。
- TBT 曾因 `NO_TTI_CPU_IDLE_PERIOD`/`NO_TTI_NETWORK_IDLE_PERIOD` 缺失。记录可算样本数和原因；固定 FCP→30s 阻塞窗口只作补充。
- 全仓 Theme Check 曾因 Node 内存不足失败，反复同样重跑没有价值。按改动风险做局部语法/适用检查；如做隔离前后比较，要说明既有或缺依赖提示，不能宣称全仓零错误。
- UK M10 的多轮定向 Theme Check 使用了不同文件和依赖集合，问题数量随范围变化。缺失 locale、asset 或模板引起的隔离环境提示，应与真实源文件既有问题分开；相同依赖集合中的新增为零，只证明未检出新增问题，不代表检查退出码为零。
- 有文件保留 CRLF；必要时使用 `git -c core.whitespace=cr-at-eol diff --check`，不要为通过检查批量格式化。`docs` 被 Git 忽略，报告没有进入 git status 不代表没保存。
