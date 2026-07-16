# 中国法制史 · Chinese Legal History

中国法制史（法律硕士联考科目）的知识库与训练数据集，含一个交互式双语时间线网页。
A knowledge base and training dataset for Chinese Legal History, with an interactive bilingual timeline page.

**Live page:** https://qingjingchen.github.io/Chinese-Legal-History/
**穿越游戏 / Story game:** https://qingjingchen.github.io/Chinese-Legal-History/game.html

## 内容 / Contents

| 路径 | 说明 |
|---|---|
| `index.html` | 交互式双语时间线（八大时期、可搜索知识树、中/英切换） |
| `game.html` | 《梦回律典 / Dream of the Law Codes》——法硕考生穿越八朝的剧情向知识游戏（20 幕，考点即剧情抉择，中英一键切换） |
| `source/法制史笔记.md` | 原始大纲笔记（约 45 万字符、2,789 个知识节点，1–9 级层级） |
| `dataset/corpus.jsonl` | 结构化语料：每行一个知识节点，含层级路径、优先级、历年真题引用 |
| `dataset/sft_messages.jsonl` | SFT 问答对（chat messages 格式，285 条） |
| `dataset/sft_alpaca.jsonl` | 同上内容的 Alpaca 格式（`instruction` / `input` / `output`） |
| `scripts/build_dataset.py` | 从大纲笔记自动生成上述数据集的脚本 |

## 数据集 / Dataset

### 1. `corpus.jsonl` — 结构化知识语料

每行一个 JSON 对象，保留完整知识树信息，适合做 RAG 检索库或继续预训练语料：

```json
{
  "id": 741,
  "depth": 6,
  "path": ["法制史", "第三章 秦汉三国两晋南北朝法律制度", "第三节 三国两晋南北朝法律制度", "二、刑事立法", "“八议”“官当”入律"],
  "title": "八议",
  "notes": [],
  "priority": null,
  "exam_refs": ["F10/19；T15/39；F20/38；21/30"]
}
```

- `path`：从根到该节点的祖先标题链
- `priority`：笔记中标注的背诵优先级（1 最高）
- `exam_refs`：历年联考真题引用（如 `T15/39` = 2015 年法学第 39 题）

### 2. `sft_messages.jsonl` — 对话格式微调数据

```json
{
  "messages": [
    {"role": "system", "content": "你是一位精通中国法制史的法学助教……"},
    {"role": "user", "content": "名词解释：法官责任制度。"},
    {"role": "assistant", "content": "- （1）为保证司法审判的公正、合法，唐朝严格规定了……"}
  ],
  "meta": {"topic": "法官责任制度", "path": [...], "priority": 2, "exam_refs": ["T11/69"]}
}
```

问题按主题类型自动生成（名词解释 / 简述 / 论述），并带朝代与章节上下文；答案为该主题子树的结构化要点。共 285 对，答案中位长度约 400 字，覆盖原笔记约 99% 的实质内容。可直接用于 LLaMA-Factory、axolotl 等框架（`sharegpt`/`messages` 模板），Alpaca 格式同理。

### 3. 重新生成 / Rebuild

```bash
python3 scripts/build_dataset.py source/法制史笔记.md dataset
```

## 说明 / Notes

- 笔记基于法律硕士联考通行教材内容整理，含个人背诵标记与助记符，仅供学习研究使用。
- The notes are compiled from standard Chinese Legal History textbooks for the law master's entrance exam; they include personal study annotations. For learning and research use only.

## License

本仓库内容（数据集、笔记、网页）采用 [CC BY-NC-SA 4.0](LICENSE)（署名—非商业性使用—相同方式共享）许可。`scripts/` 下的代码可在相同条款下自由使用。

Licensed under [CC BY-NC-SA 4.0](LICENSE) (Attribution–NonCommercial–ShareAlike). Non-commercial use with attribution; derivatives must be shared under the same terms.
