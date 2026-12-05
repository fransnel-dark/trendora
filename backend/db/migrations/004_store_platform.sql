-- Migration 004 — Support multi-plateforme
--
-- La table s'appelle shopify_stores pour des raisons historiques. Elle
-- accueille désormais aussi les boutiques WooCommerce, dont le Store API
-- (/wp-json/wc/store/v1/products) est public et actif par défaut depuis
-- la version 4.0, exactement comme le /products.json de Shopify.
alter table shopify_stores add column if not exists platform text not null default 'shopify';
create index if not exists idx_stores_platform on shopify_stores (platform);
