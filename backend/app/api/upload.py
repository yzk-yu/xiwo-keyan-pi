"""上传接口 (支持 PPT + 教案 双输入)

POST /api/v1/upload
接收 PPT 和/或 教案文件,触发后台 pipeline
"""
import uuid
from pathlib import Path
from fastapi import APIRouter, File, UploadFile, HTTPException, BackgroundTasks
import aiofiles

from app.utils.task_store import create_task, update_task, request_confirmation
from app.services.ppt_parser import parse_ppt
from app.services.knowledge_extractor import extract_all_slides, filter_global_emphasis
from app.services.script_generator import generate_script
from app.services.tts_client import synthesize as tts_synthesize
from app.services.video_synthesizer import synthesize_video
from app.services.visual_renderer import record_emphasis_overlay
from app.services.lesson_parser import parse_lesson
from app.services.lesson_retriever import build_index

router = APIRouter()


@router.post("/upload")
async def upload(
    background_tasks: BackgroundTasks,
    ppt_file: UploadFile = File(None),
    lesson_file: UploadFile = File(None),
    theme: str = "modern",
):
    """接收 PPT 和/或教案上传,启动后台处理"""

    # 至少要传一个文件
    if ppt_file is None and lesson_file is None:
        raise HTTPException(400, "请至少上传 PPT 或教案文件之一")

    # 验证文件类型
    if ppt_file and not ppt_file.filename.lower().endswith(".pptx"):
        raise HTTPException(400, "PPT 文件必须是 .pptx 格式")
    if lesson_file and not lesson_file.filename.lower().endswith(".docx"):
        raise HTTPException(400, "教案文件必须是 .docx 格式")

    # 生成任务 ID
    task_id = str(uuid.uuid4())[:8]
    work_dir = Path("storage") / task_id
    work_dir.mkdir(parents=True, exist_ok=True)

    # 保存上传文件
    ppt_path = None
    lesson_path = None

    if ppt_file:
        ppt_path = work_dir / "input.pptx"
        async with aiofiles.open(ppt_path, "wb") as f:
            content = await ppt_file.read()
            await f.write(content)

    if lesson_file:
        lesson_path = work_dir / "input.docx"
        async with aiofiles.open(lesson_path, "wb") as f:
            content = await lesson_file.read()
            await f.write(content)

    # 创建任务记录
    mode = "ppt_only" if ppt_path and not lesson_path else (
           "lesson_only" if lesson_path and not ppt_path else "ppt_with_lesson")

    create_task(task_id, {
        "status": "pending",
        "stage": "uploaded",
        "progress": 0,
        "mode": mode,
        "theme": theme,
        "message": f"已上传 ({mode}), 等待处理"
    })

    # 后台执行 pipeline
    background_tasks.add_task(
        run_pipeline_background,
        task_id,
        str(ppt_path) if ppt_path else None,
        str(lesson_path) if lesson_path else None,
        theme
    )

    return {
        "task_id": task_id,
        "status": "pending",
        "mode": mode,
        "message": "已上传,处理中..."
    }


