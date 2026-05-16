# 希沃课研 π · AI 微课自动生成 Agent

> 一份教案,一堂好课 — AI 把教师 4 小时备课压缩为 5 分钟

## 🌐 在线体验

**Demo**: http://122.51.240.252:3000

建议使用 Chrome / Safari 打开

## 💡 项目简介

K12 教师备一节微课需 4 小时,80% 时间在做 PPT、写讲稿、配音、剪辑等体力活。希沃课研 π 把这 4 小时压缩为 1 次上传 + 5 分钟等待 — AI 做了 95% 的工作,但 100% 是您的课。

**核心理念**:AI 不"代替"老师讲课 — AI "复述"老师的话。教学逻辑、重点判断 100% 来自老师;AI 只做体力活(拆分知识点、合成语音、剪辑视频)。

## 🚀 五大核心创新

### 1. 多模型评分共识(LLM-as-Judge)

DeepSeek + 通义千问 + Kimi 三个国产大模型并行独立提取候选知识点,再由第 4 个评委模型按 3 维度(准确性 / 教学价值 / 具体性)打分排序,合并语义相似项后取 Top 3,显著降低单模型偏见。

### 2. 教案锚点 RAG

用 BGE 中文 embedding 把老师教案切片,生成每页讲稿时,用语义相似度检索教案中最相关的段落作为 LLM 上下文,让讲稿优先复述教师原话,根本性解决"AI 生成讲稿很机械"的问题。

### 3. 跨页场景区分(父-子标签)

同一概念在多个页面反复出现时,用"父概念 -- 子场景"标签格式区分,避免"AI 反复输出同一标签"的视觉污染。

### 4. Human-in-the-loop 用户审核

Pipeline 主动暂停,把 AI 提取的所有知识点呈现给老师审核(编辑/删除/标重点),确认后 Pipeline 严格按审核结果生成讲稿。AI 不替代老师做判断,只放大老师的能力。

### 5. 三路径输入

仅 PPT / PPT + 教案(推荐,RAG 锚定) / 仅教案(AI 自动生成虚拟 PPT)三条路径共享同一套底层管线。

## 🤖 多 Agent 协作架构

```
DeepSeek Agent  →  候选知识点 A
通义千问 Agent  →  候选知识点 B   →  评分共识 Agent (3 维度打分 → Top 3)
Kimi Agent      →  候选知识点 C
                                       ↓
                                用户审核环节
                                       ↓
                                讲稿生成 (教案 RAG)
                                       ↓
                                Edge TTS + ffmpeg
```

## 🏗️ 技术栈

- **前端**:Next.js 15 + React + TypeScript
- **后端**:FastAPI + Python 3.13
- **AI 模型**:DeepSeek · 通义千问 · Kimi · BGE embedding
- **渲染 / 媒体**:Playwright · Edge TTS · ffmpeg
- **部署**:腾讯云轻量服务器 · OpenClaw 框架

## 📊 代码规模

- 总代码量:5500+ 行真实代码
- 后端:3894 行 Python(15 个 services 模块)
- 前端:1599 行 TypeScript / TSX
- 文件数:112 个
- 开发模式:Solo 全栈独立交付

## ⚙️ 本地运行

### 后端

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python run.py
```

### 前端

```bash
cd frontend
npm install
npm run dev
```

打开 http://localhost:3000

## 📝 环境变量

参考 `backend/.env.example`,需要配置:

- **DeepSeek**:https://platform.deepseek.com
- **通义千问**:https://dashscope.aliyun.com
- **Kimi (Moonshot)**:https://platform.moonshot.cn

## 🏆 作者

**郁钟凯 (Yu Zhongkai)** — Solo 全栈独立交付

- MSc Business Analytics @ HKU (2026)
- MS Real Estate & Infrastructure @ Johns Hopkins (2025-2026)
- GitHub: [@yzk-yu](https://github.com/yzk-yu)

---

⭐ 如果这个项目对你有帮助,欢迎给个 Star!