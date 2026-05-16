"""TTS 模块: 把讲稿转成语音

使用 Edge TTS (免费,无需 API key)
支持 [停顿N秒] 标记: 自动切段 + 插入静音
后续可替换为火山 TTS,只需修改本文件,外部接口不变
"""
import asyncio
import re
import subprocess
import tempfile
import edge_tts
from pathlib import Path
from mutagen.mp3 import MP3


VOICE_PRESETS = {
    "warm_female": "zh-CN-XiaoxiaoNeural",
    "energetic_female": "zh-CN-XiaoyiNeural",
    "calm_male": "zh-CN-YunjianNeural",
}

DEFAULT_VOICE = "warm_female"

# 匹配 [停顿N秒] 标记 (N 是 1-99 的整数)
PAUSE_PATTERN = re.compile(r"\[停顿(\d{1,2})秒\]")


async def _synthesize_async(text, voice_name, output_path):
    communicate = edge_tts.Communicate(text, voice_name)
    await communicate.save(output_path)


def _generate_silence(duration_sec, output_path):
    """生成指定时长的静音 MP3"""
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi",
        "-i", "anullsrc=r=24000:cl=mono",
        "-t", str(duration_sec),
        "-q:a", "9",
        output_path
    ], capture_output=True)


def _concat_mp3s(input_paths, output_path):
    """拼接多个 MP3 文件"""
    list_file = Path(output_path).parent / f"_concat_list_{Path(output_path).stem}.txt"
    with open(list_file, "w", encoding="utf-8") as f:
        for p in input_paths:
            abs_path = Path(p).resolve()
            f.write(f"file \'{abs_path}\'\n")

    subprocess.run([
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(list_file),
        "-c:a", "libmp3lame",
        "-b:a", "192k",
        str(output_path)
    ], capture_output=True)

    list_file.unlink(missing_ok=True)


def _get_duration(file_path):
    """获取音频时长"""
    try:
        return MP3(str(file_path)).info.length
    except Exception:
        result = subprocess.run([
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(file_path)
        ], capture_output=True, text=True)
        return float(result.stdout.strip())


def synthesize(text, output_path, voice="warm_female"):
    """把文字合成成 MP3 音频
    
    支持 [停顿N秒] 标记: 自动切段,停顿处插入真实静音
    
    返回: 总时长 (秒)
    """
    if not text or not text.strip():
        return 0.0

    voice_name = VOICE_PRESETS.get(voice, VOICE_PRESETS[DEFAULT_VOICE])
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 检查是否包含停顿标记
    if not PAUSE_PATTERN.search(text):
        # 没有停顿标记,直接合成
        asyncio.run(_synthesize_async(text, voice_name, str(output_path)))
        return _get_duration(output_path)

    # 有停顿标记: 切段处理
    # 把文本按停顿标记分割成: [文本段1, 停顿秒数, 文本段2, 停顿秒数, ...]
    segments = []
    last_end = 0
    for match in PAUSE_PATTERN.finditer(text):
        text_part = text[last_end:match.start()].strip()
        pause_sec = int(match.group(1))
        if text_part:
            segments.append(("text", text_part))
        segments.append(("pause", pause_sec))
        last_end = match.end()

    # 处理最后一段
    tail = text[last_end:].strip()
    if tail:
        segments.append(("text", tail))

    # 合成每个片段
    tmp_dir = output_path.parent / f"_tts_tmp_{output_path.stem}"
    tmp_dir.mkdir(exist_ok=True)

    fragment_paths = []
    for i, (kind, value) in enumerate(segments):
        frag_path = tmp_dir / f"frag_{i:03d}.mp3"
        if kind == "text":
            asyncio.run(_synthesize_async(value, voice_name, str(frag_path)))
        else:  # pause
            _generate_silence(value, str(frag_path))
        fragment_paths.append(frag_path)

    # 拼接所有片段
    _concat_mp3s(fragment_paths, output_path)

    # 清理临时文件
    for p in fragment_paths:
        p.unlink(missing_ok=True)
    tmp_dir.rmdir()

    return _get_duration(output_path)


if __name__ == "__main__":
    print("测试 1: 普通讲稿 (无停顿)")
    print("=" * 60)
    text1 = "同学们好,今天我们来学习面积的概念。面积就是物体表面的大小。"
    out1 = "test_output/tts_test_1.mp3"
    duration = synthesize(text1, out1)
    print(f"  时长: {duration:.2f}s")
    print(f"  文件: {out1}")
    print()

    print("测试 2: 带停顿的练习题讲稿")
    print("=" * 60)
    text2 = "现在请大家来做一道题。长方形长 9 厘米,宽 4 厘米,面积是多少?[停顿5秒]好,算好了吗?我们一起来看,长乘宽,9 乘 4 等于 36,所以面积是 36 平方厘米。"
    out2 = "test_output/tts_test_2_with_pause.mp3"
    duration = synthesize(text2, out2)
    print(f"  时长: {duration:.2f}s")
    print(f"  文件: {out2}")
    print(f"  (应该比测试 1 长 5 秒左右,因为有 5 秒静音)")
    print()

    print("测试 3: 多个停顿 (游戏页)")
    print("=" * 60)
    text3 = "面积侦探游戏开始!第一题: 房间长 5 米宽 4 米,要铺多少平方米?[停顿4秒]答案是 20 平方米。看下一题: 边长 6 米的菜地,问一圈多长?注意这是陷阱题。[停顿4秒]这是求周长,6 乘 4 等于 24 米。"
    out3 = "test_output/tts_test_3_game.mp3"
    duration = synthesize(text3, out3)
    print(f"  时长: {duration:.2f}s")
    print(f"  文件: {out3}")
    print(f"  (有 2 个 4 秒停顿,共多 8 秒)")
    print()

    print("试听:")
    print(f"  open {out1}")
    print(f"  open {out2}")
    print(f"  open {out3}")
