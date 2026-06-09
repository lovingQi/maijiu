"""切片 + Embedding 导入管线 [S1 · Checklist #8]

发布生效时调用：重建该条目的切片与向量。
"""
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.logging import logger
from app.knowledge.models import KnowledgeChunk, KnowledgeItem
from app.retrieval.chunking import chunk_text
from app.retrieval.embeddings import get_embedding_provider


def ingest_item(db: Session, item: KnowledgeItem) -> int:
    """对单个知识条目执行：清旧切片 -> 切片 -> Embedding -> 入库。

    Returns:
        生成的切片数量。
    """
    db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.item_id == item.id))

    # 标题并入正文头部，提升可检索性
    full_text = f"{item.title}\n{item.body}".strip()
    pieces = chunk_text(full_text)
    if not pieces:
        logger.warning(f"知识条目 {item.id} 无可切片内容")
        return 0

    embeddings = get_embedding_provider().embed(pieces)

    for content, vector in zip(pieces, embeddings):
        db.add(
            KnowledgeChunk(
                item_id=item.id,
                content=content,
                embedding=vector,
                meta={
                    "source": item.source,
                    "version": item.version,
                    "category": item.category.value,
                    "title": item.title,
                    "product_ref": item.product_ref,
                },
                tokens=len(content),
            )
        )
    db.flush()
    logger.info(f"知识条目 {item.id} 导入 {len(pieces)} 个切片")
    return len(pieces)
