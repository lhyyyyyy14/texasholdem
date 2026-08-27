# 给 Luna 的后端开发与DeepSeek接入指令 V3

你现在负责在本仓库中直接实现并一次性完成 AI Poker Arena 的完整后端 MVP。仓库中已有一版后端骨架，但经审查远未达到MVP要求；不要把现有测试通过当成完成依据。

不要只输出方案、伪代码、审查报告或待办清单。你必须直接修改代码、补齐测试、运行验收命令并持续修复，直到本文全部完成标准满足。允许大幅重构或替换现有后端实现；不要为了保留错误代码而打零碎补丁。

## 零、当前代码审查基线（必须全部清零）

开始工作前先复现当前测试并阅读现有代码。当前已知基线是`5 passed`，但只有3个浅层Engine测试和2个握手测试，不代表功能完成。

以下是已确认缺陷，不需要再次询问是否要做，必须在本轮全部修复：

### 0.1 游戏无法实际运行

- `RuleBot`仅被导入，没有实例化、注册或调度；轮到AI后牌局停住。
- 没有本地玩家120秒超时、AI 3秒超时、Check/Fold兜底。
- 没有`ai_min_think_ms + seat * 70ms`展示延迟。
- 没有自动下一手、暂停/恢复计时任务和过期后台任务取消。
- `deadline_at`始终为空，刷新/重连无法恢复倒计时。

### 0.2 开始条件与生命周期错误

- 当前代码把`min_players`和`can_start`按2人计算，实际1名本地玩家+1个AI就能开始；必须改为至少3人。
- `start_match`没有严格限制`SETUP + can_start`，可以重复开始。
- `sit_ai/remove_seat`没有限制SETUP，且可能移除本地玩家。
- `pause`错误地允许手牌中途调用，`next_hand`错误地允许任意时刻调用。
- `leave_match`没有完整清理牌堆、底牌、投入额、行动记录、按钮/盲注位和后台任务。
- `game_id`目前固定为`local-game`，必须在开始比赛时生成，SETUP时为`null`，退出后重新置`null`。

### 0.3 Poker Engine规则错误

- 新下注轮没有合法`bet`，却错误提供`raise`。
- `to_call == 0`时不能Fold，与规则文档不符。
- 短All-in错误关闭尚未行动玩家的加注权。
- 所有人All-in后没有自动依次发完Flop/Turn/River。
- 使用`if not acting_seat`把合法的`seat 0`误判为空，可能提前摊牌。
- 摊牌只用`max()`选一个赢家，没有平分、零头筹码和多边池独立赢家。
- 无摊牌收池后投入状态没有正确归零。
- 首手按钮不是安全随机；后续按钮游标混用数组下标和座位号，非连续座位会轮转错误。
- 发底牌顺序不是从按钮左侧开始。
- 烧牌没有写入内部`burn_cards`。
- 盲注、最小下注、初始筹码等仍有散落硬编码，没有完整使用集中配置。

### 0.4 协议没有真正实现

- 所有动画都伪造成空数据的`player_action`。
- 缺少`hand_started`、`blinds_posted`、`hole_cards_dealt`、`community_dealt`、`pot_collected`、`showdown_revealed`、`pot_awarded`和`player_eliminated`真实事件。
- 缺少完整`hand_result`和`match_over`。
- 多个错误码与协议不一致，例如错误使用`STALE_STATE`、`INVALID_ACTION`、`INVALID_AMOUNT`和`INVALID_PHASE`。
- 命令payload没有逐类型Pydantic模型；缺字段可能抛`KeyError`并断开WS，而不是返回`INVALID_MESSAGE`。
- 当前额外接受协议不存在的`start_game`，必须删除。
- `hello.resumed`被写死为`true`。

### 0.5 状态投影错误

- `hand_number`永远为0。
- `start_blocked_reason`不符合协议。
- 默认`next_hand_delay_sec`错误地为1秒，必须为3秒。
- `last_action`永远为空。
- AI显示名是内部ID，没有使用定稿角色名和同类型罗马数字后缀。
- 弃牌玩家仍可能返回`["??","??"]`，协议要求`null`。
- 无摊牌获胜时可能在SETTLED状态泄露赢家底牌。
- `self`和Raise范围字段没有覆盖所有合法行动边界。
- 配置、状态和事件中存在硬编码值与实际Settings不一致。

