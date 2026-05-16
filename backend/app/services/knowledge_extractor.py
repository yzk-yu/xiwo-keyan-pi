"""知识点提取(支持多模型评分 + 跨页场景区分)

工作流:
1. 3 个模型并行提取知识点(DeepSeek / 通义 / Kimi)
2. 评委模型(DeepSeek)合并相似项 + 打分
3. 按总分排序,取 top-N
4. 全局过滤限制 is_key 数量

跨页场景区分:
- 首次出现的概念: 简洁标签(如"长方形面积公式")
- 重复出现的概念: 加场景修饰(如"长方形面积公式 -- 组合图形")
- 重点页: 独立精炼标签(不强行套格式)
"""
import json
import concurrent.futures
from app.services.llm_client import chat_json


# ========== 单模型提取 Prompt ==========
EXTRACT_PROMPT = """你是一位严谨的中小学教研专家。请从下面这一页 PPT 的文字中,提取该页【实际讲解】的知识点。

PPT 第 {index} 页内容:
---
{text}
---

{seen_context}

【严格规则】(必须遵守):

1. 只提取 PPT 文字中【已经实际讲解或定义】的知识点,不要"脑补"
2. 标题页/封面页/目录页/过渡页/单纯的练习题页 -> 返回空列表
3. 知识点必须是"具体的概念或方法",不是教学活动、不是练习题
4. 每页通常 0-3 个知识点,不要凑数

5. 【关键格式】每个知识点的 text 必须遵循以下规则:

   场景 A: 这个概念在【前面页没有出现过】(首次出现)
   → 用简洁标签 5-12 字
   ✓ "长方形面积公式" / "面积的定义" / "面积单位 cm²"

   场景 B: 这个概念在【前面页已经出现过】(重复)
   → 用"父概念 -- 本页场景"格式,体现这一页和前面的区别
   ✓ "长方形面积公式 -- 基础应用"
   ✓ "长方形面积公式 -- 组合图形"
   ✓ "长方形面积公式 -- 逆向求宽度"
   ✓ "长方形面积公式 -- 复习总结"
   子场景词控制在 4-8 字,体现教学环节(应用/练习/换算/组合/逆向/复习/...)

   场景 C: 是核心重点(is_key=true)
   → 用独立精炼标签,不强行套"父概念 -- "格式
   ✓ "面积单位换算口诀" (重点知识本身就值得单独命名)
   ✓ "长方形面积公式 S=a×b" (公式作为重点,直接显示)

6. evidence 字段填具体原文 (5-15 字)
7. 每个知识点必须能在 PPT 原文找到对应内容

【是否重点 (is_key) - 极严格规则】:

★ 黑名单(is_key=false):
- 定义类、对比类、方法类、应用类
- 辅助说明、铺垫、总结、回顾、过渡

★ 白名单(只有这两类才是 is_key=true):
1. 【公式】明确写出"= xxx"形式的核心公式 (S=长×宽)
2. 【必背单位/常数】学生必须记住的(cm², π=3.14)

★ 强制配额:
- 单页 is_key=true 最多 1 个
- 不确定时默认 is_key=false

【输出格式】 JSON:
{{
  "knowledge_points": [
    {{
      "text": "短标签(按上面 5 条规则)",
      "is_key": true/false,
      "evidence": "原文片段(5-15字)"
    }}
  ]
}}

如果是标题/过渡/纯练习题页,直接输出 {{"knowledge_points": []}}"""


