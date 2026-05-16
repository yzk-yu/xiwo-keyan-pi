"""视频合成模块

负责: 把每一页的 PNG 图片 + MP3 音频,合成为完整的 mp4 微课视频
"""
import subprocess
from pathlib import Path


def make_slide_clip(image_path, audio_path, output_path, duration):
    """把一页的图片 + 音频合成一个 mp4 小片段

    参数:
        image_path: PNG 图片路径
        audio_path: MP3 音频路径
        output_path: 输出 mp4 路径
        duration: 视频时长 (秒)
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ffmpeg",
        "-y",                           # 覆盖输出文件
        "-loop", "1",                   # 图片循环作为视频流
        "-i", str(image_path),          # 输入图片
        "-i", str(audio_path),          # 输入音频
        "-c:v", "libx264",              # 视频编码 H.264
        "-tune", "stillimage",          # 优化静态图编码
        "-c:a", "aac",                  # 音频编码 AAC
        "-b:a", "192k",                 # 音频码率
        "-pix_fmt", "yuv420p",          # 像素格式 (兼容性最好)
        "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=white",  # 缩放并居中,白色补边
        "-r", "30",                     # 帧率
        "-t", str(duration),            # 时长
        "-shortest",                    # 以最短流为准 (避免音频被截或图片续播)
        str(output_path)
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg 合成片段失败: {result.stderr[-500:]}")


def make_animated_slide_clip(animation_video_path, audio_path, output_path, audio_duration):
    """把动效视频 + 音频合成一个 mp4 小片段

    动效视频是入场动画 (约 2 秒)。
    如果音频比动效长,动效播完后【最后一帧静止延伸】到音频结束。
    这样画面表现: 入场动画 -> 停在最终状态 -> 音频继续讲解。

    参数:
        animation_video_path: 动效视频 mp4 路径
        audio_path: MP3 音频路径
        output_path: 输出 mp4 路径
        audio_duration: 音频时长 (秒)
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 取动效视频的实际时长
    probe = subprocess.run([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(animation_video_path)
    ], capture_output=True, text=True)
    try:
        anim_duration = float(probe.stdout.strip())
    except (ValueError, AttributeError):
        anim_duration = 4.0

    # 关键: 用 tpad 滤镜把最后一帧延伸到音频结束
    # 这样: 入场动效播完一次 -> 画面停止,音频继续讲解
    needed_extra = max(0, audio_duration - anim_duration)

    vf_chain = (
        f"tpad=stop_mode=clone:stop_duration={needed_extra:.2f},"
        "scale=1920:1080:force_original_aspect_ratio=decrease,"
        "pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=white"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", str(animation_video_path),
        "-i", str(audio_path),
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-c:a", "aac",
        "-b:a", "192k",
        "-pix_fmt", "yuv420p",
        "-vf", vf_chain,
        "-r", "30",
        "-t", str(audio_duration),
        "-map", "0:v:0",
        "-map", "1:a:0",
        str(output_path)
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg 合成动效片段失败: {result.stderr[-500:]}")


def make_overlay_slide_clip(image_path, overlay_video_path, audio_path, output_path, audio_duration):
    """PPT 路径重点页专用合成:
    
    底层: PPT 截图 (全屏 1920x1080,完全不动)
    中层: 透明动效 webm (4 秒动效,带 alpha)
    顶层: TTS 音频
    
    特殊处理: overlay 只播一次,后续画面静止 (overlay 自然消失,只留下最后一帧)
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 取 overlay 视频实际时长
    probe = subprocess.run([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(overlay_video_path)
    ], capture_output=True, text=True)
    try:
        overlay_duration = float(probe.stdout.strip())
    except (ValueError, AttributeError):
        overlay_duration = 4.0

    # 关键 ffmpeg 命令:
    # input 0: PPT 静态图片 (loop 成视频)
    # input 1: 透明 overlay 视频 (有 alpha)
    # input 2: 音频
    # filter:
    #   - 用 tpad 让 overlay 视频"最后一帧停住"延伸 (这样角标会一直在)
    #   - overlay 滤镜叠加
    cmd = [
        "ffmpeg", "-y",
        "-loop", "1",                            # 图片循环
        "-i", str(image_path),                   # 输入 0: PPT 图片
        "-i", str(overlay_video_path),           # 输入 1: 透明 overlay
        "-i", str(audio_path),                   # 输入 2: 音频
        "-filter_complex",
        # 拉 PPT 到 1920x1080,然后 overlay 上叠加带 alpha 的动效层
        # 关键: PPT 用 yuv420p (不要 yuva,否则被覆盖变黑),overlay 自带 alpha
        f"[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=white[bg];"
        f"[1:v]tpad=stop_mode=clone:stop_duration={max(0, audio_duration - overlay_duration):.2f}[ov];"
        f"[bg][ov]overlay=0:0[out]",
        "-map", "[out]",
        "-map", "2:a:0",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-c:a", "aac",
        "-b:a", "192k",
        "-pix_fmt", "yuv420p",
        "-r", "30",
        "-t", str(audio_duration),
        str(output_path)
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg 合成 overlay 片段失败: {result.stderr[-500:]}")


def concat_clips(clip_paths, output_path):
    """把多个 mp4 片段拼接成一个完整视频

    参数:
        clip_paths: mp4 片段路径列表 (按顺序)
        output_path: 输出最终 mp4 路径
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 创建 concat 列表文件
    list_file = output_path.parent / "_concat_list.txt"
    with open(list_file, "w", encoding="utf-8") as f:
        for clip in clip_paths:
            abs_path = Path(clip).resolve()
            f.write(f"file '{abs_path}'\n")

    cmd = [
        "ffmpeg",
        "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(list_file),
        "-c", "copy",                   # 直接拷贝流,不重新编码 (快)
        str(output_path)
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)

    # 删除临时列表文件
    list_file.unlink(missing_ok=True)

    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg 拼接视频失败: {result.stderr[-500:]}")


def synthesize_video(slides_data, output_path, work_dir):
    """合成完整微课视频

    参数:
        slides_data: 每页的数据列表,每个元素是:
            {
                "image_path": "...png",
                "audio_path": "...mp3",
                "duration": 12.5
            }
        output_path: 最终 mp4 路径
        work_dir: 临时工作目录 (用来存中间片段)

    返回:
        最终 mp4 路径
    """
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)

    # 第一步: 对每一页生成片段
    # 如果 slide 有 animation_video_path (重点页) -> 用动效合成
    # 否则用静态图片合成
    clip_paths = []
    for i, slide in enumerate(slides_data):
        clip_path = work_dir / f"clip_{i:03d}.mp4"
        duration = slide["duration"]

        if slide.get("animation_video_path"):
            print(f"  合成片段 {i+1}/{len(slides_data)} [动效] (时长 {duration:.1f}s)...")
            make_animated_slide_clip(
                slide["animation_video_path"],
                slide["audio_path"],
                clip_path,
                duration
            )
        elif slide.get("overlay_video_path"):
            print(f"  合成片段 {i+1}/{len(slides_data)} [重点+overlay] (时长 {duration:.1f}s)...")
            make_overlay_slide_clip(
                slide["image_path"],
                slide["overlay_video_path"],
                slide["audio_path"],
                clip_path,
                duration
            )
        else:
            print(f"  合成片段 {i+1}/{len(slides_data)} [静态] (时长 {duration:.1f}s)...")
            make_slide_clip(
                slide["image_path"],
                slide["audio_path"],
                clip_path,
                duration
            )
        clip_paths.append(clip_path)

    # 第二步: 拼接所有片段
    print(f"  拼接 {len(clip_paths)} 个片段...")
    concat_clips(clip_paths, output_path)

    return str(output_path)


if __name__ == "__main__":
    # 简单测试: 用 test_output 里的图片 + 之前生成的音频,做一个 1 页的视频
    from app.services.tts_client import synthesize

    test_image = "test_output/slide_000.png"
    test_audio = "test_output/test_audio.mp3"
    test_video = "test_output/test_single_slide.mp4"

    if not Path(test_image).exists():
        print("缺少", test_image)
        print("请先跑: python3 -m app.services.ppt_parser examples/test.pptx")
        exit(1)

    if not Path(test_audio).exists():
        print("缺少", test_audio)
        print("请先跑: python3 -m app.services.tts_client")
        exit(1)

    # 读取音频时长
    from mutagen.mp3 import MP3
    duration = MP3(test_audio).info.length

    print("测试视频合成 (单页)")
    print("=" * 60)
    print("图片:", test_image)
    print("音频:", test_audio, f"(时长 {duration:.2f}s)")
    print("输出:", test_video)
    print()
    print("正在合成...")

    make_slide_clip(test_image, test_audio, test_video, duration)

    print("OK 合成完成")
    print("视频:", test_video)
    print()
    print("可以用以下命令观看:")
    print("  open", test_video)
