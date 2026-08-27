# AI Poker Arena · 前端

React 19 + TypeScript + Vite。严格按照仓库根目录的
[`前后端通信协议 V1.0.md`](../前后端通信协议%20V1.0.md)、[`前端需求.md`](../前端需求.md)、
[`前端风格.md`](../前端风格.md) 实现，不推导任何规则结论——合法行动、加注范围、牌型、
赢家、底池分配全部来自服务端 `state` / `hand_result` 字段。

## 运行

```bash
npm install
npm run dev
```

默认假定后端与页面同源（`/api/session`、`/ws/table/...`）。若后端跑在别的端口，用环境变量指向：

```bash
# .env.local
VITE_API_BASE=http://localhost:8000
# 不设置时由 VITE_API_BASE 按协议自动推导（http→ws, https→wss）
VITE_WS_BASE=ws://localhost:8000
```

## 目录结构

```
src/
  protocol/types.ts     # 协议 V1.0 的完整 TS 类型（信封、state payload、事件、错误码）
  net/session.ts         # POST /api/session，令牌存取 localStorage.poker_player_token
  net/wsClient.ts         # WebSocket 生命周期：指数退避重连、close code 处理、心跳、时钟校准
  net/eventBus.ts         # event 动画流的排队/丢弃（积压 >1.5s 整队丢弃）
  state/reducer.ts        # state_version 版本闸门、hand_result/match_over/toast 等状态
  state/GameProvider.tsx  # 连接 + reducer 的 React Context，对外暴露 10 条命令
  components/             # TableView 及其子组件（Seat、ActionBar、SettlementOverlay……）
  styles/                 # 设计令牌 tokens.css、自托管字体 fonts.css、基础样式 global.css
public/fonts/             # Rye / IM Fell English / Special Elite 的自托管 woff2 子集（合计 <80KB）
```

## 已知未完成项（文档 §14 标注为“待办，实现时确认”）

- 移动端 <768px 下椭圆座位布局的网格降级方案未实现，目前只做了基础响应式（不会横向溢出），
  尚未切换为“上方 4 列网格 + 下方本地玩家”的降级布局。
- 音效方向本期未实现（文档标注为待定，可不做）。
- `event` 动画流目前只做了排队与积压丢弃的基础设施，尚未接入逐帧的筹码飞入/发牌错位等精细
  动效编排；仅凭 `state` 已能正确渲染全部信息，符合协议 §3 的强约束。

## 与后端联调

仓库目前只有协议文档，没有后端实现（本次只交付前端）。启动一个符合
[`前后端通信协议 V1.0.md`](../前后端通信协议%20V1.0.md) §11 最小可跑序列的后端后，
设置好 `VITE_API_BASE` 即可直接联调。
