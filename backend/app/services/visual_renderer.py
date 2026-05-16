"""HTML 视觉渲染器

输入: 一个虚拟页面 (page_type + data) 和上下文信息
输出: 渲染好的 PNG 图片

使用 Playwright + Chromium 渲染 HTML 模板。
"""
import asyncio
import html as html_lib
from pathlib import Path
from playwright.async_api import async_playwright


BASE_TEMPLATE_PATH = "app/templates/visual/base.html"


def esc(text):
    """HTML 转义,防止特殊字符破坏布局"""
    if text is None:
        return ""
    return html_lib.escape(str(text))


# ========== 页面类型的 HTML 模板 ==========

def render_title(data, page_no, total, course_name):
    """标题页"""
    course = esc(data.get("course_name", "未命名课程"))
    subtitle = esc(data.get("subtitle", ""))
    grade = esc(data.get("grade", ""))

    return f"""
<div style="flex: 1; display: flex; flex-direction: column; justify-content: center; align-items: flex-start;">

  <div style="display: inline-flex; align-items: center; gap: 14px; padding: 12px 24px; background: var(--primary-light); border-radius: 100px; margin-bottom: 56px;">
    <span style="width: 8px; height: 8px; border-radius: 50%; background: var(--primary);"></span>
    <span style="font-size: 26px; color: var(--primary); font-weight: 600; letter-spacing: 1px;">微课</span>
  </div>

  <h1 style="font-size: 136px; font-weight: 700; color: var(--text-dark); line-height: 1.05; margin-bottom: 32px; letter-spacing: -2px;">
    {course}
  </h1>

  <div style="display: flex; align-items: center; gap: 24px; margin-top: 16px;">
    <div style="width: 80px; height: 5px; background: var(--accent); border-radius: 100px;"></div>
    <span style="font-size: 36px; color: var(--text-mid); font-weight: 400;">{subtitle if subtitle else grade}</span>
  </div>

</div>
"""


def render_objectives(data, page_no, total, course_name):
    """学习目标页"""
    objectives = data.get("objectives", [])

    items_html = ""
    for i, obj in enumerate(objectives, 1):
        items_html += f"""
    <div style="display: flex; gap: 24px; align-items: flex-start; padding: 24px 0;">
      <div style="flex-shrink: 0; width: 52px; height: 52px; background: linear-gradient(135deg, var(--primary), #5C7CFA); color: white; border-radius: 14px; display: flex; align-items: center; justify-content: center; font-size: 26px; font-weight: 700; box-shadow: 0 4px 12px rgba(59, 91, 219, 0.25);">{i}</div>
      <p style="font-size: 38px; color: var(--text-dark); line-height: 1.5; font-weight: 500; padding-top: 6px;">{esc(obj)}</p>
    </div>
"""

    return f"""
<span class="page-type-label">&#x1F3AF; 学习目标</span>

<h1 style="font-size: 80px; font-weight: 700; color: var(--text-dark); line-height: 1.1; margin-bottom: 16px; letter-spacing: -1px;">
  本节课你将学会
</h1>

<p style="font-size: 30px; color: var(--text-light); margin-bottom: 56px;">
  让我们一起达成这些目标
</p>

<div style="display: flex; flex-direction: column;">
{items_html}
</div>
"""


def render_intro(data, page_no, total, course_name):
    """导入页"""
    question = esc(data.get("question", ""))
    context = esc(data.get("context", ""))

    return f"""
<span class="page-type-label">&#x1F4AC; 课堂导入</span>

<div style="flex: 1; display: flex; flex-direction: column; justify-content: center;">

  <div style="font-size: 52px; color: var(--accent); font-weight: 700; margin-bottom: 24px; letter-spacing: 4px;">想一想 ?</div>

  <h1 style="font-size: 72px; font-weight: 700; color: var(--text-dark); line-height: 1.3; margin-bottom: 60px; letter-spacing: -1px;">
    {question}
  </h1>

  <div style="background: var(--bg-soft); border-radius: 24px; padding: 40px 48px; max-width: 1400px;">
    <p style="font-size: 32px; color: var(--text-mid); line-height: 1.6;">
      {context}
    </p>
  </div>

</div>
"""


