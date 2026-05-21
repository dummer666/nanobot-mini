# nanobot-mini v1.0

这是一个为了“复现 nanobot 核心主链”而写的最小版本 Agent。它不是完整框架，也不是产品化实现，而是一个刻意压缩后的教学版本。

这个版本的目标很明确：

1. 保留一个 Agent 从接收输入到调用模型、执行工具、返回结果的最小闭环
2. 把主要实现控制在少量 Python 文件中，便于逐行阅读
3. 用最少的抽象还原 nanobot 的几个关键概念：CLI、Provider、Tool Registry、Agent Loop、Session Persistence、Workspace Guard

如果你后面要继续做 1.1、1.2、2.0，这个版本就是基线。

## 当前版本定位

当前版本是一个单机、本地、单会话、命令行驱动的 Agent。

它能完成的事情是：

1. 从命令行接收用户 prompt
2. 把消息历史发送给 OpenAI-compatible 模型接口
3. 允许模型决定是否调用工具
4. 执行本地文件系统工具
5. 把工具结果回填给模型继续推理
6. 在模型给出最终自然语言回复后结束本轮
7. 把对话历史保存到单个 session 文件中
8. 把每次运行的完整交互轨迹保存到 JSON 文件中

它不能完成的事情是：

1. 没有 WebUI
2. 没有飞书、Telegram、Discord 等聊天渠道
3. 没有多用户、多 session 路由
4. 没有 MCP
5. 没有子代理
6. 没有长期任务和 Goal State
7. 没有 Dream memory 或记忆压缩
8. 没有插件式自动工具发现
9. 没有权限分级、审批流、沙箱执行器
10. 没有复杂并发和异步消息总线

换句话说，这个版本只保留了“Agent 最小主链”，其余能力都被故意拿掉了。

## 当前版本已经实现的功能

### 1. CLI 入口

当前版本只有一个命令行入口 [main.py](main.py)。

支持两个子命令：

1. `run "prompt"`
  作用：一次性执行一个 prompt，输出结果后退出。
2. `chat`
  作用：启动一个交互式循环，持续读取输入并输出回复，直到输入 `exit` 或 `quit`。
3. `reset-context`
  作用：清空 `session.json` 和 `trace.json`，重新开始对话上下文；执行前会要求输入确认文本。

此外支持：

1. `--config`
  作用：指定配置文件路径，默认是当前目录下的 `config.json`。

### 2. OpenAI-compatible Provider

当前版本通过 [provider.py](provider.py) 封装模型调用。

实现特点：

1. 使用 `openai` Python SDK
2. 通过 `base_url` 兼容 DeepSeek、OpenRouter、LM Studio、vLLM、OpenAI-compatible 网关等接口
3. 使用 `chat.completions.create(...)` 发起请求
4. 支持读取模型返回的 `tool_calls`
5. 把模型的工具调用转换为本地可执行的 `ToolCallRequest`

这意味着当前版本并没有抽象出多 provider 工厂，也没有 provider registry，而是固定为一个“OpenAI-compatible”的最小实现。

### 3. Agent Loop

当前版本真正的核心在 [agent.py](agent.py)。

`MiniAgent.run_once()` 的执行路径是：

1. 读取历史消息
2. 追加本轮用户消息
3. 进入 `_run_loop()`
4. 调用 provider 请求模型
5. 若模型没有工具调用，直接返回最终文本
6. 若模型产生工具调用，则执行工具
7. 把工具结果以 `role=tool` 的消息回写到消息列表
8. 继续下一轮模型调用
9. 达到 `max_iterations` 时终止，返回错误提示
10. 如果启用持久化，则把消息历史写回 `session.json`

这个流程对应的是一个最小版的“模型 -> 工具 -> 模型”的循环，也就是 nanobot 中最值得先复现的那一段。

### 4. 工具系统

当前版本有一个极简 Tool Registry，定义在 [tools/__init__.py](tools/__init__.py)。

