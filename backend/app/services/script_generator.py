"""讲稿生成模块 (升级版)

支持两种模式:
1. PPT-only: 只基于 PPT 文字 + 知识点生成讲稿
2. PPT + 教案: 基于 PPT 文字 + 知识点 + 教案 RAG 检索片段生成讲稿
   → 让 AI 用上老师自己的备课语言
"""
from app.services.llm_client import chat


SCRIPT_PROMPT_BASIC = """你是一位经验丰富的中小学教师,正在录制微课视频。请为下面这一页 PPT 生成讲解稿。

【PPT 文字内容】
---
{text}
---

【本页核心知识点】
{kp_list}

【讲稿要求】

1. 风格自然口语化,像真人老师在讲课,不要用"本节课将探讨"这种书面腔
2. 用"我们""大家""同学们"等称呼,让人感觉是在对学生说话
3. 必须涵盖所有列出的知识点;标有"重点"的知识点要讲得详细一些
4. 只讲 PPT 文字里实际有的内容,不要自由发挥、不要补充 PPT 没提到的知识
5. 长度控制在 30-60 秒可以读完(约 100-180 字)
6. 如果本页没有知识点(可能是标题页、过渡页、练习题页),讲稿可以简短(20-50 字),只做承接或引导
7. 不要使用"接下来""下面""下一页"这种引到后续页面的词,因为每页讲稿是独立录制的
8. 【重要】如果本页内容包含练习题、判断题、提问、互动游戏、思考问题,必须在题目念完之后插入【停顿N秒】标记,让学生有时间思考。具体规则:
   - 简单判断题/选择题: 念完题后插入 [停顿8秒]
   - 计算题: 念完题后插入 [停顿10秒]
   - 复杂题/多步骤题: 念完题后插入 [停顿15秒]
   - 公布答案前用过渡语,如"好,我们一起来看看""算好了吗,正确答案是"
   - 如有多道题,每道题之间都要有停顿,可用"看下一题"连接
   - 互动游戏: 在每个任务卡题目后插入 [停顿8秒]

【严禁】

- 不要输出"讲稿:""第X页:"这类前缀
- 不要使用 Markdown 格式(如**加粗**、#标题)
- 不要使用括号补充说明(如"(指着图)")
- 直接输出可以被朗读出来的文字

请直接输出讲稿,不要任何前后说明。
"""


SCRIPT_PROMPT_WITH_LESSON = """你是一位经验丰富的中小学教师,正在录制微课视频。请为下面这一页 PPT 生成讲解稿。

【PPT 文字内容】
---
{text}
---

【本页核心知识点】
{kp_list}

【教师备课参考资料】(从老师的教案中检索到的相关段落)

{lesson_context}

【讲稿要求】

1. 风格自然口语化,像真人老师在讲课,不要用"本节课将探讨"这种书面腔
2. 用"我们""大家""同学们"等称呼,让人感觉是在对学生说话
3. 必须涵盖所有列出的知识点;标有"重点"的知识点要讲得详细一些
4. **优先使用教师备课参考资料中的措辞、例子和教学心得**——这是老师自己的教学语言,要尽量保留
5. 比如教案中有"6 × 4 是因为每行 6 个、4 行就是 4 个 6 相加"这样的解释,讲稿里要用类似的说法
6. 比如教案中有易错点提醒("千万别搞混""一定要写 cm²"),讲稿里也要保留这些提醒
7. 长度控制在 30-90 秒可以读完(约 100-250 字)——有教案参考时可以稍长一些;练习页/游戏页因为有停顿,字数可不计停顿
8. 不要使用"接下来""下面""下一页"这种引到后续页面的词
9. 【重要】如果本页内容包含练习题、判断题、提问、互动游戏、思考问题,必须在题目念完之后插入【停顿N秒】标记,让学生有时间思考。具体规则:
   - 简单判断题/选择题: 念完题后插入 [停顿8秒]
   - 计算题: 念完题后插入 [停顿10秒]
   - 复杂题/多步骤题: 念完题后插入 [停顿15秒]
   - 公布答案前用过渡语,如"好,我们一起来看看""算好了吗,正确答案是"
   - 如有多道题,每道题之间都要有停顿,可用"看下一题"连接
   - 互动游戏: 在每个任务卡题目后插入 [停顿8秒]
   - 教案中如果有"停顿""让学生思考""等学生回答"等指令,严格遵循

【严禁】

- 不要引入 PPT 和教案参考资料之外的新知识点
- 不要输出"讲稿:""第X页:"这类前缀
- 不要使用 Markdown 格式
- 直接输出可以被朗读出来的文字

请直接输出讲稿,不要任何前后说明。
"""