def render_concept(data, page_no, total, course_name):
    """知识点页 (重点页有特殊视觉强化 + 动效 class)"""
    title = esc(data.get("title", "知识点"))
    key_points = data.get("key_points", [])
    is_emphasis = data.get("is_emphasis", False)
    memo = esc(data.get("memo", ""))

    # 重点页的整体视觉强化
    page_type_label_text = "&#x2B50; 重点知识" if is_emphasis else "&#x1F4A1; 核心知识点"
    page_type_label_style = "background: var(--accent-light); color: var(--accent);" if is_emphasis else ""

    # 重点页给每个编号项加上 anim-item class (用于动效)
    item_class = "anim-item" if is_emphasis else ""

    points_html = ""
    for i, point in enumerate(key_points, 1):
        points_html += f"""
    <div class="{item_class}" style="display: flex; gap: 28px; align-items: center; padding: 20px 0;">
      <div style="flex-shrink: 0; width: 48px; height: 48px; background: var(--primary); color: white; border-radius: 14px; display: flex; align-items: center; justify-content: center; font-size: 24px; font-weight: 700;">{i}</div>
      <p style="font-size: 36px; color: var(--text-dark); line-height: 1.5; font-weight: 500;">{esc(point)}</p>
    </div>
"""

    memo_html = ""
    if memo:
        label = "&#x2B50; 重点" if is_emphasis else "&#x1F4DD; 提示"
        bg_color = "var(--accent-light)" if is_emphasis else "var(--primary-light)"
        text_color = "var(--accent)" if is_emphasis else "var(--primary)"
        border_color = "var(--accent)" if is_emphasis else "var(--primary)"

        # 重点 memo 卡片加 emphasis-memo class (光晕动效)
        memo_class = "emphasis-memo" if is_emphasis else ""
        # 公式部分加 formula-pop class (弹出动效)
        formula_class = "formula-pop" if is_emphasis else ""

        memo_html = f"""
<div class="{memo_class}" style="background: {bg_color}; border-left: 6px solid {border_color}; padding: 32px 40px; border-radius: 20px; margin-top: 32px;">
  <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 12px;">
    <span style="font-size: 24px; color: {text_color}; font-weight: 700; letter-spacing: 1px;">{label}</span>
  </div>
  <p class="{formula_class}" style="font-size: 40px; font-weight: 700; color: var(--text-dark); font-family: Inter, 'Noto Sans SC', sans-serif; letter-spacing: -0.5px; line-height: 1.3;">
    {memo}
  </p>
</div>
"""

    emphasis_badge = ""
    if is_emphasis:
        emphasis_badge = '<span style="display: inline-block; padding: 6px 16px; background: var(--accent-light); color: var(--accent); border-radius: 100px; font-size: 22px; font-weight: 600; margin-left: 16px; vertical-align: middle;">本节重点</span>'

    emphasis_stripe = '<div class="emphasis-stripe"></div>' if is_emphasis else ""

    return f"""
{emphasis_stripe}
<span class="page-type-label" style="{page_type_label_style}">{page_type_label_text}</span>

<h1 style="font-size: 80px; font-weight: 700; color: var(--text-dark); line-height: 1.1; margin-bottom: 56px; letter-spacing: -1px;">
  {title}{emphasis_badge}
</h1>

<div style="display: flex; flex-direction: column; flex: 1;">
{points_html}
{memo_html}
</div>
"""