它做三件事：

1. 注册工具名和对应函数
2. 注册每个工具的 schema，供模型进行函数调用
3. 根据模型返回的工具名与参数执行工具

当前版本内置了三个工具，全部定义在 [tools/filesystem.py](tools/filesystem.py)：

1. `list_dir`
  作用：列出目录下的文件和文件夹
2. `read_file`
  作用：读取工作区中的文本文件
3. `write_file`
  作用：把完整文本写入工作区文件

这些工具都返回字符串，这样主循环可以直接把结果塞回模型，不再引入复杂的结果对象。

### 5. Workspace Guard

当前版本的一个重要约束是：工具不能访问工作区之外的路径。

这个约束通过 [tools/filesystem.py](tools/filesystem.py) 里的 `WorkspaceGuard` 实现。

核心逻辑：

1. 所有工具路径都基于 `workspace` 根目录解析
2. 调用 `Path.resolve()` 得到绝对路径
3. 使用 `relative_to(self.workspace)` 检查目标是否仍然位于工作区内
4. 一旦越界，抛出错误

这意味着模型即使尝试访问 `../` 上级目录，也会被拦住。

### 6. Session Persistence

当前版本的最小会话持久化定义在 [memory.py](memory.py)。

实现方式很简单：

1. 所有消息保存在单个 JSON 文件中
2. 每次启动时读取这个 JSON 列表
3. 每次请求完成后把最新消息列表写回
4. 默认仅保留最后 30 条消息
5. 如果 JSON 损坏，直接回退为空历史

这是最简版的“上下文连续性”实现。它没有 session manager，也没有会话索引，没有压缩策略，没有摘要，只是一个稳定可读的 JSON 文件。

### 7. Trace Logging

当前版本支持把每次运行的完整交互轨迹写入 JSON 文件，默认路径可以通过 `trace_file` 配置。

每一条 trace 会记录：

1. 本次运行的 `run_id` 和开始时间
2. 用户输入
3. 每一轮发给模型的 `messages` 和 `tools`
4. 模型返回的原始 assistant message 和 tool_calls
5. 每次工具调用的名称、参数和结果
6. 最终返回文本、结束时间，以及本轮结束后的完整消息列表

这份文件适合直接打开查看，理解“模型看到了什么、决定调用什么工具、工具返回了什么、最后如何形成自然语言回复”。

配置示例：

```json
{
  "provider": "openai-compatible",
  "api_key": "your-api-key",
  "base_url": "https://api.deepseek.com",
  "model": "deepseek-chat",
  "workspace": "./workspace",
  "session_file": "./session.json",
  "trace_file": "./trace.json",
  "max_iterations": 6
}
```

运行一次后，可以直接打开 `trace.json` 查看本次与模型的完整交互轨迹。

如果你想把历史上下文清空，再做一轮新的对比测试，可以运行：

```bash
python main.py reset-context
```

这个命令只会删除 `session_file` 和 `trace_file` 指向的文件，不会删除 `workspace` 中的业务文件。执行前需要手动输入 `RESET` 作为二次确认。

## 代码结构与职责

当前目录结构如下：

```text
v1.0/
├── main.py
├── agent.py
├── provider.py
├── memory.py
├── config.json
├── config.example.json
├── requirements.txt
├── workspace/
│   └── README.md
└── tools/
   ├── __init__.py
   └── filesystem.py
```

各文件职责如下。

### [main.py](main.py)

负责 CLI 层。

主要内容：

1. 用 `argparse` 解析参数
2. 解析 `run` / `chat` 子命令
3. 加载配置
4. 创建 `MiniAgent`
5. 执行单次调用或交互循环

它不负责模型调用、工具执行和会话存储，只负责进程入口与用户交互。

### [agent.py](agent.py)

负责 Agent 主链。

主要内容：