### 0.6 幂等、重连和并发错误

- 幂等缓存当前存在单条WS连接局部变量中，重连后失效；必须按`player_token`维护最近64条。
- 一条命令产生多帧响应时当前只缓存最后一帧；重复命令必须重放首次命令的完整确定性响应，且绝不能再次执行状态变更。
- 现有`TableService.cache`未使用。
- 所有异常被宽泛捕获并吞掉，没有稳定`INTERNAL_ERROR`和结构化日志。
- 同token新连接接管、旧连接4009、任务清理和连接注册存在竞态风险。
- 没有AI任务、玩家超时任务、自动下一手任务之间的版本/手牌/行动位并发保护。

### 0.7 AI策略没有达到最低要求

- 当前四种AI只看合法行动和单次随机数，不看自身底牌、公共牌、位置、底池赔率或有效筹码。
- `GTO`只是随机最小加注，不是文档要求的近似平衡启发式策略。
- 没有注入随机源和四种风格统计差异测试。

### 0.8 测试严重不足

- 当前只有5个测试。
- 规则文档§16的29项没有逐项覆盖。
- 协议10条命令、7类服务端事件、错误码、关闭码均无完整契约测试。
- 没有边池、平局、零头筹码、隐藏牌、连续多手、超时、重连、幂等和竞态测试。
- 没有从SETUP一直运行到`match_over`再退出回SETUP的端到端测试。

以上只是已知缺陷，不是排他的完整列表。你仍需按权威文档逐条审查，不得以“这里只列了这些”为由忽略其他要求。

### 0.9 第二次审查新增发现（当前8个测试版本）

现有代码在第一次审查后只增加到8个测试，`backend/TRACEABILITY.md`也明确承认10条命令、7类事件、29条规则和覆盖率都未验证。以下新增问题必须与§0.1–0.8一起清零：

- AI虽然开始调度，但`RuleBot`拿到的是默认`local-player`视角快照：它可能看到真人底牌，却看不到自己的真实底牌。接入DeepSeek前必须实现按AI座位投影的独立视图。
- AI请求超时抛出`TimeoutError`后当前代码直接返回，没有执行Check/Fold兜底，牌局仍会卡死。
- AI异常被宽泛吞掉，没有`AGENT_ERROR`兜底、事件或日志。
- DeepSeek网络等待必须在牌桌锁外执行，并用`game_id/hand_id/state_version/acting_seat`防止过期响应落入新状态。
- 所有人All-in仍只推进一条街，未自动跑完剩余公共牌。
- 烧牌仍只`pop()`不写入`burn_cards`；现有测试没有真正进入发公共牌场景。
- 无人下注时同时暴露`bet`和`raise`，Bet金额范围仍依赖错误的Raise字段。
- 短All-in的`raise_right_open`仍未正确记录已行动与尚未行动玩家的差异。
- 零头筹码排序可能把按钮本人排在按钮左侧玩家之前。
- 结算没有保存真实winners、refunds、net_change和eliminated；`hand_result`仍是空占位。
- 多数`event.data`仍为空；后台AI结束手牌时不会发送完整`hand_result/match_over`。
- 自动下一手未实现，`resume`也不会恢复下一手定时任务。
- `leave_match`替换全局cache后，当前WS仍持有旧OrderedDict引用，leave命令不能可靠幂等。
- `ClientMessage.payload`仍是无类型`dict`，错误payload可能以`KeyError/TypeError`断开连接。
- 宽泛异常捕获和广播中的吞异常仍隐藏真实故障。
- 三个以上同类型AI的罗马数字后缀错误，只会生成固定`II`。
- 当前规则AI仍不读取底牌、公共牌、位置、赔率和筹码，也没有风格差异统计测试。

不得用新增DeepSeek功能推迟这些基础缺陷。执行顺序必须是：先完成第一阶段规则/协议，再接DeepSeek。

## 一、开始前必须完整阅读

按以下顺序完整阅读仓库文档：

