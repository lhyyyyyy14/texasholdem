# AI德州扑克竞技平台后端需求说明书 V1.0

## 1. 项目概述

### 1.1 项目名称

AI Poker Arena（暂定）

### 1.2 项目目标

构建一个支持真人在线对战、AI Agent 对战、强化学习训练的大型德州扑克竞技平台。

系统需要支持：

- 真人玩家通过 Web 页面进行实时多人对战
- AI Agent 作为普通玩家参与游戏
- GPT/Claude/Qwen 等大模型作为策略型玩家
- 强化学习模型进行自我训练
- 游戏数据记录、回放和分析
- Token 虚拟积分体系

系统定位：

不是简单扑克小游戏，而是一个 AI Agent 博弈实验平台。

### 1.3 当前MVP边界

当前版本只实现单机形态：1名本地玩家与2至7名本地规则AI在同一牌桌对局，由本地玩家手动开始游戏。

本期不实现登录、真人联网邀请、在线房间匹配、Token账户、排行榜、LLM Agent或强化学习训练。架构需为这些能力保留清晰接口，但不得要求MVP依赖对应的外部服务。

Poker Engine的行为、下注合法性、All-in、边池、摊牌和结算必须遵循[`德州扑克完整牌局规则.md`](./德州扑克完整牌局规则.md)。该文档是牌局规则与验收测试的唯一权威来源。

前后端接口的字段名、报文结构、枚举值和错误码必须遵循[`前后端通信协议 V1.0.md`](./前后端通信协议%20V1.0.md)。该文档是接口的唯一权威来源，后端不得自行改名或增删字段语义。

---

# 2. 总体架构

长期目标采用服务化设计。

```
                    Client
                      |
                 WebSocket
                      |
                 API Gateway
                      |
        --------------------------------
        |              |               |
   Game Service   User Service    AI Service
        |
 Poker Engine
        |
 Redis
        |
 PostgreSQL
```

## 2.1 MVP运行形态

MVP采用模块化单体：FastAPI承载页面所需接口，Poker Engine作为无网络、无数据库依赖的独立模块运行；本地规则AI通过统一玩家接口接入。牌桌状态默认保存在进程内，可选保存为本地快照。

API Gateway、Redis、PostgreSQL、独立User Service和独立AI Service均为未来部署形态，不是MVP启动依赖。

核心模块之间通过接口隔离：

- `PlayerAdapter`：本期实现本地玩家输入和规则AI；未来增加远程真人、LLM及RL适配器。
- `GameStateRepository`：本期实现内存存储；未来增加Redis/PostgreSQL实现。
- `GameTransport`：本期实现本地WebSocket；未来可接入网关和分布式消息系统。
- `PlayerViewProjector`：按玩家生成可见状态，保证隐藏牌不会通过任何适配器泄露。

---

# 3. 技术选型

## 3.1 后端

语言：

Python 3.12+

框架：

- FastAPI
- Pydantic
- SQLAlchemy
- AsyncIO

通信：

- WebSocket

缓存：

- Redis

数据库：

- PostgreSQL


## 3.2 AI

支持：

- OpenAI API
- Anthropic API
- Ollama
- 自训练模型


## 3.3 部署

开发：

本机Python 3.12+直接运行是MVP必需路径。

Docker Compose为可选便利启动方式，不作为第一、第二阶段验收阻塞项。

生产：

Kubernetes 可扩展

---

# 4. 服务拆分

## 4.1 Poker Engine（核心引擎）

最高优先级模块。

职责：

- 牌组管理
- 洗牌
- 发牌
- 牌型计算
- 游戏流程控制
- 行动合法性判断
- 胜负结算


要求：

Poker Engine 不依赖：

- 网络
- 数据库
- 用户系统
- AI模型


输入：

Player Action（`action` + 可选 `amount`，`amount` 语义为“本下注轮加注到的总投入额”，见规则文档§8.5）


输出：

