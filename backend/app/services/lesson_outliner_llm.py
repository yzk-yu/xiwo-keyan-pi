"""教案结构化解析器(标签+详情格式)

负责: 把教案 docx 转换成"虚拟 PPT 大纲"
每个列表项现在是 {"label": 短标签, "detail": 详细内容}
"""
import json
from app.services.llm_client import chat_json
from app.services.lesson_parser import extract_paragraphs


OUTLINE_PROMPT = """你是一位资深的中小学教研专家。请把下面这份教案,转化成一份"虚拟微课大纲"。

【教案全文】
{lesson_text}

【生成规则】

请根据教案内容,组织成一系列页面。每页有一个 page_type 和对应的 data。

1. 必须有且只有 1 个 title 页 (第一页)
2. 必须有且只有 1 个 summary 页 (最后一页)
3. 中间页根据教案内容动态组织:objectives → intro → 多个 concept → 多个 example
4. 总页数控制在 6-12 页
5. 每页必须有实质内容

【重要格式约定】

所有"列表型字段"必须是【对象数组】,每项含 label 和 detail:
- label: 5-12 字的【短标签/主题词】(老师扫一眼能秒懂这一条讲什么)
- detail: 完整的描述/句子(原本的内容)

短标签写法:
  ✓ 好的: "面积的定义" / "长方形面积公式" / "面积单位换算"
  ✗ 不好的: "理解面积含义" / "掌握公式" (这是动词,不是名词主题)

【6 种 page_type 及 data 结构】

1. title (标题页) - 必须 1 个
   data: {{
     "course_name": "课题名",
     "subtitle": "副标题/年级/课时",
     "grade": "年级"
   }}

2. objectives (学习目标页) - 0-1 个
   data: {{
     "objectives": [
       {{"label": "面积的定义", "detail": "理解面积含义,区分面积与周长"}},
       {{"label": "面积单位认识", "detail": "认识常用面积单位,能合理选择"}},
       {{"label": "长方形面积公式", "detail": "掌握长方形、正方形面积公式"}}
     ]
   }}

3. intro (情境导入页) - 0-1 个
   data: {{
     "question": "用一句话抛出引导性问题",
     "context": "1-2 句情境描述"
   }}
   注: intro 的 question 和 context 是单个文本,不需要 label-detail 拆分

4. concept (核心概念/知识点页) - 1-5 个
   data: {{
     "title": "知识点名称(简短)",
     "key_points": [
       {{"label": "公式定义", "detail": "面积 = 长 × 宽"}},
       {{"label": "字母表示", "detail": "S = a × b"}},
       {{"label": "单位要求", "detail": "答案要写平方厘米"}}
     ],
     "is_emphasis": true/false,
     "memo": "(可选)关键提示或公式"
   }}

5. example (例题/练习页) - 0-3 个
   data: {{
     "title": "例题标题",
     "problem": "题目描述",
     "steps": [
       {{"label": "确定公式", "detail": "面积 = 长 × 宽"}},
       {{"label": "代入数值", "detail": "8 × 5 = 40"}},
       {{"label": "写出单位", "detail": "40 平方厘米"}}
     ],
     "answer": "最终答案"
   }}

6. summary (总结页) - 必须 1 个
   data: {{
     "recap": [
       {{"label": "面积的定义", "detail": "物体表面或封闭图形的大小"}},
       {{"label": "长方形面积", "detail": "S = 长 × 宽"}},
       {{"label": "正方形面积", "detail": "S = 边长 × 边长"}}
     ],
     "homework": "课后作业内容"
   }}

【输出格式】

严格 JSON,不要任何其他内容:
{{
  "pages": [
    {{"page_type": "title", "data": {{...}}}},
    {{"page_type": "objectives", "data": {{...}}}},
    ...
  ]
}}

【关键要求】

- 内容必须来自教案原文
- label 是【名词主题词】,不是动词("面积的定义"而非"理解面积")
- detail 保留原教案的完整表述
- label 控制在 5-12 字,detail 不超过 30 字
- 同一概念在不同页出现时,label 加场景修饰: "长方形面积公式 -- 例题应用"
"""


