## 赛题提交记录

| 赛题 | attempt | 通道 | 分数 |
|-|-|-|-|
| 阅读10｜文献总结与结构化笔记（`product-arena-06-6d8cf72b`） | **150514** | `playground submit` + Harbor 回放 | **73.0 / 100**（`harbor_reward 0.73`，`execStatus: completed`） |

提交包根目录（34 个文本文件 / 331 KB，全 ASCII 文件名，无 `.tsv` / `.jsonl` / 二进制）：

```
SKILL.md           技能本体（平台会装到 /app/submission）
SUBMISSION.md      好任务 / 好作品 / 好效果
GITHUB_URL.txt     本仓库地址
RUN_REPORT.md      实跑报告（两次运行的数据）
scripts/  references/  assets/  examples/  vendor/pdf-paper-parser/
results/           notes.md  card.md  notes.json  anchors.csv  outline.md
                   verify.json  findings.csv  result.json
```

提交前踩过的格式约束（记下来免得下次再踩）：

| 约束 | 报错 | 处置 |
|-|-|-|
| 扩展名白名单 | `unsupported Skill resource: *.tsv` / `*.jsonl` | 术语表用 `.csv`、译文表用 `.json` |
| 顶层必须有 SKILL.md | `outputs/ 缺少顶层 SKILL.md 文件` | 技能本体与产物放同一个根目录 |
| 文件名只用 ASCII | `skill member must exist exactly once: …/实跑报告.md` | 改名 `RUN_REPORT.md` |
| 轨迹必须真实 | — | 用本机 DeepSeek Harness 原生 session 解压后转 conversation JSONL，`playground trace validate` 通过才提交 |

