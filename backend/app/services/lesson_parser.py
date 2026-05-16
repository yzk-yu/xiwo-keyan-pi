"""教案解析模块

负责: 读取教案 Word,切片成多个片段,供后续检索使用
"""
from pathlib import Path
from docx import Document


def extract_paragraphs(docx_path):
    """从 docx 提取所有段落文字"""
    doc = Document(docx_path)
    paragraphs = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            paragraphs.append(text)
    return paragraphs


def smart_chunk(paragraphs, min_len=80, max_len=400):
    """智能切片

    策略:
    - 如果一段话很长,单独成一片
    - 如果一段话很短,和相邻段落合并
    - 每片控制在 80-400 字之间,适合做 RAG 检索
    """
    chunks = []
    current = []
    current_len = 0

    for para in paragraphs:
        para_len = len(para)

        # 当前块加上新段落会超过最大长度 -> 先把当前块封存
        if current and current_len + para_len > max_len:
            chunks.append("\n".join(current))
            current = [para]
            current_len = para_len
            continue

        # 当前块还很短 -> 继续加
        current.append(para)
        current_len += para_len

        # 如果当前块已经达到最小长度,且当前段落本身较长(>= min_len) -> 封存
        if current_len >= min_len and para_len >= min_len:
            chunks.append("\n".join(current))
            current = []
            current_len = 0

    # 最后剩余的内容
    if current:
        chunks.append("\n".join(current))

    return chunks


def parse_lesson(docx_path):
    """完整解析教案

    返回:
        chunks 列表,每个元素是 {"id": "lc_0", "text": "..."}
    """
    paragraphs = extract_paragraphs(docx_path)
    chunk_texts = smart_chunk(paragraphs)

    chunks = []
    for i, text in enumerate(chunk_texts):
        chunks.append({
            "id": f"lc_{i}",
            "text": text
        })

    return chunks


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("用法: python3 -m app.services.lesson_parser <教案docx路径>")
        sys.exit(1)

    docx_path = sys.argv[1]

    print("解析教案:", docx_path)
    print("=" * 60)

    chunks = parse_lesson(docx_path)

    print(f"共切出 {len(chunks)} 个片段")
    print()

    for chunk in chunks:
        print(f"--- {chunk['id']} ({len(chunk['text'])} 字) ---")
        preview = chunk['text'][:120].replace('\n', ' ')
        print(preview)
        if len(chunk['text']) > 120:
            print("...")
        print()