def render_example(data, page_no, total, course_name):
    """例题页"""
    title = esc(data.get("title", "例题"))
    problem = esc(data.get("problem", ""))
    steps = data.get("steps", [])
    answer = esc(data.get("answer", ""))

    # 步骤太长就截断
    if len(problem) > 100:
        problem = problem[:97] + "..."

    steps_html = ""
    for i, step in enumerate(steps[:4], 1):  # 最多显示 4 步
        step_text = esc(step)
        if len(step_text) > 80:
            step_text = step_text[:77] + "..."
        steps_html += f"""
    <div style="display: flex; gap: 20px; align-items: flex-start;">
      <div style="flex-shrink: 0; width: 36px; height: 36px; background: white; border: 2px solid var(--primary); color: var(--primary); border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 20px; font-weight: 700; margin-top: 4px;">{i}</div>
      <p style="font-size: 28px; color: var(--text-dark); line-height: 1.5; font-weight: 500;">{step_text}</p>
    </div>
"""

    answer_html = ""
    if answer:
        answer_html = f"""
<div style="background: var(--success-light); border-radius: 20px; padding: 32px 40px; margin-top: 32px; display: flex; align-items: center; gap: 24px;">
  <div style="font-size: 24px; color: var(--success); font-weight: 700; letter-spacing: 1px;">&#x2713; 答案</div>
  <p style="font-size: 36px; font-weight: 700; color: var(--text-dark); font-family: Inter, 'Noto Sans SC', sans-serif;">
    {answer}
  </p>
</div>
"""

    return f"""
<span class="page-type-label">&#x270F;&#xFE0F; 例题</span>

<h1 style="font-size: 64px; font-weight: 700; color: var(--text-dark); line-height: 1.1; margin-bottom: 32px; letter-spacing: -1px;">
  {title}
</h1>

<div style="background: var(--bg-soft); border-radius: 20px; padding: 32px 40px; margin-bottom: 32px;">
  <div style="font-size: 22px; color: var(--text-light); font-weight: 600; letter-spacing: 1px; margin-bottom: 12px;">题目</div>
  <p style="font-size: 32px; color: var(--text-dark); line-height: 1.5; font-weight: 500;">{problem}</p>
</div>

<div style="display: flex; flex-direction: column; gap: 18px; flex: 1;">
{steps_html}
</div>

{answer_html}
"""


def render_summary(data, page_no, total, course_name):
    """总结页"""
    recap = data.get("recap", [])
    homework = esc(data.get("homework", ""))

    if len(homework) > 120:
        homework = homework[:117] + "..."

    recap_html = ""
    for i, item in enumerate(recap, 1):
        recap_html += f"""
    <div style="display: flex; gap: 20px; align-items: center;">
      <div style="flex-shrink: 0; width: 12px; height: 12px; background: var(--primary); border-radius: 50%;"></div>
      <p style="font-size: 34px; color: var(--text-dark); line-height: 1.5; font-weight: 500;">{esc(item)}</p>
    </div>
"""

    homework_html = ""
    if homework:
        homework_html = f"""
<div style="background: linear-gradient(135deg, var(--accent-light), #FFFAF1); border-left: 6px solid var(--accent); padding: 32px 40px; border-radius: 20px; margin-top: auto;">
  <div style="font-size: 22px; color: var(--accent); font-weight: 700; letter-spacing: 1px; margin-bottom: 12px;">&#x1F4DA; 课后任务</div>
  <p style="font-size: 28px; color: var(--text-dark); line-height: 1.5; font-weight: 500;">
    {homework}
  </p>
</div>
"""

    return f"""
<span class="page-type-label">&#x1F389; 本课小结</span>

<h1 style="font-size: 80px; font-weight: 700; color: var(--text-dark); line-height: 1.1; margin-bottom: 16px; letter-spacing: -1px;">
  今天你学会了
</h1>

<p style="font-size: 30px; color: var(--text-light); margin-bottom: 48px;">
  让我们一起回顾本节课的核心内容
</p>

<div style="display: flex; flex-direction: column; gap: 24px; margin-bottom: 40px;">
{recap_html}
</div>

{homework_html}
"""


# ========== 渲染调度 ==========

RENDERERS = {
    "title": render_title,
    "objectives": render_objectives,
    "intro": render_intro,
    "concept": render_concept,
    "example": render_example,
    "summary": render_summary,
}


def build_html(page, page_no, total, course_name, theme="modern"):
    """构建完整的 HTML 字符串

    参数:
        theme: "modern" / "textbook" / "friendly"
    """
    page_type = page.get("page_type", "concept")
    data = page.get("data", {})

    renderer = RENDERERS.get(page_type, render_concept)
    content = renderer(data, page_no, total, course_name)

    base_html = Path(BASE_TEMPLATE_PATH).read_text(encoding="utf-8")

    # 构建 body class: theme-modern / theme-textbook / theme-friendly
    # 重点页另加 is-emphasis class
    theme_class = f"theme-{theme}"
    if page_type == "concept" and data.get("is_emphasis"):
        theme_class += " is-emphasis"

    html = base_html.replace("{{title}}", esc(course_name))
    html = html.replace("{{content}}", content)
    html = html.replace("{{footer_left}}", esc(course_name))
    html = html.replace("{{footer_right}}", f"{page_no}/{total}")
    html = html.replace("{{theme_class}}", theme_class)

    return html


