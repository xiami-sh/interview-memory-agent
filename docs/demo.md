# Demo：30 秒跑通完整流程

`ima demo` 会使用临时数据目录，把你自己的真实记忆目录（`~/.interview-memory-agent`）完全隔离，运行结束后自动清理。

```bash
# 方式 A：安装后使用
python3 -m pip install -e .
ima demo

# 方式 B：不安装，直接从仓库根目录运行
PYTHONPATH=. python3 -m interview_memory_agent.cli demo
```

演示会依次执行 6 个步骤：

1. **导入一次面试记录**：解析 Markdown 笔记，生成结构化 Memory Card。
2. **混合检索**：用标签 + 关键词 + 本地哈希向量检索“工具调用失败恢复”。
3. **模拟面试**：离线生成热身问题、深挖问题和追问链。
4. **复盘教练**：根据 feedback / weak_points 输出复盘，并保存为 review 记忆。
5. **岗位匹配**：对照示例 JD 输出已覆盖项、待补齐项和历史薄弱点。
6. **复习计划 + SM-2 间隔复习**：完成一次复习并生成 3 天计划。

终端效果：

![ima demo](../assets/demo-terminal.svg)

## 手动体验命令

```bash
ima add --file examples/sample_interview.md
ima list
ima search "工具调用失败恢复"
ima mock --role "LLM Agent 算法实习生" --round "二面" --focus "工具调用,失败恢复"
ima review <memory_id> --save
ima match --jd-text "熟悉 Python、Agent、工具调用与 RAG，有评测经验优先"
ima plan --days 7
ima due
ima done <memory_id> --quality 5
ima eval
```

所有命令默认只读写本地 SQLite；只有显式使用 `--backend lazyllm --allow-cloud` 或 `IMA_ALLOW_CLOUD=1` 才会调用外部模型，并写入本地 `audit.log`。