1. [`README.md`](./README.md)：范围、权威关系和已定死决策。
2. [`德州扑克完整牌局规则.md`](./德州扑克完整牌局规则.md)：牌局规则语义与规则验收清单。
3. [`前后端通信协议 V1.0.md`](./前后端通信协议%20V1.0.md)：端点、报文、字段、枚举、错误码和时序。
4. [`AI德州扑克竞技平台后端需求说明书 V1.0.md`](./AI德州扑克竞技平台后端需求说明书%20V1.0.md)：架构边界与技术选型。
5. [`前端需求.md`](./前端需求.md)：后端需要支持的交互流程与AI角色文案。
6. [`前端风格.md`](./前端风格.md)：只需了解动画事件和展示节奏，不要实现前端视觉。
7. [`DeepSeek AI接入设计 V1.0.md`](./DeepSeek%20AI接入设计%20V1.0.md)：第二阶段3个DeepSeek角色、调用边界、降级与测试。

权威顺序不是简单的“后一份覆盖前一份”，而是按领域划分：

- 规则是否合法、如何结算：以牌局规则文档为准。
- HTTP/WS字段、枚举、错误码、顺序：以通信协议为准。
- MVP范围与模块边界：以README和后端需求为准。
- AI名称及性格方向：以前端需求§8.2为准。

不要从旧示例推导新接口，也不要自行修改协议字段名、大小写或金额语义。

## 二、任务范围

只实现后端，不实现Vue、HTML、CSS或任何前端页面。后端需求MVP清单中的“简单Vue牌桌”不属于本任务。

本期必须完成：

- Python 3.12+、FastAPI、Pydantic、AsyncIO；
- 单个本地牌桌，固定`table_id = "local"`；
- 1名本地玩家，固定`player_id = "local-player"`、`seat = 0`；
- 2–7名本地规则AI，支持`TIGHT`、`MANIAC`、`FISH`、`GTO`；
- 3–8人无限注德州扑克完整引擎；
- `POST /api/session`；
- `ws://<host>/ws/table/{table_id}?token=<player_token>`；
- 协议定义的10条客户端命令与全部服务端事件；
- 连续多手、淘汰、单挑、比赛无法继续、退出重置；
- 内存状态仓储、刷新/重连恢复、幂等和并发保护；
- 本机Python直接启动；Docker为可选便利方式，不是完成门槛；
- 完整自动化测试。
- 第二阶段接入3个DeepSeek角色：`DS_MARSHAL`、`DS_OUTLAW`、`DS_PROSPECTOR`；
- DeepSeek模型固定为`deepseek-v4-flash`，不得加入Pro或旧模型名分支；
- 不配置DeepSeek Key时，规则AI和整个应用仍须正常工作。

本期禁止引入为未来功能服务的实际依赖或实现：

- 不做登录、JWT、在线真人、房间匹配、观战；
- 不做Token、排行榜、回放落库；
- 不做Redis、PostgreSQL、SQLAlchemy持久化；
- 不调用OpenAI、Claude、Qwen或Ollama；除DeepSeek Flash外不接入其他外部模型；
- 不做RL训练、真正的GTO求解器或微服务拆分；
- 不做Kubernetes。

可以定义未来接口/Protocol，但当前运行不得依赖未来服务。

## 三、不可更改的决策

1. 初始筹码10,000，小盲50，大盲100，无Ante，固定盲注。
2. 本地玩家默认行动时限120秒，配置为0表示不限时；AI超时3秒。
3. AI最小展示延迟默认`900ms + seat * 70ms`，测试可配置为0。展示延迟与AI超时必须使用不同计时器。
4. 首手按钮位从活跃参与者中使用密码学安全随机源选出；后续使用规则文档定义的简单前移按钮，不实现Dead Button。
5. 没有`FINISHED`状态。对外状态只有`SETUP`、`RUNNING`、`PAUSED`。
6. 仅剩1人或本地玩家出局时发送`match_over`并停止发牌，保持等待；只有`leave_match`真正结束比赛并回到`SETUP`。
7. `leave_match`保留座位与AI配置，重置筹码，清空当前比赛/手牌与幂等缓存，`state_version`归零。
8. 本地玩家出局后不继续AI比赛，也不进入观战。
9. `raise.amount`和`bet.amount`都表示本下注轮行动后要达到的总投入额，不是增量。
10. 短All-in不为本轮已经完成行动的玩家重新开放加注权。
11. 边池退还看“该层级投入者人数”，底池赢取资格看“未弃牌候选人”。只有一个投入者的层级才是退款。
12. 隐藏牌必须在服务端投影视图时删除；不能把真牌发给前端后要求前端隐藏。
13. 权威状态永远先于描述该结果的动画`event`发送。
14. 前端不做乐观更新，后端每次权威状态变化都发送全量`state`。

