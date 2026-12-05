-- Migration 003 — Radar produits (bascule de l'espionnage publicitaire
-- vers l'intelligence boutique). Idempotente.
--
-- Contexte : l'API Meta Ad Library ne renvoie pas les publicités
-- commerciales hors UE, et le Creative Center TikTok ne couvre pas
-- l'Afrique subsaharienne. Les produits gagnants sont donc déduits du
-- suivi des catalogues Shopify dans le temps, sur endpoints publics.

-- Annuaire de boutiques suivies
alter table shopify_stores add column if not exists country text;
alter table shopify_stores add column if not exists is_tracked boolean not null default false;
alter table shopify_stores add column if not exists tracked_at timestamptz;
alter table shopify_stores add column if not exists last_crawled_at timestamptz;
alter table shopify_stores add column if not exists crawl_count integer not null default 0;

-- Historique produit par boutique : une ligne par (boutique, produit),
-- enrichie à chaque passage. Série temporelle compressée en compteurs.
alter table shopify_products add column if not exists product_key text;
alter table shopify_products add column if not exists first_seen_at date;
alter table shopify_products add column if not exists last_seen_at date;
alter table shopify_products add column if not exists crawl_count integer not null default 0;
alter table shopify_products add column if not exists featured_count integer not null default 0;
alter table shopify_products add column if not exists variants_first integer;
alter table shopify_products add column if not exists winning_score integer;
alter table shopify_products add column if not exists confidence text;
alter table shopify_products add column if not exists africa_potential integer;
alter table shopify_products add column if not exists signals jsonb default '{}'::jsonb;
alter table shopify_products add column if not exists updated_at timestamptz not null default now();

create unique index if not exists uniq_store_product on shopify_products (store_id, handle);
create index if not exists idx_sp_score on shopify_products (winning_score desc nulls last);
create index if not exists idx_sp_key on shopify_products (product_key);
create index if not exists idx_stores_tracked on shopify_stores (is_tracked) where is_tracked;
