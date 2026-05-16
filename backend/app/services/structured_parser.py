
"""标准教案解析器

把标准教案(有完整章节标题)按规则切分、映射成虚拟 PPT 页面。
LLM 只负责对每页内容做精简,不参与结构决策。
"""
import re
from app.services.lesson_parser import extract_paragraphs
from app.services.llm_client import chat_json


MAIN_SECTION_PATTERN = re.compile(
    r'^[一二三四五六七八九十]+[、.]\s*'
    r'(教学目标|教学重点|教学难点|教学重点与难点|教学准备|教学过程|'
    r'教学反思|板书设计|课后作业|学习目标|教学方法|课后练习)'
)

PHASE_PATTERN = re.compile(
    r'^环节[一二三四五六七八九十\d]+\s*[:：]\s*(.+?)(?:[(（]|$)'
)

EXAMPLE_PATTERN = re.compile(r'^(?:例题?\s*\d+|例\s*\d+)\s*[:：]\s*(.+)')

META_PATTERN = re.compile(r'^(课题|年级|课时|授课教师)\s*[:：]\s*(.+)')


def split_into_sections(paragraphs):
    # 把段落按主章节切分
    sections = {"meta": []}
    current_section = "meta"

    for para in paragraphs:
        match = MAIN_SECTION_PATTERN.match(para.strip())
        if match:
            current_section = match.group(1)
            sections[current_section] = []
        else:
            sections[current_section].append(para)

    return sections


def split_process_by_phases(process_paragraphs):
    # 把教学过程按环节切分
    phases = []
    current = None

    for para in process_paragraphs:
        match = PHASE_PATTERN.match(para.strip())
        if match:
            if current:
                phases.append(current)
            current = {"name": match.group(1).strip(), "paragraphs": []}
        else:
            if current is None:
                continue
            current["paragraphs"].append(para)

    if current:
        phases.append(current)

    return phases


def classify_phase(phase_name):
    # 根据环节名判断页面类型
    if any(k in phase_name for k in ["导入", "情境", "引入", "复习导入"]):
        return "intro"
    if any(k in phase_name for k in ["例题", "练习", "练一练", "分层练习", "课堂练习"]):
        return "example"
    if any(k in phase_name for k in ["游戏", "活动", "互动", "竞赛"]):
        return "example"
    if any(k in phase_name for k in ["总结", "小结", "回顾"]):
        return "summary_part"
    return "concept"


def extract_examples_from_phase(phase_paragraphs):
    # 从环节段落里识别多个例题
    examples = []
    current = None

    for para in phase_paragraphs:
        match = EXAMPLE_PATTERN.match(para.strip())
        if match:
            if current:
                examples.append(current)
            current = {"title": para.strip(), "paragraphs": []}
        else:
            if current:
                current["paragraphs"].append(para)

    if current:
        examples.append(current)

    return examples


CLEAN_OBJECTIVES = """以下是教案中的教学目标原文。请精简成 3-5 条学习目标。

【格式要求】每条目标输出为对象: {{"label": "5-12 字短标签", "detail": "完整的目标描述,≤25 字"}}
- label 是【名词主题词】(如"面积的定义"),不是动词(如"理解面积")
- detail 保留原教案的完整表述

原文:
{text}

只输出 JSON: {{"objectives": [{{"label": "面积的定义", "detail": "理解面积含义,区分面积与周长"}}, ...]}}"""

CLEAN_CONCEPT = """以下是教案中一个教学环节的原文,讲解某个概念或知识点。请把它精简成一页 PPT 内容。

原文:
{text}

提取字段:
- title: 概念的简短名称(≤10 字)
- key_points: 2-4 条要点,每条格式为 {{"label": "5-12 字短标签", "detail": "≤30 字详细描述"}}
  label 是名词主题词,不是动词;detail 保留原意
- is_emphasis: 是否本节重点(依据原文是否反复强调)
- memo: 可选,一句关键提示或公式(≤30 字)

只输出 JSON:
{{"title": "知识点名", "key_points": [{{"label": "短标签", "detail": "详细描述"}}], "is_emphasis": false, "memo": ""}}"""

CLEAN_INTRO = "以下是教案中的导入环节原文。请提取:\n- question: 老师向学生抛出的引导性问题(≤30字)\n- context: 情境描述(≤50字)\n\n原文:\n{text}\n\n只输出 JSON: {{\"question\": \"\", \"context\": \"\"}}"

CLEAN_EXAMPLE = """以下是教案中一道例题的原文。请提取:
- title: 例题标题
- problem: 题目内容
- steps: 解题步骤(3-5 条),每条格式为 {{"label": "5-12 字标签", "detail": "≤30 字具体步骤"}}
  label 描述这一步在做什么(如"写公式""代入数值""计算结果")
  detail 是具体的算式或操作
- answer: 最终答案

原文:
{text}

只输出 JSON:
{{"title": "例题1", "problem": "题目描述", "steps": [{{"label": "写公式", "detail": "S = 长 × 宽"}}], "answer": "40 cm²"}}"""

CLEAN_SUMMARY = """以下是教案中的总结回顾内容。请精简成 3-5 条回顾要点。

【格式】每条要点格式: {{"label": "5-12 字短标签", "detail": "≤25 字详细内容"}}
- label 是名词主题词
- detail 是具体内容(可以是公式或定义)

原文:
{text}

只输出 JSON: {{"recap": [{{"label": "长方形面积", "detail": "S = 长 × 宽"}}, ...]}}"""


