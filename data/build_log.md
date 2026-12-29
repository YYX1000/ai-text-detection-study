# 样本库构建日志（G1-6：去重与清洗记录）

## v1 构建（2026-12-28）

- 原始文件 `data/raw/all.jsonl`：24322 条 HC3 问题记录（来源分布：{'reddit_eli5': 17112, 'open_qa': 1187, 'wiki_csai': 842, 'finance': 3933, 'medicine': 1248}）
- 统一过滤：人类与 ChatGPT 回答均为 500–1200 字符、同题配对取首答、跨记录按回答 md5 去重、按问题级 8:2 切分（seed=42）；每文体上限 100 对
- v1 产物：测试 666 条 / 校准 166 条 = 832 条（416 对）；各文体 100 对，但 open_qa 仅 16 对（HC3 的 open_qa 人类回答中位数仅约 158 字符，500 字符下限把候选筛光）
- 校验：`python3 src/build_samples.py --validate` → PASS

## open_qa 增量补充（2026-12-29，`python3 src/build_samples.py --augment-openqa`）

- 原始 open_qa 记录 1187 条；放宽 open_qa 长度窗口到 300–1200 字符后，首答配对合格候选 87 对（已按回答 md5 与既有 832 条去重、排除已有 pair_id）
- 追加 44 对，使 open_qa 达到 60 对（120 条）：测试 +78 条（39 对）、校准 +10 条（5 对）
- 切分方式：新增配对按 pair_id 的 SHA-256 哈希值以 8:2 确定性分流（配对不跨切分）；既有 832 条 id 与切分完全不变（未重算）
- 去重结果：全库 920 条文本两两不同（920/920 唯一 md5）；测试/校准配对交集 0
- 扩充后统计：样本 744 条（测试）+ 176 条（校准）= 920 条（460 对）；配对率 100%
- 整体长度中位数：human 708 vs chatgpt 982 字符，差异 27.9%（G1-3 要求 <30%）
- 已知副作用（如实记录）：open_qa 内人类回答普遍短于 ChatGPT 回答（长度分布不匹配）；追加后部分检测器误报与校准阈值发生变化（见 report/flaw_analysis.md §1.1/§1.2）
- 校验：`python3 src/build_samples.py --validate` → PASS（schema / id 唯一性 / 切分隔离）

## 各「文体 × 模型」条数（v2）

| 文体 | human | chatgpt-gpt-3.5 | 合计 |
| --- | --- | --- | --- |
| eli5_explanation | 100 | 100 | 200 |
| finance_qa | 100 | 100 | 200 |
| medicine_qa | 100 | 100 | 200 |
| open_qa | 60 | 60 | 120 |
| wiki_qa | 100 | 100 | 200 |
