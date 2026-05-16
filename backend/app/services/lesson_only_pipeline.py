"""仅教案模式 - 主流程

输入: 一份教案 docx
输出: 一个 mp4 视频

流程:
1. 教案 -> 虚拟 PPT 大纲 (lesson_outliner)
2. 大纲 -> PNG 图片 (visual_renderer)
3. 教案 -> RAG 索引 (lesson_retriever)
4. 每页生成讲稿 (script_generator, 用教案锚点)
5. TTS 合成音频
6. 视频合成
"""
import uuid
import time
from pathlib import Path

from app.services.lesson_outliner import build_outline
from app.services.visual_renderer import render_all_pages, record_animation_video
from app.services.lesson_parser import parse_lesson
from app.services.lesson_retriever import build_index
from app.services.script_generator import generate_script
from app.services.tts_client import synthesize as tts_synthesize
from app.services.video_synthesizer import synthesize_video
from app.utils.task_store import request_confirmation, update_task


def _convert_concept_to_kps(page):
    """把 outline 的 concept 页转换成 knowledge_points 格式
    供讲稿生成器复用
    """
    if page["page_type"] != "concept":
        return []
    data = page.get("data", {})
    title = data.get("title", "")
    is_emphasis = data.get("is_emphasis", False)
    if not title:
        return []
    return [{
        "text": title,
        "is_key": is_emphasis,
        "evidence": ""
    }]


def _extract_page_text_for_script(page):
    """从 outline 的页面提取讲稿用的文字 (要包含丰富信息)"""
    page_type = page["page_type"]
    data = page.get("data", {})

    if page_type == "title":
        return f"课题: {data.get('course_name', '')}\n{data.get('subtitle', '')}"

    if page_type == "objectives":
        objectives = data.get("objectives", [])
        return "学习目标:\n" + "\n".join(f"- {o}" for o in objectives)

    if page_type == "intro":
        return f"导入问题: {data.get('question', '')}\n情境: {data.get('context', '')}"

    if page_type == "concept":
        title = data.get("title", "")
        kps = data.get("key_points", [])
        memo = data.get("memo", "")
        is_emp = data.get("is_emphasis", False)
        parts = [f"知识点: {title}"]
        if is_emp:
            parts.append("(本节重点)")
        parts.append("要点:")
        parts.extend(f"- {kp}" for kp in kps)
        if memo:
            parts.append(f"关键提示: {memo}")
        return "\n".join(parts)

    if page_type == "example":
        title = data.get("title", "")
        problem = data.get("problem", "")
        steps = data.get("steps", [])
        answer = data.get("answer", "")
        parts = [f"例题: {title}", f"题目: {problem}", "解题步骤:"]
        parts.extend(f"- {s}" for s in steps)
        if answer:
            parts.append(f"答案: {answer}")
        return "\n".join(parts)

    if page_type == "summary":
        recap = data.get("recap", [])
        homework = data.get("homework", "")
        parts = ["本课小结:"]
        parts.extend(f"- {r}" for r in recap)
        if homework:
            parts.append(f"课后任务: {homework}")
        return "\n".join(parts)

    return ""


