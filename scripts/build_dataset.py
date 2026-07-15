#!/usr/bin/env python3
"""Build a training dataset from the 法制史 outline-style markdown notes.

Input : an outline markdown file where heading depth (number of '#') encodes
        the knowledge-tree level (1-9), and plain lines (e.g. "Priority: 1")
        attach to the heading above them.
Output: dataset/corpus.jsonl      - one record per knowledge node (full tree info)
        dataset/sft_messages.jsonl- chat-format SFT pairs (OpenAI/Anthropic style)
        dataset/sft_alpaca.jsonl  - Alpaca-format SFT pairs

Usage : python3 scripts/build_dataset.py <input.md> <output_dir>
"""
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

# ---------------------------------------------------------------- cleaning

EXAM_REF_RE = re.compile(
    r"【[TF]{0,2}\d{2,4}(?:分析题?)?(?=[/／；;，,])[TF\d/／；;，,、 　]*】?"
    r"|【[TF]{0,2}\d{2}分析题?】?"
)
HTML_TAG_RE = re.compile(r"</?(?:u|mark|b|i)>")
LONE_STAR_RE = re.compile(r"(?<!\*)\*(?!\*)")  # single '*' emphasis marker


def extract_exam_refs(text: str):
    refs = [m.group(0).strip("【】；;, ") for m in EXAM_REF_RE.finditer(text)]
    return EXAM_REF_RE.sub("", text), refs


def clean(text: str) -> str:
    text = HTML_TAG_RE.sub("", text)
    text = LONE_STAR_RE.sub("", text)
    text = text.replace("_", "")
    return re.sub(r"[ \t　]+$", "", text).strip()


# ---------------------------------------------------------------- parsing

@dataclass
class Node:
    depth: int
    title: str
    exam_refs: list = field(default_factory=list)
    priority: int | None = None
    notes: list = field(default_factory=list)
    children: list = field(default_factory=list)
    parent: "Node | None" = None


HEADING_RE = re.compile(r"^(#{1,9})\s+(.*?)\s*$")
PRIORITY_RE = re.compile(r"^Priority:\s*(\d+)\s*$")


def parse(path: Path) -> Node:
    root = Node(depth=0, title="ROOT")
    stack = [root]
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.rstrip()
        m = HEADING_RE.match(line)
        if m:
            depth = len(m.group(1))
            text, refs = extract_exam_refs(m.group(2))
            node = Node(depth=depth, title=clean(text), exam_refs=refs)
            while stack[-1].depth >= depth:
                stack.pop()
            node.parent = stack[-1]
            stack[-1].children.append(node)
            stack.append(node)
        elif line.strip():
            pm = PRIORITY_RE.match(line.strip())
            if pm:
                stack[-1].priority = int(pm.group(1))
            else:
                text, refs = extract_exam_refs(line)
                text = clean(text)
                if text:
                    stack[-1].notes.append(text)
                stack[-1].exam_refs.extend(refs)
    return root


# ---------------------------------------------------------------- helpers

STRUCT_LABELS = {
    "定义", "规定", "内容", "主要内容", "意义", "背景", "解释", "举例", "渊源",
    "地位", "特点", "评价", "原因", "影响", "目的", "沿革", "程序", "例外",
}
DYNASTIES = {
    "夏", "商", "西周", "春秋", "战国", "秦", "汉", "西汉", "东汉", "三国",
    "晋", "西晋", "东晋", "南北朝", "北魏", "北齐", "北周", "隋", "唐", "宋",
    "元", "明", "清", "清末", "民国", "先秦", "魏晋",
}
SECTION_RE = re.compile(r"^第[一二三四五六七八九十]+节")
ORDINAL_RE = re.compile(r"^[一二三四五六七八九十]+、")
CHAPTER_RE = re.compile(r"^第[一二三四五六七八九十]+章\s*")


def is_structural(title: str) -> bool:
    t = title.strip("：: ")
    return (
        t in STRUCT_LABELS
        or t in DYNASTIES
        or bool(SECTION_RE.match(t))
        or bool(ORDINAL_RE.match(t))
        or ORDINAL_RE.sub("", t) != t
    )


def path_titles(node: Node):
    out = []
    cur = node.parent
    while cur and cur.depth > 0:
        out.append(cur.title)
        cur = cur.parent
    return list(reversed(out))


def context_of(node: Node) -> str:
    """Human-readable context: chapter (minus 第X章) + dynasty/section ancestors."""
    parts = []
    for t in path_titles(node):
        if t.startswith("第") and CHAPTER_RE.match(t):
            parts.append(CHAPTER_RE.sub("", t))
        elif t in DYNASTIES:
            parts.append(t + "朝" if len(t) == 1 else t)
        elif SECTION_RE.match(t):
            parts.append(SECTION_RE.sub("", t).strip())
    # dedupe while keeping order
    seen, out = set(), []
    for p in parts:
        if p not in seen:
            seen.add(p)
            out.append(p)
    return " · ".join(out)


