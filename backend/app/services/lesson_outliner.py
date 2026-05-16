"""教案大纲生成 - 统一入口

根据教案格式,自动选择最合适的解析策略:
- structured (标准教案): 规则切分 + LLM 内容清洗 (高精度)
- outline/freeform (提纲/散文): LLM 通用解析 (兜底)

外部只需调用 build_outline(docx_path)
"""
from app.services.lesson_classifier import classify_lesson
from app.services.structured_parser import parse_structured
from app.services.lesson_outliner_llm import build_outline_llm


def build_outline(docx_path, verbose=True):
    """根据教案格式,生成虚拟 PPT 大纲

    参数:
        docx_path: 教案 docx 路径
        verbose: 是否打印进度

    返回:
        {
            "pages": [...],
            "meta": {
                "format": "structured" | "outline" | "freeform",
                "confidence": 0.xx,
                "parser_used": "structured_parser" | "llm_outliner"
            }
        }
    """
    # 第 1 步: 分类
    classification = classify_lesson(docx_path)
    fmt = classification["format"]
    conf = classification["confidence"]

    if verbose:
        print(f"[教案大纲] 格式: {fmt} (置信度 {conf:.2f})")

    # 第 2 步: 路由到对应解析器
    if fmt == "structured":
        if verbose:
            print(f"[教案大纲] 走标准教案高精度解析")
        outline = parse_structured(docx_path)
        parser_used = "structured_parser"
    else:
        if verbose:
            print(f"[教案大纲] 走 LLM 通用解析 (格式: {fmt})")
        outline = build_outline_llm(docx_path)
        parser_used = "llm_outliner"

    # 附加元信息
    outline["meta"] = {
        "format": fmt,
        "confidence": conf,
        "parser_used": parser_used
    }

    return outline


def print_outline(outline):
    """打印大纲 (调试用)"""
    pages = outline.get("pages", [])
    meta = outline.get("meta", {})

    print()
    print("=" * 60)
    print(f"教案大纲 (共 {len(pages)} 页)")
    if meta:
        print(f"格式: {meta.get('format')}, 解析器: {meta.get('parser_used')}")
    print("=" * 60)

    for i, p in enumerate(pages, 1):
        print()
        print(f"[{i}] {p['page_type'].upper()}")
        data = p["data"]
        for key, value in data.items():
            if isinstance(value, list):
                print(f"     {key}:")
                for item in value:
                    print(f"       - {item}")
            elif isinstance(value, bool):
                print(f"     {key}: {value}")
            elif value:
                print(f"     {key}: {value}")


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    import sys

    if len(sys.argv) < 2:
        print("用法: python3 -m app.services.lesson_outliner <教案docx>")
        sys.exit(1)

    outline = build_outline(sys.argv[1])
    print_outline(outline)
