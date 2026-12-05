"use client";

// Recherche Publicités — affiche et filtre la bibliothèque alimentée par le
// worker de collecte. Branchée sur POST /api/ads/search.
// Le filtre « Afrique » est l'avantage concurrentiel : activé par défaut.

import { useEffect, useState, type ReactNode } from "react";
import { api } from "@/lib/api";

type Ad = {
  id: string;
  platform: string;
  page_name?: string | null;
  headline?: string | null;
  body_text?: string | null;
  cta_text?: string | null;
  media_type?: string | null;
  landing_url?: string | null;
  shopify_domain?: string | null;
  countries: string[];
  languages: string[];
  first_seen_at?: string | null;
  days_active?: number | null;
  variants_count: number;
  winning_score?: number | null;
  confidence?: string | null;
  africa_potential?: number | null;
  category?: string | null;
};
type SearchResponse = { total: number; page: number; page_size: number; results: Ad[] };

const PAGE_SIZE = 12;

const COUNTRIES: [string, string][] = [
  ["SN", "Sénégal"], ["CI", "Côte d'Ivoire"], ["CM", "Cameroun"], ["CG", "Congo"],
  ["ML", "Mali"], ["BF", "Burkina Faso"], ["BJ", "Bénin"], ["TG", "Togo"],
  ["GA", "Gabon"], ["MA", "Maroc"],
];
const CATEGORIES: [string, string][] = [
  ["sante", "Santé"], ["beaute", "Beauté"], ["maison", "Maison"], ["automobile", "Automobile"],
  ["fitness", "Fitness"], ["mode", "Mode"], ["tech", "Tech"], ["autre", "Autre"],
];
const FLAGS: Record<string, string> = {
  SN: "🇸🇳", CI: "🇨🇮", CM: "🇨🇲", CG: "🇨🇬", ML: "🇲🇱", BF: "🇧🇫", MA: "🇲🇦",
  BJ: "🇧🇯", TG: "🇹🇬", GA: "🇬🇦", GN: "🇬🇳", RW: "🇷🇼", DZ: "🇩🇿", TN: "🇹🇳",
  NE: "🇳🇪", TD: "🇹🇩", NG: "🇳🇬", GH: "🇬🇭", FR: "🇫🇷",
};
const flag = (c: string) => FLAGS[c] || c;

const PLATFORM: Record<string, { label: string; dot: string }> = {
  facebook: { label: "Facebook", dot: "bg-[#4267B2]" },
  instagram: { label: "Instagram", dot: "bg-[#E1306C]" },
  tiktok: { label: "TikTok", dot: "bg-ink_text" },
  messenger: { label: "Messenger", dot: "bg-brand" },
  audience_network: { label: "Audience", dot: "bg-muted" },
};
const MEDIA: Record<string, string> = { video: "Vidéo", image: "Image", carousel: "Carrousel" };
const CONF: Record<string, { label: string; cls: string }> = {
  faible: { label: "Confiance faible", cls: "text-muted" },
  moyenne: { label: "Confiance moyenne", cls: "text-ink_text" },
  elevee: { label: "Confiance élevée", cls: "text-good" },
};