完整内部Game State，最小字段集见规则文档§15。对外下发前必须经`PlayerViewProjector`按查看者过滤，线上报文结构见[`前后端通信协议 V1.0.md`](./前后端通信协议%20V1.0.md)§6。

> 早期草稿中的 `{"stage":"flop","pot":500,"next_player":"player2"}` 示例已作废，不代表实际输出结构，实现时不得参考。

---

# 5. Game Service

负责实时游戏。

## 功能

### 房间管理

支持：

- 创建房间
- 加入房间
- 离开房间
- 房间销毁


MVP中的“房间”表示单个本地牌桌会话，不具备公网邀请或匹配能力。牌桌生命周期只有`SETUP`/`RUNNING`/`PAUSED`三态，**没有`FINISHED`**；比赛的终止一律由本地玩家发送`leave_match`触发，详见规则文档§4。

房间状态的对外结构见[`前后端通信协议 V1.0.md`](./前后端通信协议%20V1.0.md)§6的`state` payload，本文档不再单独定义。


---

## 游戏流程

支持：

- PreFlop
- Flop
- Turn
- River
- Showdown


支持：

- Check
- Call
- Bet
- Raise
- Fold
- All in


---

# 6. WebSocket系统

**本节的具体协议已全部迁移至[`前后端通信协议 V1.0.md`](./前后端通信协议%20V1.0.md)，实现以该文档为准。** 本节仅保留架构层要求。

连接端点：`ws://<host>/ws/table/{table_id}`，会话令牌通过 query 参数传入。

后端必须满足：

1. 报文信封包含 `message_id`、`game_id`、`hand_id`、`state_version` 和 `server_time`。
2. 服务端按 `message_id` 保证命令幂等，每个会话缓存最近64条处理结果。
3. **状态全量推送**，不做增量同步；`state_version` 在整场比赛内单调递增，被拒绝的非法行动不递增。
4. 仅向客户端发送该玩家有权看到的状态，隐藏牌在服务端过滤，绝不下发。
5. 权威状态与动画提示分离：`state` 为权威快照，`event` 为可丢弃的动画提示，`event` 必须在对应 `state` 之后发送。
6. 未来增加鉴权、断线重连和远程房间时，不修改 Poker Engine 接口。


---

# 7. 玩家系统

统一玩家抽象。


接口：

```python
class PlayerAdapter:

    async def request_action(self, player_view, legal_actions, deadline):
        pass
```


实现：

## Local Human Player

本地真人玩家，通过浏览器操作提交行动。


## Rule Bot

规则机器人，本期实现并与游戏服务运行在同一进程。


## RL Agent

强化学习模型（未来实现）。


## LLM Agent

大语言模型玩家（未来实现）。

所有适配器只能接收由`PlayerViewProjector`生成的玩家视图和合法行动集合，并必须支持超时。AI超时或异常时执行预先定义的兜底行动（能Check则Check，否则Fold）。

---

# 8. AI Agent系统（未来独立服务）

MVP的规则AI通过进程内`PlayerAdapter`运行。本节描述未来LLM/RL Agent拆分为独立服务后的接口方向，不作为本期部署要求。


## Agent输入

包含：

- 当前手牌
- 公共牌
- 位置
- 当前筹码
- 底池
- 历史行动
- 对手信息


## Agent输出

标准格式：

```json
{
"action":"raise",
"amount":300,
"confidence":0.8
}
```


---

# 9. 强化学习训练系统（未来实现）

目标：

训练扑克AI。


## 环境

提供 Gym 接口：

```python
reset()

step(action)

reward()
```


## 训练算法

初期支持：

- PPO

后续：

- DQN
- Self Play


训练模式：

AI VS AI


训练数据：

保存：

- 状态
- 行动
- 奖励
- 胜负


---

# 10. 用户系统（未来实现）

功能：

- 注册
- 登录
- 用户信息
- Token余额


用户字段：

```
id
username
password_hash
token_balance
rating
created_time
```