def generate_script(slide_text, knowledge_points, lesson_chunks=None):
    """为一页 PPT 生成讲稿

    参数:
        slide_text: 这一页的 PPT 文字
        knowledge_points: 知识点列表,每个是 {"text": "...", "is_key": True/False}
        lesson_chunks: (可选) 从教案检索到的相关片段列表
                       每个是 {"id": "lc_X", "text": "...", "score": 0.xx}
                       如果传入,会启用"教案锚点"模式

    返回:
        讲稿字符串
    """
    if not slide_text or not slide_text.strip():
        return ""

    # 格式化知识点
    if knowledge_points:
        kp_lines = []
        for kp in knowledge_points:
            marker = "[重点] " if kp.get("is_key") else "      "
            kp_lines.append(marker + kp["text"])
        kp_list = "\n".join(kp_lines)
    else:
        kp_list = "(本页无明确知识点,可能是标题页/过渡页/练习页,讲稿可以简短)"

    # 判断用哪个 Prompt
    if lesson_chunks:
        # 教案锚点模式: 把检索到的教案片段加入 Prompt
        lesson_lines = []
        for i, chunk in enumerate(lesson_chunks, 1):
            lesson_lines.append(f"--- 教案片段 {i} (相关度 {chunk.get('score', 0)}) ---")
            lesson_lines.append(chunk["text"])
            lesson_lines.append("")
        lesson_context = "\n".join(lesson_lines)

        prompt = SCRIPT_PROMPT_WITH_LESSON.format(
            text=slide_text,
            kp_list=kp_list,
            lesson_context=lesson_context
        )
    else:
        # 基础模式: 只用 PPT 内容
        prompt = SCRIPT_PROMPT_BASIC.format(text=slide_text, kp_list=kp_list)

    try:
        script = chat(prompt)
        return script.strip()
    except Exception as e:
        print("WARN 讲稿生成失败:", e)
        return ""


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()

    # 测试: 用 PPT 第 3 页 + 教案 RAG
    from app.services.lesson_parser import parse_lesson
    from app.services.lesson_retriever import build_index

    test_text = "什么是面积?\n面积是物体表面或封闭图形的大小。\n周长:一圈边线的长度\n面积:里面铺满的大小\n判断:下面两句话哪个说的是面积?\nA. 给相框贴一圈彩带,要看边线长度。\nB. 给桌面铺保护膜,要看桌面有多大。"

    test_kps = [
        {"text": "面积是物体表面或封闭图形的大小", "is_key": True},
        {"text": "周长是一圈边线的长度", "is_key": False}
    ]

    print("=" * 60)
    print("测试 A: 仅 PPT 模式(无教案)")
    print("=" * 60)
    script_a = generate_script(test_text, test_kps)
    print(script_a)
    print()
    print(f"字数: {len(script_a)}")
    print()

    print("=" * 60)
    print("测试 B: PPT + 教案 RAG 模式")
    print("=" * 60)

    print("加载教案并检索...")
    chunks = parse_lesson("examples/test_lesson.docx")
    index = build_index(chunks)
    lesson_chunks = index.search(test_text, top_k=3)
    print(f"找到 {len(lesson_chunks)} 个相关教案片段")
    for c in lesson_chunks:
        print(f"  - {c['id']} (相似度 {c['score']})")
    print()

    print("生成讲稿...")
    script_b = generate_script(test_text, test_kps, lesson_chunks=lesson_chunks)
    print(script_b)
    print()
    print(f"字数: {len(script_b)}")
    print()

    print("=" * 60)
    print("对比 (看 B 是否用了老师备课的措辞和例子)")
    print("=" * 60)