export default function RecherchePage() {
  // Filtres
  const [q, setQ] = useState("");
  const [country, setCountry] = useState("");
  const [category, setCategory] = useState("");
  const [language, setLanguage] = useState("");
  const [minScore, setMinScore] = useState(0);
  const [minDays, setMinDays] = useState(0);
  const [africaOnly, setAfricaOnly] = useState(true);
  const [sort, setSort] = useState<"score" | "recent" | "days_active">("score");

  // Résultats / état
  const [page, setPage] = useState(1);
  const [reload, setReload] = useState(0); // bumpé pour relancer une recherche
  const [data, setData] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [favs, setFavs] = useState<Set<string>>(new Set());

  async function runSearch() {
    setLoading(true);
    setError(null);
    try {
      const body = {
        query: q.trim() || null,
        country: country || null,
        language: language || null,
        category: category || null,
        africa_only: country ? false : africaOnly, // un pays précis prime sur le filtre global
        min_score: minScore > 0 ? minScore : null,
        min_days_active: minDays > 0 ? minDays : null,
        sort,
        page,
        page_size: PAGE_SIZE,
      };
      const res = await api<SearchResponse>("/ads/search", {
        method: "POST",
        body: JSON.stringify(body),
      });
      setData(res);
    } catch (e: any) {
      setError(e.message || "La recherche a échoué.");
      setData(null);
    } finally {
      setLoading(false);
    }
  }

  // Relance quand on change de page, de tri, ou via le bouton (reload).
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { runSearch(); }, [page, sort, reload]);

  function applyFilters() {
    setPage(1);
    setReload((r) => r + 1); // batché avec setPage → une seule requête
  }

  async function toggleFav(id: string) {
    if (favs.has(id)) return;
    setFavs((s) => new Set(s).add(id)); // optimiste
    try {
      await api(`/favorites?ad_id=${id}`, { method: "POST" });
    } catch {
      /* déjà en favori ou hors-ligne : on garde l'état optimiste, sans bloquer l'UI */
    }
  }

  const total = data?.total ?? 0;
  const from = total === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
  const to = Math.min(page * PAGE_SIZE, total);
  const lastPage = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="max-w-6xl">
      <header className="mb-6">
        <h1 className="font-display text-2xl md:text-3xl flex items-center gap-2">
          <span className="heat-text">⌕</span> Recherche Publicités
        </h1>
        <p className="text-muted mt-1">
          Explorez les publicités qui tournent en Afrique francophone et repérez les produits gagnants.
        </p>
      </header>

      {/* Barre de filtres */}
      <div className="card p-5 mb-5">
        <div className="flex gap-2">
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && applyFilters()}
            placeholder="Rechercher un produit, un mot-clé, un annonceur…"
            className="flex-1 bg-ink border border-line rounded-xl px-3 py-2.5 outline-none focus:border-brand"
          />
          <button
            onClick={applyFilters}
            className="heat-gradient text-ink font-medium rounded-xl px-5 py-2.5 whitespace-nowrap"
          >
            Rechercher
          </button>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mt-3">
          <Select label="Pays" value={country} onChange={setCountry}
            options={[["", "Tous les pays"], ...COUNTRIES]} />
          <Select label="Catégorie" value={category} onChange={setCategory}
            options={[["", "Toutes"], ...CATEGORIES]} />
          <Select label="Langue" value={language} onChange={setLanguage}
            options={[["", "Toutes"], ["fr", "Français"], ["wo", "Wolof"], ["en", "Anglais"]]} />
          <Select label="Jours actifs min." value={String(minDays)} onChange={(v) => setMinDays(Number(v))}
            options={[["0", "Indifférent"], ["7", "7 j+"], ["14", "14 j+"], ["30", "30 j+"]]} />
        </div>

        <div className="flex flex-wrap items-end gap-x-6 gap-y-3 mt-4">
          <label className="flex flex-col gap-1.5 grow max-w-xs">
            <span className="text-sm text-muted">
              Score minimum : <span className="heat-text font-display">{minScore}</span>
            </span>
            <input
              type="range" min={0} max={100} step={5} value={minScore}
              onChange={(e) => setMinScore(Number(e.target.value))}
              className="accent-brand"
            />
          </label>

          <button
            onClick={() => setAfricaOnly((v) => !v)}
            disabled={!!country}
            className={`flex items-center gap-2 rounded-xl px-3 py-2 border text-sm transition-colors ${
              africaOnly && !country
                ? "border-brand text-brand bg-brand/10"
                : "border-line text-muted"
            } ${country ? "opacity-40 cursor-not-allowed" : ""}`}
            title={country ? "Désactivé : un pays précis est sélectionné" : ""}
          >
            <span>{africaOnly && !country ? "◉" : "○"}</span> Afrique francophone uniquement
          </button>

          <div className="ml-auto flex items-center gap-2">
            <span className="text-sm text-muted">Trier par</span>
            <select
              value={sort}
              onChange={(e) => { setPage(1); setSort(e.target.value as any); }}
              className="bg-ink border border-line rounded-xl px-3 py-2 outline-none focus:border-brand text-sm"
            >
              <option value="score">Score gagnant</option>
              <option value="recent">Plus récentes</option>
              <option value="days_active">Jours actifs</option>
            </select>
          </div>
        </div>
      </div>

      {/* Barre de résultats */}
      <div className="flex items-center justify-between mb-3 text-sm text-muted">
        <span>
          {loading ? "Recherche…" : total > 0 ? `${from}–${to} sur ${total} publicités` : "Aucun résultat"}
        </span>
        {!country && africaOnly && (
          <span className="text-brand">Filtre actif : Afrique francophone</span>
        )}
      </div>

      {/* Erreur */}
      {error && (
        <div className="card p-4 border-heat2/40 text-heat2 text-sm mb-4">
          {error}
        </div>
      )}

      {/* Squelettes de chargement */}
      {loading && (
        <div className="grid md:grid-cols-2 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="card p-4 h-44 animate-pulse" />
          ))}
        </div>
      )}

      {/* Résultats */}
      {!loading && data && data.results.length > 0 && (
        <div className="grid md:grid-cols-2 gap-4">
          {data.results.map((ad) => (
            <AdCard key={ad.id} ad={ad} fav={favs.has(ad.id)} onFav={() => toggleFav(ad.id)} />
          ))}
        </div>
      )}

      {/* État vide */}
      {!loading && data && data.results.length === 0 && !error && (
        <div className="card p-8 text-center">
          <p className="font-display text-lg">Aucune publicité ne correspond</p>
          <p className="text-muted text-sm mt-2">
            Élargissez les filtres, ou remplissez la base avec le worker de collecte :
          </p>
          <code className="inline-block mt-3 text-xs bg-ink border border-line rounded-lg px-3 py-1.5 text-good">
            python -m worker.run --demo
          </code>
        </div>
      )}

      {/* Pagination */}
      {!loading && total > PAGE_SIZE && (
        <div className="flex items-center justify-center gap-3 mt-6">
          <PagerBtn disabled={page <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))}>← Précédent</PagerBtn>
          <span className="text-sm text-muted">Page {page} / {lastPage}</span>
          <PagerBtn disabled={page >= lastPage} onClick={() => setPage((p) => p + 1)}>Suivant →</PagerBtn>
        </div>
      )}
    </div>
  );
}

