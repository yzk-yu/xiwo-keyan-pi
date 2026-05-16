/**
 * 后端 API 封装
 *
 * 后端运行在 http://localhost:8000
 */

export const API_BASE = "http://localhost:8000";

export type TaskStatus =
  | "pending"
  | "processing"
  | "awaiting_confirmation"
  | "completed"
  | "failed";

export type TaskStage =
  | "uploaded"
  | "parsing"
  | "indexing_lesson"
  | "extracting_kp"
  | "generating_script"
  | "tts"
  | "video_synth"
  | "lesson_only"
  | "done";

export type TaskMode = "ppt_only" | "lesson_only" | "ppt_with_lesson";

export interface TaskInfo {
  task_id: string;
  status: TaskStatus;
  stage?: TaskStage;
  progress?: number;
  mode?: TaskMode;
  theme?: string;
  message?: string;
  result_url?: string;
  slides?: SlideInfo[];
  outline_meta?: { format?: string; parser_used?: string };
  total_duration?: number;
  editable_data?: EditableData;
}

export interface EditableData {
  mode?: string;
  slides?: SlideInfo[];
  pages?: OutlinePage[];
  course_name?: string;
}

export interface OutlinePage {
  page_type: string;
  data: {
    title?: string;
    course_name?: string;
    subtitle?: string;
    grade?: string;
    objectives?: string[];
    question?: string;
    context?: string;
    key_points?: string[];
    is_emphasis?: boolean;
    memo?: string;
    problem?: string;
    steps?: string[];
    answer?: string;
    recap?: string[];
    homework?: string;
  };
}

export interface SlideInfo {
  index: number;
  page_type?: string;
  thumbnail_path?: string;
  extracted_text?: string;
  knowledge_points?: KnowledgePoint[];
  script?: string;
  duration?: number;
  lesson_chunks_used?: LessonChunkUsed[];
}

export interface KnowledgePoint {
  text: string;
  is_key: boolean;
  evidence?: string;
}

export interface LessonChunkUsed {
  id: string;
  text: string;
  score: number;
}

export interface UploadResponse {
  task_id: string;
  status: string;
  mode: TaskMode;
  message: string;
}

/**
 * 上传 PPT 和/或教案,启动后台 pipeline
 */
export type Theme = "modern" | "textbook" | "friendly";

export async function uploadFiles(
  pptFile: File | null,
  lessonFile: File | null,
  theme: Theme = "modern"
): Promise<UploadResponse> {
  if (!pptFile && !lessonFile) {
    throw new Error("请至少上传 PPT 或教案文件之一");
  }

  const formData = new FormData();
  if (pptFile) formData.append("ppt_file", pptFile);
  if (lessonFile) formData.append("lesson_file", lessonFile);
  formData.append("theme", theme);

  const res = await fetch(`${API_BASE}/api/v1/upload`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`上传失败 (${res.status}): ${errText}`);
  }

  return res.json();
}

/**
 * 查询任务状态
 */
export async function getTaskStatus(taskId: string): Promise<TaskInfo> {
  const res = await fetch(`${API_BASE}/api/v1/status/${taskId}`);
  if (!res.ok) {
    throw new Error(`查询状态失败 (${res.status})`);
  }
  return res.json();
}

/**
 * 拼接视频/图片的完整 URL
 */
export function fullUrl(path: string): string {
  if (!path) return "";
  if (path.startsWith("http")) return path;
  if (path.startsWith("/static/")) return `${API_BASE}${path}`;
  if (path.startsWith("storage/")) return `${API_BASE}/static/${path.replace("storage/", "")}`;
  return `${API_BASE}${path}`;
}


/**
 * 提交用户确认后的数据
 */
export async function confirmTask(
  taskId: string,
  confirmedData: any
): Promise<{ task_id: string; status: string; message: string }> {
  const res = await fetch(`${API_BASE}/api/v1/confirm/${taskId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ confirmed_data: confirmedData }),
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`确认失败 (${res.status}): ${errText}`);
  }
  return res.json();
}

/**
 * 跳过确认 - 使用 AI 原始结果
 */
export async function skipConfirmation(
  taskId: string
): Promise<{ task_id: string; status: string; message: string }> {
  const res = await fetch(`${API_BASE}/api/v1/confirm/${taskId}/skip`, {
    method: "POST",
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`跳过失败 (${res.status}): ${errText}`);
  }
  return res.json();
}
