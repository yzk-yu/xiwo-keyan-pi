"""PPT 解析模块

负责:
1. 从 PPT 提取每页文字
2. 把 PPT 每页转成 PNG 图片
"""
import subprocess
from pathlib import Path
from pptx import Presentation


def extract_text_from_ppt(file_path: str) -> list[dict]:
    """读 PPT,返回每页的文字"""
    prs = Presentation(file_path)
    slides_data = []
    
    for i, slide in enumerate(prs.slides):
        # 收集这一页所有形状里的文字
        text_parts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    text = "".join(run.text for run in para.runs)
                    if text.strip():
                        text_parts.append(text.strip())
        
        slides_data.append({
            "index": i,
            "extracted_text": "\n".join(text_parts),
        })
    
    return slides_data


def convert_ppt_to_images(file_path: str, output_dir: Path) -> list[str]:
    """把 PPT 每页转成 PNG 图片"""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 第一步: PPT -> PDF (用 LibreOffice 的 soffice 命令)
    result = subprocess.run([
        "soffice", "--headless", "--convert-to", "pdf",
        "--outdir", str(output_dir), file_path
    ], capture_output=True, text=True)
    
    if result.returncode != 0:
        raise RuntimeError(f"LibreOffice 转 PDF 失败: {result.stderr}")
    
    # 第二步: PDF -> PNG (用 pdf2image)
    from pdf2image import convert_from_path
    pdf_path = output_dir / (Path(file_path).stem + ".pdf")
    
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF 没生成: {pdf_path}")
    
    images = convert_from_path(str(pdf_path), dpi=150)
    
    image_paths = []
    for i, img in enumerate(images):
        img_path = output_dir / f"slide_{i:03d}.png"
        img.save(img_path, "PNG")
        image_paths.append(str(img_path))
    
    return image_paths


def parse_ppt(file_path: str, output_dir: Path) -> list[dict]:
    """一次性完成: 提取文字 + 转图片"""
    texts = extract_text_from_ppt(file_path)
    images = convert_ppt_to_images(file_path, output_dir)
    
    # 把文字和对应的图片路径合起来
    result = []
    for text_info, img_path in zip(texts, images):
        result.append({
            **text_info,
            "thumbnail_path": img_path,
        })
    
    return result


# 让这个文件可以直接命令行跑测试
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("用法: python -m app.services.ppt_parser <PPT文件路径>")
        sys.exit(1)
    
    file_path = sys.argv[1]
    output_dir = Path("./test_output")
    
    print(f"开始解析: {file_path}")
    print(f"输出目录: {output_dir.absolute()}")
    print()
    
    slides = parse_ppt(file_path, output_dir)
    
    print(f"✓ 解析完成,共 {len(slides)} 页")
    print()
    
    for slide in slides:
        print(f"=== 第 {slide['index']+1} 页 ===")
        print(f"图片: {slide['thumbnail_path']}")
        text_preview = slide['extracted_text'][:100]
        print(f"文字: {text_preview}")
        print()
