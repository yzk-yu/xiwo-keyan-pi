"""教案检索模块

负责: 把教案片段建索引,根据查询找最相关的 top-k 片段
使用 BGE-small-zh-v1.5 中文 embedding 模型
"""
import numpy as np
from sentence_transformers import SentenceTransformer


_model = None


def get_model():
    """获取或加载 embedding 模型"""
    global _model
    if _model is None:
        print("[首次使用] 加载 BGE 中文 embedding 模型...")
        _model = SentenceTransformer("BAAI/bge-small-zh-v1.5")
        print("[OK] 模型加载完成")
    return _model


class LessonIndex:
    """教案检索索引"""

    def __init__(self, chunks):
        self.chunks = chunks
        self.embeddings = self._build_embeddings()

    def _build_embeddings(self):
        model = get_model()
        texts = [c["text"] for c in self.chunks]
        embeddings = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return embeddings

    def search(self, query, top_k=3, min_score=0.4):
        """检索 top-k 相关片段"""
        model = get_model()
        query_embedding = model.encode([query], normalize_embeddings=True)[0]
        scores = np.dot(self.embeddings, query_embedding)
        top_indices = np.argsort(scores)[::-1][:top_k]

        results = []
        for idx in top_indices:
            score = float(scores[idx])
            if score < min_score:
                continue
            results.append({
                "id": self.chunks[idx]["id"],
                "text": self.chunks[idx]["text"],
                "score": round(score, 3)
            })
        return results


def build_index(chunks):
    """便捷函数: 构建索引"""
    return LessonIndex(chunks)


if __name__ == "__main__":
    from app.services.lesson_parser import parse_lesson

    print("加载教案...")
    chunks = parse_lesson("examples/test_lesson.docx")
    print(f"教案共 {len(chunks)} 个片段")
    print()

    print("构建检索索引...")
    index = build_index(chunks)
    print("OK")
    print()

    queries = [
        "什么是面积",
        "长方形面积公式",
        "面积单位换算",
        "组合图形面积",
        "课堂游戏",
    ]

    for query in queries:
        print(f"查询: \'{query}\'")
        print("-" * 60)
        results = index.search(query, top_k=2)

        if not results:
            print("  (未找到相关片段)")
        else:
            for r in results:
                preview = r["text"][:100].replace("\n", " ")
                print(f"  [{r['id']}] (相似度 {r['score']})")
                print(f"     {preview}...")
        print()
