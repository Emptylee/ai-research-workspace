"""阶段一跑分: 重排到底有没有用?

只做验证, 不改项目检索代码。流程:

1. 读取本地小语料(一个 .md 就是一篇文档);
2. 用项目同款 embedding 模型(SiliconFlow `BAAI/bge-m3`)把文档和问题都转向量,
   按余弦相似度排出"重排前"的结果;
3. 取前若干候选交给 cross-encoder(`BAAI/bge-reranker-v2-m3`)重排, 得到"重排后"的结果;
4. 打印 recall@k / MRR 的前后对比表。

在 `backend/` 下运行:

    uv run python -m scripts.eval_rerank

重排这一步走 SiliconFlow 的 rerank 接口(与阶段二本地 TEI 用的是同款模型), 零本地下载。
需要 `backend/.env` 里的 `EMBEDDING_API_KEY`。接口连不上时脚本直接报错退出, 不会静默兜底。
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path

import httpx
from openai import OpenAI

from app.config import settings

_HERE = Path(__file__).resolve().parent
DEFAULT_CORPUS_DIR = _HERE / "eval_data" / "corpus"
DEFAULT_QUESTIONS = _HERE / "eval_data" / "questions.json"


@dataclass(frozen=True, slots=True)
class Question:
    id: str
    question: str
    relevant: set[str]


def _load_corpus(corpus_dir: Path) -> dict[str, str]:
    docs = {
        path.name: path.read_text(encoding="utf-8")
        for path in sorted(corpus_dir.glob("*.md"))
    }
    if not docs:
        raise SystemExit(f"语料目录里没有 .md 文件: {corpus_dir}")
    return docs


def _load_questions(path: Path) -> list[Question]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [
        Question(id=item["id"], question=item["question"], relevant=set(item["relevant"]))
        for item in raw
    ]


def _embed(texts: list[str]) -> list[list[float]]:
    client = OpenAI(api_key=settings.embedding_api_key, base_url=settings.embedding_base_url)
    response = client.embeddings.create(input=texts, model=settings.embedding_model)
    ordered = sorted(response.data, key=lambda item: item.index)
    vectors = [item.embedding for item in ordered]
    for vector in vectors:
        if len(vector) != settings.embedding_dimensions:
            raise SystemExit(
                f"向量维度 {len(vector)} 与配置的 {settings.embedding_dimensions} 不一致"
            )
    return vectors


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _ranked_docs(scores: dict[str, float]) -> list[str]:
    return sorted(scores, key=lambda doc: scores[doc], reverse=True)


RERANK_MODEL = "BAAI/bge-reranker-v2-m3"
DEFAULT_RERANK_URL = f"{settings.embedding_base_url.rstrip('/')}/rerank"


def _rerank(rerank_url: str, query: str, texts: list[str]) -> list[int]:
    """返回按 cross-encoder 打分从高到低排好的候选下标。"""
    try:
        response = httpx.post(
            rerank_url,
            headers={"Authorization": f"Bearer {settings.embedding_api_key}"},
            json={"model": RERANK_MODEL, "query": query, "documents": texts},
            timeout=60.0,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise SystemExit(f"重排接口不可用 ({rerank_url}): {exc}") from exc
    results = response.json()["results"]
    ranked = sorted(results, key=lambda item: item["relevance_score"], reverse=True)
    return [int(item["index"]) for item in ranked]


def _recall_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    if not relevant:
        return 0.0
    return len(set(ranked[:k]) & relevant) / len(relevant)


def _reciprocal_rank(ranked: list[str], relevant: set[str], k: int) -> float:
    for position, doc in enumerate(ranked[:k], start=1):
        if doc in relevant:
            return 1.0 / position
    return 0.0


def _rank_of(ranked: list[str], relevant: set[str]) -> int | None:
    for position, doc in enumerate(ranked, start=1):
        if doc in relevant:
            return position
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS_DIR)
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    parser.add_argument("--rerank-url", default=DEFAULT_RERANK_URL)
    parser.add_argument("--k", type=int, default=3, help="最终返回篇数, 用于算 recall@k / MRR")
    parser.add_argument("--candidate-k", type=int, default=8, help="送去重排的候选篇数")
    args = parser.parse_args()

    if args.candidate_k < args.k:
        raise SystemExit("--candidate-k 必须大于等于 --k")

    corpus = _load_corpus(args.corpus)
    doc_ids = list(corpus)
    questions = _load_questions(args.questions)

    print(
        f"语料 {len(doc_ids)} 篇 | 问题 {len(questions)} 条 | "
        f"k={args.k} candidate_k={args.candidate_k}"
    )
    print(f"重排接口 {args.rerank_url}\n")

    doc_vectors = _embed([corpus[doc] for doc in doc_ids])
    query_vectors = _embed([q.question for q in questions])

    base_recall = base_recall1 = base_rr = 0.0
    rerank_recall = rerank_recall1 = rerank_rr = 0.0
    rows: list[tuple[Question, int | None, int | None, float, float, float, float]] = []

    for question, query_vector in zip(questions, query_vectors, strict=True):
        scores = {
            doc: _cosine(query_vector, vector)
            for doc, vector in zip(doc_ids, doc_vectors, strict=True)
        }
        ranked = _ranked_docs(scores)
        base_top = ranked[: args.k]

        candidates = ranked[: args.candidate_k]
        order = _rerank(args.rerank_url, question.question, [corpus[doc] for doc in candidates])
        reranked = [candidates[index] for index in order]
        rerank_top = reranked[: args.k]

        b_recall = _recall_at_k(base_top, question.relevant, args.k)
        b_rr = _reciprocal_rank(base_top, question.relevant, args.k)
        r_recall = _recall_at_k(rerank_top, question.relevant, args.k)
        r_rr = _reciprocal_rank(rerank_top, question.relevant, args.k)

        base_recall += b_recall
        base_recall1 += _recall_at_k(base_top, question.relevant, 1)
        base_rr += b_rr
        rerank_recall += r_recall
        rerank_recall1 += _recall_at_k(rerank_top, question.relevant, 1)
        rerank_rr += r_rr
        rows.append(
            (
                question,
                _rank_of(candidates, question.relevant),
                _rank_of(reranked, question.relevant),
                b_recall,
                r_recall,
                b_rr,
                r_rr,
            )
        )

    total = len(questions)
    print(f"{'问题':<6}{'正确文档':<24}{'基线排名':>10}{'重排排名':>10}   变化")
    for question, base_rank, rr_rank, _b_recall, _r_recall, _b_rr, _r_rr in rows:
        improved = rr_rank is not None and (base_rank is None or rr_rank < base_rank)
        flag = "↑" if improved else ""
        base_text = "-" if base_rank is None else str(base_rank)
        rr_text = "-" if rr_rank is None else str(rr_rank)
        target = ",".join(sorted(question.relevant))
        print(f"{question.id:<6}{target:<24}{base_text:>10}{rr_text:>10}   {flag}")

    print("-" * 60)
    avg_b_recall = base_recall / total
    avg_r_recall = rerank_recall / total
    avg_b_recall1 = base_recall1 / total
    avg_r_recall1 = rerank_recall1 / total
    avg_b_rr = base_rr / total
    avg_r_rr = rerank_rr / total
    print(f"平均 recall@1   基线 {avg_b_recall1:.3f} -> 重排 {avg_r_recall1:.3f}")
    print(f"平均 recall@{args.k}   基线 {avg_b_recall:.3f} -> 重排 {avg_r_recall:.3f}")
    print(f"平均 MRR        基线 {avg_b_rr:.3f} -> 重排 {avg_r_rr:.3f}")

    delta_recall1 = avg_r_recall1 - avg_b_recall1
    delta_recall = avg_r_recall - avg_b_recall
    delta_rr = avg_r_rr - avg_b_rr
    deltas = (delta_recall1, delta_recall, delta_rr)
    print()
    if max(deltas) > 0:
        print(
            f"结论: 重排有提升 (recall@1 {delta_recall1:+.3f}, "
            f"recall@{args.k} {delta_recall:+.3f}, MRR {delta_rr:+.3f})。"
        )
    elif min(deltas) < 0:
        print(
            f"结论: 重排有下降 (recall@1 {delta_recall1:+.3f}, "
            f"recall@{args.k} {delta_recall:+.3f}, MRR {delta_rr:+.3f})。"
        )
    else:
        print("结论: 重排前后分数完全一致。")


if __name__ == "__main__":
    main()