def run_pipeline_background(task_id, ppt_path, lesson_path, theme="modern"):
    """后台执行完整 pipeline (支持双输入)"""
    work_dir = Path("storage") / task_id

    try:
        # ========== 仅教案模式: 走单独的路径 ==========
        if lesson_path and not ppt_path:
            from app.services.lesson_only_pipeline import run_lesson_only_pipeline
            update_task(task_id, status="processing", stage="lesson_only",
                        progress=10, message="教案模式: 正在分析教案...")
            result = run_lesson_only_pipeline(task_id, lesson_path, work_dir, theme=theme)
            update_task(
                task_id,
                status="completed",
                stage="done",
                progress=100,
                message="完成",
                result_url=f"/static/{task_id}/output.mp4",
                slides=result.get("slides", []),
                outline_meta=result.get("outline_meta", {}),
                total_duration=result.get("total_duration", 0)
            )
            return

        # ========== PPT 模式 或 PPT+教案 模式 ==========

        # 第 1 步: 解析 PPT
        update_task(task_id, status="processing", stage="parsing",
                    progress=10, message="正在解析 PPT...")
        slides = parse_ppt(ppt_path, work_dir / "slides")

        # 第 2 步 (可选): 教案处理
        lesson_index = None
        if lesson_path:
            update_task(task_id, stage="indexing_lesson",
                        progress=20, message="正在分析教案,建立检索索引...")
            chunks = parse_lesson(lesson_path)
            lesson_index = build_index(chunks)

        # 第 3 步: 提取知识点
        update_task(task_id, stage="extracting_kp",
                    progress=30, message=f"正在提取知识点 (共 {len(slides)} 页)...")
        # 批量提取(跨页传递 seen_concepts,实现场景区分)
        extract_all_slides(slides)

        # 全局过滤:整节课最多 3 个重点页
        filter_global_emphasis(slides, max_emphasis=3)
        emphasis_count = sum(1 for s in slides if any(kp.get("is_key") for kp in (s.get("knowledge_points") or [])))
        print(f"  全局过滤后,共 {emphasis_count} 个重点页")

        # ========== 暂停-确认: 让用户审核知识点 ==========
        editable_data = {
            "slides": [
                {
                    "index": s["index"],
                    "thumbnail_path": s.get("thumbnail_path", ""),
                    "extracted_text": s["extracted_text"],
                    "knowledge_points": s["knowledge_points"],
                }
                for s in slides
            ]
        }
        confirmed = request_confirmation(task_id, editable_data)
        # 把确认后的数据写回 slides
        if confirmed and "slides" in confirmed:
            confirmed_slides_map = {s["index"]: s for s in confirmed["slides"]}
            for slide in slides:
                if slide["index"] in confirmed_slides_map:
                    slide["knowledge_points"] = confirmed_slides_map[slide["index"]].get(
                        "knowledge_points", slide["knowledge_points"]
                    )

        # 第 4 步: 生成讲稿 (含教案 RAG)
        update_task(task_id, stage="generating_script",
                    progress=50, message="正在生成讲稿..." +
                    (" (使用教案锚点)" if lesson_index else ""))
        for slide in slides:
            lesson_chunks = None
            if lesson_index:
                lesson_chunks = lesson_index.search(
                    slide["extracted_text"], top_k=3, min_score=0.5)
            script = generate_script(
                slide["extracted_text"], slide["knowledge_points"],
                lesson_chunks=lesson_chunks)
            slide["script"] = script
            slide["lesson_chunks_used"] = lesson_chunks or []

        # 第 5 步: TTS
        update_task(task_id, stage="tts",
                    progress=70, message="正在合成语音...")
        audio_dir = work_dir / "audio"
        for slide in slides:
            audio_path = audio_dir / f"slide_{slide['index']:03d}.mp3"
            if slide["script"]:
                duration = tts_synthesize(slide["script"], str(audio_path))
            else:
                duration = 1.0
                _make_silence(str(audio_path), 1.0)
            slide["audio_path"] = str(audio_path)
            slide["duration"] = duration

        # 第 5.5 步: 重点页录制 overlay (有 is_key 知识点的页)
        emphasis_slide_indices = []
        for slide in slides:
            kps = slide.get("knowledge_points") or []
            if any(kp.get("is_key") for kp in kps):
                emphasis_slide_indices.append(slide["index"])

        if emphasis_slide_indices:
            update_task(task_id, stage="overlay",
                        progress=82,
                        message=f"正在为 {len(emphasis_slide_indices)} 个重点页录制动效...")
            overlay_dir = work_dir / "overlays"
            overlay_dir.mkdir(exist_ok=True)
            for idx in emphasis_slide_indices:
                overlay_path = overlay_dir / f"overlay_{idx:03d}.webm"
                try:
                    # record_emphasis_overlay 会自动改成 .mov 后缀,返回实际路径
                    actual_path = record_emphasis_overlay(str(overlay_path), duration_sec=4.0)
                    slides[idx]["overlay_video_path"] = actual_path
                    print(f"  OK 第 {idx+1} 页 overlay 已录制 ({Path(actual_path).suffix})")
                except Exception as e:
                    print(f"  WARN 第 {idx+1} 页 overlay 录制失败 (降级为静态): {e}")

        # 第 6 步: 合成视频
        update_task(task_id, stage="video_synth",
                    progress=85, message="正在合成视频...")
        slides_for_video = [
            {"image_path": s["thumbnail_path"], "audio_path": s["audio_path"],
             "duration": s["duration"],
             "overlay_video_path": s.get("overlay_video_path")}
            for s in slides
        ]
        output_video = work_dir / "output.mp4"
        synthesize_video(slides_for_video, output_video, work_dir / "clips")

        update_task(task_id, status="completed", stage="done", progress=100,
                    message="完成",
                    result_url=f"/static/{task_id}/output.mp4",
                    slides=slides)

    except Exception as e:
        import traceback
        traceback.print_exc()
        update_task(task_id, status="failed", message=f"处理失败: {e}")


def _make_silence(output_path, duration):
    import subprocess
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi",
        "-i", "anullsrc=r=24000:cl=mono",
        "-t", str(duration), "-q:a", "9", output_path
    ], capture_output=True)