## 四、协议实现解释

通信协议§3.2是统一出站信封。除WebSocket close frame外，`hello`、`state`、`event`、`hand_result`、`match_over`、`error`、`pong`均使用该信封：

```json
{
  "type": "state",
  "table_id": "local",
  "game_id": null,
  "hand_id": null,
  "state_version": 0,
  "server_time": "2026-08-27T12:00:00.000Z",
  "in_reply_to": null,
  "payload": {}
}
```

协议§5各事件示例应视为对应的`payload`结构。对于`error`，`in_reply_to`放在信封层；`payload`包含`code`、`message`、`state_version`、`retryable`。对于`pong`，信封自带`server_time`，`payload`可再按协议保留`server_time`，以契约测试为准。

客户端命令严格使用协议§3.1的`message_id/type/payload`结构。服务端出站事件没有`message_id`，使用`in_reply_to`关联命令。

`leave_match`是协议明确规定的版本重置例外：返回的SETUP快照使用`state_version = 0`。不要为了维持全局单调而擅自继续旧版本号。

所有时间戳使用带`Z`的ISO-8601 UTC毫秒格式；内部超时判定使用单调时钟，墙上时钟只用于生成`deadline_at`和协议时间。

## 五、建议代码结构

可根据实现调整文件名，但必须保持相同边界：

```text
backend/
  pyproject.toml
  Dockerfile
  app/
    main.py
    config.py
    domain/
      cards.py
      models.py
      evaluator.py
      pots.py
      engine.py
      actions.py
    application/
      table_service.py
      session_service.py
      ai_orchestrator.py
    ports/
      player_adapter.py
      state_repository.py
      transport.py
    adapters/
      memory_repository.py
      rule_bots.py
      player_view_projector.py
    transport/
      schemas.py
      http.py
      websocket.py
  tests/
    unit/
    integration/
    contract/
docker-compose.yml
```

架构要求：

- `domain`中的Poker Engine必须是纯Python，不导入FastAPI、WebSocket、数据库或AI提供商。
- Engine负责规则状态转换、合法行动、发牌、底池、牌型、结算和筹码守恒，不负责网络、休眠或墙上时钟。
- Application层负责会话、命令串行化、计时、AI调度、下一手调度和事件发送。
- Transport层只做Pydantic校验、错误映射和协议序列化，不重写牌局规则。
- `PlayerViewProjector`是内部完整状态通往任何调用者的唯一出口。
- `GameStateRepository`使用内存实现，但接口必须允许未来替换。

## 六、Poker Engine实现要求

完整实现规则文档，不得依赖第三方在线扑克服务。可以使用经过维护的本地牌型库，但若引入，仍必须用规则文档§16的测试验证其语义；优先自行实现清晰、可测试的7选5牌型比较器。

至少提供：

- 52张牌建模、牌面编码和安全洗牌；
- 测试固定牌组/随机源注入；
- 首手与后续按钮/盲注计算，包括3人减至2人的切换；
- PRE_FLOP/FLOP/TURN/RIVER/SHOWDOWN/SETTLED推进；
- Check/Call/Bet/Raise/Fold/All-in合法行动集合；
- `to_call/call_amount/min_raise_to/max_raise_to/short_all_in_only/all_in_amount`；
- 完整加注增量与短All-in加注权；
- 主池、多个边池、退款、平分和零头筹码；
- 7张取最佳5张、中文`hand_name`、稳定`best_five`顺序；
- 所有人弃牌立即收池；
- 所有人All-in自动发完公共牌；
- 淘汰和单挑；
- 每次结算后筹码守恒断言。

非法动作返回领域错误，不得部分修改状态。建议采用“先验证、后提交”的事务式状态转换，避免异常留下半更新状态。

## 七、四种规则AI

四种AI都实现同一个异步`PlayerAdapter`，输入仅包括该AI的`player_view`、服务端提供的`legal_actions`和截止时间。不得读取完整Engine状态或其他玩家底牌。

