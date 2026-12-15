# Interview Memory Agent

![Status](https://img.shields.io/badge/status-v0.1%20MVP-1F4E79?style=flat-square)
![Privacy](https://img.shields.io/badge/privacy-local--first-0F766E?style=flat-square)
![Framework](https://img.shields.io/badge/framework-LazyLLM%20adapter-4F46E5?style=flat-square)
![Tests](https://img.shields.io/badge/tests-19%20passed-15803D?style=flat-square)

> 隐私优先的个人面试记忆与 Agent 系统，基于 LazyLLM 构建。
>
> A privacy-first personal interview memory and agent system built with LazyLLM.

## 项目简介

面试准备最缺的不是题库，而是**属于你自己的上下文**：你做过什么项目、被问过什么问题、哪一类追问总是答不好、哪些知识点反复遗忘。

Interview Memory Agent 把每一次面试、复盘和练习沉淀为结构化、可检索、可复用的个人记忆，再基于这些记忆生成模拟面试题、复盘建议和复习计划。所有数据默认保存在本地 SQLite 中；只有用户显式同意后，才会调用 LazyLLM 接入的外部模型。

当前版本是 **v0.1 MVP**：已经包含本地 CLI、SQLite 存储、混合检索、离线 Agent 工作流、隐私脱敏与审计日志，以及可选的 LazyLLM 外部模型适配。

## 为什么需要它

- **信息碎片化**：面经、复盘、题目和心得散落在备忘录、聊天记录和文档里，下次面试前很难快速找到。
- **通用模型没有个人上下文**：通用大模型能讲八股文，但不知道你的项目细节、历史回答和薄弱环节。
- **隐私顾虑**：面试记录往往包含公司名、岗位、薪资、项目细节甚至个人信息，不适合默认上传云端。
- **准备是长期过程**：同一个知识点可能在多轮面试中反复出现，需要持续记录、检索和间隔复习。

## 设计原则

1. **Privacy-first**：默认本地存储、默认不联网；任何云端模型调用、导出或同步都需要用户确认。
2. **Memory as structured asset**：记忆不是原始聊天记录，而是带 schema 的 Memory Card，便于检索、统计和更新。
3. **Retrieval before generation**：Agent 回答前先检索个人记忆，避免凭空生成与个人经历无关的内容。
4. **Human-in-the-loop**：用户可以查看、编辑、删除、标注和导出每一条记忆。
5. **Model-agnostic via LazyLLM**：离线模式无需任何模型即可运行；需要更强生成质量时，通过 LazyLLM `OnlineChatModule` 适配外部模型。

## 核心概念：Memory Card

| 字段 | 说明 |
| --- | --- |
| `id` | 记忆唯一标识（自动生成 `mem_...`） |
| `type` | `interview_record` / `question_card` / `review` / `job_note` / `skill_profile` |
| `company` / `role` | 公司、岗位 |
| `round` | 面试轮次：一面 / 二面 / 三面 / HR 面 |
| `topics` | 技术主题标签，如 Agent、RAG、工具调用、故障恢复 |
| `questions` | 被问到的问题与追问链 |
| `answers` | 当时的回答要点（可选） |
| `feedback` | 自我复盘或面试官反馈 |
| `weak_points` | 需要改进的关键点 |
| `source` | `manual` / `markdown_import` / `json_import` / `mock_agent` / `review_agent` 等 |
| `created_at` / `updated_at` | 创建与更新时间（UTC ISO） |
| `raw_text` | 原始文本（可选） |

示例笔记（`examples/sample_interview.md`）：

```markdown
# 示例公司 - LLM Agent 算法实习生 - 一面

topics: Agent, 工具调用, 故障恢复, 项目追问

## 问题
1. 介绍一下你做的 Agent 项目，为什么这么设计？
2. 工具调用失败时，你的系统怎么恢复？

## 反馈
- 项目背景讲得太长，结论不够前置。

## 薄弱点
- 回答结构
- 失败恢复
```

导入后会生成结构化 Memory Card，并自动参与检索与后续 Agent 工作流。

## 系统架构

```text
┌─────────────────────────────────────────────────────────────┐
│                        用户入口                              │
│         CLI (ima)  /  Markdown / JSON 导入                   │
└──────────────────────────────┬──────────────────────────────┘
                               │ 结构化 / 脱敏
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                    Memory Store（本地 SQLite）               │
│        memories 表  +  本地哈希向量检索（无需外部模型）        │
└──────────────────────────────┬──────────────────────────────┘
                               │ 混合检索：标签 + 关键词 + 语义
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                 Agent Workflows                              │
│   ├─ 模拟面试官：基于岗位/轮次/重点 + 历史薄弱点出题与追问     │
│   ├─ 复盘教练：结合本次记录与相似历史，给出结构化改进建议       │
│   ├─ 复习规划：按薄弱点与主题频率生成每日复习计划               │
│   └─ LazyLLM Backend（可选）：外部模型生成，需显式 --allow-cloud │
└──────────────────────────────┬──────────────────────────────┘
                               │ 生成新问题 / 复盘 / 计划
                               ▼
                 写回 Memory Store，形成个人记忆闭环
```

## 快速开始

要求：Python 3.9+；核心功能只依赖标准库。

```bash
git clone https://github.com/xiami-sh/interview-memory-agent.git
cd interview-memory-agent

# 方式 A：安装后使用 ima 命令（推荐）
python3 -m pip install -e .
ima --help

# 方式 B：不安装，直接用模块运行
PYTHONPATH=. python3 -m interview_memory_agent.cli --help
```

### 1. 记录一次面试

```bash
ima add --file examples/sample_interview.md
# 或手动指定字段
ima add --company "示例公司" --role "LLM Agent 算法实习生" --round "一面" \
  --topic "Agent,工具调用" --question "介绍一下你的 Agent 项目" \
  --feedback "结论不够前置" --weak-point "失败恢复,指标口径"
```

### 2. 查看与检索

```bash
ima list
ima show <memory_id>
ima search "工具调用失败恢复" --k 5
```

### 3. 生成模拟面试与复盘

```bash
# 离线模式：无需任何 API Key
ima mock --role "LLM Agent 算法实习生" --round "二面" --focus "工具调用,失败恢复"
ima review <memory_id>
ima review <memory_id> --save   # 把复盘保存为一条 review 记忆
ima plan --days 7
```

### 4. 导出与删除

```bash
ima export --format markdown --output ./interview-memory-export
ima export --format json --output ./interview-memory-export-json
ima delete <memory_id> --yes
```

默认数据目录为 `~/.interview-memory-agent/`，可通过 `--home <dir>` 或环境变量 `IMA_HOME` 修改。

## 离线模式与 LazyLLM

- **默认离线模式（`--backend offline`）**：使用确定性的本地模板与检索结果生成模拟题、复盘和计划，不发起任何网络请求。
- **LazyLLM 模式（`--backend lazyllm`）**：通过 LazyLLM 的 `OnlineChatModule` 调用外部模型；必须先显式传入 `--allow-cloud` 或设置 `IMA_ALLOW_CLOUD=1`，否则会被隐私保护拦截。
- 发送给外部模型前，会对 Memory Card 中的邮箱、手机号、身份证号和 URL 做脱敏，并将公司名匿名化为 `[COMPANY]`；每次外部调用都会写入本地 `audit.log`。
- 安装 LazyLLM 可选依赖：

```bash
python3 -m pip install -e ".[lazyllm]"
# 配置好 LazyLLM 所需的模型配置后：
ima mock --backend lazyllm --allow-cloud --model <model> --source <source> \
  --role "LLM Agent 算法实习生" --focus "失败恢复"
```

## 隐私与安全

- **本地优先**：SQLite、检索索引与审计日志默认保存在本机 `IMA_HOME`。
- **外部调用门禁**：没有 `--allow-cloud` / `IMA_ALLOW_CLOUD=1` 时，无法创建 LazyLLM 后端。
- **脱敏**：`privacy.redact_text` 处理邮箱、手机号、身份证号和 URL；`redact_card` 用于外部模型上下文。
- **可删除与导出**：支持单条删除与 Markdown / JSON 全量导出。
- **可审计**：外部模型调用记录写入 `audit.log`，包含用途、backend 名称、记忆 ID 和脱敏统计。

## 项目结构

```text
interview-memory-agent/
├── README.md
├── pyproject.toml
├── examples/
│   └── sample_interview.md
├── interview_memory_agent/
│   ├── __init__.py
│   ├── models.py            # MemoryCard schema 与校验
│   ├── storage.py           # SQLite 本地存储
│   ├── parsing.py           # Markdown / JSON 导入解析
│   ├── retrieval.py         # 标签 + 关键词 + 本地哈希向量混合检索
│   ├── privacy.py           # 脱敏、外部调用门禁、审计日志
│   ├── cli.py               # ima 命令行入口
│   └── agents/
│       ├── backend.py       # 离线 / LazyLLM 后端
│       ├── prompts.py       # 各工作流 Prompt 模板
│       ├── interviewer.py   # 模拟面试官
│       ├── reviewer.py      # 复盘教练
│       └── planner.py       # 复习规划
└── tests/                   # 19 个 unittest 用例
```

## 测试

```bash
python3 -m unittest discover -s tests -v
```

当前 19 个测试全部通过，覆盖模型校验、SQLite CRUD、脱敏与隐私门禁、混合检索排序、三个离线 Agent 工作流、CLI 端到端流程以及 LazyLLM 调用必须获得显式同意。

## Roadmap

| 阶段 | 目标 | 状态 |
| --- | --- | --- |
| v0.1 | Memory Card schema、SQLite 存储、CLI 录入/查看/删除/导出 | ✅ 已完成 |
| v0.2 | 标签 + 关键词 + 本地哈希向量混合检索 | ✅ 已完成基础版 |
| v0.3 | 模拟面试官、复盘教练 + LazyLLM 适配 | ✅ MVP 已完成（离线工作流 + LazyLLM 后端） |
| v0.4 | 复习规划、岗位匹配与间隔复习 | 🟡 复习规划已完成；岗位匹配待做 |
| v0.5 | 本地 embedding / 本地模型、加密存储、导入导出 | 🟡 Markdown/JSON 导入导出已完成；加密与本地模型待做 |
| v1.0 | 评估集、端到端隐私审计 | ⏳ 规划中 |

## 非目标

- 不爬取公开面经或未经授权的面试内容。
- 不默认做云端同步或共享记忆。
- 不替代真实面试练习，而是作为个人长期记忆与复盘工具。
- 不收集与面试准备无关的个人数据。

## 致谢与参考

- [LazyLLM](https://github.com/LazyAGI/LazyLLM)：低代码大模型应用开发框架，用于外部模型与 Workflow 编排适配。

## License

待补充。
