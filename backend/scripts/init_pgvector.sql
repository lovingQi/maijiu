-- 初始化扩展（容器首次启动时执行）
CREATE EXTENSION IF NOT EXISTS vector;
-- pg_trgm：支持关键词/全文相似检索（word_similarity / GIN 三元组索引）
CREATE EXTENSION IF NOT EXISTS pg_trgm;