本期是可替换的启发式规则AI，不要求真实GTO：

- `TIGHT / THE DEACON`：起手范围窄，弱牌高弃牌率，强牌价值下注，极少诈唬。
- `MANIAC / MAD DOG`：起手范围宽，高Bet/Raise频率，允许较高但受控的诈唬频率。
- `FISH / GREENHORN`：宽松跟注，低主动加注率，较差底池赔率纪律。
- `GTO / THE SURVEYOR`：使用位置、可见牌力、底池赔率和可配置混合频率做相对平衡的近似策略。

要求：

- 行动永远从`legal_actions`中选择，金额必须在服务端范围内；
- 使用注入的随机源，使测试可复现；
- 四种风格必须在统计测试中呈现明显不同的入池/加注/弃牌倾向；
- 同类型多AI的`display_name`按落座顺序生成罗马数字后缀，如`MAD DOG II`；
- AI异常、超时或返回非法动作时，能Check则Check，否则Fold，并写入协议规定的reason；
- AI展示延迟在Application层实现，不放进策略或Engine。

### 7.1 三种DeepSeek AI

完整实现[`DeepSeek AI接入设计 V1.0.md`](./DeepSeek%20AI接入设计%20V1.0.md)，不得只增加枚举或伪造响应。

- 模型只允许`deepseek-v4-flash`；删除Pro和旧模型名切换入口。
- 新增`LLMClient`端口与基于`httpx.AsyncClient`的DeepSeek适配器，复用连接池并在应用关闭时关闭。
- 新增`DS_MARSHAL`、`DS_OUTLAW`、`DS_PROSPECTOR`三个PlayerAdapter，使用设计文档规定的角色提示词、Thinking模式和温度。
- 使用Chat Completions非流式接口和JSON Output，Pydantic严格验证`action/amount`。
- 为每个AI构造其自身视角DTO，绝对禁止复用默认本地玩家快照。
- DeepSeek请求在锁外执行；返回后重新核对game/hand/version/acting seat。
- 网络超时、HTTP错误、空响应、非法JSON、非法动作和非法金额全部Check/Fold降级并记录正确reason。
- 没有`DEEPSEEK_API_KEY`时规则AI照常工作，选择DeepSeek角色返回`AI_PROVIDER_NOT_CONFIGURED`。
- 普通测试使用Fake Client，不访问外网、不消耗额度；真实Flash冒烟只能由`DEEPSEEK_LIVE_TEST=1`显式开启。
- 不保存或输出模型思维链，不记录完整提示词和底牌。

## 八、会话、WebSocket与并发

严格实现通信协议：

- `POST /api/session`首次签发不可预测的UUID令牌；有效令牌恢复同一`local-player`和牌桌状态；
- WS握手校验token和固定table；失败使用4001/4004；
- 同token最后连接获胜，新连接接管并用4009关闭旧连接；
- 连接成功立即依次发送`hello`和全量`state`；
- 每连接每秒最多10条命令；
- 每个token缓存最近64个`message_id`的首次处理结果；
- 重复命令不重复扣筹码、不重复推进版本；
- `action`校验`hand_id`和`state_version`；
- `resync`不递增版本；非法命令不递增版本；
- `ping/pong`不改变状态；
- 任何改变权威状态的命令和自动动作都生成新快照；
- 同一牌桌的状态变化必须串行化，不能因玩家命令、AI任务、超时任务和下一手任务竞态而重复行动；
- 每次行动位变化时取消旧超时任务并创建新任务；重连不重置截止时间；
- AI延迟结束后再次校验`hand_id/state_version/acting_seat`，过期任务静默退出；
- `pause/resume/next_hand/leave_match`完全遵循协议合法时机。

不要在持有会阻塞其他命令的锁时执行900ms展示休眠或AI推理。可以记录预期的手牌、版本和行动座位，锁外等待，重新加锁后验证仍然有效再提交。

## 九、状态投影与事件

实现协议§6的完整8座位快照：

