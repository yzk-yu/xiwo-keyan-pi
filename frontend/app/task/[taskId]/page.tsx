"use client";

import { useEffect, useState, useRef } from "react";
import { use } from "react";
import Link from "next/link";
import {
  getTaskStatus, TaskInfo, fullUrl, SlideInfo, EditableData, OutlinePage,
  confirmTask, skipConfirmation,
} from "@/lib/api";

const STAGE_LABELS: Record<string, string> = {
  uploaded: "已上传",
  parsing: "解析 PPT",
  indexing_lesson: "分析教案",
  extracting_kp: "提取知识点",
  confirmation: "等待确认",
  generating_script: "生成讲稿",
  tts: "合成语音",
  video_synth: "合成视频",
  lesson_only: "教案模式处理",
  confirming: "等待确认",
  outlining: "生成大纲",
  rendering: "渲染画面",
  indexing: "建立索引",
  script: "生成讲稿",
  video: "合成视频",
  done: "完成",
};

const STAGE_ORDER = [
  "uploaded",
  "parsing",
  "indexing_lesson",
  "extracting_kp",
  "confirmation",
  "generating_script",
  "tts",
  "video_synth",
  "done",
];

export default function TaskPage({ params }: { params: Promise<{ taskId: string }> }) {
  const { taskId } = use(params);
  const [task, setTask] = useState<TaskInfo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedSlide, setSelectedSlide] = useState<number>(0);
  const intervalRef = useRef<NodeJS.Timeout | null>(null);

  useEffect(() => {
    const poll = async () => {
      try {
        const data = await getTaskStatus(taskId);
        setTask(data);

        // 完成、失败、或等待确认时停止轮询
        if (data.status === "completed" || data.status === "failed") {
          if (intervalRef.current) {
            clearInterval(intervalRef.current);
            intervalRef.current = null;
          }
        }
      } catch (err: any) {
        setError(err.message || "查询失败");
      }
    };

    poll();
    intervalRef.current = setInterval(poll, 2000);

    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [taskId]);

  if (error) {
    return <ErrorView msg={error} />;
  }

  if (!task) {
    return <LoadingView />;
  }

  const isAwaiting = task.status === "awaiting_confirmation";
  const isDone = task.status === "completed";
  const isFailed = task.status === "failed";
  const isProcessing = (task.status === "processing" || task.status === "pending") && !isAwaiting;

  return (
    <main className="min-h-screen bg-white">
      <div className="max-w-6xl mx-auto px-8 py-12">
        {/* 顶部导航 */}
        <div className="flex items-center justify-between mb-12">
          <Link href="/" className="flex items-center gap-3 hover:opacity-80">
            <div className="w-9 h-9 rounded-xl flex items-center justify-center text-white font-bold" style={{ background: "var(--primary)" }}>π</div>
            <div className="font-bold text-lg" style={{ color: "var(--text-dark)" }}>希沃课研 π</div>
          </Link>
          <Link href="/upload" className="text-sm" style={{ color: "var(--text-light)" }}>+ 新建任务</Link>
        </div>

        {isAwaiting && <ConfirmView task={task} taskId={taskId} />}
        {isProcessing && <ProcessingView task={task} />}
        {isFailed && <FailedView task={task} />}
        {isDone && <CompletedView task={task} selectedSlide={selectedSlide} setSelectedSlide={setSelectedSlide} />}
      </div>
    </main>
  );
}

function ErrorView({ msg }: { msg: string }) {
  return (
    <main className="min-h-screen flex items-center justify-center bg-white px-8">
      <div className="text-center max-w-md">
        <div className="text-6xl mb-4">⚠</div>
        <h1 className="text-2xl font-bold mb-3" style={{ color: "var(--text-dark)" }}>查询失败</h1>
        <p style={{ color: "var(--text-mid)" }}>{msg}</p>
        <Link href="/upload" className="btn-primary inline-block mt-6">重新上传</Link>
      </div>
    </main>
  );
}

function LoadingView() {
  return (
    <main className="min-h-screen flex items-center justify-center bg-white">
      <div className="text-center" style={{ color: "var(--text-light)" }}>
        <div className="text-3xl mb-4 pulse">⏳</div>
        <div>正在加载任务...</div>
      </div>
    </main>
  );
}