def _to_label_detail_list(items):
    """规范化列表,确保每项都是 {label, detail} 格式"""
    if not isinstance(items, list):
        return []
    result = []
    for item in items:
        if isinstance(item, dict):
            label = str(item.get("label", "")).strip()
            detail = str(item.get("detail", "")).strip()
            if not label and detail:
                label = detail[:12]
            if not detail and label:
                detail = label
            if label or detail:
                result.append({"label": label, "detail": detail})
        elif isinstance(item, str) and item.strip():
            text = item.strip()
            result.append({"label": text[:12], "detail": text})
    return result


def clean_objectives(text):
    try:
        r = chat_json(CLEAN_OBJECTIVES.format(text=text))
        return _to_label_detail_list(r.get("objectives", []))
    except Exception:
        return []


def clean_concept(text):
    try:
        r = chat_json(CLEAN_CONCEPT.format(text=text))
        r["key_points"] = _to_label_detail_list(r.get("key_points", []))
        return r
    except Exception:
        return {"title": "知识点", "key_points": [], "is_emphasis": False, "memo": ""}


def clean_intro(text):
    try:
        return chat_json(CLEAN_INTRO.format(text=text))
    except Exception:
        return {"question": "", "context": ""}


def clean_example(text):
    try:
        r = chat_json(CLEAN_EXAMPLE.format(text=text))
        r["steps"] = _to_label_detail_list(r.get("steps", []))
        return r
    except Exception:
        return {"title": "例题", "problem": "", "steps": [], "answer": ""}


def clean_summary_recap(text):
    try:
        r = chat_json(CLEAN_SUMMARY.format(text=text))
        return _to_label_detail_list(r.get("recap", []))
    except Exception:
        return []


def parse_structured(docx_path):
    print("[标准教案解析器]")
    paragraphs = extract_paragraphs(docx_path)
    sections = split_into_sections(paragraphs)

    pages = []

    # 1. TITLE 页
    course_name = "未命名课程"
    grade = ""
    subtitle = ""

    for para in sections.get("meta", []):
        m = META_PATTERN.match(para.strip())
        if m:
            key, value = m.group(1), m.group(2).strip()
            if key == "课题":
                course_name = value
            elif key == "年级":
                grade = value
            elif key == "课时":
                subtitle = value

    if course_name == "未命名课程":
        for para in sections.get("meta", []):
            m = re.search(r'《(.+?)》', para)
            if m:
                course_name = m.group(1)
                break

    pages.append({
        "page_type": "title",
        "data": {
            "course_name": course_name,
            "subtitle": subtitle or grade,
            "grade": grade,
        }
    })
    print("  [+] TITLE:", course_name)

    # 2. OBJECTIVES 页
    obj_paras = sections.get("教学目标") or sections.get("学习目标") or []
    if obj_paras:
        obj_text = "\n".join(obj_paras)
        objectives = clean_objectives(obj_text)
        if objectives:
            pages.append({
                "page_type": "objectives",
                "data": {"objectives": objectives}
            })
            print("  [+] OBJECTIVES:", len(objectives), "条")

    # 3. 教学过程 -> 多个页面
    process_paras = sections.get("教学过程", [])
    summary_extras = []

    if process_paras:
        phases = split_process_by_phases(process_paras)
        print("  教学过程切出", len(phases), "个环节")

        for phase in phases:
            phase_text = "\n".join(phase["paragraphs"])
            ptype = classify_phase(phase["name"])

            if ptype == "intro":
                d = clean_intro(phase_text)
                pages.append({"page_type": "intro", "data": d})
                print("  [+] INTRO:", phase["name"])

            elif ptype == "concept":
                d = clean_concept(phase_text)
                pages.append({"page_type": "concept", "data": d})
                print("  [+] CONCEPT:", phase["name"])

            elif ptype == "example":
                examples = extract_examples_from_phase(phase["paragraphs"])
                if examples:
                    for ex in examples:
                        ex_text = ex["title"] + "\n" + "\n".join(ex["paragraphs"])
                        d = clean_example(ex_text)
                        pages.append({"page_type": "example", "data": d})
                        title_preview = (d.get("title") or "")[:30]
                        print("  [+] EXAMPLE:", title_preview)
                else:
                    d = clean_example(phase_text)
                    pages.append({"page_type": "example", "data": d})
                    print("  [+] EXAMPLE:", phase["name"])

            elif ptype == "summary_part":
                summary_extras.append(phase_text)
                print("  (并入 SUMMARY):", phase["name"])

    # 4. SUMMARY 页
    homework_paras = sections.get("课后作业") or []
    homework_text = "\n".join(homework_paras)

    if summary_extras:
        recap_source = "\n".join(summary_extras)
    else:
        recap_source = "\n".join(sections.get("教学目标", []))

    recap = clean_summary_recap(recap_source) if recap_source else []

    pages.append({
        "page_type": "summary",
        "data": {
            "recap": recap,
            "homework": homework_text[:200] if homework_text else "完成相关练习"
        }
    })
    print("  [+] SUMMARY:", len(recap), "条回顾")

    return {"pages": pages}


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    import sys

    if len(sys.argv) < 2:
        print("用法: python3 -m app.services.structured_parser <教案docx>")
        sys.exit(1)

    docx_path = sys.argv[1]

    print("解析标准教案:", docx_path)
    print("=" * 60)

    outline = parse_structured(docx_path)

    print()
    print("=" * 60)
    print("完成: 共", len(outline["pages"]), "页")
    print("=" * 60)

    for i, p in enumerate(outline["pages"], 1):
        print()
        print("[" + str(i) + "]", p["page_type"].upper())
        for k, v in p["data"].items():
            if isinstance(v, list):
                print("    ", k + ":")
                for item in v:
                    print("       -", item)
            elif isinstance(v, bool):
                print("    ", k + ":", v)
            elif v:
                print("    ", k + ":", v)