# ========== 评委 Prompt(对 3 模型结果打分) ==========
JUDGE_PROMPT = """你是一位资深教研专家,需要从 3 个候选 AI 提取的知识点列表中,筛选出最优质的最终结果。

==== 这页 PPT 的原始内容 ====
{text}

{seen_context}

==== 候选 1 (DeepSeek) ====
{candidate_a}

==== 候选 2 (通义千问) ====
{candidate_b}

==== 候选 3 (Kimi) ====
{candidate_c}

==== 你的任务 ====

1. **合并相似项**: 把语义重复的项合并

2. **修正标签格式**: 根据规则调整 text:
   - 如果这个概念在【前面页已出现】(看上面的"前面已讲过"列表)
     → 改成 "父概念 -- 本页场景" 格式
     例: "长方形面积公式" + 这页是讲组合图形 → "长方形面积公式 -- 组合图形"
   - 如果是首次出现 → 保持简洁
   - 如果是重点(is_key=true) → 独立精炼标签,不强行套"--"格式

3. **逐条打分**(每条 0-10 分):
   - accuracy: 准确性
   - teaching_value: 教学价值
   - specificity: 具体性

4. **判断 is_key**:
   - 只有"明确公式(含=号)"或"必背单位/常数"才算重点
   - 单页 is_key=true 最多 1 个

5. **去除低分项**: total < 18 的项丢弃

6. **按总分排序**,输出前 3 名

==== 输出格式 ====
严格 JSON:
{{
  "consolidated": [
    {{
      "text": "标签(按格式规则)",
      "is_key": true/false,
      "scores": {{"accuracy": 0-10, "teaching_value": 0-10, "specificity": 0-10}},
      "total": 0-30,
      "evidence": "原文片段",
      "sources": ["A", "B", "C"]
    }}
  ]
}}

如果这页没有有价值知识点,输出 {{"consolidated": []}}"""


def _build_seen_context(seen_concepts: list) -> str:
    """构建"前面已讲过"的上下文字符串"""
    if not seen_concepts:
        return ""
    items = "、".join(seen_concepts[:15])  # 最多列 15 个,避免 Prompt 过长
    return f"""【前面页已讲过的核心概念】(如果本页讲到同样概念,标签要加场景修饰):
{items}
"""


def _extract_with_provider(slide_index: int, slide_text: str, 
                           seen_concepts: list, provider: str) -> list:
    """用单个 provider 提取知识点"""
    if not slide_text or len(slide_text.strip()) < 5:
        return []

    prompt = EXTRACT_PROMPT.format(
        index=slide_index + 1,
        text=slide_text,
        seen_context=_build_seen_context(seen_concepts),
    )

    try:
        result = chat_json(prompt, provider=provider)
        kps = result.get("knowledge_points", [])
        clean = []
        for kp in kps:
            if isinstance(kp, dict) and kp.get("text"):
                clean.append({
                    "text": str(kp["text"]).strip(),
                    "is_key": bool(kp.get("is_key", False)),
                    "evidence": str(kp.get("evidence", "")).strip()
                })
        return clean
    except Exception as e:
        print(f"  WARN 第 {slide_index + 1} 页 {provider} 提取失败: {e}")
        return []


def _format_candidate(kps: list) -> str:
    """把候选列表格式化"""
    if not kps:
        return "(无)"
    lines = []
    for i, kp in enumerate(kps, 1):
        flag = "[重点]" if kp.get("is_key") else "[一般]"
        lines.append(f"  {i}. {flag} {kp['text']}  (依据: {kp.get('evidence', '')})")
    return "\n".join(lines)


def _extract_parent_concept(text: str) -> str:
    """从标签中提取父概念(去掉" -- 场景"部分)
    
    例:
      "长方形面积公式 -- 组合图形" -> "长方形面积公式"
      "面积的定义"               -> "面积的定义"
    """
    if " -- " in text:
        return text.split(" -- ")[0].strip()
    return text.strip()