1. `AgentConfig`：承载配置值
2. `load_config()`：从 JSON 文件读取运行参数
3. `MiniAgent.__init__()`：组装 provider、session store、tool registry、workspace guard
4. `MiniAgent.run_once()`：完成单轮请求的入口
5. `MiniAgent._run_loop()`：执行模型与工具之间的循环

这是整个 1.0 的控制中心。

### [provider.py](provider.py)

负责模型接口适配。

主要内容：

1. `ToolCallRequest`：模型工具调用的本地表示
2. `LLMResponse`：一次模型调用返回的标准化结果
3. `OpenAICompatProvider`：封装 OpenAI-compatible 请求
4. `_safe_load_json()`：把模型返回的工具参数字符串安全解析成字典

这一层把“远端模型响应”转换成“本地 Agent 可理解的数据结构”。

### [memory.py](memory.py)

负责单文件会话存储。

主要内容：

1. `load_messages()`：读取历史消息
2. `save_messages()`：写回消息并裁剪长度

它不做任何总结、记忆合并或向量化，只做最基本的持久化。

### [tools/__init__.py](tools/__init__.py)

负责工具注册中心。

主要内容：

1. `ToolRegistry.register()`：注册工具和 schema
2. `tool_schemas`：生成给模型使用的函数描述数组
3. `execute()`：按照模型提供的 name + arguments 执行工具
4. `register_default_tools()`：注册当前版本的三个默认工具

它是“模型工具调用协议”和“本地 Python 函数”之间的桥。

### [tools/filesystem.py](tools/filesystem.py)

负责当前版本的文件系统工具实现。

主要内容：

1. `WorkspaceGuard`：路径约束
2. `list_dir()`：列目录
3. `read_file()`：读文件
4. `write_file()`：写文件
5. `build_filesystem_tools()`：把这些函数封装成可注册对象

### [config.json](config.json)

这是当前版本默认的运行配置。

当前字段意义：

1. `provider`
  当前版本只是占位字段，程序并不会根据它切换 provider。
2. `api_key`
  模型接口鉴权凭据。
3. `base_url`
  OpenAI-compatible 接口地址。
4. `model`
  实际调用的模型名。
5. `workspace`
  工具允许访问的工作区根目录。
6. `session_file`
  用于保存对话历史的 JSON 文件路径。
7. `max_iterations`
  模型和工具循环的最大迭代次数，用来避免死循环。

## 一次请求的完整执行流程

如果你执行下面的命令：

```bash
python main.py run "请列出当前工作区文件"
```

实际内部流程如下：

1. `main.py` 解析命令行参数
2. `load_config()` 读取 `config.json`
3. 构造 `MiniAgent`
4. `MiniAgent` 初始化 provider、session store、tool registry、workspace guard
5. 读取已有 `session.json`
6. 追加本轮用户消息
7. 把消息历史和工具 schema 发给模型
8. 如果模型直接回答，则输出答案
9. 如果模型请求 `list_dir`，则本地执行 `list_dir`
10. 把工具返回内容追加为 `tool` 消息
11. 再次请求模型，让它基于工具结果生成最终回答
12. 保存更新后的消息历史
13. 把最终文本打印到终端

这就是当前版本最核心的控制链条。

## 当前支持的配置

建议你把 [config.example.json](config.example.json) 复制为 `config.json` 后再修改。

一个适配 DeepSeek 的示例如下：

```json
{
  "provider": "openai-compatible",
  "api_key": "your-api-key",
  "base_url": "https://api.deepseek.com",
  "model": "deepseek-chat",
  "workspace": "./workspace",
  "session_file": "./session.json",
  "max_iterations": 6
}
```

一个适配官方 OpenAI 接口的示例如下：

```json
{
  "provider": "openai-compatible",
  "api_key": "your-api-key",
  "base_url": "https://api.openai.com/v1",
  "model": "gpt-4.1-mini",
  "workspace": "./workspace",
  "session_file": "./session.json",
  "max_iterations": 6
}
```