def run_lesson_only_pipeline(task_id, lesson_path, work_dir, voice="warm_female",
                              theme="modern", progress_callback=None):
    """仅教案模式的完整 pipeline

    参数:
        task_id: 任务 ID
        lesson_path: 教案 docx 路径
        work_dir: 工作目录 (Path 对象)
        voice: TTS 音色
        progress_callback: (可选) function(stage, progress, message)
                           用于 API 模式上报进度

    返回:
        final_video_path
    """
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)

    def _progress(stage, progress, message):
        print(f"  [{progress}%] {message}")
        if progress_callback:
            progress_callback(stage, progress, message)

    print()
    print("=" * 60)
    print("仅教案模式 Pipeline")
    print("=" * 60)
    print("教案:", lesson_path)
    print("任务 ID:", task_id)
    print("视觉主题:", theme)
    print()

    t_start = time.time()

    # ========== 1. 生成虚拟 PPT 大纲 ==========
    _progress("outlining", 15, "正在分析教案,生成虚拟课件大纲...")
    outline = build_outline(lesson_path, verbose=True)
    pages = outline.get("pages", [])
    if not pages:
        raise RuntimeError("教案大纲生成失败,无页面")
    print(f"  OK 生成 {len(pages)} 页大纲")
    print(f"  格式: {outline.get('meta', {}).get('format')}")
    print()

    course_name = pages[0]["data"].get("course_name", "未命名课程") if pages else "未命名"

    # 全局过滤: lesson_only 路径,最多 3 个重点 concept 页
    emphasis_pages = [(i, p) for i, p in enumerate(pages) 
                       if p.get("page_type") == "concept" and p.get("data", {}).get("is_emphasis")]
    if len(emphasis_pages) > 3:
        # 按出现顺序保留前 3 个,其他降级
        keep_ids = {i for i, _ in emphasis_pages[:3]}
        for i, p in enumerate(pages):
            if p.get("page_type") == "concept" and i not in keep_ids:
                p["data"]["is_emphasis"] = False
        print(f"  全局过滤: 重点页从 {len(emphasis_pages)} 降至 3")

    # ========== 暂停-确认: 让用户审核大纲 ==========
    _progress("confirming", 25, "等待您审核虚拟课件大纲...")
    editable_data = {
        "mode": "lesson_only",
        "pages": pages,
        "course_name": course_name,
    }
    confirmed = request_confirmation(task_id, editable_data)
    if confirmed and "pages" in confirmed:
        pages = confirmed["pages"]
        outline["pages"] = pages
        course_name = confirmed.get("course_name", course_name)
        print(f"  用户确认后: {len(pages)} 页")

    # ========== 2. 渲染所有页面为 PNG ==========
    _progress("rendering", 35, f"正在渲染 {len(pages)} 页课件图片...")
    slides_dir = work_dir / "slides"
    rendered_slides = render_all_pages(outline, course_name, slides_dir, theme=theme)
    print(f"  OK 渲染 {len(rendered_slides)} 页")
    print()

    # ========== 2.5 为重点页录制动效视频 ==========
    emphasis_pages_idx = []
    for i, page in enumerate(pages):
        if page.get("page_type") == "concept" and page.get("data", {}).get("is_emphasis"):
            emphasis_pages_idx.append(i)

    if emphasis_pages_idx:
        _progress("animating", 45, f"正在为 {len(emphasis_pages_idx)} 个重点页录制动效...")
        anim_dir = work_dir / "animations"
        anim_dir.mkdir(exist_ok=True)
        for idx in emphasis_pages_idx:
            page = pages[idx]
            anim_path = anim_dir / f"anim_{idx:03d}.mp4"
            try:
                record_animation_video(
                    page,
                    page_no=idx + 1,
                    total=len(pages),
                    course_name=course_name,
                    output_path=str(anim_path),
                    theme=theme,
                    duration_sec=4.0,
                )
                rendered_slides[idx]["animation_video_path"] = str(anim_path)
                print(f"  OK 第 {idx+1} 页动效已录制")
            except Exception as e:
                print(f"  WARN 第 {idx+1} 页动效录制失败 (降级为静态): {e}")
        print()
    else:
        print("  (本次无重点页,跳过动效录制)")
        print()

    # ========== 3. 教案 RAG 索引 ==========
    _progress("indexing", 50, "正在分析教案,建立检索索引...")
    chunks = parse_lesson(lesson_path)
    lesson_index = build_index(chunks)
    print(f"  OK 教案 {len(chunks)} 个片段已索引")
    print()

    # ========== 4. 为每页生成讲稿 (用教案 RAG) ==========
    _progress("script", 65, "正在生成讲稿 (使用教案锚点)...")
    slides_data = []
    for i, page in enumerate(pages):
        page_text = _extract_page_text_for_script(page)
        kps = _convert_concept_to_kps(page)

        # 教案 RAG 检索
        lesson_chunks = lesson_index.search(page_text, top_k=3, min_score=0.4)

        # 生成讲稿
        script = generate_script(page_text, kps, lesson_chunks=lesson_chunks)

        slides_data.append({
            "index": i,
            "page_type": page["page_type"],
            "thumbnail_path": rendered_slides[i]["thumbnail_path"],
            "animation_video_path": rendered_slides[i].get("animation_video_path"),
            "page_data": page["data"],
            "script": script,
            "lesson_chunks_used": lesson_chunks,
        })
        print(f"  第 {i+1}/{len(pages)} 页 [{page['page_type']:10}] 讲稿 {len(script)} 字 [用了 {len(lesson_chunks)} 个教案片段]")
    print()

    # ========== 5. TTS 合成 ==========
    _progress("tts", 80, "正在合成语音...")
    audio_dir = work_dir / "audio"
    audio_dir.mkdir(exist_ok=True)
    for slide in slides_data:
        audio_path = audio_dir / f"slide_{slide['index']:03d}.mp3"
        if slide["script"]:
            duration = tts_synthesize(slide["script"], str(audio_path), voice=voice)
        else:
            duration = 1.0
            _make_silence(str(audio_path), 1.0)
        slide["audio_path"] = str(audio_path)
        slide["duration"] = duration
        print(f"  第 {slide['index']+1} 页音频: {duration:.1f}s")
    print()

    # ========== 6. 合成视频 ==========
    _progress("video", 92, "正在合成视频...")
    slides_for_video = [
        {
            "image_path": s["thumbnail_path"],
            "audio_path": s["audio_path"],
            "duration": s["duration"],
            "animation_video_path": s.get("animation_video_path"),
        }
        for s in slides_data
    ]
    output_video = work_dir / "output.mp4"
    synthesize_video(slides_for_video, output_video, work_dir / "clips")

    t_elapsed = time.time() - t_start
    total_duration = sum(s["duration"] for s in slides_data)

    print()
    print("=" * 60)
    print("OK 完成!")
    print("=" * 60)
    print(f"耗时: {t_elapsed:.1f}s")
    print(f"视频时长: {total_duration:.1f}s ({total_duration/60:.1f} 分钟)")
    print(f"输出: {output_video.absolute()}")
    print()

    _progress("done", 100, "完成")

    return {
        "output_video": str(output_video),
        "slides": slides_data,
        "outline_meta": outline.get("meta", {}),
        "total_duration": total_duration,
    }


def _make_silence(output_path, duration):
    import subprocess
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi",
        "-i", "anullsrc=r=24000:cl=mono",
        "-t", str(duration), "-q:a", "9", output_path
    ], capture_output=True)


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    import sys

    if len(sys.argv) < 2:
        print("用法: python3 -m app.services.lesson_only_pipeline <教案docx>")
        sys.exit(1)

    lesson_path = sys.argv[1]
    if not Path(lesson_path).exists():
        print(f"ERROR 教案文件不存在: {lesson_path}")
        sys.exit(1)

    task_id = str(uuid.uuid4())[:8]
    work_dir = Path("storage") / task_id

    result = run_lesson_only_pipeline(task_id, lesson_path, work_dir)
    print()
    print("观看视频:")
    print(f"  open {result['output_video']}")
