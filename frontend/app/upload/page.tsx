"use client";

import { useState, useRef } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { uploadFiles, Theme } from "@/lib/api";

export default function UploadPage() {
  const router = useRouter();
  const [pptFile, setPptFile] = useState<File | null>(null);
  const [lessonFile, setLessonFile] = useState<File | null>(null);
  const [theme, setTheme] = useState<Theme>("modern");
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const pptInputRef = useRef<HTMLInputElement>(null);
  const lessonInputRef = useRef<HTMLInputElement>(null);

  const handlePptChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (f) setPptFile(f);
  };

  const handleLessonChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (f) setLessonFile(f);
  };

  const handleDrop = (
    e: React.DragEvent<HTMLDivElement>,
    type: "ppt" | "lesson"
  ) => {
    e.preventDefault();
    const f = e.dataTransfer.files[0];
    if (!f) return;
    if (type === "ppt" && f.name.toLowerCase().endsWith(".pptx")) {
      setPptFile(f);
    } else if (type === "lesson" && f.name.toLowerCase().endsWith(".docx")) {
      setLessonFile(f);
    } else {
      setError(`文件类型不对,${type === "ppt" ? "PPT 需要 .pptx" : "教案需要 .docx"}`);
    }
  };

  const handleSubmit = async () => {
    if (!pptFile && !lessonFile) {
      setError("请至少选择 PPT 或教案文件之一");
      return;
    }
    setError(null);
    setUploading(true);
    try {
      const result = await uploadFiles(pptFile, lessonFile, theme);
      router.push(`/task/${result.task_id}`);
    } catch (err: any) {
      setError(err.message || "上传失败");
      setUploading(false);
    }
  };

  const mode = pptFile && lessonFile ? "ppt_with_lesson"
    : pptFile ? "ppt_only"
    : lessonFile ? "lesson_only" : null;

  const modeLabel = {
    ppt_only: { name: "仅 PPT 模式", desc: "AI 将根据 PPT 提取知识点并生成讲稿" },
    lesson_only: { name: "仅教案模式", desc: "AI 将自动生成虚拟 PPT 结构和画面" },
    ppt_with_lesson: { name: "PPT + 教案模式", desc: "最完整方案,讲稿将使用教案中的教学心得" },
  }[mode || "ppt_only"];

  return (
    <main className="min-h-screen bg-white">
      <div className="max-w-4xl mx-auto px-8 py-12">
        {/* 顶部导航 */}
        <div className="flex items-center justify-between mb-12">
          <Link href="/" className="flex items-center gap-3 hover:opacity-80">
            <div
              className="w-9 h-9 rounded-xl flex items-center justify-center text-white font-bold"
              style={{ background: "var(--primary)" }}
            >
              π
            </div>
            <div className="font-bold text-lg" style={{ color: "var(--text-dark)" }}>
              希沃课研 π
            </div>
          </Link>
          <Link href="/" className="text-sm" style={{ color: "var(--text-light)" }}>
            ← 返回首页
          </Link>
        </div>

        {/* 标题 */}
        <div className="mb-10">
          <span className="label mb-4 inline-block">第 1 步</span>
          <h1
            className="text-5xl font-bold mb-4"
            style={{ color: "var(--text-dark)", letterSpacing: "-1px" }}
          >
            上传您的备课文件
          </h1>
          <p className="text-lg" style={{ color: "var(--text-mid)" }}>
            PPT 和教案均可,两者同时上传效果最佳
          </p>
        </div>

        {/* 模式提示 */}
        {mode && (
          <div
            className="mb-8 p-5 rounded-2xl flex items-center gap-4"
            style={{ background: "var(--primary-soft)" }}
          >
            <div
              className="flex-shrink-0 w-12 h-12 rounded-xl flex items-center justify-center text-white text-xl font-bold"
              style={{ background: "var(--primary)" }}
            >
              {mode === "ppt_with_lesson" ? "✨" : mode === "lesson_only" ? "📝" : "📊"}
            </div>
            <div>
              <div className="font-semibold" style={{ color: "var(--text-dark)" }}>
                当前: {modeLabel.name}
              </div>
              <div className="text-sm" style={{ color: "var(--text-mid)" }}>
                {modeLabel.desc}
              </div>
            </div>
          </div>
        )}

        {/* 两个上传区 */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-8">
          {/* PPT 上传 */}
          <div>
            <div className="flex items-center gap-2 mb-3">
              <span className="text-2xl">📊</span>
              <span className="font-semibold" style={{ color: "var(--text-dark)" }}>
                PPT 课件
              </span>
              <span className="text-sm" style={{ color: "var(--text-light)" }}>
                .pptx 格式
              </span>
            </div>
            <div
              className={`drop-zone ${pptFile ? "has-file" : ""}`}
              onClick={() => pptInputRef.current?.click()}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => handleDrop(e, "ppt")}
            >
              <input
                ref={pptInputRef}
                type="file"
                accept=".pptx"
                onChange={handlePptChange}
                className="hidden"
              />
              {pptFile ? (
                <div>
                  <div className="text-3xl mb-2">✓</div>
                  <div
                    className="font-semibold mb-1 break-all"
                    style={{ color: "var(--text-dark)" }}
                  >
                    {pptFile.name}
                  </div>
                  <div className="text-sm" style={{ color: "var(--text-mid)" }}>
                    {(pptFile.size / 1024 / 1024).toFixed(1)} MB
                  </div>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      setPptFile(null);
                    }}
                    className="mt-3 text-sm underline"
                    style={{ color: "var(--text-light)" }}
                  >
                    重新选择
                  </button>
                </div>
              ) : (
                <div>
                  <div className="text-4xl mb-3" style={{ color: "var(--text-light)" }}>
                    📊
                  </div>
                  <div className="font-semibold mb-1" style={{ color: "var(--text-dark)" }}>
                    点击或拖拽上传 PPT
                  </div>
                  <div className="text-sm" style={{ color: "var(--text-light)" }}>
                    支持 .pptx 格式
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* 教案上传 */}
          <div>
            <div className="flex items-center gap-2 mb-3">
              <span className="text-2xl">📝</span>
              <span className="font-semibold" style={{ color: "var(--text-dark)" }}>
                教案 Word
              </span>
              <span className="text-sm" style={{ color: "var(--text-light)" }}>
                .docx 格式
              </span>
            </div>
            <div
              className={`drop-zone ${lessonFile ? "has-file" : ""}`}
              onClick={() => lessonInputRef.current?.click()}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => handleDrop(e, "lesson")}
            >
              <input
                ref={lessonInputRef}
                type="file"
                accept=".docx"
                onChange={handleLessonChange}
                className="hidden"
              />
              {lessonFile ? (
                <div>
                  <div className="text-3xl mb-2">✓</div>
                  <div
                    className="font-semibold mb-1 break-all"
                    style={{ color: "var(--text-dark)" }}
                  >
                    {lessonFile.name}
                  </div>
                  <div className="text-sm" style={{ color: "var(--text-mid)" }}>
                    {(lessonFile.size / 1024 / 1024).toFixed(1)} MB
                  </div>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      setLessonFile(null);
                    }}
                    className="mt-3 text-sm underline"
                    style={{ color: "var(--text-light)" }}
                  >
                    重新选择
                  </button>
                </div>
              ) : (
                <div>
                  <div className="text-4xl mb-3" style={{ color: "var(--text-light)" }}>
                    📝
                  </div>
                  <div className="font-semibold mb-1" style={{ color: "var(--text-dark)" }}>
                    点击或拖拽上传教案
                  </div>
                  <div className="text-sm" style={{ color: "var(--text-light)" }}>
                    支持 .docx 格式
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* 风格选择 */}
        <div className="mb-8">
          <div className="flex items-center gap-2 mb-3">
            <span className="text-2xl">🎨</span>
            <span className="font-semibold" style={{ color: "var(--text-dark)" }}>
              选择视觉风格
            </span>
            <span className="text-sm" style={{ color: "var(--text-light)" }}>
              影响生成视频的画面设计
            </span>
          </div>
          <div className="grid grid-cols-3 gap-4">
            {[
              { id: "modern" as Theme, name: "现代卡片", desc: "蓝橙现代风", colors: ["#3B5BDB", "#FFA94D"], bg: "#F8F9FA" },
              { id: "textbook" as Theme, name: "教材风", desc: "人教版庄重", colors: ["#1E4D8B", "#D63031"], bg: "#FAF5E9" },
              { id: "friendly" as Theme, name: "可爱友好", desc: "粉蓝绘本感", colors: ["#74C0FC", "#FF8FAB"], bg: "#FFFBF5" },
            ].map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setTheme(t.id)}
                className="rounded-2xl p-5 text-left transition-all"
                style={{
                  background: t.bg,
                  border: `3px solid ${theme === t.id ? t.colors[0] : "transparent"}`,
                  transform: theme === t.id ? "scale(1.02)" : "scale(1)",
                  boxShadow: theme === t.id ? `0 6px 20px ${t.colors[0]}33` : "none",
                }}
              >
                <div className="flex items-center gap-2 mb-2">
                  <div className="flex gap-1">
                    {t.colors.map((c, i) => (
                      <div
                        key={i}
                        className="w-6 h-6 rounded-md"
                        style={{ background: c }}
                      />
                    ))}
                  </div>
                  {theme === t.id && (
                    <span
                      className="ml-auto text-xs font-bold px-2 py-0.5 rounded-md text-white"
                      style={{ background: t.colors[0] }}
                    >
                      ✓ 已选
                    </span>
                  )}
                </div>
                <div className="font-bold mb-1" style={{ color: "var(--text-dark)" }}>
                  {t.name}
                </div>
                <div className="text-sm" style={{ color: "var(--text-mid)" }}>
                  {t.desc}
                </div>
              </button>
            ))}
          </div>
        </div>

        {/* 错误提示 */}
        {error && (
          <div
            className="mb-6 p-4 rounded-xl text-sm"
            style={{ background: "var(--danger-light)", color: "var(--danger)" }}
          >
            ⚠ {error}
          </div>
        )}

        {/* 提交按钮 */}
        <div className="flex items-center justify-between">
          <div className="text-sm" style={{ color: "var(--text-light)" }}>
            {!pptFile && !lessonFile
              ? "请至少上传一个文件"
              : `已选 ${[pptFile && "PPT", lessonFile && "教案"].filter(Boolean).join(" + ")}`}
          </div>
          <button
            onClick={handleSubmit}
            disabled={uploading || (!pptFile && !lessonFile)}
            className="btn-primary text-lg inline-flex items-center gap-2"
          >
            {uploading ? "上传中..." : "开始生成微课 →"}
          </button>
        </div>

        {/* 说明 */}
        <div
          className="mt-12 p-6 rounded-2xl text-sm leading-relaxed"
          style={{ background: "var(--bg-soft)", color: "var(--text-mid)" }}
        >
          <div className="font-semibold mb-2" style={{ color: "var(--text-dark)" }}>
            💡 提示
          </div>
          <ul className="space-y-1 list-disc pl-5">
            <li>整个过程预计 3-8 分钟,取决于内容长度</li>
            <li>教案中的"教学目标""教学重点""教学过程"等会被自动识别</li>
            <li>同时上传 PPT 和教案时,AI 会用教案中的措辞来生成讲稿</li>
          </ul>
        </div>
      </div>
    </main>
  );
}
