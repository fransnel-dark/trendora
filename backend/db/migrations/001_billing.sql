-- Migration 001 — Monétisation (Phase 5)
-- À exécuter sur une base déjà déployée (avant Phase 5). Idempotent.
-- Les nouvelles installations n'en ont pas besoin : tout est dans schema.sql.

-- 1) Compteur de recherches mensuel sur le profil
alter table profiles add column if not exists searches_used integer not null default 0;

-- 2) Journal des paiements / abonnements
create table if not exists payments (
  id          uuid primary key default uuid_generate_v4(),
  user_id     uuid not null references profiles(id) on delete cascade,
  provider    text not null,
  reference   text,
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
drop policy if exists "own_payments_select" on payments;
create policy "own_payments_select" on payments for select using (auth.uid() = user_id);

-- 3) Réinitialisation mensuelle : inclure searches_used
create or replace function reset_monthly_quota() returns void as $$
begin update profiles set ai_credits_used = 0, searches_used = 0; end;
$$ language plpgsql;