def _validate_label_detail_list(lst):
    """验证并规范化"对象数组"字段
    
    输入可能是:
        - 新格式: [{"label": "...", "detail": "..."}]
        - 旧格式: ["xxx", "yyy"] (AI 可能不听话)
        - 混合格式
    
    统一规范成: [{"label": "...", "detail": "..."}]
    """
    if not isinstance(lst, list):
        return []
    
    result = []
    for item in lst:
        if isinstance(item, dict):
            label = str(item.get("label", "")).strip()
            detail = str(item.get("detail", "")).strip()
            if not label and detail:
                # 只有 detail 没 label, 用 detail 前 12 字当 label
                label = detail[:12]
            if not detail and label:
                detail = label
            if label or detail:
                result.append({"label": label, "detail": detail})
        elif isinstance(item, str) and item.strip():
            # 旧格式: 字符串
            text = item.strip()
            label = text[:12]
            detail = text
            result.append({"label": label, "detail": detail})
    
    return result


def _normalize_page(page):
    """规范化单页数据(确保列表字段都是 label-detail 格式)"""
    page_type = page.get("page_type")
    data = page.get("data", {})
    
    if not isinstance(data, dict):
        return None
    
    # 规范化 objectives
    if page_type == "objectives" and "objectives" in data:
        data["objectives"] = _validate_label_detail_list(data["objectives"])
    
    # 规范化 concept 的 key_points
    if page_type == "concept" and "key_points" in data:
        data["key_points"] = _validate_label_detail_list(data["key_points"])
    
    # 规范化 example 的 steps
    if page_type == "example" and "steps" in data:
        data["steps"] = _validate_label_detail_list(data["steps"])
    
    # 规范化 summary 的 recap
    if page_type == "summary" and "recap" in data:
        data["recap"] = _validate_label_detail_list(data["recap"])
    
    return {"page_type": page_type, "data": data}


def build_outline_llm(lesson_docx_path):
    """从教案 docx 生成虚拟 PPT 大纲(标签+详情格式)"""
    paragraphs = extract_paragraphs(lesson_docx_path)
    lesson_text = "\n".join(paragraphs)

    if len(lesson_text) > 8000:
        lesson_text = lesson_text[:8000] + "\n\n(教案后续内容已截断)"

    prompt = OUTLINE_PROMPT.format(lesson_text=lesson_text)

    try:
        result = chat_json(prompt)
        pages = result.get("pages", [])

        clean_pages = []
        for p in pages:
            if not isinstance(p, dict):
                continue
            page_type = p.get("page_type")
            if not page_type:
                continue
            normalized = _normalize_page(p)
            if normalized:
                clean_pages.append(normalized)

        return {"pages": clean_pages}
    except Exception as e:
        print(f"WARN 大纲生成失败: {e}")
        return {"pages": []}


def print_outline(outline):
    """打印大纲(调试用)"""
    pages = outline.get("pages", [])
    print(f"共 {len(pages)} 页")
    print()
    for i, p in enumerate(pages, 1):
        print(f"[{i}] {p['page_type'].upper()}")
        data = p["data"]
        for key, value in data.items():
            if isinstance(value, list):
                print(f"     {key}:")
                for item in value:
                    if isinstance(item, dict):
                        label = item.get("label", "")
                        detail = item.get("detail", "")
                        print(f"       - [{label}] {detail}")
                    else:
                        print(f"       - {item}")
            elif isinstance(value, bool):
                print(f"     {key}: {value}")
            elif value:
                print(f"     {key}: {value}")
        print()


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()

    import sys
    if len(sys.argv) < 2:
        print("用法: python3 -m app.services.lesson_outliner_llm <教案docx>")
        sys.exit(1)

    docx_path = sys.argv[1]
    print(f"解析教案并生成虚拟大纲: {docx_path}")
    print("=" * 60)

    outline = build_outline_llm(docx_path)

    if not outline["pages"]:
        print("ERROR 大纲生成失败")
        sys.exit(1)

    print()
    print_outline(outline)
