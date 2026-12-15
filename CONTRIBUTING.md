# Contributing to Interview Memory Agent

感谢你愿意参与改进！无论是 Bug 报告、使用反馈、文档修正还是代码 PR 都欢迎。

## 提交 Issue

- **Bug**：使用 Bug report 模板，尽量附上环境、完整命令、报错输出和最小复现步骤。
- **功能建议**：使用 Feature request 模板，说明使用场景和想解决的问题，并确认是否符合项目的隐私优先原则。
- **使用问题**：使用 Usage question 模板，附上运行过的命令和环境信息。

请勿在 Issue 中粘贴真实公司面经、个人信息、账号密钥或内部数据；如需说明数据格式，请使用脱敏示例。

## 本地开发

要求：Python 3.9+，核心功能只依赖标准库。

```bash
git clone https://github.com/xiami-sh/interview-memory-agent.git
cd interview-memory-agent

# 安装为可编辑包（提供 ima 命令）
python3 -m pip install -e .

# 不安装也可以运行
PYTHONPATH=. python3 -m interview_memory_agent.cli --help

# 运行测试
python3 -m unittest discover -s tests -v

# 运行离线检索评估
python3 scripts/evaluate_retrieval.py

# 一键演示（使用临时数据目录）
ima demo
```

## 代码结构

- `interview_memory_agent/models.py`：Memory Card schema 与校验
- `interview_memory_agent/storage.py`：SQLite 存储、复习计划表
- `interview_memory_agent/parsing.py`：Markdown / JSON 导入解析
- `interview_memory_agent/retrieval.py`：混合检索与本地哈希向量
- `interview_memory_agent/privacy.py`：脱敏、云端调用门禁、审计日志
- `interview_memory_agent/srs.py`：SM-2 间隔复习
- `interview_memory_agent/evaluation.py`：Recall@k / MRR 离线评估
- `interview_memory_agent/agents/`：模拟面试、复盘、复习规划、岗位匹配、LazyLLM 后端
- `interview_memory_agent/cli.py`：`ima` 命令行入口
- `evaluation/retrieval_cases.json`：合成离线评估集
- `tests/`：unittest 测试

## 开发约定

1. **默认离线、隐私优先**：新功能不能默认联网或调用外部模型；外部调用必须经过 `require_cloud_consent` 并写入审计日志。
2. **发送外部模型前必须脱敏**：使用 `privacy.redact_card` / `redact_text`，不要把原始 Memory Card 直接发给云端。
3. **新增行为要补测试**：至少覆盖正常路径和一个边界情况；修改检索逻辑时同时更新或验证 `evaluation/retrieval_cases.json` 的指标。
4. **不要提交真实个人数据**：测试和示例中使用虚构公司、虚构面经。
5. **保持依赖轻量**：核心功能只用 Python 标准库；额外依赖放到 `pyproject.toml` 的 optional-dependencies 中，并做懒加载。
6. **CLI 与 README 同步**：新增/修改命令时更新 `README.md`、`README_EN.md` 和相关 docs。

## 提交 PR

- 使用 Pull Request 模板，说明修改内容、关联 Issue、本地验证结果和隐私检查。
- 保持单个 PR 聚焦，避免混入无关改动。
- 提交前请运行：

```bash
python3 -m unittest discover -s tests -v
```

感谢你的贡献！
