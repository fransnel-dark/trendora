"use client";

// Radar Produits — ce que vendent les boutiques suivies, classé par signal.
// Remplace la recherche de publicités : l'API Meta ne renvoie pas les pubs
// commerciales hors UE, donc les produits gagnants sont déduits du suivi
// des catalogues Shopify dans le temps.

import { useEffect, useState, type ReactNode } from "react";
import { api } from "@/lib/api";

type Product = {
  id: string;
  store_domain?: string | null;
  store_country?: string | null;
  title?: string | null;
  image_url?: string | null;
  price_min?: number | null;
  currency?: string | null;
  variants_count?: number | null;
  days_present: number;
  crawl_count: number;
  featured_count: number;
  stores_count: number;
  category?: string | null;
  winning_score?: number | null;
  confidence?: string | null;
  africa_potential?: number | null;
  explanation?: string | null;
  is_new: boolean;
  product_url?: string | null;
};
type SearchResponse = { total: number; page: number; page_size: number; results: Product[] };

const PAGE_SIZE = 24;
const CATEGORIES: [string, string][] = [
  ["", "Toutes"], ["sante", "Santé"], ["beaute", "Beauté"], ["maison", "Maison"],
  ["fitness", "Fitness"], ["automobile", "Auto"], ["tech", "Tech"], ["mode", "Mode"],
];
const COUNTRIES: [string, string][] = [
  ["", "Tous les pays"], ["SN", "Sénégal"], ["CI", "Côte d'Ivoire"], ["CM", "Cameroun"],
  ["CG", "Congo"], ["ML", "Mali"], ["BF", "Burkina Faso"], ["MA", "Maroc"],
];
const FLAGS: Record<string, string> = {
  SN: "🇸🇳", CI: "🇨🇮", CM: "🇨🇲", CG: "🇨🇬", ML: "🇲🇱", BF: "🇧🇫", MA: "🇲🇦",
  BJ: "🇧🇯", TG: "🇹🇬", GA: "🇬🇦", GN: "🇬🇳",
};
const CAT_LABEL: Record<string, string> = Object.fromEntries(CATEGORIES.slice(1));
const CONF: Record<string, string> = {
  faible: "text-muted", moyenne: "text-ink_text", elevee: "text-good",
};
const nf = new Intl.NumberFormat("fr-FR");

export default function RadarPage() {
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [country, setCountry] = useState("");
  const [minScore, setMinScore] = useState(0);
  const [onlyNew, setOnlyNew] = useState(false);
  const [onlyMulti, setOnlyMulti] = useState(false);
  const [sort, setSort] = useState<"score" | "recent" | "stores" | "persistence">("score");

  const [page, setPage] = useState(1);
  const [reload, setReload] = useState(0);
  const [data, setData] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    setLoading(true);
    setError(null);
    try {
      const p = new URLSearchParams({ sort, page: String(page), page_size: String(PAGE_SIZE) });
      if (q.trim()) p.set("query", q.trim());
      if (category) p.set("category", category);
      if (country) p.set("country", country);
      if (minScore > 0) p.set("min_score", String(minScore));
      if (onlyNew) p.set("only_new", "true");
      if (onlyMulti) p.set("only_multi_store", "true");
      setData(await api<SearchResponse>(`/radar/products?${p.toString()}`));
    } catch (e: any) {
      setError(e.message || "La recherche a échoué.");
      setData(null);
    } finally {
      setLoading(false);
    }
  }

  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { run(); }, [page, sort, onlyNew, onlyMulti, reload]);

  function applyFilters() {
    setPage(1);
    setReload((r) => r + 1);
  }

  const total = data?.total ?? 0;
  const lastPage = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="max-w-6xl">
      <header className="mb-6">
        <h1 className="font-display text-2xl md:text-3xl flex items-center gap-2">
          <span className="heat-text">◎</span> Radar Produits
        </h1>
        <p className="text-muted mt-1">
          Ce que vendent les boutiques que vous suivez — et ce qui commence à percer.
        </p>
      </header>

      <div className="card p-5 mb-5">
        <div className="flex gap-2">
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && applyFilters()}
            placeholder="Rechercher un produit…"
            className="flex-1 bg-ink border border-line rounded-xl px-3 py-2.5 outline-none focus:border-brand"
          />
          <button onClick={applyFilters} className="heat-gradient text-ink font-medium rounded-xl px-5 py-2.5">
            Rechercher
          </button>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-3 gap-3 mt-3">
          <label className="flex flex-col gap-1.5">
            <span className="text-sm text-muted">Catégorie</span>
            <select value={category} onChange={(e) => setCategory(e.target.value)}
              className="bg-ink border border-line rounded-xl px-3 py-2.5 outline-none focus:border-brand">
              {CATEGORIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-sm text-muted">Pays de la boutique</span>
            <select value={country} onChange={(e) => setCountry(e.target.value)}
              className="bg-ink border border-line rounded-xl px-3 py-2.5 outline-none focus:border-brand">
              {COUNTRIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-sm text-muted">
              Score minimum : <span className="heat-text font-display">{minScore}</span>
            </span>
            <input type="range" min={0} max={100} step={5} value={minScore}
              onChange={(e) => setMinScore(Number(e.target.value))} className="accent-brand mt-2" />
          </label>
        </div>

        <div className="flex flex-wrap items-center gap-2 mt-4">
          <Toggle on={onlyNew} onClick={() => { setPage(1); setOnlyNew((v) => !v); }}>
            Nouveautés (7 j)
          </Toggle>
          <Toggle on={onlyMulti} onClick={() => { setPage(1); setOnlyMulti((v) => !v); }}>
            Vendu par plusieurs boutiques
          </Toggle>
          <div className="ml-auto flex items-center gap-2">
            <span className="text-sm text-muted">Trier par</span>
            <select value={sort} onChange={(e) => { setPage(1); setSort(e.target.value as any); }}
              className="bg-ink border border-line rounded-xl px-3 py-2 text-sm outline-none focus:border-brand">
              <option value="score">Score</option>
              <option value="stores">Nombre de boutiques</option>
              <option value="recent">Nouveautés</option>
              <option value="persistence">Ancienneté au catalogue</option>
            </select>
          </div>
        </div>
      </div>

      <div className="flex items-center justify-between mb-3 text-sm text-muted">
        <span>{loading ? "Recherche…" : total > 0 ? `${total} produit${total > 1 ? "s" : ""}` : "Aucun résultat"}</span>
      </div>

      {error && <div className="card p-4 border-heat2/40 text-heat2 text-sm mb-4">{error}</div>}

      {loading && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-4">
          {Array.from({ length: 8 }).map((_, i) => <div key={i} className="card h-64 animate-pulse" />)}
        </div>
      )}

      {!loading && data && data.results.length > 0 && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-4">
          {data.results.map((p) => <ProductCard key={p.id} p={p} />)}
        </div>
      )}

      {!loading && data && data.results.length === 0 && !error && (
        <div className="card p-8 text-center">
          <p className="font-display text-lg">Le radar est vide</p>
          <p className="text-muted text-sm mt-2 max-w-lg mx-auto">
            Le radar observe les boutiques de votre annuaire. Allez sur
            <span className="text-ink_text"> Analyse Boutique</span>, analysez une boutique
            concurrente, puis cliquez sur <span className="text-ink_text">« Suivre cette boutique »</span>.
            Le worker relèvera son catalogue toutes les 6 heures.
          </p>
          <p className="text-muted text-xs mt-3">
            Les premiers scores se stabilisent après deux à trois semaines de relevés.
          </p>
        </div>
      )}

      {!loading && total > PAGE_SIZE && (
        <div className="flex items-center justify-center gap-3 mt-6">
          <button onClick={() => setPage((p) => Math.max(1, p - 1))} disabled={page <= 1}
            className="border border-line rounded-xl px-4 py-2 text-sm hover:border-brand disabled:opacity-40">← Précédent</button>
          <span className="text-sm text-muted">Page {page} / {lastPage}</span>
          <button onClick={() => setPage((p) => p + 1)} disabled={page >= lastPage}
            className="border border-line rounded-xl px-4 py-2 text-sm hover:border-brand disabled:opacity-40">Suivant →</button>
        </div>
      )}
    </div>
  );
}

