# 商品交互与购物车

[返回历史案例索引](../ecoflow-lessons.md)

## 交互与模板导航

- 移除 `_updatePrice` 内只服务于已注释条件的 JSON 解析：U01/U02/U03各3次真实选项切换，精确payload解析8→6，事件仍为2次，所选主变体正确。AFTER记录价格和主图，但BEFORE没有这些字段，不能声称未记录字段已做严格前后对照。临时解析计数器只包裹目标payload，检查后恢复原生方法；不要把所有JSON.parse计数混作价格解析收益。证明的是计算减少，没有测 INP 就不宣称 INP 提升。
- U04/U05 有业务需要的 `?view=` 跳转。使用 `URL.searchParams.set` 修复重复/错误 view，保留 variant、追踪参数、hash 和 quick-view 条件。证明参数修复，不声称消除了必要跳转或稳定快几秒。
- App/GTM 同时存在并不证明重复上报；Preciso 特定模板的 jQuery 与主题 jQuery 分开审计。

## 购物车测试与恢复

- U01正式站加购触发自动优惠，原有商品line key变化；按旧key/新key区分测试项曾误删原商品。已恢复原variant、quantity、key和金额。这证明key不是测试前后稳定的商品身份，不能只凭key变化清理。
- 测试前保存variant、properties、selling plan及数量；同variant不同properties可能是不同商品，同一身份再次加购也可能合并数量。清理前读取最新cart，使用当前key操作已确认身份，仅恢复数量差额。已有优惠、赠品和未知商品不能当作可删除测试数据；恢复失败时停止后续测试并报告实际差异。
- U03开发购物车原为空，加购的商品自带`Shipping: ''`属性。脚本最初假设properties为空而停止清理，核实身份后只移除该测试项并确认空车。不要要求测试商品properties必为空；校验应对照实际表单和本次加入的身份。
- U01安装服务checkbox关联绑定条款，本轮仅验证UI显示，未勾选；不要将“服务面板存在”写成安装服务购买验收完成。
