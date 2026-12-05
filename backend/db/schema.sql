-- ============================================================================
-- TRENDORA — Schéma PostgreSQL (compatible Supabase)
-- ----------------------------------------------------------------------------
-- Convention : la table `auth.users` est gérée par Supabase Auth.
-- On crée une table `profiles` liée 1-1 à `auth.users` pour stocker le métier.
-- Toutes les tables sont protégées par RLS (Row Level Security).
-- ============================================================================

create extension if not exists "uuid-ossp";
create extension if not exists "pg_trgm";        -- recherche full-text / similarité
create extension if not exists "unaccent";       -- recherche insensible aux accents (FR)

-- ----------------------------------------------------------------------------
-- ENUMS
-- ----------------------------------------------------------------------------
do $$ begin
  create type plan_tier as enum ('free', 'starter', 'pro', 'agency');
exception when duplicate_object then null; end $$;

do $$ begin
  create type ad_platform as enum ('facebook', 'instagram', 'tiktok', 'messenger', 'audience_network');
exception when duplicate_object then null; end $$;

do $$ begin
  create type product_category as enum ('sante', 'beaute', 'maison', 'automobile', 'fitness', 'mode', 'tech', 'autre');
exception when duplicate_object then null; end $$;

do $$ begin
  create type generation_type as enum ('script', 'angles', 'facebook_ad', 'tiktok_hook', 'full_pack');
exception when duplicate_object then null; end $$;

-- ----------------------------------------------------------------------------
-- PROFILES (1-1 avec auth.users)
-- ----------------------------------------------------------------------------
create table if not exists profiles (
  id              uuid primary key references auth.users(id) on delete cascade,
  email           text,
  full_name       text,
  country         text default 'SN',          -- ISO-3166 alpha-2
  plan            plan_tier not null default 'free',
  -- Quota d'usage IA réinitialisé chaque mois (voir fonction reset_monthly_quota)
  ai_credits_used   integer not null default 0,
  ai_credits_limit  integer not null default 15,
  -- Quotas mensuels (limites dérivées du plan côté API)
  searches_used        integer not null default 0,
  store_analyses_used  integer not null default 0,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now()
);

-- ----------------------------------------------------------------------------
-- ADS — bibliothèque de publicités collectées (Meta Ad Library, TikTok, etc.)
-- ----------------------------------------------------------------------------
create table if not exists ads (
  id                uuid primary key default uuid_generate_v4(),
  external_id       text,                       -- ad_archive_id Meta, etc.
  platform          ad_platform not null default 'facebook',

  -- Annonceur / page
  page_name         text,
  page_id           text,

  -- Contenu créatif
  headline          text,
  body_text         text,
  cta_text          text,
  media_type        text,                       -- 'video' | 'image' | 'carousel'
  media_url         text,
  thumbnail_url     text,
  landing_url       text,                       -- lien boutique
  shopify_domain    text,                       -- domaine extrait si Shopify détecté

  -- Ciblage / diffusion
  countries         text[] default '{}',        -- ['SN','CI','CM',...]
  languages         text[] default '{}',        -- ['fr','wo',...]
  first_seen_at     date,
  last_seen_at      date,
  days_active       integer generated always as (
                      greatest(0, coalesce(last_seen_at, first_seen_at) - coalesce(first_seen_at, last_seen_at))
                    ) stored,

  -- Signaux d'engagement (best-effort, selon source)
  variants_count    integer default 1,          -- nb de créatifs/variantes de l'annonce
  reactions_count   integer default 0,
  comments_count    integer default 0,
  shares_count      integer default 0,

  -- Scoring (calculé côté backend, mis en cache ici)
  winning_score     integer,                    -- 0..100
  confidence        text,                        -- 'faible' | 'moyenne' | 'elevee'
  africa_potential  integer,                    -- 0..100

  category          product_category default 'autre',
  raw               jsonb,                       -- payload brut de la source
  created_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now(),

  unique (platform, external_id)
);

create index if not exists idx_ads_countries     on ads using gin (countries);
create index if not exists idx_ads_score          on ads (winning_score desc nulls last);
create index if not exists idx_ads_category       on ads (category);
create index if not exists idx_ads_days_active    on ads (days_active desc);
create index if not exists idx_ads_body_trgm      on ads using gin (lower(coalesce(body_text,'')) gin_trgm_ops);
create index if not exists idx_ads_page_trgm      on ads using gin (lower(coalesce(page_name,'')) gin_trgm_ops);