def extract_knowledge_points(slide_index: int, slide_text: str,
                             seen_concepts: list = None) -> list:
    """提取单页知识点(多模型评分版 + 跨页场景区分)
    
    参数:
        slide_index: 0-based 页号
        slide_text: 该页 PPT 文字
        seen_concepts: 前面页已经出现过的"父概念"列表(用于场景区分)
    """
    if not slide_text or len(slide_text.strip()) < 5:
        return []
    
    seen_concepts = seen_concepts or []

    # ---------- 第 1 步: 并发调用 3 个模型 ----------
    candidates = {"deepseek": [], "qwen": [], "moonshot": []}
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        futures = {
            executor.submit(_extract_with_provider, slide_index, slide_text, 
                          seen_concepts, p): p
            for p in candidates.keys()
        }
        for future in concurrent.futures.as_completed(futures, timeout=90):
            provider = futures[future]
            try:
                candidates[provider] = future.result()
            except Exception as e:
                print(f"  WARN {provider} 超时或失败: {e}")
                candidates[provider] = []

    print(f"  [第 {slide_index + 1} 页] 3 模型候选: "
          f"DeepSeek={len(candidates['deepseek'])} "
          f"通义={len(candidates['qwen'])} "
          f"Kimi={len(candidates['moonshot'])}")

    total = sum(len(v) for v in candidates.values())
    if total == 0:
        return []

    # 如果只有 1 个模型有结果,直接用
    non_empty = [v for v in candidates.values() if v]
    if len(non_empty) == 1:
        kps = non_empty[0]
        key_count = sum(1 for kp in kps if kp.get("is_key"))
        if key_count > 1:
            found = False
            for kp in kps:
                if kp.get("is_key"):
                    if found:
                        kp["is_key"] = False
                    else:
                        found = True
        return kps[:3]

    # ---------- 第 2 步: 评委模型合并打分 ----------
    judge_prompt = JUDGE_PROMPT.format(
        text=slide_text,
        seen_context=_build_seen_context(seen_concepts),
        candidate_a=_format_candidate(candidates["deepseek"]),
        candidate_b=_format_candidate(candidates["qwen"]),
        candidate_c=_format_candidate(candidates["moonshot"]),
    )

    try:
        judge_result = chat_json(judge_prompt, provider="deepseek")
        consolidated = judge_result.get("consolidated", [])
    except Exception as e:
        print(f"  WARN 第 {slide_index + 1} 页评委失败,回退: {e}")
        return candidates["deepseek"][:3] if candidates["deepseek"] else []

    # ---------- 第 3 步: 后处理 ----------
    final = []
    for item in consolidated:
        if not isinstance(item, dict) or not item.get("text"):
            continue
        final.append({
            "text": str(item["text"]).strip(),
            "is_key": bool(item.get("is_key", False)),
            "evidence": str(item.get("evidence", "")).strip(),
            "scores": item.get("scores", {}),
            "total": item.get("total", 0),
            "sources": item.get("sources", []),
        })

    final.sort(key=lambda x: -x.get("total", 0))
    final = final[:3]
    
    # 单页 is_key 最多 1 个
    key_count = sum(1 for kp in final if kp.get("is_key"))
    if key_count > 1:
        found = False
        for kp in final:
            if kp.get("is_key"):
                if found:
                    kp["is_key"] = False
                else:
                    found = True

    if final:
        scores_summary = " ".join([
            f"{kp['text'][:8]}({kp.get('total', 0)})"
            for kp in final
        ])
        print(f"    评委打分: {scores_summary}")

    return final


def extract_all_slides(slides: list) -> list:
    """批量提取所有页知识点(跨页传递 seen_concepts)
    
    参数:
        slides: 解析后的 slides 列表,每项有 "index" 和 "extracted_text"
    
    返回:
        修改后的 slides(in-place 也修改),每页有 "knowledge_points"
    """
    seen_concepts = []
    
    for slide in slides:
        kps = extract_knowledge_points(
            slide["index"], 
            slide["extracted_text"],
            seen_concepts=seen_concepts,
        )
        slide["knowledge_points"] = kps
        
        # 累计本页的"父概念"到 seen 列表(供下一页使用)
        for kp in kps:
            parent = _extract_parent_concept(kp["text"])
            if parent and parent not in seen_concepts:
                seen_concepts.append(parent)
    
    return slides


def filter_global_emphasis(slides, max_emphasis=3):
    """全局后处理: 限制整节课 is_key=true 的页数 <= max_emphasis"""
    candidates = []
    for slide in slides:
        kps = slide.get("knowledge_points") or []
        has_key = any(kp.get("is_key") for kp in kps)
        if not has_key:
            continue
        score = 0
        for kp in kps:
            if not kp.get("is_key"):
                continue
            text = kp.get("text", "")
            if "公式" in text or "=" in text:
                score += 3
            if "单位" in text:
                score += 2
            if "换算" in text:
                score += 2
            if len(text) <= 8:
                score += 1
        candidates.append((slide["index"], score))

    candidates.sort(key=lambda x: -x[1])
    keep_indices = {idx for idx, _ in candidates[:max_emphasis]}
    
    for slide in slides:
        if slide["index"] not in keep_indices:
            for kp in slide.get("knowledge_points") or []:
                kp["is_key"] = False

    return slides
