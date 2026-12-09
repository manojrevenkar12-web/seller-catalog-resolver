-- Product pages, listings and their 128-dimension embeddings in Postgres with pgvector.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS product_page (
    page_id      bigint PRIMARY KEY,
    category     text   NOT NULL,
    model_code   text,
    gtin         char(13),
    facets       jsonb  NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS listing (
    listing_id   bigint PRIMARY KEY,
    seller_id    bigint NOT NULL,
    category     text   NOT NULL,           -- published category
    facets       jsonb  NOT NULL DEFAULT '{}'::jsonb,
    gtin         char(13),
    page_id      bigint REFERENCES product_page(page_id),
    embedding    vector(128) NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now()
);

-- Approximate nearest neighbours by cosine distance, one index for the whole table; the category filter is applied
-- in the query. ef_search is set per session in the repository.
CREATE INDEX IF NOT EXISTS listing_embedding_hnsw ON listing USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);
CREATE INDEX IF NOT EXISTS listing_category ON listing (category);
CREATE INDEX IF NOT EXISTS listing_gtin ON listing (gtin) WHERE gtin IS NOT NULL;
