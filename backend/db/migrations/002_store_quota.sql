-- Migration 002 — Quota d'analyses de boutique
-- Les plans annonçaient une limite d'analyses (5 / 30 / 150 / illimité)
-- qui n'était jamais appliquée faute de compteur. Idempotent.

alter table profiles add column if not exists store_analyses_used integer not null default 0;

-- La remise à zéro mensuelle doit inclure le nouveau compteur.
create or replace function reset_monthly_quota() returns void as $$
begin
  update profiles
     set ai_credits_used = 0,
         searches_used = 0,
         store_analyses_used = 0;
end;
$$ language plpgsql;
