# Interview Memory Agent

![Status](https://img.shields.io/badge/status-v0.1%20MVP-1F4E79?style=flat-square)
![Privacy](https://img.shields.io/badge/privacy-local--first-0F766E?style=flat-square)
![Framework](https://img.shields.io/badge/framework-LazyLLM%20adapter-4F46E5?style=flat-square)
![Tests](https://img.shields.io/badge/tests-28%20passed-15803D?style=flat-square)

[简体中文](README.md) | [English](README_EN.md)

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

<p align="center">
  <a href="assets/architecture.svg">
    <img src="assets/architecture.svg" alt="Interview Memory Agent 系统架构" width="100%" />
  </a>
</p>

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

# 一键演示完整流程（使用临时数据目录，不污染真实数据）
ima demo
```

### 一键 Demo

<p align="center">
  <a href="assets/demo-terminal.svg">
    <img src="assets/demo-terminal.svg" alt="ima demo 终端输出" width="100%" />
  </a>
</p>

更多说明见 [docs/demo.md](docs/demo.md)。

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

### 4. 岗位匹配与间隔复习

```bash
# 对照 JD 做岗位匹配分析（离线规则 + 历史记忆）
ima match --jd-file ./jd.md --role "LLM Agent 算法实习生"
ima match --jd-text "熟悉 Python、Agent、工具调用与 RAG，有评测经验优先"

# 间隔复习（SM-2）：查看到期记忆、完成后更新下次复习时间
ima due
ima done <memory_id> --quality 5   # quality 0-5，>=3 表示记住

# 查看本地外部调用审计日志
ima audit --tail 20
```

### 5. 导出与删除

```bash
ima export --format markdown --output ./interview-memory-export
ima export --format json --output ./interview-memory-export-json
ima delete <memory_id> --yes
```

默认数据目录为 `~/.interview-memory-agent/`，可通过 `--home <dir>` 或环境变量 `IMA_HOME` 修改。

## 离线检索评估

仓库内置一份固定合成评估集 `evaluation/retrieval_cases.json`（10 条记忆卡片、15 条查询，覆盖 Agent、RAG、RL、CAD、数据库、Prompt Cache、Judge、多轮会话等主题），用于离线对比检索策略，不调用任何外部模型。

```bash
ima eval
ima eval --format json --min-recall5 0.9 --min-mrr 0.8
python3 scripts/evaluate_retrieval.py
```

当前基线结果：

| 指标 | 结果 |
| --- | ---: |
| MRR | 0.8833 |
| Recall@1 | 0.8000 |
| Recall@3 | 0.8667 |
| Recall@5 | 0.9333 |

评估集为合成数据，仅用于回归对比与演示，不代表真实用户分布；改动 tokenizer、检索权重或 embedding 后可以重新运行，观察指标变化。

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
├── README_EN.md
├── CONTRIBUTING.md
├── LICENSE
├── pyproject.toml
├── .github/
│   ├── ISSUE_TEMPLATE/
│   └── PULL_REQUEST_TEMPLATE.md
├── assets/
│   ├── architecture.svg
│   └── demo-terminal.svg
├── docs/
│   └── demo.md
├── examples/
│   └── sample_interview.md
├── evaluation/
│   └── retrieval_cases.json  # 合成离线评估集
├── scripts/
│   └── evaluate_retrieval.py # 评估脚本
├── interview_memory_agent/
│   ├── __init__.py
│   ├── models.py            # MemoryCard schema 与校验
│   ├── storage.py           # SQLite 本地存储
│   ├── parsing.py           # Markdown / JSON 导入解析
│   ├── retrieval.py         # 标签 + 关键词 + 本地哈希向量混合检索
│   ├── privacy.py           # 脱敏、外部调用门禁、审计日志
│   ├── srs.py               # SM-2 间隔复习调度
│   ├── evaluation.py        # Recall@k / MRR 离线评估
│   ├── demo.py              # 一键演示（临时数据目录）
│   ├── cli.py               # ima 命令行入口
│   └── agents/
│       ├── backend.py       # 离线 / LazyLLM 后端
│       ├── prompts.py       # 各工作流 Prompt 模板
│       ├── interviewer.py   # 模拟面试官
│       ├── reviewer.py      # 复盘教练
│       ├── planner.py       # 复习规划
│       └── matcher.py       # 岗位 JD 匹配
└── tests/                   # 28 个 unittest 用例
```

## 测试

```bash
python3 -m unittest discover -s tests -v
```

当前 28 个测试全部通过，覆盖模型校验、SQLite CRUD、脱敏与隐私门禁、混合检索排序、离线检索评估（Recall@k / MRR）、四个离线 Agent 工作流、SM-2 间隔复习、`ima demo`、CLI 端到端流程以及 LazyLLM 调用必须获得显式同意。

## Roadmap

| 阶段 | 目标 | 状态 |
| --- | --- | --- |
| v0.1 | Memory Card schema、SQLite 存储、CLI 录入/查看/删除/导出 | ✅ 已完成 |
| v0.2 | 标签 + 关键词 + 本地哈希向量混合检索 | ✅ 已完成基础版 |
| v0.3 | 模拟面试官、复盘教练 + LazyLLM 适配 | ✅ MVP 已完成（离线工作流 + LazyLLM 后端） |
| v0.4 | 复习规划、岗位匹配与间隔复习 | ✅ 已完成（复习规划 + 岗位匹配 + SM-2 间隔复习） |
| v0.5 | 本地 embedding / 本地模型、加密存储、导入导出 | 🟡 Markdown/JSON 导入导出已完成；加密与本地模型待做 |
| v1.0 | 评估集、端到端隐私审计 | 🟡 离线检索评估集已完成（Recall@k / MRR）；端到端隐私审计待做 |

## 非目标

- 不爬取公开面经或未经授权的面试内容。
- 不默认做云端同步或共享记忆。
- 不替代真实面试练习，而是作为个人长期记忆与复盘工具。
- 不收集与面试准备无关的个人数据。

## 致谢与参考

- [LazyLLM](https://github.com/LazyAGI/LazyLLM)：低代码大模型应用开发框架，用于外部模型与 Workflow 编排适配。

## 贡献与反馈

欢迎试用并提交真实的使用反馈：

- 🐛 [Bug Report](https://github.com/xiami-sh/interview-memory-agent/issues/new?template=bug_report.md)
- 💡 [Feature Request](https://github.com/xiami-sh/interview-memory-agent/issues/new?template=feature_request.md)
- ❓ [Usage Question](https://github.com/xiami-sh/interview-memory-agent/issues/new?template=usage_question.md)

提交 Issue 前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)：不要在 Issue 中粘贴真实面经、公司内部信息或个人敏感数据，请使用脱敏示例。

## License

[MIT](LICENSE) © 2026 Sun Hao (xiami-sh)