- `seats`永远长度8且按0–7排序；
- 本地玩家自己的底牌可见；
- 未摊牌对手为`["??","??"]`；
- 弃牌、空座和未发牌时按协议使用`null`；
- 烧牌和牌堆不得出现在对外模型、日志或异常响应；
- `self.legal_actions`只在本地玩家行动时非空；所有金额由Engine给出；
- `can_start/start_blocked_reason`由服务端计算；
- `deadline_at`仅在有人行动时存在；
- `hand_result`准确区分pots和refunds；
- 无摊牌获胜时不得泄露赢家底牌。

每个状态变化的发送顺序：

1. 提交权威状态并递增`state_version`；
2. 发送新的全量`state`；
3. 再发送描述该结果的一个或多个`event`；
4. 手牌结算时，在SETTLED `state`之后发送`hand_result`；
5. 无法继续比赛时再发送`match_over`。

`event.seq`在整场比赛内单调递增，和`state_version`分开；测试不能依赖真实动画耗时。

## 十、测试要求

不要把测试留到最后。先完成纯Engine单元测试，再接Application和协议契约测试。

本轮不得保留`skip`、`xfail`、空断言、只验证“不抛异常”的占位测试，也不得通过放宽断言、删除失败测试或修改权威文档来制造绿色结果。

### 10.1 Engine单元测试

逐项实现并覆盖规则文档§16的全部29项验收场景。对每个下注边界同时测试合法值、差1的非法值、筹码不足和All-in边界。

牌型测试至少覆盖：

- 10种显示牌型及同级比较；
- A2345最低顺子；
- 公共牌为最佳牌的平局；
- 葫芦、两对、同花的多级踢脚比较；
- 稳定`best_five`和中文`hand_name`。

### 10.2 Application/并发测试

至少覆盖：

- AI、超时和真人命令同时到达时只执行一个合法行动；
- 旧AI任务/旧超时任务不会作用到新版本或下一手；
- AI展示延迟设为0时测试快速且结果一致；
- pause/resume/next_hand/自动下一手任务正确取消和恢复；
- 本地玩家出局及仅剩一人后不再自动发牌；
- leave_match中途退出和结算期退出均正确清理任务并重置。

### 10.3 HTTP/WS契约测试

使用FastAPI TestClient或等价异步客户端验证：

- session首次创建、有效令牌恢复、无效令牌换新；
- WS 4001/4004/4009；
- 首帧严格为hello，第二帧严格为state；
- 全部10种命令的成功和失败路径；
- 出站信封、字段类型、枚举大小写和错误码与协议一致；
- state先于对应event；
- state_version递增、拒绝不递增、resync不递增、leave后归零；
- stale version、hand mismatch、重复message_id；
- 64条幂等缓存边界和每秒10条限流；
- 刷新/重连恢复相同视图且deadline不重置；
- 对手底牌、弃牌底牌、牌堆和烧牌从不泄露；
- SETTLED state → hand_result → 可选match_over的顺序；
- 协议§11最小联调序列完整跑通。

测试必须使用短配置和注入时钟/随机源，禁止真实等待120秒或900ms。

### 10.4 可追溯验收矩阵

新增`backend/TRACEABILITY.md`，使用表格逐项列出：

- 规则文档§16的29个编号；
- 协议10条客户端命令；
- 7类服务端事件及`event.kind`全部枚举；
- 协议错误码和4001/4004/4009关闭码；
- 本文§0列出的每组已知缺陷。

每一行必须写明：实现位置、测试文件、测试函数名、验证结果。没有对应自动化测试的项目不得标记完成。

### 10.5 覆盖率与质量门槛

- 把`pytest`、`pytest-asyncio`、`pytest-cov`和实际使用的测试客户端加入开发依赖。
- `app.domain`与`app.application`的关键分支必须被测试覆盖。
- 运行`python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=90`并达到至少90%总覆盖率。
- 覆盖率只是附加门槛，不能代替§10.4的语义验收矩阵。
- 测试必须可重复运行，不得依赖执行顺序、真实等待或前一次测试遗留的全局`service`状态。

## 十一、工程与交付要求

