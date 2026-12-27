# 连接性专项审查清单（LAN / USB / TLS / 后台）

改动 `RelayService`、TLS、配对、重连、心跳或服务端监听时附带本清单：

1. **连接语义**：明确「单次拉取 vs 持续流式推送」、保活窗、息屏/后台断开时机（变更须先停 `H1`）。
2. **证书与零密钥**：校验证书固定 SHA-256 指纹，错 pin 拒连；客户端/手表端零私钥、零明文凭证日志；锁屏 `errSecInteractionNotAllowed` 不清空配置。
3. **重连与并发竞速**：多候选错峰竞速、带抖动退避、`ping/pong` 活性探测、单调 `resume` 快进；断连/回调必校验连接实例归属并置空 handler。
4. **序列号与帧边界**：分离外部 `resume` 上界、持久化上界（坏值复位）与自增溢出守卫；入站与出站均校验 `maxLineBytes` 上限，超限裁剪/兜底并留元数据裕量。
5. **会话代次与后台预算**：随机进程 `session_id` + 递增 `req_id` 防重启碰撞；`backgroundTimeRemaining` 过滤 `DBL_MAX`/非有限值；异步完成回调禁绕过单调时钟/代次校验。
6. **真机与回环边界**：`loopback` 不等于 `physical_device`；内存异常须静置 `≥65s` 排除 `Network.framework` `nw_association` 延迟回收。