function ProcessingView({ task }: { task: TaskInfo }) {
  const progress = task.progress || 0;
  const currentStage = task.stage || "uploaded";
  const stageLabel = STAGE_LABELS[currentStage] || currentStage;

  return (
    <div className="max-w-2xl mx-auto">
      <span className="label mb-4 inline-block">处理中</span>
      <h1 className="text-4xl font-bold mb-3" style={{ color: "var(--text-dark)", letterSpacing: "-1px" }}>正在为您生成微课</h1>
      <p className="text-lg mb-10" style={{ color: "var(--text-mid)" }}>{task.message || "正在处理..."}</p>

      <div className="mb-8">
        <div className="flex justify-between items-center mb-3">
          <span className="font-semibold" style={{ color: "var(--text-dark)" }}>{stageLabel}</span>
          <span className="font-bold text-2xl" style={{ color: "var(--primary)", fontFamily: "Inter" }}>{progress}%</span>
        </div>
        <div className="progress-bar"><div className="progress-fill" style={{ width: `${progress}%` }} /></div>
      </div>

      <div className="mt-6 text-center text-sm" style={{ color: "var(--text-light)" }}>
        💡 整个过程预计 3-8 分钟,请稍候
      </div>
    </div>
  );
}

function FailedView({ task }: { task: TaskInfo }) {
  return (
    <div className="max-w-2xl mx-auto text-center py-16">
      <div className="text-6xl mb-6">⚠</div>
      <h1 className="text-3xl font-bold mb-3" style={{ color: "var(--text-dark)" }}>处理失败</h1>
      <p className="text-lg mb-8" style={{ color: "var(--text-mid)" }}>{task.message || "未知错误"}</p>
      <Link href="/upload" className="btn-primary inline-block">重新上传</Link>
    </div>
  );
}

// ========== 确认页 ==========

function ConfirmView({ task, taskId }: { task: TaskInfo; taskId: string }) {
  const editable = task.editable_data;
  const isLessonOnly = editable?.mode === "lesson_only";

  if (isLessonOnly) {
    return <ConfirmLessonOnly task={task} taskId={taskId} />;
  }
  return <ConfirmPptKp task={task} taskId={taskId} />;
}

// ----- PPT 路径: 全平铺审核 (新版) -----