## 如何运行当前版本

建议在你已有的 `nanobot_env` 环境里运行。

安装依赖：

```bash
pip install -r requirements.txt
```

查看帮助：

```bash
python main.py --help
```

单次运行：

```bash
python main.py run "请列出当前工作区文件"
```

进入交互模式：

```bash
python main.py chat
```

## 适合做什么验证

当前版本最适合做以下几类验证：

1. 验证模型是否能正确发起工具调用
2. 验证 `workspace` 限制是否生效
3. 验证 session 历史是否能跨运行保留
4. 验证 `max_iterations` 是否能阻止失控循环
5. 验证不同 `base_url` 下的 OpenAI-compatible 兼容性

建议你先做这几个实验：

1. 让模型列出 `workspace` 文件
2. 让模型创建一个新文件
3. 让模型读取刚创建的文件
4. 故意要求访问工作区外路径，确认会被拒绝
5. 连续运行两次，观察 `session.json` 是否积累历史

## 当前版本的已知限制

这部分很重要，因为 1.0 不是“功能没写完”，而是“故意只做到这里”。

### 1. `provider` 字段目前不参与分发

虽然配置里有 `provider`，但当前代码没有 provider factory，也没有根据该字段切换实现。

### 2. 只有单会话

当前所有历史都写到一个 `session.json` 文件，没有 session id，没有会话隔离。

### 3. 工具返回值全部是字符串

这样实现最简单，但也意味着后续如果要做结构化结果、附件、图片或 richer event，就必须升级协议。

### 4. 只支持文本文件

`read_file` 和 `write_file` 都按 UTF-8 文本处理，不支持二进制。

### 5. 没有流式输出

当前版本只在模型完整返回后一次性输出结果，没有 token streaming。

### 6. 没有系统提示词治理

当前没有单独的 system prompt 组装层，也没有 skills 注入、策略注入和安全提示注入。

### 7. 错误处理仍然偏简单

工具执行错误会被转成字符串回给模型；配置错误会直接抛异常；还没有更完整的异常分层。

### 8. 没有测试

目前这个版本还没有配套单元测试和回归测试。

## 当前版本与原始 nanobot 的对应关系

你可以把这个版本理解成对 nanobot 若干核心模块的压缩映射：

1. `main.py`
  对应 nanobot 的 CLI 入口层
2. `agent.py`
  对应 nanobot 的 AgentLoop / AgentRunner 主干
3. `provider.py`
  对应 nanobot 的 provider 抽象层
4. `tools/__init__.py` + `tools/filesystem.py`
  对应 nanobot 的 Tool Registry 和内置工具
5. `memory.py`
  对应 nanobot 的最小会话历史存储能力

但这个版本没有还原以下关键子系统：

1. MessageBus
2. ChannelManager
3. WebUI / Gateway
4. SessionManager
5. Hook 体系
6. Skill 注入
7. 长期任务与调度
8. Dream memory
9. 插件式工具和渠道自动发现

## 为什么 README 要写这么细

因为这个项目不是给“直接使用者”准备的，而是给“正在复现 nanobot 的学习者”准备的。README 的职责不是营销，而是把当前版本的真实边界、真实实现和真实欠缺说清楚。

你后面每升一个版本，都应该继续沿用这种写法：

1. 这一版实现了什么
2. 这一版刻意没实现什么
3. 这一版的控制流是什么
4. 这一版每个文件负责什么
5. 这一版和原始 nanobot 的映射关系是什么

## 后续演进方向

建议后续版本按下面顺序演进：

1. v1.1：把单会话升级为多会话
2. v1.2：增加 `exec` 工具
3. v1.3：加入 system prompt 和更清晰的消息构造层
4. v1.4：加入测试
5. v2.0：引入 channel 抽象和异步消息流
6. v2.1：加入 WebSocket / WebUI
7. v2.2：加入长期任务、记忆和更完整的 runtime 能力
