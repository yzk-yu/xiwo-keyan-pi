"""端到端主控脚本 (支持 PPT 和教案双输入)

用法:
    # 仅 PPT
    python3 -m app.run examples/test.pptx

    # PPT + 教案
    python3 -m app.run examples/test.pptx --lesson examples/test_lesson.docx
"""
import sys
import uuid
import time
import argparse
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

from app.services.ppt_parser import parse_ppt
from app.services.knowledge_extractor import extract_knowledge_points
from app.services.script_generator import generate_script
from app.services.tts_client import synthesize as tts_synthesize
from app.services.video_synthesizer import synthesize_video
from app.services.lesson_parser import parse_lesson
from app.services.lesson_retriever import build_index


def run_pipeline(ppt_path, lesson_path=None, voice="warm_female"):
    """跑完整 pipeline

    参数:
        ppt_path: PPT 文件路径
        lesson_path: (可选) 教案 docx 路径
        voice: TTS 音色
    """
    task_id = str(uuid.uuid4())[:8]
    work_dir = Path("storage") / task_id
    work_dir.mkdir(parents=True, exist_ok=True)

    print()
    print("=" * 60)
    print("希沃课研 π · 端到端 Pipeline")
    print("=" * 60)
    print("输入 PPT:", ppt_path)
    if lesson_path:
        print("输入教案:", lesson_path, "[启用教案锚点]")
    else:
        print("输入教案: (无)")
    print("任务 ID:", task_id)
    print()

    t_start = time.time()

    # ========== 第 1 步: 解析 PPT ==========
    print("[1/6] 解析 PPT...")
    slides = parse_ppt(ppt_path, work_dir / "slides")
    print(f"  OK 共 {len(slides)} 页")
    print()

    # ========== 第 2 步 (可选): 解析教案 + 建索引 ==========
    lesson_index = None
    if lesson_path:
        print("[2/6] 解析教案 + 构建检索索引...")
        chunks = parse_lesson(lesson_path)
        print(f"  教案切出 {len(chunks)} 个片段")
        lesson_index = build_index(chunks)
        print(f"  OK 索引构建完成")
        print()
    else:
        print("[2/6] 跳过教案处理 (未提供)")
        print()

    # ========== 第 3 步: 提取每页知识点 ==========
    print("[3/6] 提取知识点...")
    for slide in slides:
        kps = extract_knowledge_points(slide["index"], slide["extracted_text"])
        slide["knowledge_points"] = kps
        kp_count = len(kps)
        print(f"  第 {slide['index']+1} 页: {kp_count} 个知识点")
    print()

    # ========== 第 4 步: 生成讲稿 (含教案检索) ==========
    print("[4/6] 生成讲稿...")
    for slide in slides:
        # 如果有教案索引,先检索相关片段
        lesson_chunks = None
        if lesson_index:
            lesson_chunks = lesson_index.search(
                slide["extracted_text"],
                top_k=3,
                min_score=0.5
            )

        script = generate_script(
            slide["extracted_text"],
            slide["knowledge_points"],
            lesson_chunks=lesson_chunks
        )
        slide["script"] = script
        slide["lesson_chunks_used"] = lesson_chunks or []

        marker = f"[用了 {len(lesson_chunks or [])} 个教案片段]" if lesson_index else ""
        print(f"  第 {slide['index']+1} 页讲稿: {len(script)} 字 {marker}")
    print()

    # ========== 第 5 步: 合成 TTS 音频 ==========
    print("[5/6] 合成 TTS 音频...")
    audio_dir = work_dir / "audio"
    for slide in slides:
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

    # ========== 第 6 步: 合成视频 ==========
    print("[6/6] 合成视频...")
    slides_for_video = [
        {
            "image_path": s["thumbnail_path"],
            "audio_path": s["audio_path"],
            "duration": s["duration"]
        }
        for s in slides
    ]
    output_video = work_dir / "output.mp4"
    synthesize_video(slides_for_video, output_video, work_dir / "clips")
    print()

    t_elapsed = time.time() - t_start
    total_duration = sum(s["duration"] for s in slides)

    print("=" * 60)
    print("OK 完成!")
    print("=" * 60)
    print(f"耗时: {t_elapsed:.1f}s")
    print(f"视频时长: {total_duration:.1f}s ({total_duration/60:.1f} 分钟)")
    print(f"输出视频: {output_video.absolute()}")
    print()
    print("观看视频:")
    print(f"  open {output_video}")
    print()

    return str(output_video)


def _make_silence(output_path, duration):
    import subprocess
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi",
        "-i", "anullsrc=r=24000:cl=mono",
        "-t", str(duration), "-q:a", "9", output_path
    ], capture_output=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="希沃课研 π 端到端 pipeline")
    parser.add_argument("ppt", help="PPT 文件路径")
    parser.add_argument("--lesson", help="(可选) 教案 docx 文件路径", default=None)
    parser.add_argument("--voice", help="TTS 音色", default="warm_female",
                        choices=["warm_female", "energetic_female", "calm_male"])

    args = parser.parse_args()

    if not Path(args.ppt).exists():
        print(f"ERROR PPT 不存在: {args.ppt}")
        sys.exit(1)

    if args.lesson and not Path(args.lesson).exists():
        print(f"ERROR 教案不存在: {args.lesson}")
        sys.exit(1)

    run_pipeline(args.ppt, lesson_path=args.lesson, voice=args.voice)
