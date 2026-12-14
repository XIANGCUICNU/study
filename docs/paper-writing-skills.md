# 论文写作 Skills

以下上游项目的Skill 快照已加入 `.agents/skills/`，保留各自许可证。

- [PaperSpine](https://github.com/WUBING2023/PaperSpine)，Codex 发行目录，来源树 42312b8d9c76ab25990cddfd76e3622276854118；MIT。其工作流程需要配套运行环境、Web 界面；本仓库使用固定版本，不在论文任务中联网更新。
- [latex-paper-skills](https://github.com/yunshenwuchuxun/latex-paper-skills)，来源树 7965fbc06cd2c34ef7a0a3a566c089f4757c3de5；MIT，模板另有许可证，见目录中的第三方声明。主要面向 ML/AI 论文。
- [research-paper-writing](https://github.com/Master-cai/Research-Paper-Writing-Skills)，来源树 77e7c2c1ba06f7d71844873147665437a03aac1b；MIT，主要面向 ML/CV/NLP 论文。

在支持项目级 Skills 的 Codex 中打开本仓库并重新加载会话后，可显式调用相应名称。加入 GitHub 并不等于安装到 ChatGPT 个人 Skills，也不代表依赖已经安装或在当前环境可运行。使用前应审阅第三方指令和脚本。


## PaperSpine 版本管理

- 上面记录的是来源树，不是本地修改后目录的哈希。此仓库的本地改动取消了调用时的更新预检；源码、许可证和配套的上游更新器均保留。
- 使用仓库当前固定的 Skill 和另行安装、已验证兼容的运行环境。缺少环境时报告版本和缺项，不能在启动／恢复论文任务中下载或安装更新。
- 升级另开维护 PR：记录候选版本与来源提交／发行包校验值，审查文件差异、依赖和许可证；在隔离的测试环境验证版本和启动／恢复，不动现有论文 profile。通过后更新此处来源记录，由维护者审阅后合并。