/* ---------------------------------------------------------------- */
/* Composants                                                        */
/* ---------------------------------------------------------------- */

function Select({
  label, value, onChange, options,
}: {
  label: string; value: string; onChange: (v: string) => void; options: [string, string][];
}) {
  return (
    <label className="flex flex-col gap-1.5">
      <span className="text-sm text-muted">{label}</span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="bg-ink border border-line rounded-xl px-3 py-2.5 outline-none focus:border-brand"
      >
        {options.map(([val, lbl]) => (
          <option key={val} value={val}>{lbl}</option>
        ))}
      </select>
    </label>
  );
}

function PagerBtn({
  children, disabled, onClick,
}: {
  children: ReactNode; disabled?: boolean; onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className="border border-line rounded-xl px-4 py-2 text-sm hover:border-brand disabled:opacity-40 disabled:hover:border-line transition-colors"
    >
      {children}
    </button>
  );
}

function ScoreGauge({ value, size = 76 }: { value: number | null | undefined; size?: number }) {
  const r = 30;
  const c = 2 * Math.PI * r;
  const v = value ?? 0;
  const offset = c * (1 - v / 100);
  return (
    <svg viewBox="0 0 80 80" width={size} height={size} className="shrink-0">
      <defs>
        <linearGradient id="heatGauge" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#FFB020" />
          <stop offset="100%" stopColor="#FF5C7A" />
        </linearGradient>
      </defs>
      <circle cx="40" cy="40" r={r} fill="none" stroke="#252C40" strokeWidth="8" />
      <circle
        cx="40" cy="40" r={r} fill="none" stroke="url(#heatGauge)" strokeWidth="8"
        strokeLinecap="round" strokeDasharray={c} strokeDashoffset={offset}
        transform="rotate(-90 40 40)"
      />
      <text x="40" y="44" textAnchor="middle" className="fill-ink_text font-display" fontSize="20">
        {value ?? "—"}
      </text>
    </svg>
  );
}

