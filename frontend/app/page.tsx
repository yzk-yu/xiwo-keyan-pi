import Link from "next/link";

export default function Home() {
  return (
    <main className="min-h-screen bg-white relative overflow-hidden">
      {/* 背景装饰 */}
      <div
        className="absolute -top-32 -right-32 w-96 h-96 rounded-full opacity-40 blur-3xl"
        style={{ background: "var(--primary-light)" }}
      />
      <div
        className="absolute -bottom-32 -left-32 w-96 h-96 rounded-full opacity-40 blur-3xl"
        style={{ background: "var(--accent-light)" }}
      />

      <div className="relative max-w-6xl mx-auto px-8 pt-24 pb-16">
        {/* 顶部品牌 */}
        <div className="flex items-center gap-3 mb-20">
          <div
            className="w-10 h-10 rounded-xl flex items-center justify-center text-white font-bold text-lg"
            style={{ background: "var(--primary)" }}
          >
            π
          </div>
          <div>
            <div className="font-bold text-lg" style={{ color: "var(--text-dark)" }}>
              希沃课研 π
            </div>
            <div className="text-xs" style={{ color: "var(--text-light)" }}>
              AI 微课生成
            </div>
          </div>
        </div>

        {/* 主标题区 */}
        <div className="max-w-4xl mb-20">
          <span className="label mb-8 inline-block">教研工作流 · AI 助手</span>

          <h1
            className="font-bold leading-tight tracking-tight mb-8"
            style={{
              color: "var(--text-dark)",
              fontSize: "76px",
              letterSpacing: "-2px",
            }}
          >
            一份教案,
            <br />
            一堂好课。
          </h1>

          <p
            className="text-2xl leading-relaxed mb-12 max-w-3xl"
            style={{ color: "var(--text-mid)" }}
          >
            AI 帮你做完所有体力活——拆分知识点、生成讲稿、合成语音、剪辑视频。
            <br />
            但教学逻辑、重点判断、教学心得,100% 来自您。
          </p>

          <div className="flex gap-4 items-center">
            <Link
              href="/upload"
              className="btn-primary text-lg inline-flex items-center gap-2"
            >
              开始制作微课
              <span>→</span>
            </Link>
            <span className="text-sm" style={{ color: "var(--text-light)" }}>
              支持 PPT、教案,或两者同时上传
            </span>
          </div>
        </div>

        {/* 三条路径展示 */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-20">
          {[
            {
              icon: "📊",
              title: "仅 PPT",
              desc: "已有完整 PPT,快速生成讲解视频。AI 提取知识点并配音解说。",
              badge: "最快",
              badgeStyle: "label-success",
            },
            {
              icon: "📚",
              title: "PPT + 教案",
              desc: "最完整方案。PPT 作为画面骨架,教案中的教学心得通过 RAG 注入讲稿。",
              badge: "推荐",
              badgeStyle: "label-accent",
            },
            {
              icon: "📝",
              title: "仅教案",
              desc: "只有 Word 教案?AI 自动生成虚拟 PPT 结构和精美画面。",
              badge: "全自动",
              badgeStyle: "label",
            },
          ].map((item) => (
            <div key={item.title} className="card p-7">
              <div className="flex items-center justify-between mb-4">
                <div className="text-4xl">{item.icon}</div>
                <span className={item.badgeStyle}>{item.badge}</span>
              </div>
              <h3
                className="text-2xl font-bold mb-3"
                style={{ color: "var(--text-dark)" }}
              >
                {item.title}
              </h3>
              <p
                className="leading-relaxed"
                style={{ color: "var(--text-mid)" }}
              >
                {item.desc}
              </p>
            </div>
          ))}
        </div>

        {/* 特性列表 */}
        <div
          className="rounded-3xl p-10"
          style={{ background: "var(--bg-soft)" }}
        >
          <h2
            className="text-3xl font-bold mb-8"
            style={{ color: "var(--text-dark)" }}
          >
            让 AI 用你的话讲课
          </h2>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {[
              {
                title: "教案锚点机制",
                desc: "AI 检索教案中的具体段落,生成讲稿时优先使用您的措辞和教学心得",
              },
              {
                title: "教案格式智能识别",
                desc: "标准教案、提纲式、散文式自动分类,采用最合适的解析策略",
              },
              {
                title: "知识点重点标记",
                desc: "AI 自动判断重点知识,可由您审核确认,确保符合您的教学意图",
              },
              {
                title: "三条输入路径",
                desc: "PPT、教案、PPT+教案三种输入,适应不同备课习惯",
              },
            ].map((feat) => (
              <div key={feat.title} className="flex items-start gap-4">
                <div
                  className="flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center text-white font-bold text-sm mt-1"
                  style={{ background: "var(--primary)" }}
                >
                  ✓
                </div>
                <div>
                  <div
                    className="font-semibold mb-1"
                    style={{ color: "var(--text-dark)" }}
                  >
                    {feat.title}
                  </div>
                  <div
                    className="text-sm leading-relaxed"
                    style={{ color: "var(--text-mid)" }}
                  >
                    {feat.desc}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </main>
  );
}
