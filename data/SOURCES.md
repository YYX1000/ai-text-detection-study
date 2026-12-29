# 数据来源与许可记录（门禁 G1-4 / G7-3）

| 数据/来源 | 类型 | License | 用途 | 声明 |
| --- | --- | --- | --- | --- |
| HC3 英文版（Hello-SimpleAI/chatgpt-comparison-detection） | 公开人机对照数据集 | 官方声明：源数据集 License 比 CC-BY-SA 严格则从其源（reddit_eli5→ELI5 BSD；open_qa→WikiQA PWC Custom；finance→FiQA Unknown，已邮件询问作者），否则遵循 **CC-BY-SA** | v1 样本库主体：同题「人类回答 vs ChatGPT 回答」配对，5 个来源域 | 原始文件 data/raw/all.jsonl（24,322 条），来源：ModelScope simpleai/HC3 |
| 自写人类文本 | 自有 | 项目开源协议 | 多文体（议论文/说明文/邮件/代码说明）的人类对照，同题配对 | 声明：撰写者本人确认无 AI 参与，记录撰写者与耗时（待 S1 多模型切片执行时收集） |
| 多模型生成文本（GPT/Claude/Qwen 等） | API 生成 | 项目开源协议 | 样本库 AI 侧多模型切片 | 生成脚本记录模型名、temperature=0.7、生成时间；模板见 config/prompt_templates.json |

## 使用合规要点

- HC3 属研究用途公开语料，发布实验数据时在 data/ 中保留来源说明与原始获取脚本（不重新分发原始全集，仅提交抽样的样本子集与获取命令）。
- Finance 域源数据 License 标注 Unknown，发布前需确认作者回复；未确认前该域仅用于内部实验，不在开源仓库中分发其原文。
- 所有人类侧自写文本必须附「无 AI 参与」声明与撰写记录。


> （注：文档部分内容可能由 AI 生成）