# Feuille de route — Trendora

De ce scaffold MVP jusqu'au SaaS payant. Chaque phase est livrable indépendamment.

---

## ✅ Phase 0 — Fondations (ce dépôt)
- [x] Architecture, schéma PostgreSQL + RLS
- [x] Backend FastAPI : auth Supabase, scoring, analyse Shopify, IA marketing
- [x] Frontend : dashboard, page IA marketing, design system mode sombre
- [x] Contrats API (endpoints `ads`, `shopify`, `ai`, `products`)

---

## Phase 1 — Authentification & socle (semaine 1)
- [ ] Brancher Supabase Auth côté front : pages **inscription / connexion** (email + OTP).
- [ ] Middleware Next.js protégeant les routes du dashboard (redirection si non connecté).
- [ ] Page **Paramètres** : profil, pays par défaut, plan, quota IA.
- [ ] Connecter `/api/me` → afficher le vrai quota dans la sidebar.
- [ ] Déployer : backend sur Railway, front sur Vercel, vérifier le CORS prod.

## Phase 2 — Collecte de publicités (semaines 2-3) ⭐ le moteur
- [x] **Worker de collecte** (`backend/worker/`) : pipeline fetch → enrich → score
      → upsert. Ingestion idempotente, **déduplication par `(platform, external_id)`**
      via `INSERT … ON CONFLICT DO UPDATE`. CLI cron-friendly (`python -m worker.run`).
- [x] **Enrichissement** (`worker/enrich.py`) : normalisation pays (noms → ISO,
      corrige la sortie API), catégorisation par mots-clés FR/EN, parsing des dates.
- [x] Recalcul et **mise en cache du score** (winning_score / confidence /
      africa_potential) à chaque ingestion.
- [x] Détection automatique du **domaine Shopify** depuis le lien de la pub.
- [x] Mode `--demo` : amorce la base sans token Meta (le dashboard tourne alors
      sur de vraies lignes DB et non plus sur des données codées en dur).
- [ ] Brancher un **token Meta** réel et tester `search_api` par pays africains
      (couverture des pubs commerciales à vérifier côté Meta).
- [ ] Étoffer le fallback web `meta_ads.search_web` (sélecteurs Playwright) pour
      les pays/segments non couverts par l'API.
- [x] Page **Recherche Publicités** (frontend) : barre de recherche + filtres
      (pays, langue, catégorie, score min, jours actifs, tri) → `/api/ads/search`,
      avec pagination et ajout aux favoris.
- [x] Carte de publicité : annonceur, texte créatif, plateforme, jours actifs,
      pays (drapeaux), variantes, **jauge de score** + pill potentiel Afrique,
      lien boutique (détection Shopify mise en avant).

## Phase 3 — Produits gagnants & analyse boutique (semaine 4)
- [x] Page **Produits Gagnants** : classement par score, filtre Afrique, seuil de
      score réglable, jauges de score, ajout aux favoris → `/api/products/winning`
      (endpoint typé `AdOut` pour une sérialisation propre).
- [x] Page **Analyse Boutique** : champ URL → `/api/shopify/analyze` → vue
      d'ensemble (produits, thème), **applications détectées** (COD mis en avant),
      produits mis en avant (image + prix), collections. Accepte `?url=` pour un
      lien direct depuis la page Recherche.
- [ ] Améliorer l'estimation best-sellers (croiser `/collections/frontpage/products.json`
      et la position dans les collections).
- [x] **Favoris** : page dédiée listant pubs (et produits) sauvegardés avec la pub
      jointe (score, pays, lien boutique), retrait en un geste → `GET /api/favorites`
      (joint, typé `FavoriteOut`) + `DELETE /api/favorites/{id}`.

## Phase 4 — IA Marketing avancée (semaine 5)
- [x] Prompt enrichi : variations **Wolof/Nouchi** optionnelles + formats par réseau
      (Facebook posé, TikTok ultra-court, **message WhatsApp** prêt pour la vente COD).
- [x] **Bibliothèque produits** curée par catégorie (Santé, Beauté, Maison, Auto,
      Fitness, Tech) avec **angles + scripts pré-générés** et **pubs similaires**
      reliées → `GET /api/products` (liste) et `GET /api/products/{id}` (fiche).
      Fiche → bouton « Générer le pack IA » qui pré-remplit l'IA Marketing.
- [x] Export du pack en **copier-coller** (par bloc et pack complet).
- [ ] Export **PDF** + page d'**historique des générations** (`ai_generations` est
      déjà journalisé côté backend ; reste la vue de consultation).
- [ ] Détection de tendances : produits dont le nombre de pubs/jours actifs grimpe.

## Phase 5 — Monétisation (semaine 6)
- [x] Plans **Free / Starter / Pro / Agency** avec quotas (générations IA +
      recherches). Catalogue côté serveur (`services/billing.py`), limites
      appliquées via `require_ai_credits` et `require_search_quota`.
- [x] Paiement adapté à l'Afrique : **Mobile Money** (Wave, Orange Money, MTN/Moov)
      via **Paystack** et **Flutterwave** (cartes incluses) ; emplacement Stripe
      prêt pour l'international. Aucune donnée de carte ne transite par Trendora :
      redirection vers la page hébergée du fournisseur.
- [x] **Webhooks d'abonnement signés** (`POST /api/billing/webhook/{provider}`) →
      vérification de signature (HMAC Paystack / hash Flutterwave), upgrade du
      plan + journal `payments`, idempotent.
- [x] Page **Paramètres** : plan courant, barres de consommation, cartes de plans,
      paiement Mobile Money en un clic.
- [ ] Programmer le cron mensuel `reset_monthly_quota()` (la fonction existe et
      réinitialise IA + recherches ; reste à l'attacher via pg_cron / scheduled
      function Supabase). Migration existants : `db/migrations/001_billing.sql`.

## Phase 6 — Croissance & robustesse (continu)
- [x] **Logs structurés** (JSON optionnel) + middleware **request-id / timing** +
      **Sentry** optionnel (`app/logging_config.py`, activé si `SENTRY_DSN`).
- [x] **Tests automatisés backend** (pytest : scoring, enrichissement, billing,
      prompt IA — 33 tests) + **CI GitHub Actions** (compile + pytest + type-check
      frontend) dans `.github/workflows/ci.yml`.
- [ ] Cache **Redis** + pagination optimisée (index dédiés sur les filtres chauds).
- [ ] **Tests e2e Playwright** côté frontend.
- [ ] TikTok Ads / TikTok Creative Center en source supplémentaire.
- [ ] Alertes : « nouveau produit gagnant détecté au Sénégal ».
- [ ] Programme d'affiliation pour la diffusion auprès des e-commerçants africains.

---

### Priorités de différenciation (à ne jamais perdre de vue)
1. **Couverture Afrique réelle** : la qualité de la collecte par pays = votre fossé.
2. **Pertinence culturelle de l'IA** : COD, WhatsApp, réassurance, prix FCFA.
3. **Simplicité mobile** : la plupart des utilisateurs piloteront depuis un téléphone.
