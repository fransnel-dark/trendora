# Trendora 🌍

**Le premier outil de recherche de produits gagnants et d'espionnage publicitaire pensé pour l'e-commerce africain francophone** (Sénégal, Côte d'Ivoire, Cameroun, Congo, Mali, Maroc…).

Inspiré de Minea / AfriSpy, avec une différence centrale : **focus Afrique** + **génération IA d'angles et de scripts adaptés aux consommateurs africains** (paiement à la livraison, commande WhatsApp, sensibilité prix en FCFA, réassurance).

> Ce dépôt est un **scaffold MVP fonctionnel** : architecture propre et évolutive, base de données, API, authentification, scoring « produit gagnant », analyse Shopify, IA marketing et dashboard. La feuille de route détaille la mise en production.

---

## 1. Architecture

```
┌─────────────────────┐      HTTPS/JWT      ┌──────────────────────┐
│   Frontend (Vercel) │ ──────────────────▶ │   API (Railway/VPS)  │
│  Next.js + Tailwind │                     │   FastAPI (Python)   │
└─────────┬───────────┘                     └──────────┬───────────┘
          │                                            │
          │ Auth (JWT)                                 │ SQL
          ▼                                            ▼
┌─────────────────────┐                     ┌──────────────────────┐
│   Supabase Auth     │                     │  PostgreSQL (Supabase)│
└─────────────────────┘                     └──────────────────────┘
                                                       ▲
                          ┌────────────────────────────┼───────────────────────┐
                          │                            │                        │
                   ┌──────┴──────┐            ┌────────┴────────┐      ┌────────┴────────┐
                   │ Meta Ad Lib │            │ Shopify (public)│      │  IA (Claude/GPT)│
                   │  (collecte) │            │   analyzer      │      │   marketing     │
                   └─────────────┘            └─────────────────┘      └─────────────────┘
```

**Principe clé** : Supabase gère l'authentification ; le backend FastAPI vérifie le JWT Supabase (HS256) et applique la logique métier ; PostgreSQL stocke catalogue + données privées, protégées par **RLS** (Row Level Security).

---

## 2. Stack technique

| Couche        | Technologie                                  |
|---------------|----------------------------------------------|
| Frontend      | Next.js 14 (App Router), TypeScript, Tailwind |
| Backend       | FastAPI, SQLAlchemy 2 (async), Pydantic v2    |
| Base de données | PostgreSQL (via Supabase)                   |
| Auth          | Supabase Auth (JWT)                           |
| Scraping      | httpx + BeautifulSoup, Playwright (fallback)  |
| IA            | Claude API (par défaut) / OpenAI API          |
| Hébergement   | Vercel (front) · Railway ou VPS (back)        |

---

## 3. Structure du dépôt

```
trendora/
├── backend/
│   ├── app/
│   │   ├── main.py            # point d'entrée FastAPI + CORS
│   │   ├── config.py          # variables d'environnement
│   │   ├── database.py        # connexion async SQLAlchemy
│   │   ├── models.py          # modèles ORM
│   │   ├── schemas.py         # DTO Pydantic
│   │   ├── auth.py            # vérification JWT Supabase + quota
│   │   ├── routers/           # endpoints : ads, shopify, ai_marketing, products
│   │   └── services/          # logique métier :
│   │       ├── scoring.py         #   score « produit gagnant » (transparent)
│   │       ├── meta_ads.py        #   collecte Meta Ad Library
│   │       ├── shopify_analyzer.py #  analyse boutique Shopify
│   │       └── ai_service.py      #   génération IA marketing (Afrique)
│   ├── worker/                # worker de collecte (Phase 2, cron-friendly)
│   │   ├── run.py                 #   CLI : --once / --loop / --demo
│   │   ├── collector.py           #   pipeline fetch→enrich→score→upsert (dédup)
│   │   ├── enrich.py              #   pays→ISO, catégorie, domaine Shopify, dates
│   │   └── seeds.py               #   requêtes + pays cibles + annonces démo
│   ├── db/schema.sql          # schéma PostgreSQL complet + RLS
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── app/                   # pages (dashboard, ia-marketing, …)
│   ├── components/Sidebar.tsx
│   ├── lib/api.ts             # client API authentifié
│   └── …config (tailwind, tsconfig, next)
└── docs/ROADMAP.md
```

---

## 4. Installation

### Pré-requis
Node 18+, Python 3.11+, un projet Supabase (gratuit), une clé API Claude ou OpenAI.

### 4.1 Base de données (Supabase)
1. Créez un projet sur supabase.com.
2. Dans **SQL Editor**, collez et exécutez `backend/db/schema.sql`.
3. Récupérez : `Settings → Database` (connection string), `Settings → API` (URL, anon key, service role key, **JWT Secret**).

### 4.2 Backend
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium          # pour le fallback de scraping
cp .env.example .env                 # puis renseignez les valeurs
uvicorn app.main:app --reload --port 8000
```
→ Docs interactives : http://localhost:8000/docs

### 4.3 Frontend
```bash
cd frontend
npm install
cp .env.local.example .env.local     # renseignez SUPABASE + API_URL
npm run dev
```
→ http://localhost:3000

### 4.4 Worker de collecte (Phase 2)
Le worker alimente la table `ads` (le dashboard et la recherche tournent ensuite sur ces données).

```bash
cd backend                           # avec le venv activé + .env renseigné

# Amorcer la base SANS token Meta (données de démo réalistes)
python -m worker.run --demo          # annonces de démo + bibliothèque produits curée

# Un passage de collecte réel (nécessite META_ACCESS_TOKEN dans .env)
python -m worker.run --once

# Boucle continue (worker dédié) — alternative au cron système
python -m worker.run --loop --interval 3600

# Cibler des requêtes / pays, forcer l'API officielle
python -m worker.run --once --source api \
    --queries "ceinture minceur,montre connectée" --countries "SN,CI"
```

**Fonctionnement** : pour chaque annonce → enrichissement (pays en codes ISO, catégorie déduite du texte, domaine Shopify, dates) → scoring mis en cache → `INSERT … ON CONFLICT (platform, external_id) DO UPDATE`. L'ingestion est **idempotente** : relancer le worker met à jour les annonces déjà vues (last_seen_at, engagement, score) au lieu de créer des doublons.

**Planification en production** : un cron horaire suffit pour démarrer.
```cron
0 * * * * cd /app/backend && /app/.venv/bin/python -m worker.run --once >> /var/log/trendora-worker.log 2>&1
```
Sur Railway/Render, configurez un *Cron Job* qui lance `python -m worker.run --once`.

---

## 5. API — endpoints principaux

| Méthode | Route                         | Description                                  |
|---------|-------------------------------|----------------------------------------------|
| GET     | `/api/health`                 | Healthcheck                                  |
| GET     | `/api/me`                     | Profil + quota IA de l'utilisateur connecté  |
| POST    | `/api/ads/search`             | Recherche de pubs (filtres + **filtre Afrique**) |
| GET     | `/api/ads/{id}/score`         | Score gagnant détaillé d'une pub             |
| POST    | `/api/shopify/analyze`        | Analyse d'une boutique Shopify               |
| POST    | `/api/ai/marketing`           | **Génération du pack marketing IA** (Wolof/Nouchi, WhatsApp) |
| GET     | `/api/products`               | Bibliothèque produits curée (filtre catégorie) |
| GET     | `/api/products/{id}`          | Fiche produit : angles, scripts, pubs similaires |
| GET     | `/api/products/winning`       | Top des publicités au meilleur score         |
| GET/POST/DELETE | `/api/favorites`      | Favoris (lister/joints, ajouter, retirer)    |
| GET     | `/api/stats/overview`         | Chiffres du tableau de bord (volumes, gagnants, quotas) |
| GET     | `/api/ai/history`             | Packs marketing déjà générés                 |
| GET     | `/api/billing/plans` · `/billing/subscription` | Plans + abonnement/quotas       |
| POST    | `/api/billing/checkout`       | Initialise un paiement Mobile Money (redirection) |
| POST    | `/api/billing/webhook/{provider}` | Webhook signé → upgrade du plan          |

Toutes les routes (sauf `/health`) exigent l'en-tête `Authorization: Bearer <token Supabase>`.

---

## 6. Le score « produit gagnant »

Score **transparent** sur 100 = moyenne pondérée de 3 signaux (voir `services/scoring.py`) :

- **Longévité (45%)** — une pub qui tourne longtemps est validée par le marché (courbe saturante : ~14 j → 70).
- **Engagement (35%)** — réactions + commentaires×3 + partages×5, échelle logarithmique.
- **Variantes (20%)** — plus de créatifs = l'annonceur scale (= ça marche).

Sont aussi renvoyés un **niveau de confiance** (complétude des données) et un **Potentiel Afrique** (ciblage en Afrique, catégorie performante en COD, gamme de prix compatible ~8 000–35 000 FCFA).

---

## 7. ⚖️ Conformité & sources de données (à lire)

- **Meta Ad Library** : outil de transparence **public** de Meta. On privilégie **l'API officielle** (`graph.facebook.com/.../ads_archive`). La couverture API des pubs commerciales varie selon les pays — un fallback web (Playwright) existe, à n'utiliser que sur données publiques, avec rate-limiting, dans le respect des ToS de Meta. Ne jamais contourner d'authentification ni collecter de données non publiques.
- **Shopify** : on lit uniquement les endpoints **publics** (`/products.json`, `/collections.json`) — veille concurrentielle classique. Respecter le rate-limiting.
- **IA & allégations** : le prompt système **interdit les allégations médicales fausses ou garanties** (« guérit », « 100% »). C'est éthique **et** dans votre intérêt : Facebook/TikTok bannissent les comptes diffusant des pubs santé trompeuses. Le contenu reste sur le confort/ressenti et l'accompagnement.

---

## 8. Monétisation & quotas (Phase 5)

Plans **Free / Starter / Pro / Agency** définis côté serveur dans `app/services/billing.py` (source de vérité). Les quotas mensuels (générations IA, recherches) sont appliqués par les dépendances `require_ai_credits` et `require_search_quota`.

Paiement adapté à l'Afrique : **Mobile Money** (Wave, Orange Money, MTN/Moov) via **Paystack** et **Flutterwave**. Trendora ne manipule **aucune donnée de carte** — l'utilisateur paie sur la page hébergée du fournisseur, et un **webhook signé** déclenche la mise à niveau du plan.

Mise en route :
1. Base déjà déployée ? Appliquer `backend/db/migrations/001_billing.sql` (les nouvelles installations ont déjà tout dans `schema.sql`).
2. Renseigner les clés fournisseur dans `.env` (`PAYSTACK_SECRET_KEY`, `FLUTTERWAVE_SECRET_KEY`, `FLUTTERWAVE_WEBHOOK_HASH`…).
3. Configurer l'URL de webhook chez chaque fournisseur : `https://<api>/api/billing/webhook/paystack` (resp. `/flutterwave`).
4. Programmer la remise à zéro mensuelle des quotas, p. ex. avec **pg_cron** sur Supabase :
   ```sql
   select cron.schedule('reset-quota', '0 0 1 * *', $$ select reset_monthly_quota(); $$);
   ```

---

## 9. Tests & CI (Phase 6)

Suite **pytest** côté backend (logique pure, sans base réelle) :
```bash
cd backend
pip install -r requirements-dev.txt
pytest -q          # scoring, enrichissement, billing (webhooks signés), prompt IA
```
Type-check **frontend** :
```bash
cd frontend && npm install && npm run typecheck
```
La **CI GitHub Actions** (`.github/workflows/ci.yml`) exécute à chaque push/PR : compilation + `pytest` (backend) et `tsc --noEmit` (frontend).

**Observabilité** : logs structurés JSON (`LOG_JSON=true`), middleware qui attache un `X-Request-ID` et journalise méthode/chemin/statut/durée, et **Sentry** optionnel (défini par `SENTRY_DSN`).

---

## 10. Feuille de route

Voir **[docs/ROADMAP.md](docs/ROADMAP.md)** pour le détail étape par étape (de ce scaffold jusqu'au SaaS payant).