---

# 11. Token系统（未来实现）

虚拟积分。

功能：

- 初始赠送
- 游戏扣除
- 游戏奖励
- 排行榜


禁止：

- 真实货币兑换
- 赌博功能

---

# 12. 数据库设计（未来持久化方案）

## user

用户表


## game_room

房间记录


## game_record

对局记录


字段：

```
game_id
room_id
winner
duration
created_time
```


## hand_history

单手牌记录


字段：

```
hand_id
player_id
action
amount
result
timestamp
```


---

# 13. 回放系统（未来实现）

记录完整行动链。


支持：

- 查看历史牌局
- 重放动作
- AI分析


数据：

```
Initial State

↓

Action List

↓

Final Result
```

---

# 14. AI分析系统（未来实现）

提供：

- 胜率分析
- 错误决策分析
- AI解释


例如：

输出：

```
Turn阶段应该下注。

原因：
当前牌力较强，
对手范围较弱。
```

---

# 15. 非功能要求

## 性能

未来在线部署目标（不作为本地MVP验收指标）：

单节点支持：

- 1000+在线连接
- 100+同时游戏房间


## 稳定性

要求：

- MVP允许通过本地快照恢复最近牌桌状态
- 未来在线版要求游戏状态不可丢失，并定义Redis与PostgreSQL之间的一致性和恢复策略
- 异常恢复


## 安全

必须：

- 服务端验证所有操作
- 防止客户端修改筹码
- 防止查看隐藏牌

---

# 16. 第一阶段开发范围（MVP）

必须完成：

1. Poker Engine
2. FastAPI服务
3. 本地WebSocket通信
4. 单个本地牌桌会话
5. 1名本地玩家与基础规则AI适配器
6. 至少3名参与者入座后的手动开始机制
7. 简单Vue牌桌
8. 内存状态仓储及未来持久化接口
9. 会话令牌接口`POST /api/session`，支持刷新后恢复玩家身份
10. AI行动的服务端展示节奏（`ai_min_think_ms`），见规则文档§10.7
11. 连续多手、淘汰、比赛无法继续与退出回到`SETUP`的完整流程


暂不实现：

- 强化学习
- LLM Agent
- 真人联网邀请与在线房间
- 注册、登录和用户系统
- Token系统
- 排行榜
- 回放


---

# 17. 第二阶段

增加：

- DeepSeek API接入，模型固定为`deepseek-v4-flash`
- `DS_MARSHAL`、`DS_OUTLAW`、`DS_PROSPECTOR`三个LLM玩家
- DeepSeek调用超时、重试、安全降级、用量与脱敏日志
- 面向AI座位的独立玩家视图，严禁泄露其他玩家底牌
- AI观战（第二阶段后续迭代，本轮DeepSeek接入不实现）
- 牌局分析（第二阶段后续迭代，本轮DeepSeek接入不实现）

DeepSeek具体设计与验收以[`DeepSeek AI接入设计 V1.0.md`](./DeepSeek%20AI接入设计%20V1.0.md)为准。第一阶段规则与协议验收未完成前，不得在错误引擎上直接叠加LLM调用。


---

# 18. 第三阶段

增加：

- PPO训练
- Self Play
- AI排行榜
- 大规模模拟训练


---

# 19. 后端开发原则

1. Poker Engine 必须独立。
2. AI和真人必须通过同一个 PlayerAdapter 接口接入。
3. 游戏状态必须由服务器维护。
4. 所有客户端输入必须验证。
5. 所有模块必须可在本机Python环境直接运行；Docker部署为可选能力。
6. 优先保证架构正确，再开发UI。

---

# 20. 项目最终目标

形成一个：

“支持真人、传统AI、大语言模型Agent、强化学习Agent共同竞技的实时德州扑克平台”。

技术覆盖：

- 实时通信
- 游戏服务器
- AI Agent
- 强化学习
- 大模型调用
- 数据分析
- 分布式系统
