## 这个 PR 做了什么

请简要说明修改内容和动机。

## 关联 Issue

Closes #

## 修改类型

- [ ] Bug fix
- [ ] New feature
- [ ] Documentation
- [ ] Tests / evaluation
- [ ] Refactor

## 本地验证

- [ ] `python3 -m unittest discover -s tests -v` 通过
- [ ] `python3 scripts/evaluate_retrieval.py` 已运行（如果修改了检索相关代码）
- [ ] 没有引入未脱敏的真实面试/个人信息

## 隐私检查

- [ ] 默认行为不联网、不调用外部模型
- [ ] 外部模型调用仍需 `--allow-cloud` / `IMA_ALLOW_CLOUD=1`
- [ ] 没有提交真实密钥、个人数据或内部配置

## 补充说明