function ConfirmPptKp({ task, taskId }: { task: TaskInfo; taskId: string }) {
  const initialSlides: SlideInfo[] = task.editable_data?.slides || [];
  const [slides, setSlides] = useState<SlideInfo[]>(initialSlides);
  const [submitting, setSubmitting] = useState(false);
  const [expandedPage, setExpandedPage] = useState<number | null>(null);

  if (slides.length === 0) {
    return <div>暂无数据</div>;
  }

  // 统计
  const totalKps = slides.reduce((sum, s) => sum + (s.knowledge_points?.length || 0), 0);
  const totalKey = slides.reduce(
    (sum, s) => sum + (s.knowledge_points?.filter(k => k.is_key).length || 0),
    0
  );

  const handleAddKp = (slideIdx: number) => {
    const next = [...slides];
    const kps = next[slideIdx].knowledge_points || [];
    next[slideIdx] = {
      ...next[slideIdx],
      knowledge_points: [...kps, { text: "新知识点", is_key: false, evidence: "" }],
    };
    setSlides(next);
  };

  const handleDeleteKp = (slideIdx: number, kpIdx: number) => {
    const next = [...slides];
    const kps = [...(next[slideIdx].knowledge_points || [])];
    kps.splice(kpIdx, 1);
    next[slideIdx] = { ...next[slideIdx], knowledge_points: kps };
    setSlides(next);
  };

  const handleEditKp = (slideIdx: number, kpIdx: number, field: "text" | "is_key", value: any) => {
    const next = [...slides];
    const kps = [...(next[slideIdx].knowledge_points || [])];
    kps[kpIdx] = { ...kps[kpIdx], [field]: value };
    next[slideIdx] = { ...next[slideIdx], knowledge_points: kps };
    setSlides(next);
  };

  const handleToggleKey = (slideIdx: number, kpIdx: number) => {
    const next = [...slides];
    const kps = [...(next[slideIdx].knowledge_points || [])];
    kps[kpIdx] = { ...kps[kpIdx], is_key: !kps[kpIdx].is_key };
    next[slideIdx] = { ...next[slideIdx], knowledge_points: kps };
    setSlides(next);
  };

  const handleSubmit = async () => {
    setSubmitting(true);
    try {
      await confirmTask(taskId, { slides });
    } catch (err: any) {
      alert("提交失败: " + err.message);
      setSubmitting(false);
    }
  };

  const handleSkip = async () => {
    setSubmitting(true);
    try {
      await skipConfirmation(taskId);
    } catch (err: any) {
      alert("跳过失败: " + err.message);
      setSubmitting(false);
    }
  };

  return (
    <div className="pb-32">
      <div className="mb-8">
        <span className="label-accent label mb-3 inline-block">第 2 步</span>
        <h1 className="text-4xl font-bold mb-3" style={{ color: "var(--text-dark)", letterSpacing: "-1px" }}>
          审核 AI 提取的知识点
        </h1>
        <div className="flex items-center gap-4 text-sm" style={{ color: "var(--text-mid)" }}>
          <span>共 {slides.length} 页</span>
          <span>·</span>
          <span>{totalKps} 个知识点</span>
          <span>·</span>
          <span style={{ color: "var(--accent)" }}>{totalKey} 个标记为重点</span>
        </div>
        <p className="text-base mt-3" style={{ color: "var(--text-mid)" }}>
          扫一眼下面的知识点。觉得不对的, 点击那一行可以展开编辑。
        </p>
      </div>

      {/* 全平铺列表 */}
      <div className="space-y-2">
        {slides.map((slide, slideIdx) => {
          const kps = slide.knowledge_points || [];
          const isExpanded = expandedPage === slideIdx;

          return (
            <div
              key={slideIdx}
              className="card transition-all"
              style={{
                borderColor: isExpanded ? "var(--primary)" : "var(--border)",
                borderWidth: isExpanded ? "2px" : "1px",
              }}
            >
              {/* 摘要行 */}
              <button
                onClick={() => setExpandedPage(isExpanded ? null : slideIdx)}
                className="w-full text-left px-5 py-4 hover:bg-gray-50 transition-colors flex items-start gap-4"
                style={{ background: isExpanded ? "var(--primary-soft)" : "transparent" }}
              >
                {/* 页码 */}
                <div
                  className="flex-shrink-0 w-9 h-9 rounded-lg flex items-center justify-center text-sm font-bold mt-0.5"
                  style={{
                    background: isExpanded ? "var(--primary)" : "var(--bg-soft)",
                    color: isExpanded ? "white" : "var(--text-mid)",
                  }}
                >
                  {slideIdx + 1}
                </div>

                {/* 知识点摘要 */}
                <div className="flex-1 min-w-0">
                  {kps.length === 0 ? (
                    <div className="text-sm py-1.5" style={{ color: "var(--text-light)" }}>
                      (无知识点 · 标题页/过渡页)
                    </div>
                  ) : (
                    <div className="flex flex-wrap gap-2">
                      {kps.map((kp, kpIdx) => (
                        <span
                          key={kpIdx}
                          className="inline-flex items-center gap-1 px-3 py-1 rounded-lg text-sm"
                          style={{
                            background: kp.is_key ? "var(--accent-light)" : "var(--bg-soft)",
                            color: kp.is_key ? "var(--accent)" : "var(--text-dark)",
                            fontWeight: kp.is_key ? 600 : 500,
                            border: kp.is_key ? "1px solid var(--accent)" : "1px solid var(--border)",
                          }}
                        >
                          {kp.is_key && "★ "}
                          {kp.text}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                {/* 展开/收起箭头 */}
                <div
                  className="flex-shrink-0 text-xl mt-1 transition-transform"
                  style={{
                    color: "var(--text-light)",
                    transform: isExpanded ? "rotate(90deg)" : "rotate(0deg)",
                  }}
                >
                  ›
                </div>
              </button>

              {/* 展开的编辑区 */}
              {isExpanded && (
                <div className="border-t px-5 py-5" style={{ borderColor: "var(--border)", background: "white" }}>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                    {/* 左: PPT 缩略图 + 原文 */}
                    <div>
                      {slide.thumbnail_path && (
                        <div className="mb-3 card overflow-hidden">
                          <img
                            src={fullUrl(slide.thumbnail_path)}
                            alt=""
                            className="w-full"
                            style={{ aspectRatio: "16/9", objectFit: "cover" }}
                          />
                        </div>
                      )}
                      <div className="text-xs font-semibold mb-1.5" style={{ color: "var(--text-light)" }}>
                        AI 看到的原文
                      </div>
                      <div
                        className="text-sm leading-relaxed p-3 rounded-lg max-h-32 overflow-y-auto"
                        style={{ background: "var(--bg-soft)", color: "var(--text-mid)" }}
                      >
                        {slide.extracted_text || "(无文字)"}
                      </div>
                    </div>

                    {/* 右: 知识点编辑 */}
                    <div>
                      <div className="flex items-center justify-between mb-3">
                        <span className="text-xs font-semibold" style={{ color: "var(--text-light)" }}>
                          知识点 · 共 {kps.length} 个
                        </span>
                        <button
                          onClick={() => handleAddKp(slideIdx)}
                          className="text-xs font-semibold px-3 py-1 rounded-md"
                          style={{ background: "var(--primary-soft)", color: "var(--primary)" }}
                        >
                          + 添加
                        </button>
                      </div>

                      {kps.length === 0 && (
                        <div className="text-center py-8 text-sm rounded-lg" style={{ color: "var(--text-light)", background: "var(--bg-soft)" }}>
                          本页无知识点
                          <br />
                          <span className="text-xs">(标题/过渡页通常如此)</span>
                        </div>
                      )}

                      <div className="space-y-2">
                        {kps.map((kp, kpIdx) => (
                          <div
                            key={kpIdx}
                            className="flex items-center gap-2 p-2 rounded-lg"
                            style={{
                              background: kp.is_key ? "var(--accent-light)" : "var(--bg-soft)",
                              border: kp.is_key ? "1px solid var(--accent)" : "1px solid transparent",
                            }}
                          >
                            <button
                              onClick={() => handleToggleKey(slideIdx, kpIdx)}
                              className="flex-shrink-0 px-2 py-1 rounded text-xs font-bold"
                              style={{
                                background: kp.is_key ? "var(--accent)" : "white",
                                color: kp.is_key ? "white" : "var(--text-light)",
                                border: kp.is_key ? "none" : "1px solid var(--border)",
                              }}
                              title={kp.is_key ? "取消重点" : "标为重点"}
                            >
                              {kp.is_key ? "★ 重点" : "标重点"}
                            </button>
                            <input
                              type="text"
                              value={kp.text}
                              onChange={(e) => handleEditKp(slideIdx, kpIdx, "text", e.target.value)}
                              className="flex-1 px-2 py-1.5 rounded text-sm bg-white"
                              style={{ border: "1px solid var(--border)", color: "var(--text-dark)" }}
                            />
                            <button
                              onClick={() => handleDeleteKp(slideIdx, kpIdx)}
                              className="flex-shrink-0 text-xl text-red-400 hover:text-red-600 w-7"
                              title="删除"
                            >
                              ×
                            </button>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>

      <BottomActions onSubmit={handleSubmit} onSkip={handleSkip} submitting={submitting} />
    </div>
  );
}

// ----- 仅教案路径: 确认大纲 -----

function ConfirmLessonOnly({ task, taskId }: { task: TaskInfo; taskId: string }) {
  const initialPages = task.editable_data?.pages || [];
  const courseName = task.editable_data?.course_name || "";
  const [pages, setPages] = useState<OutlinePage[]>(initialPages);
  const [submitting, setSubmitting] = useState(false);

  const updatePage = (idx: number, updater: (p: OutlinePage) => OutlinePage) => {
    const next = [...pages];
    next[idx] = updater(next[idx]);
    setPages(next);
  };

  const handleSubmit = async () => {
    setSubmitting(true);
    try {
      await confirmTask(taskId, { pages, course_name: courseName, mode: "lesson_only" });
    } catch (err: any) {
      alert("提交失败: " + err.message);
      setSubmitting(false);
    }
  };

  const handleSkip = async () => {
    setSubmitting(true);
    try {
      await skipConfirmation(taskId);
    } catch (err: any) {
      alert("跳过失败: " + err.message);
      setSubmitting(false);
    }
  };

  const pageTypeLabel: Record<string, string> = {
    title: "📑 标题",
    objectives: "🎯 目标",
    intro: "💬 导入",
    concept: "💡 知识点",
    example: "✏️ 例题",
    summary: "🎉 总结",
  };

  return (
    <div>
      <div className="mb-8">
        <span className="label-accent label mb-3 inline-block">第 2 步</span>
        <h1 className="text-4xl font-bold mb-3" style={{ color: "var(--text-dark)", letterSpacing: "-1px" }}>
          审核虚拟课件大纲
        </h1>
        <p className="text-lg" style={{ color: "var(--text-mid)" }}>
          AI 根据您的教案生成了 {pages.length} 页大纲。您可以编辑标题、要点、标记重点。
        </p>
      </div>

      <div className="space-y-4 mb-8">
        {pages.map((page, idx) => (
          <div key={idx} className="card p-5">
            <div className="flex items-center gap-3 mb-4">
              <span className="text-sm font-bold w-8 h-8 rounded-lg flex items-center justify-center" style={{ background: "var(--primary)", color: "white" }}>{idx + 1}</span>
              <span className="font-semibold text-lg">{pageTypeLabel[page.page_type] || page.page_type}</span>
              {page.page_type === "concept" && (
                <label className="ml-auto flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={page.data.is_emphasis || false} onChange={(e) => updatePage(idx, p => ({ ...p, data: { ...p.data, is_emphasis: e.target.checked } }))} className="w-5 h-5" />
                  <span className="text-sm font-bold" style={{ color: page.data.is_emphasis ? "var(--accent)" : "var(--text-light)" }}>本节重点</span>
                </label>
              )}
            </div>

            {/* 根据 page_type 显示不同字段 */}
            {(page.page_type === "title") && (
              <div className="space-y-2">
                <input value={page.data.course_name || ""} onChange={(e) => updatePage(idx, p => ({ ...p, data: { ...p.data, course_name: e.target.value } }))} placeholder="课题名" className="w-full px-3 py-2 rounded-lg text-lg font-bold" style={{ border: "1px solid var(--border)" }} />
                <input value={page.data.subtitle || ""} onChange={(e) => updatePage(idx, p => ({ ...p, data: { ...p.data, subtitle: e.target.value } }))} placeholder="副标题" className="w-full px-3 py-2 rounded-lg" style={{ border: "1px solid var(--border)" }} />
              </div>
            )}

            {(page.page_type === "objectives") && (
              <ListEditor
                items={page.data.objectives || []}
                onChange={(items) => updatePage(idx, p => ({ ...p, data: { ...p.data, objectives: items } }))}
                placeholder="学习目标"
              />
            )}

            {(page.page_type === "intro") && (
              <div className="space-y-2">
                <input value={page.data.question || ""} onChange={(e) => updatePage(idx, p => ({ ...p, data: { ...p.data, question: e.target.value } }))} placeholder="引导问题" className="w-full px-3 py-2 rounded-lg" style={{ border: "1px solid var(--border)" }} />
                <textarea value={page.data.context || ""} onChange={(e) => updatePage(idx, p => ({ ...p, data: { ...p.data, context: e.target.value } }))} placeholder="情境描述" rows={2} className="w-full px-3 py-2 rounded-lg" style={{ border: "1px solid var(--border)" }} />
              </div>
            )}

            {(page.page_type === "concept") && (
              <div className="space-y-2">
                <input value={page.data.title || ""} onChange={(e) => updatePage(idx, p => ({ ...p, data: { ...p.data, title: e.target.value } }))} placeholder="知识点名称" className="w-full px-3 py-2 rounded-lg font-bold" style={{ border: "1px solid var(--border)" }} />
                <ListEditor
                  items={page.data.key_points || []}
                  onChange={(items) => updatePage(idx, p => ({ ...p, data: { ...p.data, key_points: items } }))}
                  placeholder="要点"
                />
                <input value={page.data.memo || ""} onChange={(e) => updatePage(idx, p => ({ ...p, data: { ...p.data, memo: e.target.value } }))} placeholder="关键提示/公式 (可选)" className="w-full px-3 py-2 rounded-lg" style={{ border: "1px solid var(--border)" }} />
              </div>
            )}

            {(page.page_type === "example") && (
              <div className="space-y-2">
                <input value={page.data.title || ""} onChange={(e) => updatePage(idx, p => ({ ...p, data: { ...p.data, title: e.target.value } }))} placeholder="例题标题" className="w-full px-3 py-2 rounded-lg font-bold" style={{ border: "1px solid var(--border)" }} />
                <textarea value={page.data.problem || ""} onChange={(e) => updatePage(idx, p => ({ ...p, data: { ...p.data, problem: e.target.value } }))} placeholder="题目" rows={2} className="w-full px-3 py-2 rounded-lg" style={{ border: "1px solid var(--border)" }} />
                <ListEditor
                  items={page.data.steps || []}
                  onChange={(items) => updatePage(idx, p => ({ ...p, data: { ...p.data, steps: items } }))}
                  placeholder="解题步骤"
                />
                <input value={page.data.answer || ""} onChange={(e) => updatePage(idx, p => ({ ...p, data: { ...p.data, answer: e.target.value } }))} placeholder="答案" className="w-full px-3 py-2 rounded-lg" style={{ border: "1px solid var(--border)" }} />
              </div>
            )}

            {(page.page_type === "summary") && (
              <div className="space-y-2">
                <ListEditor
                  items={page.data.recap || []}
                  onChange={(items) => updatePage(idx, p => ({ ...p, data: { ...p.data, recap: items } }))}
                  placeholder="回顾要点"
                />
                <textarea value={page.data.homework || ""} onChange={(e) => updatePage(idx, p => ({ ...p, data: { ...p.data, homework: e.target.value } }))} placeholder="课后作业" rows={2} className="w-full px-3 py-2 rounded-lg" style={{ border: "1px solid var(--border)" }} />
              </div>
            )}
          </div>
        ))}
      </div>

      <BottomActions onSubmit={handleSubmit} onSkip={handleSkip} submitting={submitting} />
    </div>
  );
}

type LabelDetailItem = { label: string; detail: string };
type ListEditorItem = string | LabelDetailItem;

function ListEditor({ items, onChange, placeholder }: { 
  items: ListEditorItem[]; 
  onChange: (items: ListEditorItem[]) => void; 
  placeholder: string 
}) {
  const [expandedIdx, setExpandedIdx] = useState<number | null>(null);

  // 判断当前数据是字符串数组还是对象数组
  const isObjectMode = items.length > 0 && typeof items[0] === "object" && items[0] !== null;

  // 取标签文本
  const getLabel = (item: ListEditorItem): string => {
    if (typeof item === "string") return item;
    return item.label || "";
  };

  // 取详情文本
  const getDetail = (item: ListEditorItem): string => {
    if (typeof item === "string") return "";
    return item.detail || "";
  };

  const handleEditLabel = (i: number, value: string) => {
    const next = [...items];
    if (typeof next[i] === "object" && next[i] !== null) {
      next[i] = { ...(next[i] as LabelDetailItem), label: value };
    } else {
      next[i] = value;
    }
    onChange(next);
  };

  const handleEditDetail = (i: number, value: string) => {
    const next = [...items];
    if (typeof next[i] === "object" && next[i] !== null) {
      next[i] = { ...(next[i] as LabelDetailItem), detail: value };
    } else {
      // 字符串模式下,如果用户输入了 detail,自动升级为对象
      next[i] = { label: next[i] as string, detail: value };
    }
    onChange(next);
  };

  const handleDelete = (i: number) => {
    const next = [...items];
    next.splice(i, 1);
    onChange(next);
    if (expandedIdx === i) setExpandedIdx(null);
    else if (expandedIdx !== null && expandedIdx > i) setExpandedIdx(expandedIdx - 1);
  };

  const handleAdd = () => {
    if (isObjectMode) {
      onChange([...items, { label: "", detail: "" }]);
    } else {
      onChange([...items, ""]);
    }
  };

  return (
    <div className="space-y-2">
      {items.map((item, i) => {
        const label = getLabel(item);
        const detail = getDetail(item);
        const isExpanded = expandedIdx === i;
        const hasDetail = isObjectMode || detail;

        return (
          <div key={i} className="rounded-lg overflow-hidden" style={{ border: "1px solid var(--border)" }}>
            <div className="flex items-center gap-2 px-2 py-1.5">
              <span className="text-xs font-bold w-6 h-6 rounded flex items-center justify-center flex-shrink-0" style={{ background: "var(--primary-soft)", color: "var(--primary)" }}>{i + 1}</span>
              <input 
                type="text" 
                value={label} 
                onChange={(e) => handleEditLabel(i, e.target.value)} 
                placeholder={placeholder} 
                className="flex-1 px-3 py-2 rounded-lg" 
                style={{ border: "1px solid var(--border)" }} 
              />
              {hasDetail && (
                <button 
                  onClick={() => setExpandedIdx(isExpanded ? null : i)} 
                  className="text-xs px-2 py-1.5 rounded-lg font-semibold transition-colors"
                  style={{ 
                    background: isExpanded ? "var(--primary)" : "var(--bg-soft)", 
                    color: isExpanded ? "white" : "var(--text-mid)" 
                  }}
                >
                  {isExpanded ? "收起 ▲" : "详情 ▼"}
                </button>
              )}
              <button onClick={() => handleDelete(i)} className="text-xl text-red-500 hover:text-red-700 px-1">×</button>
            </div>
            {isExpanded && isObjectMode && (
              <div className="px-2 pb-2" style={{ background: "var(--bg-soft)" }}>
                <div className="text-xs font-semibold mb-1.5 mt-2 px-1" style={{ color: "var(--text-light)" }}>
                  详细内容
                </div>
                <textarea
                  value={detail}
                  onChange={(e) => handleEditDetail(i, e.target.value)}
                  placeholder="详细描述..."
                  rows={2}
                  className="w-full px-3 py-2 rounded-lg text-sm resize-none"
                  style={{ border: "1px solid var(--border)", background: "white" }}
                />
              </div>
            )}
          </div>
        );
      })}
      <button onClick={handleAdd} className="text-sm font-semibold px-3 py-1.5 rounded-lg" style={{ background: "var(--primary-soft)", color: "var(--primary)" }}>+ 添加{placeholder}</button>
    </div>
  );
}

function BottomActions({ onSubmit, onSkip, submitting }: { onSubmit: () => void; onSkip: () => void; submitting: boolean }) {
  return (
    <div className="sticky bottom-0 -mx-8 px-8 py-4 bg-white border-t" style={{ borderColor: "var(--border)" }}>
      <div className="max-w-6xl mx-auto flex items-center justify-between">
        <div className="text-sm" style={{ color: "var(--text-light)" }}>
          💡 您的修改将传给后续讲稿生成,确保 AI 按您的意图讲课
        </div>
        <div className="flex gap-3">
          <button onClick={onSkip} disabled={submitting} className="btn-secondary">跳过 (使用 AI 原始结果)</button>
          <button onClick={onSubmit} disabled={submitting} className="btn-primary">
            {submitting ? "提交中..." : "确认并继续 →"}
          </button>
        </div>
      </div>
    </div>
  );
}

function CompletedView({
  task,
  selectedSlide,
  setSelectedSlide,
}: {
  task: TaskInfo;
  selectedSlide: number;
  setSelectedSlide: (i: number) => void;
}) {
  const slides = task.slides || [];
  const current = slides[selectedSlide];

  return (
    <div>
      <div className="flex items-start justify-between mb-8 gap-6 flex-wrap">
        <div>
          <span className="label-success label mb-3 inline-block">✓ 制作完成</span>
          <h1 className="text-4xl font-bold mb-2" style={{ color: "var(--text-dark)", letterSpacing: "-1px" }}>您的微课已经准备好</h1>
          <div className="flex items-center gap-4 text-sm" style={{ color: "var(--text-mid)" }}>
            <span>共 {slides.length} 页</span>
            {task.total_duration && <span>· 时长 {Math.floor(task.total_duration / 60)} 分 {Math.round(task.total_duration % 60)} 秒</span>}
            {task.outline_meta?.format && <span>· 教案格式: {task.outline_meta.format}</span>}
          </div>
        </div>
        <Link href="/upload" className="btn-secondary">+ 制作新微课</Link>
      </div>

      {task.result_url && (
        <div className="mb-10 card overflow-hidden" style={{ background: "black" }}>
          <video controls className="w-full" style={{ maxHeight: "600px" }} src={fullUrl(task.result_url)}>您的浏览器不支持视频播放</video>
        </div>
      )}

      {slides.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-1">
            <div className="font-semibold mb-3" style={{ color: "var(--text-dark)" }}>全部页面</div>
            <div className="space-y-3 max-h-[700px] overflow-y-auto pr-2">
              {slides.map((slide, i) => (
                <SlideThumb key={i} slide={slide} index={i} active={i === selectedSlide} onClick={() => setSelectedSlide(i)} />
              ))}
            </div>
          </div>

          <div className="lg:col-span-2">
            {current && <SlideDetail slide={current} />}
          </div>
        </div>
      )}
    </div>
  );
}

function SlideThumb({ slide, index, active, onClick }: { slide: SlideInfo; index: number; active: boolean; onClick: () => void; }) {
  const pageTypeLabel: Record<string, string> = { title: "标题", objectives: "目标", intro: "导入", concept: "知识点", example: "例题", summary: "总结" };
  return (
    <button onClick={onClick} className="w-full text-left p-3 rounded-xl transition-all" style={{ background: active ? "var(--primary-soft)" : "white", border: `2px solid ${active ? "var(--primary)" : "var(--border)"}` }}>
      <div className="flex items-center gap-3 mb-2">
        <span className="text-xs font-bold w-7 h-7 rounded-md flex items-center justify-center" style={{ background: active ? "var(--primary)" : "var(--bg-soft)", color: active ? "white" : "var(--text-mid)" }}>{index + 1}</span>
        {slide.page_type && <span className="text-xs px-2 py-0.5 rounded-md" style={{ background: "var(--bg-soft)", color: "var(--text-mid)" }}>{pageTypeLabel[slide.page_type] || slide.page_type}</span>}
        {slide.duration && <span className="text-xs ml-auto" style={{ color: "var(--text-light)" }}>{Math.round(slide.duration)}s</span>}
      </div>
      {slide.thumbnail_path && <img src={fullUrl(slide.thumbnail_path)} alt={`Slide ${index + 1}`} className="w-full rounded-md" style={{ aspectRatio: "16/9", objectFit: "cover" }} />}
    </button>
  );
}

function SlideDetail({ slide }: { slide: SlideInfo }) {
  return (
    <div className="space-y-6">
      {slide.thumbnail_path && (
        <div className="card overflow-hidden">
          <img src={fullUrl(slide.thumbnail_path)} alt="Current slide" className="w-full" />
        </div>
      )}

      {slide.script && (
        <div className="card p-6">
          <div className="flex items-center gap-2 mb-3">
            <span className="label">🎙 AI 生成的讲稿</span>
            {slide.duration && <span className="text-sm" style={{ color: "var(--text-light)" }}>· 朗读约 {Math.round(slide.duration)} 秒</span>}
          </div>
          <p className="leading-relaxed text-lg" style={{ color: "var(--text-dark)" }}>{slide.script}</p>
        </div>
      )}

      {slide.knowledge_points && slide.knowledge_points.length > 0 && (
        <div className="card p-6">
          <div className="flex items-center gap-2 mb-3"><span className="label">💡 本页知识点</span></div>
          <div className="space-y-2">
            {slide.knowledge_points.map((kp, i) => (
              <div key={i} className="flex items-start gap-3 p-3 rounded-xl" style={{ background: kp.is_key ? "var(--accent-light)" : "var(--bg-soft)" }}>
                {kp.is_key && <span className="flex-shrink-0 px-2 py-0.5 rounded text-xs font-bold" style={{ background: "var(--accent)", color: "white" }}>重点</span>}
                <span style={{ color: "var(--text-dark)" }}>{kp.text}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {slide.lesson_chunks_used && slide.lesson_chunks_used.length > 0 && (
        <div className="card p-6">
          <div className="flex items-center gap-2 mb-3">
            <span className="label label-accent">📌 教案锚点</span>
            <span className="text-sm" style={{ color: "var(--text-light)" }}>· AI 引用了教案中这些段落</span>
          </div>
          <div className="space-y-3">
            {slide.lesson_chunks_used.map((chunk, i) => (
              <div key={i} className="p-4 rounded-xl text-sm" style={{ background: "var(--bg-soft)" }}>
                <div className="flex items-center gap-2 mb-2">
                  <span className="text-xs font-bold px-2 py-0.5 rounded" style={{ background: "var(--accent)", color: "white" }}>{chunk.id}</span>
                  <span style={{ color: "var(--text-light)" }}>相似度 {(chunk.score * 100).toFixed(0)}%</span>
                </div>
                <p className="leading-relaxed line-clamp-3" style={{ color: "var(--text-mid)" }}>{chunk.text}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