function AfricaPill({ value }: { value: number | null | undefined }) {
  if (value == null) return null;
  const cls =
    value >= 70 ? "heat-gradient text-ink"
    : value >= 40 ? "border border-brand text-brand"
    : "border border-line text-muted";
  return (
    <span className={`text-[11px] px-2 py-0.5 rounded-full font-medium ${cls}`}>
      Afrique {value}
    </span>
  );
}

function AdCard({ ad, fav, onFav }: { ad: Ad; fav: boolean; onFav: () => void }) {
  const plat = PLATFORM[ad.platform] || { label: ad.platform, dot: "bg-muted" };
  const conf = ad.confidence ? CONF[ad.confidence] : null;
  const shopUrl = ad.shopify_domain
    ? `https://${ad.shopify_domain}`
    : ad.landing_url || null;

  return (
    <article className="card p-4 flex flex-col gap-3 hover:border-line/80 transition-colors">
      {/* En-tête : plateforme, média, favori */}
      <div className="flex items-center gap-2">
        <span className="flex items-center gap-1.5 text-xs text-muted">
          <span className={`w-2 h-2 rounded-full ${plat.dot}`} /> {plat.label}
        </span>
        {ad.media_type && (
          <span className="text-[11px] text-muted border border-line rounded-full px-2 py-0.5">
            {MEDIA[ad.media_type] || ad.media_type}
          </span>
        )}
        {ad.category && (
          <span className="text-[11px] text-muted">· {ad.category}</span>
        )}
        <button
          onClick={onFav}
          aria-label="Ajouter aux favoris"
          className={`ml-auto text-lg leading-none transition-colors ${
            fav ? "heat-text" : "text-muted hover:text-ink_text"
          }`}
        >
          {fav ? "♥" : "♡"}
        </button>
      </div>

      {/* Corps : texte créatif + jauge */}
      <div className="flex gap-3">
        <div className="min-w-0 flex-1">
          {ad.page_name && <p className="text-xs text-muted truncate">{ad.page_name}</p>}
          <p className="font-display leading-snug mt-0.5 line-clamp-1">
            {ad.headline || "(sans titre)"}
          </p>
          {ad.body_text && (
            <p className="text-sm text-muted mt-1 line-clamp-2">{ad.body_text}</p>
          )}
        </div>
        <div className="flex flex-col items-center gap-1">
          <ScoreGauge value={ad.winning_score} />
          <AfricaPill value={ad.africa_potential} />
        </div>
      </div>

      {/* Pied : pays, longévité, variantes, lien boutique */}
      <div className="flex items-center gap-3 text-xs text-muted border-t border-line pt-3">
        <span className="flex items-center gap-1">
          {(ad.countries || []).slice(0, 4).map((c) => (
            <span key={c} title={c}>{flag(c)}</span>
          ))}
          {ad.countries && ad.countries.length > 4 && <span>+{ad.countries.length - 4}</span>}
        </span>
        {ad.days_active != null && <span>· {ad.days_active} j actifs</span>}
        {ad.variants_count > 1 && <span>· {ad.variants_count} variantes</span>}
        {conf && <span className={`· ${conf.cls}`}>· {conf.label}</span>}
        {shopUrl && (
          <a
            href={shopUrl} target="_blank" rel="noopener noreferrer"
            className="ml-auto text-brand hover:underline whitespace-nowrap"
          >
            {ad.shopify_domain ? "Boutique Shopify ↗" : "Voir l'annonce ↗"}
          </a>
        )}
      </div>
    </article>
  );
}