-- ----------------------------------------------------------------------------
-- PRODUCTS — bibliothèque produits curée
-- ----------------------------------------------------------------------------
create table if not exists products (
  id              uuid primary key default uuid_generate_v4(),
  name            text not null,
  slug            text unique,
  category        product_category not null default 'autre',
  description     text,
  cost_price      numeric(10,2),                -- prix d'achat estimé (USD)
  suggested_price numeric(10,2),                -- prix de vente conseillé (devise locale gérée à l'affichage)
  images          text[] default '{}',
  videos          text[] default '{}',
  -- Contenu marketing pré-généré (peut être enrichi par l'IA à la volée)
  marketing_angles jsonb default '[]'::jsonb,   -- [{name, rationale}]
  ad_scripts       jsonb default '[]'::jsonb,    -- [{hook, probleme, solution, promesse, cta}]
  related_ad_ids   uuid[] default '{}',          -- publicités similaires (ads.id)
  trend_score      integer,                      -- 0..100 momentum marché
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now()
);
create index if not exists idx_products_category on products (category);
create index if not exists idx_products_name_trgm on products using gin (lower(name) gin_trgm_ops);

-- ----------------------------------------------------------------------------
-- SHOPIFY_STORES — analyses de boutiques (cache)
-- ----------------------------------------------------------------------------
create table if not exists shopify_stores (
  id              uuid primary key default uuid_generate_v4(),
  domain          text not null unique,          -- ex: ma-boutique.com
  store_name      text,
  theme_name      text,
  theme_id        text,
  currency        text,
  detected_apps   text[] default '{}',           -- ['loox','klaviyo','judgeme',...]
  collections     jsonb default '[]'::jsonb,
  product_count   integer,
  best_sellers    jsonb default '[]'::jsonb,      -- estimation heuristique
  analyzed_at     timestamptz not null default now(),
  raw             jsonb,
  -- Annuaire : boutiques parcourues périodiquement par le worker
  country         text,
  platform        text not null default 'shopify',   -- 'shopify' | 'woocommerce'
  is_tracked      boolean not null default false,
  tracked_at      timestamptz,
  last_crawled_at timestamptz,
  crawl_count     integer not null default 0
);

create table if not exists shopify_products (
  id              uuid primary key default uuid_generate_v4(),
  store_id        uuid not null references shopify_stores(id) on delete cascade,
  shopify_id      bigint,
  title           text,
  handle          text,
  price_min       numeric(10,2),
  price_max       numeric(10,2),
  image_url       text,
  position        integer,                       -- rang dans la collection (signal best-seller)
  variants_count  integer,
  published_at    timestamptz,
  created_at      timestamptz not null default now(),
  -- Série temporelle compressée en compteurs (voir migration 003)
  product_key     text,                          -- titre normalisé, pour le recoupement inter-boutiques
  first_seen_at   date,
  last_seen_at    date,
  crawl_count     integer not null default 0,
  featured_count  integer not null default 0,    -- passages où le produit était en page d'accueil
  variants_first  integer,                       -- variantes au premier repérage (mesure la croissance)
  winning_score   integer,
  confidence      text,
  africa_potential integer,
  signals         jsonb default '{}'::jsonb,
  updated_at      timestamptz not null default now()
);
create unique index if not exists uniq_store_product on shopify_products (store_id, handle);
create index if not exists idx_sp_score on shopify_products (winning_score desc nulls last);
create index if not exists idx_sp_key on shopify_products (product_key);
create index if not exists idx_stores_tracked on shopify_stores (is_tracked) where is_tracked;
create index if not exists idx_stores_platform on shopify_stores (platform);
create index if not exists idx_shopify_products_store on shopify_products (store_id);

-- ----------------------------------------------------------------------------
-- AI_GENERATIONS — historique des contenus générés (+ comptage quota)
-- ----------------------------------------------------------------------------
create table if not exists ai_generations (
  id              uuid primary key default uuid_generate_v4(),
  user_id         uuid not null references profiles(id) on delete cascade,
  product_id      uuid references products(id) on delete set null,
  type            generation_type not null,
  input           jsonb,                         -- contexte fourni à l'IA
  output          jsonb,                         -- résultat structuré
  model           text,                          -- 'claude-...' | 'gpt-...'
  tokens_used     integer,
  created_at      timestamptz not null default now()
);
create index if not exists idx_ai_gen_user on ai_generations (user_id, created_at desc);

-- ----------------------------------------------------------------------------
-- FAVORITES — favoris polymorphes (pub ou produit)
-- ----------------------------------------------------------------------------
create table if not exists favorites (
  id              uuid primary key default uuid_generate_v4(),
  user_id         uuid not null references profiles(id) on delete cascade,
  ad_id           uuid references ads(id) on delete cascade,
  product_id      uuid references products(id) on delete cascade,
  note            text,
  created_at      timestamptz not null default now(),
  check (num_nonnulls(ad_id, product_id) = 1)    -- exactement une cible
);
create unique index if not exists uniq_fav_ad      on favorites (user_id, ad_id)      where ad_id is not null;
create unique index if not exists uniq_fav_product on favorites (user_id, product_id) where product_id is not null;

-- ----------------------------------------------------------------------------
-- SEARCH_HISTORY
-- ----------------------------------------------------------------------------
create table if not exists search_history (
  id              uuid primary key default uuid_generate_v4(),
  user_id         uuid not null references profiles(id) on delete cascade,
  query           text,
  filters         jsonb,
  results_count   integer,
  created_at      timestamptz not null default now()
);
create index if not exists idx_search_user on search_history (user_id, created_at desc);

-- ============================================================================
-- TRIGGERS
-- ============================================================================
-- 1) updated_at automatique
create or replace function set_updated_at() returns trigger as $$
begin new.updated_at = now(); return new; end;
$$ language plpgsql;

drop trigger if exists trg_profiles_updated on profiles;
create trigger trg_profiles_updated before update on profiles
  for each row execute function set_updated_at();
drop trigger if exists trg_ads_updated on ads;
create trigger trg_ads_updated before update on ads
  for each row execute function set_updated_at();
drop trigger if exists trg_products_updated on products;
create trigger trg_products_updated before update on products
  for each row execute function set_updated_at();

-- 2) Création auto du profil à l'inscription Supabase
create or replace function handle_new_user() returns trigger as $$
begin
  insert into public.profiles (id, email, full_name)
  values (new.id, new.email, new.raw_user_meta_data->>'full_name')
  on conflict (id) do nothing;
  return new;