async def render_page_async(page, page_no, total, course_name, output_png):
    """渲染单个页面为 PNG (异步)"""
    html = build_html(page, page_no, total, course_name)

    # 写临时 HTML
    output_png = Path(output_png)
    output_png.parent.mkdir(parents=True, exist_ok=True)
    tmp_html = output_png.with_suffix(".html")
    tmp_html.write_text(html, encoding="utf-8")

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        context = await browser.new_context(viewport={"width": 1920, "height": 1080})
        page_obj = await context.new_page()
        await page_obj.goto(f"file://{tmp_html.absolute()}")
        await page_obj.evaluate("document.fonts.ready")
        await page_obj.wait_for_timeout(800)
        await page_obj.screenshot(path=str(output_png), full_page=False)
        await browser.close()

    return str(output_png)


async def record_animation_video_async(page_data, page_no, total, course_name, output_path, theme="modern", duration_sec=4.0):
    """录制动效视频(用于重点页)
    
    参数:
        page_data: 页面数据 (含 page_type, data, is_emphasis 等)
        output_path: 输出 mp4 路径
        duration_sec: 录制时长 (秒)
    
    返回:
        视频路径
    """
    from pathlib import Path
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 构建 HTML (with-animation class 触发 CSS 动画)
    html = build_html(page_data, page_no, total, course_name, theme=theme)
    # 给 body class 加 with-animation
    html = html.replace('class="theme-', 'class="with-animation theme-')

    tmp_html = output_path.with_suffix(".html")
    tmp_html.write_text(html, encoding="utf-8")

    # 用 Playwright 录屏
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        # record_video 必须用 context 选项启用
        webm_dir = output_path.parent / "_webm_temp"
        webm_dir.mkdir(exist_ok=True)
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            record_video_dir=str(webm_dir),
            record_video_size={"width": 1920, "height": 1080},
        )
        page_obj = await context.new_page()
        await page_obj.goto(f"file://{tmp_html.absolute()}")
        await page_obj.evaluate("document.fonts.ready")
        # 等待 CSS 动画首轮完整播完
        await page_obj.wait_for_timeout(int(duration_sec * 1000))
        await page_obj.close()
        await context.close()
        await browser.close()

    # Playwright 录的是 .webm,要用 ffmpeg 转 mp4
    import subprocess
    webm_files = list(webm_dir.glob("*.webm"))
    if not webm_files:
        raise RuntimeError("Playwright 录屏失败,没有 webm 文件")
    webm_path = webm_files[0]

    subprocess.run([
        "ffmpeg", "-y",
        "-i", str(webm_path),
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-pix_fmt", "yuv420p",
        "-r", "30",
        "-t", str(duration_sec),
        str(output_path)
    ], capture_output=True)

    # 清理
    webm_path.unlink(missing_ok=True)
    try:
        webm_dir.rmdir()
    except OSError:
        pass

    return str(output_path)


def record_animation_video(page_data, page_no, total, course_name, output_path, theme="modern", duration_sec=4.0):
    """同步版本"""
    return asyncio.run(record_animation_video_async(
        page_data, page_no, total, course_name, output_path, theme=theme, duration_sec=duration_sec
    ))