def subtree_text_len(node: Node) -> int:
    total = len(node.title) + sum(len(n) for n in node.notes)
    for c in node.children:
        total += subtree_text_len(c)
    return total


def render_answer(node: Node, base_depth: int, lines: list):
    for child in node.children:
        indent = "  " * max(child.depth - base_depth - 1, 0)
        title = child.title
        if title.strip("：: ") in STRUCT_LABELS:
            lines.append(f"{indent}- **{title.strip('：: ')}**")
        else:
            lines.append(f"{indent}- {title}")
        for note in child.notes:
            lines.append(f"{indent}  {note}")
        render_answer(child, base_depth, lines)


def make_answer(node: Node) -> str:
    lines = []
    for note in node.notes:
        lines.append(note)
    render_answer(node, node.depth, lines)
    return "\n".join(lines).strip()


QUOTE_RE = re.compile(r"[“”「」\"]")


def make_question(node: Node, idx: int) -> str:
    title = node.title.strip()
    ctx = context_of(node)
    bare = QUOTE_RE.sub("", title)
    is_term = len(bare) <= 16 and not re.search(r"[，。；：]", bare)
    if is_term:
        templates = [
            f"名词解释：{title}。",
            f"什么是{title}？请结合中国法制史（{ctx}）加以说明。" if ctx else f"什么是{title}？请加以说明。",
            f"请解释中国法制史中「{bare}」的含义、主要规定及其意义。",
        ]
    else:
        templates = [
            f"请论述：{title}。" if not ctx else f"请结合{ctx}，论述：{title}。",
            f"简述{title}。",
            f"{title}——请就此展开阐述。（考查范围：中国法制史{('，' + ctx) if ctx else ''}）",
        ]
    return templates[idx % len(templates)]


# ---------------------------------------------------------------- emit

SYSTEM_PROMPT = (
    "你是一位精通中国法制史的法学助教，熟悉历代法律制度的定义、渊源、内容与意义。"
    "请依据通行的法制史教材知识，条理清晰地回答问题。"
)

MIN_ANSWER, MAX_ANSWER = 40, 2600


def walk_all(node: Node):
    yield node
    for c in node.children:
        yield from walk_all(c)


def select_qa_nodes(node: Node, picked: list):
    """Emit a node if its subtree is a reasonably sized, non-structural topic;
    otherwise recurse so large sections are covered by their children."""
    for child in node.children:
        if child.depth < 3:
            select_qa_nodes(child, picked)
            continue
        size = subtree_text_len(child)
        if (
            not is_structural(child.title)
            and (child.children or child.notes)
            and MIN_ANSWER <= size <= MAX_ANSWER
            and len(child.title) <= 60
        ):
            picked.append(child)
            # do not recurse: children are already part of this answer
        else:
            select_qa_nodes(child, picked)


def main():
    src = Path(sys.argv[1])
    out_dir = Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    root = parse(src)

    # ---- corpus.jsonl : every node with full tree info
    corpus_path = out_dir / "corpus.jsonl"
    n_nodes = 0
    with corpus_path.open("w", encoding="utf-8") as f:
        for i, node in enumerate(walk_all(root)):
            if node.depth == 0:
                continue
            rec = {
                "id": i,
                "depth": node.depth,
                "path": path_titles(node),
                "title": node.title,
                "notes": node.notes,
                "priority": node.priority,
                "exam_refs": node.exam_refs,
            }
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n_nodes += 1

    # ---- SFT pairs
    picked: list[Node] = []
    select_qa_nodes(root, picked)

    msg_path = out_dir / "sft_messages.jsonl"
    alp_path = out_dir / "sft_alpaca.jsonl"
    n_pairs = 0
    with msg_path.open("w", encoding="utf-8") as fm, alp_path.open("w", encoding="utf-8") as fa:
        for i, node in enumerate(picked):
            answer = make_answer(node)
            if len(answer) < MIN_ANSWER:
                continue
            question = make_question(node, i)
            meta = {
                "topic": node.title,
                "path": path_titles(node),
                "priority": node.priority,
                "exam_refs": node.exam_refs,
            }
            fm.write(json.dumps({
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": question},
                    {"role": "assistant", "content": answer},
                ],
                "meta": meta,
            }, ensure_ascii=False) + "\n")
            fa.write(json.dumps({
                "instruction": question,
                "input": "",
                "output": answer,
                "meta": meta,
            }, ensure_ascii=False) + "\n")
            n_pairs += 1

    print(f"nodes   : {n_nodes} -> {corpus_path}")
    print(f"qa pairs: {n_pairs} -> {msg_path}, {alp_path}")


if __name__ == "__main__":
    main()
