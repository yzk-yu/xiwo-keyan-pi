"""教案格式分类器

根据教案段落特征,判断教案属于:
- structured: 标准教案 (有"教学目标/教学重点/教学过程"等明确章节)
- outline:    提纲式 (短文档,要点为主)
- freeform:   散文式 (无明显结构)

不同格式走不同的解析策略,以提升准确率。
"""
import re
from app.services.lesson_parser import extract_paragraphs


# 标准教案的章节关键词 (这些词作为章节标题出现,是 structured 的强信号)
STANDARD_SECTIONS = [
    "教学目标",
    "教学重点",
    "教学难点",
    "教学准备",
    "教学过程",
    "教学反思",
    "板书设计",
    "课后作业",
    "学习目标",
    "重点难点",
]

# 章节编号模式 (一、二、三、 | (一)(二) | 1. 2. 3.)
SECTION_NUMBER_PATTERNS = [
    re.compile(r"^[一二三四五六七八九十]+[、.]"),
    re.compile(r"^\([一二三四五六七八九十]+\)"),
    re.compile(r"^\d+\."),
]


def classify_lesson(docx_path):
    """对教案进行格式分类

    返回:
        {
            "format": "structured" | "outline" | "freeform",
            "confidence": 0.0 - 1.0,
            "features": {...}  # 用于调试的特征统计
        }
    """
    paragraphs = extract_paragraphs(docx_path)

    if not paragraphs:
        return {"format": "freeform", "confidence": 0.0, "features": {}}

    # ========== 特征 1: 段落统计 ==========
    total_paras = len(paragraphs)
    total_chars = sum(len(p) for p in paragraphs)
    avg_para_len = total_chars / total_paras if total_paras > 0 else 0

    # ========== 特征 2: 标准章节命中数 ==========
    hit_sections = []
    for para in paragraphs:
        # 只看比较短的段落 (像章节标题)
        if len(para) > 30:
            continue
        for section in STANDARD_SECTIONS:
            if section in para and section not in hit_sections:
                hit_sections.append(section)
                break

    # ========== 特征 3: 编号段落数 ==========
    numbered_paras = 0
    for para in paragraphs:
        if len(para) > 50:
            continue
        for pattern in SECTION_NUMBER_PATTERNS:
            if pattern.match(para.strip()):
                numbered_paras += 1
                break

    # ========== 特征 4: 是否有"环节"标志词 (教学过程的细分) ==========
    has_phases = any(
        re.search(r"环节[一二三四五六七八九十\d]+", p)
        for p in paragraphs
    )

    features = {
        "total_paras": total_paras,
        "total_chars": total_chars,
        "avg_para_len": round(avg_para_len, 1),
        "hit_sections": hit_sections,
        "section_count": len(hit_sections),
        "numbered_paras": numbered_paras,
        "has_phases": has_phases,
    }

    # ========== 分类决策 ==========

    section_count = len(hit_sections)

    if section_count >= 3 and total_chars >= 1500 and numbered_paras >= 2:
        # 强信号: 标准教案
        confidence = min(1.0, 0.7 + section_count * 0.05)
        return {"format": "structured", "confidence": confidence, "features": features}

    if section_count >= 1 or numbered_paras >= 2 or has_phases:
        # 中信号: 提纲式 (有部分结构)
        confidence = 0.5 + min(0.3, section_count * 0.1)
        return {"format": "outline", "confidence": confidence, "features": features}

    # 弱信号: 散文式
    return {"format": "freeform", "confidence": 0.6, "features": features}


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("用法: python3 -m app.services.lesson_classifier <教案docx>")
        sys.exit(1)

    docx_path = sys.argv[1]

    result = classify_lesson(docx_path)

    print(f"教案: {docx_path}")
    print(f"格式: {result['format']}")
    print(f"置信度: {result['confidence']:.2f}")
    print()
    print("特征详情:")
    for k, v in result["features"].items():
        print(f"  {k}: {v}")