async def record_emphasis_overlay_async(output_path, duration_sec=4.0, fps=24):
    """录制透明背景的【重点页装饰层】(顶部条+角标+光斑)
    
    技术方案: 截图序列 (带 alpha) -> ffmpeg 合成 webm-vp9 (带 alpha)
    用于 ffmpeg overlay 叠加在 PPT 截图上方。
    """
    from pathlib import Path
    import subprocess
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    tmpl_path = Path("app/templates/visual/emphasis_overlay.html").absolute()

    # 截图目录
    frames_dir = output_path.parent / "_overlay_frames"
    frames_dir.mkdir(exist_ok=True)

    total_frames = int(duration_sec * fps)
    frame_interval_ms = int(1000 / fps)

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        # 关键: 创建透明背景 context
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
        )
        page_obj = await context.new_page()
        await page_obj.goto(f"file://{tmpl_path}")
        await page_obj.evaluate("document.fonts.ready")
        await page_obj.wait_for_timeout(100)  # 等首帧

        # 逐帧截图,每帧带 alpha
        for i in range(total_frames):
            await page_obj.screenshot(
                path=str(frames_dir / f"frame_{i:04d}.png"),
                omit_background=True,  # 关键: 透明背景
            )
            await page_obj.wait_for_timeout(frame_interval_ms)

        await browser.close()

    # 用 ffmpeg 把 PNG 序列合成带 alpha 的视频
    # 改用 prores_ks (Profile 4444) 或 qtrle - 都原生支持 alpha
    # 输出 .mov 容器 (即使传入路径是 .webm 我们也强制改成 .mov)
    output_path_str = str(output_path)
    if output_path_str.endswith(".webm"):
        output_path_str = output_path_str[:-5] + ".mov"

    cmd = [
        "ffmpeg", "-y",
        "-framerate", str(fps),
        "-i", str(frames_dir / "frame_%04d.png"),
        "-c:v", "qtrle",                # QuickTime RLE - 原生支持 alpha
        "-pix_fmt", "argb",             # 带 alpha 的 RGB
        output_path_str
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)

    # 清理
    import shutil
    shutil.rmtree(frames_dir, ignore_errors=True)

    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg 合成 overlay 失败: {result.stderr[-500:]}")

    return output_path_str  # 返回实际的 .mov 路径


def record_emphasis_overlay(output_path, duration_sec=4.0):
    """同步版本"""
    return asyncio.run(record_emphasis_overlay_async(output_path, duration_sec))


async def render_all_pages_async(outline, course_name, output_dir, theme="modern"):
    """渲染所有页面 (异步,共享 browser 实例)

    参数:
        theme: 视觉主题 modern / textbook / friendly
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    pages = outline.get("pages", [])
    total = len(pages)
    results = []

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        context = await browser.new_context(viewport={"width": 1920, "height": 1080})

        for i, page in enumerate(pages):
            page_no = i + 1
            output_png = output_dir / f"slide_{i:03d}.png"
            tmp_html = output_dir / f"slide_{i:03d}.html"

            html = build_html(page, page_no, total, course_name, theme=theme)
            tmp_html.write_text(html, encoding="utf-8")

            page_obj = await context.new_page()
            await page_obj.goto(f"file://{tmp_html.absolute()}")
            await page_obj.evaluate("document.fonts.ready")
            await page_obj.wait_for_timeout(800)
            await page_obj.screenshot(path=str(output_png), full_page=False)
            await page_obj.close()

            print(f"  [{page_no}/{total}] {page['page_type']:12} -> {output_png.name}")
            results.append({
                "index": i,
                "page_type": page["page_type"],
                "thumbnail_path": str(output_png),
                "extracted_text": _extract_page_text(page),
            })

        await browser.close()

    return results


def _extract_page_text(page):
    """从 page data 提取文字 (供后续讲稿生成用)"""
    data = page.get("data", {})
    parts = []
    for key, value in data.items():
        if isinstance(value, list):
            parts.extend(str(v) for v in value)
        elif isinstance(value, bool):
            continue
        elif value:
            parts.append(str(value))
    return "\n".join(parts)


def render_all_pages(outline, course_name, output_dir, theme="modern"):
    """同步入口
    
    参数:
        theme: 视觉主题 modern / textbook / friendly
    """
    return asyncio.run(render_all_pages_async(outline, course_name, output_dir, theme=theme))


# ========== 命令行测试 ==========

if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    import sys
    import time

    from app.services.lesson_outliner import build_outline

    if len(sys.argv) < 2:
        print("用法: python3 -m app.services.visual_renderer <教案docx>")
        sys.exit(1)

    docx_path = sys.argv[1]

    print("=" * 60)
    print("视觉渲染测试")
    print("=" * 60)

    print("1. 生成大纲...")
    outline = build_outline(docx_path, verbose=False)
    pages = outline["pages"]
    print(f"   OK 共 {len(pages)} 页")
    print()

    course_name = pages[0]["data"].get("course_name", "未命名课程") if pages else "未命名"

    print("2. 渲染所有页面...")
    output_dir = "test_output/lesson_only_slides"

    t0 = time.time()
    results = render_all_pages(outline, course_name, output_dir)
    elapsed = time.time() - t0

    print()
    print(f"   OK 渲染完成 ({elapsed:.1f}s)")
    print(f"   输出目录: {output_dir}")
    print()
    print("查看:")
    print(f"   open {output_dir}")
