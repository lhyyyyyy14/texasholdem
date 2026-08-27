# DeepSeek AI接入设计 V1.0

## 1. 文档定位

本文档定义第二阶段DeepSeek LLM玩家的角色、服务端接口、安全边界、调用策略和验收要求。

- 牌局合法性仍以[`德州扑克完整牌局规则.md`](./德州扑克完整牌局规则.md)为准。
- 前后端字段仍以[`前后端通信协议 V1.0.md`](./前后端通信协议%20V1.0.md)为准。
- DeepSeek只能从服务端提供的合法行动中选择，不能改变Poker Engine规则。
- DeepSeek不可用时必须安全降级，不能阻塞牌局。

官方资料（2026-08-27核对）：

- [DeepSeek API快速开始](https://api-docs.deepseek.com/)
- [Chat Completions API](https://api-docs.deepseek.com/api/create-chat-completion/)
- [JSON Output](https://api-docs.deepseek.com/guides/json_mode/)
- [Thinking Mode](https://api-docs.deepseek.com/guides/thinking_mode/)
- [错误码](https://api-docs.deepseek.com/quick_start/error_codes/)
- [限速与隔离](https://api-docs.deepseek.com/quick_start/rate_limit/)

---

## 2. 模型与接口决策

### 2.1 当前模型

唯一模型：`deepseek-v4-flash`。本阶段不支持也不预留`deepseek-v4-pro`切换入口。

旧模型名`deepseek-chat`和`deepseek-reasoner`已于2026-07-24退役，本项目禁止使用。

### 2.2 接口

使用OpenAI兼容的Chat Completions接口：

```text
POST https://api.deepseek.com/chat/completions
Authorization: Bearer ${DEEPSEEK_API_KEY}
```

MVP使用非流式请求。响应必须使用JSON Output：

```json
{
  "response_format": {"type": "json_object"},
  "stream": false
}
```

系统提示词必须明确包含“json”和输出示例，因为官方文档要求JSON Output同时在提示词中说明JSON格式。即使开启JSON Output，服务端仍必须处理空内容、截断和字段非法情况。

### 2.3 为什么默认Flash

扑克决策请求频繁且输出极短，首要目标是延迟、成本和稳定性，而非长篇生成，因此本阶段固定使用`deepseek-v4-flash`。

---

## 3. 三个DeepSeek角色

三个角色共享同一模型接入层，但使用不同的系统提示词、思考模式、温度和策略约束。

| `ai_type` | 英文代号 | 徽记 | 中文名 | 风格 | Thinking | Temperature |
|---|---|:--:|---|---|---|---:|
| `DS_MARSHAL` | `THE MARSHAL` | ★ | 警长 | 紧凶、纪律、控制波动 | enabled / low | 0.2 |
| `DS_OUTLAW` | `THE OUTLAW` | ✦ | 亡命客 | 松凶、施压、受控诈唬 | disabled | 0.8 |
| `DS_PROSPECTOR` | `THE PROSPECTOR` | ◆ | 淘金客 | 适应型、赔率、捕捉漏洞 | enabled / high | 0.3 |

### 3.1 DS_MARSHAL / THE MARSHAL / 警长

一行描述：`纪律严明，稳中施压`。

策略要求：

- Pre-Flop范围偏窄，位置越靠后才逐渐放宽；
- 中弱牌面对大额下注优先控池或弃牌；
- 强牌主动价值下注，不无意义慢打；
- 极少纯诈唬，但允许有阻断牌时半诈唬；
- 避免用边缘牌打超大底池。

### 3.2 DS_OUTLAW / THE OUTLAW / 亡命客

一行描述：`牌路宽野，敢压敢诈`。

策略要求：

- Pre-Flop范围宽，后位主动偷盲；
- 高频使用Bet和Raise施压；
- 可以按受控频率诈唬，但不能忽视合法行动、筹码和最小加注；
- 面对明显强烈抵抗时仍需保留弃牌能力；
- 不允许通过非法超额下注模拟“疯狂”。

### 3.3 DS_PROSPECTOR / THE PROSPECTOR / 淘金客

一行描述：`读势淘金，伺机重注`。

策略要求：

- 根据位置、底池赔率、有效筹码和本手公开行动历史适应对手；
- 对经常弃牌的对手增加偷池，对跟注站减少诈唬、增加价值下注；
- 听牌时比较跟注成本与潜在收益；
- 牌力和赔率优势明确时才扩大底池；
- 不宣称真正GTO，只做基于公开信息的适应型策略。

三个角色只影响策略偏好，不能影响规则合法性和服务端验证。

---

## 4. 配置

环境变量：

| 变量 | 默认值 | 说明 |
|---|---|---|
| `DEEPSEEK_API_KEY` | 无 | 只从环境读取，禁止提交到仓库 |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | 测试可指向Fake Server |
| `DEEPSEEK_TIMEOUT_SEC` | `15` | 单次行动总超时 |
| `DEEPSEEK_MAX_TOKENS` | `128` | JSON决定输出上限 |
| `DEEPSEEK_MAX_RETRIES` | `1` | 仅在总截止时间内重试 |
| `DEEPSEEK_ENABLED` | 根据Key自动判断 | 可显式设为false关闭 |

不得把API Key放进前端、状态快照、日志、异常文本、测试fixture或Docker镜像。

没有Key时规则AI必须继续正常工作；选择DeepSeek角色时返回`AI_PROVIDER_NOT_CONFIGURED`。

---

## 5. 玩家视图与隐私

### 5.1 独立AI视图

必须新增面向任意座位的`PlayerViewProjector.project_for(player_id/seat)`。不能把面向本地玩家的前端快照传给DeepSeek。

DeepSeek请求可以包含：

- 该AI自己的2张底牌；
- 公共牌、当前街道、按钮/盲注/行动位置；
- 该AI的筹码、投入额、`to_call`、底池和有效筹码；
- 服务端计算好的合法行动与金额上下限；
- 每个对手的公开筹码、状态和公开行动历史；
- 当前手牌内最近最多30条公开行动。

严禁包含：

- 本地玩家或其他AI的未公开底牌；
- 牌堆、烧牌、固定随机种子；
- `player_token`、API Key、内部异常和其他会话数据；
- 其他AI的私有模型输出或隐藏推理。

发送前必须有自动化隐私断言，确保序列化文本中不含其他玩家真牌。

### 5.2 user_id

按官方接口传递不含隐私信息的`user_id`，格式建议：

```text
poker-local-seat-{seat}
```

不得使用token、用户名或API Key作为`user_id`。

---

## 6. 决策输入与输出

### 6.1 输入结构

先构造明确的领域DTO，再序列化到提示词，不允许把整个GameState直接`json.dumps`：

```json
{
  "role": "DS_MARSHAL",
  "stage": "TURN",
  "hole_cards": ["As", "Kd"],
  "community_cards": ["Th", "9c", "2s", "Jd"],
  "position": {"seat": 3, "button_seat": 5, "is_small_blind": false, "is_big_blind": false},
  "stack": 4200,
  "street_committed": 200,
  "hand_committed": 500,
  "total_pot": 1500,
  "to_call": 300,
  "effective_stack": 3900,
  "legal_actions": ["fold", "call", "raise", "all_in"],
  "call_amount": 300,
  "min_raise_to": 800,
  "max_raise_to": 4200,
  "public_history": []
}
```

### 6.2 输出结构

模型只能输出以下JSON：

```json
{"action":"raise","amount":800}
```

Pydantic决策模型：

- `action`必填，只能为当前`legal_actions`成员；
- `amount`只在`bet/raise`时允许且必填；
- `amount`必须为整数且落在服务端范围；
- 其他行动的`amount`必须为空或省略；
- 禁止附带表聊、解释、Markdown和额外控制字段。

服务端必须再次通过Poker Engine验证，不能信任LLM输出。

---

## 7. 调用时序与降级

### 7.1 时序

规则AI和LLM AI使用不同执行方式：

- 规则AI：本地计算后补足`ai_min_think_ms + seat * 70ms`展示时间。
- DeepSeek AI：立即发起API请求；若响应快于最小展示时间，再补足剩余时间。
- DeepSeek总行动截止时间为`DEEPSEEK_TIMEOUT_SEC`，不是900ms展示时间。
- 网络调用、展示等待、Engine提交必须分层，不能持有牌桌状态锁等待网络。
- 请求返回后重新校验`game_id/hand_id/state_version/acting_seat`；过期响应直接丢弃。

### 7.2 失败分类

| 情况 | 行为 | `last_action.reason` |
|---|---|---|
| 总超时 | Check，否则Fold | `TIMEOUT` |
| 401/402/配置缺失 | Check，否则Fold；记录脱敏错误 | `AGENT_ERROR` |
| 400/422 | 不重试，Check/Fold | `AGENT_ERROR` |
| 429/500/503 | 总截止时间允许时最多重试1次 | 最终失败为`AGENT_ERROR` |
| 空内容、JSON错误、字段错误 | Check/Fold | `INVALID_AGENT_ACTION` |
| 合法JSON但行动/金额非法 | Check/Fold | `INVALID_AGENT_ACTION` |

任何失败都不能让牌局停住。重试、退避和最小展示时间的总和不得突破总行动截止时间。

### 7.3 日志与用量

允许记录：模型名、角色、座位、耗时、HTTP状态、prompt/completion token数、是否缓存命中、最终结果类别。

禁止记录：API Key、完整提示词、底牌、牌堆、烧牌、完整模型推理内容。

---

## 8. 前后端协议扩展

`sit_ai.ai_type`增加：

```text
DS_MARSHAL
DS_OUTLAW
DS_PROSPECTOR
```

`table.config`允许新增：

```json
{
  "llm_action_timeout_sec": 15,
  "ai_capabilities": {
    "rule": ["TIGHT", "MANIAC", "FISH", "GTO"],
    "deepseek": {
      "configured": true,
      "model": "deepseek-v4-flash",
      "available_types": ["DS_MARSHAL", "DS_OUTLAW", "DS_PROSPECTOR"]
    }
  }
}
```

新错误码：

| 错误码 | 含义 | retryable |
|---|---|:--:|
| `AI_PROVIDER_NOT_CONFIGURED` | DeepSeek未配置或被关闭 | 否 |
| `AI_PROVIDER_UNAVAILABLE` | DeepSeek当前不可用；主要用于显式探测接口 | 是 |

游戏中的单次DeepSeek失败不向客户端抛命令错误，必须走Check/Fold并通过`last_action.reason`表达，否则会卡住自动牌局。

---

## 9. 代码边界

新增或等价实现：

```text
ports/llm_client.py             DeepSeek调用抽象
adapters/deepseek_client.py     HTTP实现
adapters/deepseek_players.py    三角色PlayerAdapter
application/ai_orchestrator.py  规则AI/LLM统一调度、超时与过期响应保护
domain/ai_context.py            不含隐藏信息的决策DTO
```

DeepSeek SDK/HTTP模型不得进入`domain`。Poker Engine不得知道DeepSeek存在。

建议复用当前`httpx`，使用单例`httpx.AsyncClient`连接池，并在应用关闭时关闭；不要每次行动新建客户端。

---

## 10. 测试与验收

普通自动化测试绝不能调用真实DeepSeek或产生费用。使用实现`LLMClient`端口的Fake/Stub覆盖：

1. 三个角色生成不同请求配置和不同系统提示词。
2. 只发送当前AI自己的底牌，不泄露其他底牌、牌堆和烧牌。
3. JSON正确时提交合法动作。
4. 空内容、截断、非法JSON、额外字段、非法行动和非法金额安全降级。
5. 400/401/402/422不错误重试。
6. 429/500/503在总截止时间内最多重试1次。
7. 超时使用`TIMEOUT`，其他调用失败使用`AGENT_ERROR`。
8. API返回期间牌局已推进时，旧结果不得落入新状态。
9. 网络等待期间不持有牌桌锁，本地命令仍可处理。
10. 没有Key时规则AI仍可使用，DeepSeek角色返回`AI_PROVIDER_NOT_CONFIGURED`。
11. 多个DeepSeek AI并存时，每个只获得自己的视角。
12. 用量日志脱敏，不含Key、提示词和底牌。

提供单独的可选真实冒烟命令，仅在显式设置以下变量时执行：

```text
DEEPSEEK_API_KEY=...
DEEPSEEK_LIVE_TEST=1
```

真实冒烟只调用一次、输出脱敏结果，默认`pytest`必须跳过它且不要求开发环境拥有Key。这里允许且只允许这个付费外部测试被条件跳过。

---

## 11. 本阶段完成标准

1. 第一阶段规则与协议缺陷必须先全部修复，不能在坏引擎上叠加DeepSeek。
2. 规则AI和3个DeepSeek角色可在同一桌混合。
3. DeepSeek响应、失败或超时都不会卡住牌局。
4. DeepSeek永远看不到其他玩家隐藏牌。
5. 不配置Key时应用仍能启动、测试和使用规则AI。
6. 模型固定使用当前官方名称`deepseek-v4-flash`，代码、配置和角色中不得出现Pro切换分支。
7. 普通测试不访问外网、不消费API额度。
8. Docker仅为可选启动方式，不作为本阶段完成门槛；本机安装、测试、启动和WS联调必须通过。
