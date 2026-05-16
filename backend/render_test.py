"""第一次渲染测试"""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright


CONCEPT_CONTENT = """
<span class="page-type-label">&#x1F4A1; 核心知识点</span>

<h1 style="font-size: 80px; font-weight: 900; color: var(--text-dark); line-height: 1.1; margin-bottom: 16px;">
  长方形面积公式
</h1>

<p style="font-size: 28px; color: var(--text-mid); margin-bottom: 56px;">
  理解每行格数 &times; 行数的本质,推导核心公式
</p>

<div style="display: flex; flex-direction: column; gap: 28px; margin-bottom: 48px;">

  <div style="display: flex; gap: 24px; align-items: flex-start;">
    <div style="flex-shrink: 0; width: 44px; height: 44px; background: var(--primary); color: white; border-radius: 12px; display: flex; align-items: center; justify-content: center; font-size: 24px; font-weight: 700;">1</div>
    <p style="font-size: 36px; color: var(--text-dark); line-height: 1.5; font-weight: 500;">每行小方格数 = 长的厘米数</p>
  </div>

  <div style="display: flex; gap: 24px; align-items: flex-start;">
    <div style="flex-shrink: 0; width: 44px; height: 44px; background: var(--primary); color: white; border-radius: 12px; display: flex; align-items: center; justify-content: center; font-size: 24px; font-weight: 700;">2</div>
    <p style="font-size: 36px; color: var(--text-dark); line-height: 1.5; font-weight: 500;">行数 = 宽的厘米数</p>
  </div>

  <div style="display: flex; gap: 24px; align-items: flex-start;">
    <div style="flex-shrink: 0; width: 44px; height: 44px; background: var(--primary); color: white; border-radius: 12px; display: flex; align-items: center; justify-content: center; font-size: 24px; font-weight: 700;">3</div>
    <p style="font-size: 36px; color: var(--text-dark); line-height: 1.5; font-weight: 500;">总格子数 = 每行个数 &times; 行数</p>
  </div>

</div>

<div style="background: linear-gradient(135deg, var(--accent-light), var(--bg-soft)); border-left: 6px solid var(--accent); padding: 32px 40px; border-radius: 20px; margin-top: 16px;">
  <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 12px;">
    <span style="font-size: 28px;">&#x2B50;</span>
    <span style="font-size: 24px; color: var(--accent); font-weight: 700; letter-spacing: 1px;">重点</span>
  </div>
  <p style="font-size: 44px; font-weight: 700; color: var(--text-dark); font-family: Inter, sans-serif;">
    S = 长 &times; 宽 = a &times; b
  </p>
</div>
"""


async def render():
    base_html = Path("app/templates/visual/base.html").read_text(encoding="utf-8")

    html = base_html.replace("{{title}}", "测试页")
    html = html.replace("{{content}}", CONCEPT_CONTENT)
    html = html.replace("{{footer_left}}", "长方形和正方形的面积")
    html = html.replace("{{footer_right}}", "小学数学 - 三年级 - 5/12")

    test_html = Path("test_output/test_render.html").absolute()
    test_html.parent.mkdir(exist_ok=True)
    test_html.write_text(html, encoding="utf-8")

    output_png = Path("test_output/test_render.png").absolute()

    print("启动 Playwright...")
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        context = await browser.new_context(viewport={"width": 1920, "height": 1080})
        page = await context.new_page()

        print("加载 HTML...")
        await page.goto(f"file://{test_html}")

        print("等待字体加载...")
        await page.evaluate("document.fonts.ready")
        await page.wait_for_timeout(800)

        print("截图...")
        await page.screenshot(path=str(output_png), full_page=False)

        await browser.close()

    print()
    print("OK 渲染完成")
    print("PNG:", output_png)


if __name__ == "__main__":
    asyncio.run(render())