end;
$$ language plpgsql security definer;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function handle_new_user();

-- 3) Réinitialisation mensuelle des quotas (à appeler via cron Supabase)
create or replace function reset_monthly_quota() returns void as $$
begin update profiles set ai_credits_used = 0, searches_used = 0, store_analyses_used = 0; end;
$$ language plpgsql;

-- ============================================================================
-- ROW LEVEL SECURITY
-- ----------------------------------------------------------------------------
-- ads / products / shopify_* = contenu catalogue : lecture pour tout user connecté,
-- écriture réservée au backend (service_role bypasse la RLS).
-- profiles / ai_generations / favorites / search_history = données privées user.
-- ============================================================================
alter table profiles        enable row level security;
alter table ads             enable row level security;
alter table products        enable row level security;
alter table shopify_stores  enable row level security;
alter table shopify_products enable row level security;
alter table ai_generations  enable row level security;
alter table favorites       enable row level security;
alter table search_history  enable row level security;

-- Catalogue : lecture pour les authentifiés
create policy "read_catalog_ads"      on ads             for select to authenticated using (true);
create policy "read_catalog_products" on products        for select to authenticated using (true);
create policy "read_catalog_stores"   on shopify_stores  for select to authenticated using (true);
create policy "read_catalog_sp"       on shopify_products for select to authenticated using (true);

-- Profil : un user ne voit/modifie que le sien
create policy "own_profile_select" on profiles for select using (auth.uid() = id);
create policy "own_profile_update" on profiles for update using (auth.uid() = id);

-- Données privées : CRUD limité au propriétaire
create policy "own_gen_all"   on ai_generations for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "own_fav_all"   on favorites      for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "own_search_all" on search_history for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

-- ============================================================================
-- PAYMENTS — journal des paiements/abonnements (Phase 5, monétisation)
-- Écrit par le backend (service role) à la réception d'un webhook signé.
-- ============================================================================
create table if not exists payments (
  id          uuid primary key default uuid_generate_v4(),
  user_id     uuid not null references profiles(id) on delete cascade,
  provider    text not null,                         -- 'paystack' | 'flutterwave' | 'stripe'
  reference   text,                                  -- référence/tx_ref du fournisseur
  plan        text,
  amount      bigint,
  currency    text,
  status      text not null default 'success',
  raw         jsonb,
  created_at  timestamptz not null default now()
);
create unique index if not exists uniq_payment_ref on payments (provider, reference) where reference is not null;
create index if not exists idx_payments_user on payments (user_id, created_at desc);

alter table payments enable row level security;
-- Lecture limitée au propriétaire ; l'écriture passe par le service role (webhook).
create policy "own_payments_select" on payments for select using (auth.uid() = user_id);
