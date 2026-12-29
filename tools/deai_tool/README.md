# 「去 AI 味」写作教学辅助工具（S5 · 门禁 G5-1 / G5-2）

定位：帮助学生理解 AI 痕迹特征、规范使用并声明 AI 参与，而非帮助隐瞒使用。
教师端研判流程不采信本工具分数（见 report/judgment_workflow.md §4）。

## 运行（已验证）

```bash
export GPT2_PATH=models/gpt2   # 本地 GPT-2 权重（ModelScope 镜像下载，见 survey/smoke_test.md）
python3 tools/deai_tool/deai.py --demo          # 用样本库 ChatGPT 文本演示
python3 tools/deai_tool/deai.py --demo-human    # 用样本库人类文本演示
python3 tools/deai_tool/deai.py input.txt       # 分析任意文本文件
echo "任意文本" | python3 tools/deai_tool/deai.py
```

无 torch/transformers 环境自动降级为纯词法分析（输出标注 degraded）。

## 已验证的行为

- ChatGPT-3.5 文本（--demo）：AI 相似度 0.978 > 校准阈值 0.933（gltr_lite 在 176 条校准集重拟合后的数值），正确判「与 AI 分布一致」
- 人类文本（--demo-human）：0.00025 < 阈值，正确判「未落入 AI 分布」
- 每次输出固定附带 AI 使用声明模板（G5-2 硬性要求）

## 功能模块

1. **AI 痕迹可视化**：平均对数概率（困惑度）、top-10 高概率词命中率、逐句统计
2. **整体 AI 相似度**：复用 S2 已拟合的 gltr_lite 逻辑回归权重（data/thresholds.json），与校准阈值对照判读
3. **改写建议**：句式节奏（句长方差）、高频 AI 套话检测（中英双语词表）、用词平滑度提示
4. **AI 使用声明模板**：固定输出，与痕迹分析绑定

## 伦理设计

- 不提供改写执行与对抗优化，只做解释与建议
- 工具输出的分数不进入教师端判定
- 建议逻辑注意系统性偏差边界：句式规整可能来自学术训练或神经多样性（见 report/ethics_report.md §2）


> （注：文档部分内容可能由 AI 生成）