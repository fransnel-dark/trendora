# Déploiement de Trendora

Objectif : Trendora accessible depuis n'importe quel navigateur, par une URL, sans
jamais réinstaller quoi que ce soit en local.

## Architecture visée

```
  Navigateur
      |
      v
  Vercel  ──────────►  Render  ──────────►  Supabase
  (frontend Next.js)   (backend FastAPI)    (PostgreSQL + Auth)
                            ^
                            |
                   GitHub Actions (cron horaire)
                   worker de collecte
```

Tout est sur des offres gratuites. Seule limite notable : sur le plan gratuit de
Render, le backend s'endort après 15 min d'inactivité et met ~50 s à se réveiller
à la requête suivante. Acceptable pour un MVP ; un plan payant (~7 $/mois) le
supprime.

---

## Étape 1 — Pousser le code sur GitHub

Le dépôt est déjà initialisé avec un `.gitignore` qui exclut `.env`, `.venv` et
`node_modules`. Depuis le dossier du projet :

```bash
git remote add origin https://github.com/<ton-compte>/trendora.git
git branch -M main
git push -u origin main
```

> **Vérifie avant de pousser** qu'aucun fichier `.env` n'apparaît dans
> `git status`. Les secrets ne vont jamais dans le dépôt : ils se saisissent dans
> les tableaux de bord de Render et Vercel.

---

## Étape 2 — Backend sur Render