- 使用类型标注；领域核心避免`dict[str, Any]`四处传播，使用明确模型。
- Pydantic只负责边界模型；不要让领域模型依赖Pydantic。
- 不记录完整令牌、底牌、牌堆或烧牌到普通日志。
- 所有异常转换成稳定错误，WS处理循环不能因单条坏消息崩溃。
- 提供结构化日志，至少包含table/game/hand/version/message关联信息。
- 配置通过环境变量覆盖，提供安全默认值和测试配置。
- 提供`backend/README.md`，写明环境要求、本机安装、启动、测试、DeepSeek可选配置及当前限制。Docker说明可以保留为可选内容。
- Dockerfile和`docker-compose.yml`可以维护，但本轮不要求Docker构建或容器冒烟通过。
- 不要提交缓存、虚拟环境、测试产物或秘密文件。
- 如果仓库不是Git工作区，不要把“无法git diff”当作阻塞，继续实现并通过文件与测试检查交付。
- 不得修改六份权威需求文档来迁就实现；如果确有冲突，只能在交付说明中记录并按本文定义的权威关系处理。
- 不要修改`frontend/`中的实现；可以读取它验证协议兼容性，但本任务交付只包含后端。
- 清理已经提交到源码目录的`__pycache__`、`.pyc`、`*.egg-info`等生成产物，并补充适当`.gitignore`。

## 十二、强制执行顺序

按以下顺序连续完成，不要在某一阶段只汇报进度后停止：

1. 建立可注入配置、时钟、随机源和固定牌组的测试基础设施。
2. 重写或修复纯Poker Engine，跑通规则§16全部29项。
3. 实现正确的状态投影、牌局结果和事件领域模型，完成隐藏信息测试。
4. 实现AI策略与统计差异测试。
5. 实现TableService任务调度、超时、AI节奏、自动下一手、暂停恢复和退出清理。
6. 实现严格Pydantic命令模型、统一出站信封、错误映射、幂等、限流和连接接管。
7. 完成HTTP/WS契约与端到端测试。
8. 运行覆盖率、编译和本机实际服务冒烟测试；DeepSeek使用Fake Client，真实API冒烟为显式可选。
9. 完成`backend/README.md`、`backend/TRACEABILITY.md`和最终交付说明。

如果某阶段暴露前一阶段缺陷，立即回修并重新运行全部测试，不得把问题留给下一轮。

## 十三、完成标准

只有同时满足以下条件才算完成：

1. 后端可按README命令在本机启动；
2. `POST /api/session`和WebSocket最小联调序列可运行；
3. 全部自动化测试通过；
4. 规则文档§16全部29项有对应测试；
5. 协议的10条命令、7类事件、错误码和连接关闭码有契约测试；
6. 固定牌组可以复现完整一手含边池的结算；
7. 没有隐藏牌泄露、筹码不守恒、重复行动或后台任务越界作用问题；
8. 默认配置下可以从SETUP开始，添加2个AI，手动开始，连续打牌，结算，进入下一手，直到`match_over`，再`leave_match`回到SETUP；
9. 交付说明列出实际运行过的命令和结果，不得声称未执行的测试已通过。
10. `backend/TRACEABILITY.md`每项都有实现和自动化测试对应关系，没有“待做”“部分完成”或空白项；
11. 测试套件没有skip/xfail，覆盖率命令达到90%，并且连续运行两次结果一致；
12. `python -m compileall app`通过；
13. 本机启动服务后实际完成一次session + WS hello/state冒烟测试；Docker结果作为可选信息，不影响完成判定；
14. 清理测试生成物后重新运行完整测试仍通过；
15. 最终答复必须明确列出修改文件、测试数量、覆盖率、本机冒烟结果、DeepSeek Fake测试结果、可选真实API测试结果和仍存在的限制。如果本阶段范围内仍有未完成项，不得使用“已完成”表述。
16. DeepSeek接入设计§10的12项自动化测试全部通过；普通测试不访问外网、不消耗API额度；
17. 3个DeepSeek角色可以与规则AI混合入座，任何API错误或超时都安全降级且牌局继续；
18. 自动化测试证明每个DeepSeek AI只能看到自己的底牌，不能看到真人或其他AI底牌；
19. 源码、配置和测试中的模型名固定为`deepseek-v4-flash`，不得出现Pro或旧模型名运行分支。

实现中如果发现文档确实无法同时满足，先以本指令开头的权威关系判断；仍无法判断时，把冲突和建议记录在交付说明中，但不要用不影响核心实现的小歧义作为停止开发的理由。