function Toggle({ on, onClick, children }: { on: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button onClick={onClick}
      className={`flex items-center gap-2 rounded-xl px-3 py-2 border text-sm transition-colors ${
        on ? "border-brand text-brand bg-brand/10" : "border-line text-muted hover:text-ink_text"}`}>
      <span>{on ? "◉" : "○"}</span> {children}
    </button>
  );
}

function ProductCard({ p }: { p: Product }) {
  const score = p.winning_score ?? 0;
  return (
    <article className="card overflow-hidden flex flex-col">
      <div className="relative aspect-square bg-surface2 flex items-center justify-center">
        <span className="absolute top-2 left-2 z-10 text-[11px] font-display heat-gradient text-ink rounded-full px-2 py-0.5">
          {p.winning_score ?? "—"}
        </span>
        {p.is_new && (
          <span className="absolute top-2 right-2 z-10 text-[10px] border border-good text-good rounded-full px-2 py-0.5 bg-ink/80">
            nouveau
          </span>
        )}
        {p.image_url ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={p.image_url} alt={p.title || "produit"} loading="lazy"
            className="w-full h-full object-cover"
            onError={(e) => { (e.currentTarget as HTMLImageElement).style.display = "none"; }} />
        ) : (
          <span className="text-muted text-2xl">◎</span>
        )}
      </div>

      <div className="p-3 flex-1 flex flex-col gap-1">
        <div className="flex items-center gap-1.5 text-[11px] text-muted">
          {p.store_country && <span>{FLAGS[p.store_country] || p.store_country}</span>}
          {p.category && <span>{CAT_LABEL[p.category] || p.category}</span>}
          {p.stores_count > 1 && (
            <span className="heat-text font-medium">· {p.stores_count} boutiques</span>
          )}
        </div>

        <p className="text-sm leading-snug line-clamp-2">{p.title || "(sans titre)"}</p>

        {p.price_min != null && (
          <p className="heat-text font-display text-sm">
            {nf.format(p.price_min)} {p.currency || ""}
          </p>
        )}

        <p className="text-[11px] text-muted mt-auto pt-2">
          {p.days_present > 0 ? `${p.days_present} j au catalogue` : "premier relevé"}
          {p.featured_count > 0 && ` · vitrine ${p.featured_count}×`}
        </p>

        <div className="flex items-center justify-between text-[11px] pt-1">
          <span className={CONF[p.confidence || "faible"]}>
            {p.confidence === "elevee" ? "confiance élevée"
              : p.confidence === "moyenne" ? "confiance moyenne" : "peu d'historique"}
          </span>
          {p.product_url && (
            <a href={p.product_url} target="_blank" rel="noopener noreferrer"
              className="text-brand hover:underline">voir ↗</a>
          )}
        </div>
      </div>
    </article>
  );
}