1. Sur [render.com](https://render.com) → **New** → **Web Service** → connecte ton dépôt GitHub.
2. Render détecte `render.yaml` à la racine et pré-remplit tout
   (Docker, région Francfort, health check sur `/api/health`).
3. Renseigne les variables marquées « à saisir » :

| Variable | Valeur |
|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://postgres.ptlpuhayyuytnuyajyok:<TON_MDP_DB>@aws-0-eu-west-1.pooler.supabase.com:5432/postgres` |
| `SUPABASE_URL` | `https://ptlpuhayyuytnuyajyok.supabase.co` |
| `SUPABASE_JWT_SECRET` | Supabase → Project Settings → **JWT Keys** → JWT Secret |
| `FRONTEND_ORIGIN` | `http://localhost:3000` *(provisoire — corrigé à l'étape 4)* |
| `APP_BASE_URL` | idem, provisoire |
| `ANTHROPIC_API_KEY` | ta clé [console.anthropic.com](https://console.anthropic.com) |

⚠️ Deux pièges déjà rencontrés, à ne pas répéter :
- le préfixe doit être **`postgresql+asyncpg://`**, pas `postgresql://` ;
- l'utilisateur doit être **`postgres.ptlpuhayyuytnuyajyok`** (avec le suffixe du
  projet), sinon le pooler répond `ENOIDENTIFIER`.

4. Déploie, puis note l'URL obtenue, du type `https://trendora-api.onrender.com`.
5. Teste : `https://trendora-api.onrender.com/api/health` doit renvoyer
   `{"status":"ok",...}`.

---

## Étape 3 — Frontend sur Vercel

1. Sur [vercel.com](https://vercel.com) → **Add New** → **Project** → importe le même dépôt.
2. **Root Directory** : `frontend` ← important, sinon le build échoue.
3. Variables d'environnement :

| Variable | Valeur |
|---|---|
| `NEXT_PUBLIC_SUPABASE_URL` | `https://ptlpuhayyuytnuyajyok.supabase.co` |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | `eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InB0bHB1aGF5eXV5dG51eWFqeW9rIiwicm9sZSI6ImFub24iLCJpYXQiOjE3ODIyMTI4MDAsImV4cCI6MjA5Nzc4ODgwMH0.sbl_xiH5CI8ZoI2UhvoweGvIWWajjiUq2i-NnbM6UJE` |
| `NEXT_PUBLIC_API_URL` | `https://trendora-api.onrender.com/api` ← **l'URL Render + `/api`** |

> La clé `anon` est **publique par conception** (elle part dans le code du
> navigateur) : la poser ici ne pose aucun problème. Le JWT Secret et le mot de
> passe de la base, eux, restent côté serveur uniquement.

4. Déploie, puis note l'URL, du type `https://trendora.vercel.app`.

---

## Étape 4 — Boucler le CORS (ne pas sauter)

Le backend n'accepte que les origines qu'on lui déclare. Retourne sur Render et
corrige les deux variables provisoires avec ta vraie URL Vercel :

```
FRONTEND_ORIGIN = https://trendora.vercel.app
APP_BASE_URL    = https://trendora.vercel.app
```

Render redéploie automatiquement. `FRONTEND_ORIGIN` accepte plusieurs domaines
séparés par des virgules, et `CORS_ORIGIN_REGEX` (déjà réglée dans `render.yaml`)
autorise en plus les URL de preview Vercel.

Dernier point côté Supabase : **Authentication → URL Configuration** →
ajoute `https://trendora.vercel.app` dans *Site URL* et *Redirect URLs*.

---

## Étape 5 — Worker de collecte (cron gratuit)

Les cron jobs de Render sont payants : on passe par GitHub Actions
(`.github/workflows/worker.yml`, déjà présent, toutes les heures).

Dans GitHub → **Settings** → **Secrets and variables** → **Actions**, ajoute :

- `DATABASE_URL` — la même qu'à l'étape 2
- `SUPABASE_URL` — `https://ptlpuhayyuytnuyajyok.supabase.co`
- `META_ACCESS_TOKEN` — quand tu l'auras (sans lui, pas de collecte réelle)

> **Le piège, déjà rencontré deux fois.** Dans `DATABASE_URL`, l'utilisateur
> doit s'écrire `postgres.ptlpuhayyuytnuyajyok`, pas `postgres` tout seul. Le
> pooler Supabase lit la référence du projet dans ce suffixe ; sans lui il ne
> sait pas vers quelle base router et refuse la connexion avec
> `password authentication failed`, même si le mot de passe est juste. Le
> message trompe : ce n'est pas le mot de passe, c'est l'utilisateur.
>
> Le plus sûr est de copier la valeur depuis Render, où elle fonctionne déjà,
> plutôt que de la retaper.

Tu peux déclencher un passage à la main : onglet **Actions** → *Radar
produits* → **Run workflow**.

Le worker sort désormais en **code 1** dès qu'il n'a pas pu travailler : base
injoignable, aucune boutique suivie, aucune boutique joignable, jeton Meta
absent. Un passage vert veut donc dire qu'il a réellement relevé quelque
chose — ce n'était pas le cas avant, et un worker vert qui ne faisait rien
est passé inaperçu plusieurs heures.

---

## Vérification finale

1. Ouvre ton URL Vercel → la page de connexion s'affiche.
2. Connecte-toi (ton compte existe déjà en base).
3. **Recherche Publicités** → tes 5 pubs de démo, avec les jauges 93/88/73/57/39.
4. **Bibliothèque** → 6 produits.
5. **Paramètres** → plan Free et quotas réels.

Si une page affiche une erreur réseau, c'est presque toujours le CORS :
revérifie que `FRONTEND_ORIGIN` sur Render correspond **exactement** à l'URL
Vercel (sans barre oblique finale).

---

## Mise à jour

Une fois en place, déployer revient à :

```bash
git add -A && git commit -m "ma modification" && git push
```

Vercel et Render redéploient automatiquement à chaque push sur `main`, et la CI
(`.github/workflows/ci.yml`) lance les 33 tests à chaque fois.

---

## Rappel important — la mise en veille Supabase

Le plan gratuit Supabase met le projet **en pause après ~7 jours sans activité**,
et toute l'application tombe alors (c'est exactement ce qui est arrivé en
décembre). Le cron horaire du worker suffit à maintenir la base active.
Si l'app devient inaccessible, vérifie d'abord l'état du projet sur
[supabase.com](https://supabase.com) et clique sur **Restore** si besoin.
