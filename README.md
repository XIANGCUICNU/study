# study

光物理分析与科研工作流仓库。所有 16 个项目级 Skill 均位于 [`.agents/skills/`](.agents/skills/)；在 Codex 中打开仓库并重新加载会话，可使用 `$skill-name` 调用。克隆不会安装 Python 依赖、仪器软件或 ChatGPT 个人 Skills。

## 选哪个 Skill？

| 任务 | 入口 |
| --- | --- |
| 吸收／发射光谱、积分、拟合、相对 PLQY 或 TTA‑UC 量子产率 | [spectroscopy-analysis](.agents/skills/spectroscopy-analysis/SKILL.md) |
| 用 NMR、MS、CIF 等材料做化合物表征和联合结构推断 | [spectrum-analyzer](.agents/skills/spectrum-analyzer/SKILL.md) |
| 从论文结构图或补充信息提取结构、核对样品编号 | [chemical-structure-reading](.agents/skills/chemical-structure-reading/SKILL.md) |
| 独立精读正文和 SI，逐项核对图表和机制证据 | [photophysics-paper-deep-reading](.agents/skills/photophysics-paper-deep-reading/SKILL.md) |
| 按个人习惯做文献组会 / 本周科研进展 | [cui-literature-presentation](.agents/skills/cui-literature-presentation/SKILL.md) / [cui-research-progress-report](.agents/skills/cui-research-progress-report/SKILL.md)，保持显式调用 |
| 按白名单清理成稿的 AI 写作痕迹 | [lieflat-less-ai-tone](.agents/skills/lieflat-less-ai-tone/SKILL.md) |

更多绘图、统计和办公工具见[科研 Skills 使用与依赖](docs/research-skills.md)；第三方写作工具和固定版本规则见[论文写作 Skills](docs/paper-writing-skills.md)。

## 跑一次可复现的光谱示例

在仓库根目录用 Python 3.11+ 运行。此示例仅需标准库，使用合成数据，不代表实际分子体系。

```sh
python .agents/skills/spectroscopy-analysis/scripts/emission_yield.py --config .agents/skills/spectroscopy-analysis/examples/synthetic-uc.json --out-dir results/synthetic-uc
python -m unittest discover -s .agents/skills/spectroscopy-analysis/tests -v
```

示例输出 `yield.json` 和 `emission.svg`。预期 ΦUC 为 **20%（按 50% 上限）**或**40%（乘 2 换算，按 100% 上限）**。结果目录须尚不存在，防止覆盖前一次结果。真实数据请先读[输入约定](.agents/skills/spectroscopy-analysis/references/relative-yield.md)。未发表原始光谱、论文资料和密钥不要提交到这个公开仓库。
