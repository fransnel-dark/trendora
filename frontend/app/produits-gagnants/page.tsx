"use client";

// Produits Gagnants — le classement des publicités au meilleur score gagnant,
// filtré sur l'Afrique francophone par défaut. Branché sur GET /api/products/winning.

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Ad = {
  id: string;
  platform: string;
  page_name?: string | null;
  headline?: string | null;
  body_text?: string | null;
  media_type?: string | null;
  landing_url?: string | null;
  shopify_domain?: string | null;
  countries: string[];
  days_active?: number | null;
  variants_count: number;
  winning_score?: number | null;
  confidence?: string | null;
  africa_potential?: number | null;
  category?: string | null;
};

const FLAGS: Record<string, string> = {
  SN: "🇸🇳", CI: "🇨🇮", CM: "🇨🇲", CG: "🇨🇬", ML: "🇲🇱", BF: "🇧🇫", MA: "🇲🇦",
  BJ: "🇧🇯", TG: "🇹🇬", GA: "🇬🇦", GN: "🇬🇳", RW: "🇷🇼", DZ: "🇩🇿", TN: "🇹🇳",
  NE: "🇳🇪", TD: "🇹🇩", NG: "🇳🇬", GH: "🇬🇭", FR: "🇫🇷",
};
const flag = (c: string) => FLAGS[c] || c;
const CAT_LABEL: Record<string, string> = {
  sante: "Santé", beaute: "Beauté", maison: "Maison", automobile: "Automobile",
  fitness: "Fitness", mode: "Mode", tech: "Tech", autre: "Autre",
};

export default function ProduitsGagnantsPage() {
  const [minScore, setMinScore] = useState(70);
  const [africaOnly, setAfricaOnly] = useState(true);
  const [ads, setAds] = useState<Ad[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [favs, setFavs] = useState<Set<string>>(new Set());

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const res = await api<Ad[]>(
        `/products/winning?africa_only=${africaOnly}&min_score=${minScore}&limit=20`
      );
      setAds(res);
    } catch (e: any) {
      setError(e.message || "Chargement impossible.");
      setAds(null);
    } finally {
      setLoading(false);
    }
  }

  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { load(); }, [minScore, africaOnly]);

  async function toggleFav(id: string) {
    if (favs.has(id)) return;
    setFavs((s) => new Set(s).add(id));
    try {
      await api(`/favorites?ad_id=${id}`, { method: "POST" });
    } catch {
      /* déjà en favori ou hors-ligne : on garde l'état optimiste */
    }
  }

  return (
    <div className="max-w-5xl">
      <header className="mb-6">
        <h1 className="font-display text-2xl md:text-3xl flex items-center gap-2">
          <span className="heat-text">▲</span> Produits Gagnants
        </h1>
        <p className="text-muted mt-1">
          Le classement des publicités les plus performantes, prêtes à dupliquer.
        </p>
      </header>

      {/* Contrôles */}
      <div className="card p-4 mb-5 flex flex-wrap items-end gap-x-6 gap-y-3">
        <label className="flex flex-col gap-1.5 grow max-w-xs">
          <span className="text-sm text-muted">
            Score minimum : <span className="heat-text font-display">{minScore}</span>
          </span>
          <input
            type="range" min={50} max={95} step={5} value={minScore}
            onChange={(e) => setMinScore(Number(e.target.value))}
            className="accent-brand"
          />
        </label>
        <button
          onClick={() => setAfricaOnly((v) => !v)}
          className={`flex items-center gap-2 rounded-xl px-3 py-2 border text-sm transition-colors ${
            africaOnly ? "border-brand text-brand bg-brand/10" : "border-line text-muted"
          }`}
        >
          <span>{africaOnly ? "◉" : "○"}</span> Afrique francophone uniquement
        </button>
      </div>

      {error && <div className="card p-4 border-heat2/40 text-heat2 text-sm mb-4">{error}</div>}

      {loading && (
        <div className="space-y-3">
          {Array.from({ length: 5 }).map((_, i) => (
            <div key={i} className="card p-4 h-24 animate-pulse" />
          ))}
        </div>
      )}

      {!loading && ads && ads.length > 0 && (
        <ol className="space-y-3">
          {ads.map((ad, i) => (
            <WinnerRow key={ad.id} ad={ad} rank={i + 1} fav={favs.has(ad.id)} onFav={() => toggleFav(ad.id)} />
          ))}
        </ol>
      )}

      {!loading && ads && ads.length === 0 && !error && (
        <div className="card p-8 text-center">
          <p className="font-display text-lg">Aucun produit au-dessus de {minScore}</p>
          <p className="text-muted text-sm mt-2">
            Baissez le seuil de score, désactivez le filtre Afrique, ou remplissez la base :
          </p>
          <code className="inline-block mt-3 text-xs bg-ink border border-line rounded-lg px-3 py-1.5 text-good">
            python -m worker.run --demo
          </code>
        </div>
      )}
    </div>
  );
}

/* ---------------------------------------------------------------- */

function ScoreGauge({ value, size = 64 }: { value: number | null | undefined; size?: number }) {
  const r = 28;
  const c = 2 * Math.PI * r;
  const offset = c * (1 - (value ?? 0) / 100);
  return (
    <svg viewBox="0 0 72 72" width={size} height={size} className="shrink-0">
      <defs>
        <linearGradient id="heatWin" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#FFB020" />
          <stop offset="100%" stopColor="#FF5C7A" />
        </linearGradient>
      </defs>
      <circle cx="36" cy="36" r={r} fill="none" stroke="#252C40" strokeWidth="7" />
      <circle
        cx="36" cy="36" r={r} fill="none" stroke="url(#heatWin)" strokeWidth="7"
        strokeLinecap="round" strokeDasharray={c} strokeDashoffset={offset}
        transform="rotate(-90 36 36)"
      />
      <text x="36" y="40" textAnchor="middle" className="fill-ink_text font-display" fontSize="18">
        {value ?? "—"}
      </text>
    </svg>
  );
}

function WinnerRow({
  ad, rank, fav, onFav,
}: {
  ad: Ad; rank: number; fav: boolean; onFav: () => void;
}) {
  const shopUrl = ad.shopify_domain ? `https://${ad.shopify_domain}` : ad.landing_url || null;
  return (
    <li className="card p-4 flex items-center gap-4">
      <span className="font-display text-2xl text-muted w-8 text-center shrink-0">{rank}</span>
      <ScoreGauge value={ad.winning_score} />

      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          {ad.category && (
            <span className="text-[11px] text-muted border border-line rounded-full px-2 py-0.5">
              {CAT_LABEL[ad.category] || ad.category}
            </span>
          )}
          {ad.africa_potential != null && (
            <span
              className={`text-[11px] px-2 py-0.5 rounded-full font-medium ${
                ad.africa_potential >= 70 ? "heat-gradient text-ink" : "border border-brand text-brand"
              }`}
            >
              Afrique {ad.africa_potential}
            </span>
          )}
        </div>
        <p className="font-display leading-snug mt-1 line-clamp-1">{ad.headline || ad.page_name || "(sans titre)"}</p>
        <p className="text-xs text-muted mt-1 flex flex-wrap items-center gap-x-2">
          <span>{(ad.countries || []).slice(0, 4).map((c) => <span key={c} title={c}>{flag(c)}</span>)}</span>
          {ad.days_active != null && <span>· {ad.days_active} j actifs</span>}
          {ad.variants_count > 1 && <span>· {ad.variants_count} variantes</span>}
          {ad.page_name && <span className="truncate">· {ad.page_name}</span>}
        </p>
      </div>

      <div className="flex items-center gap-3 shrink-0">
        {shopUrl && (
          <a
            href={shopUrl} target="_blank" rel="noopener noreferrer"
            className="text-brand text-sm hover:underline whitespace-nowrap hidden sm:inline"
          >
            {ad.shopify_domain ? "Boutique ↗" : "Voir ↗"}
          </a>
        )}
        <button
          onClick={onFav}
          aria-label="Ajouter aux favoris"
          className={`text-lg leading-none transition-colors ${fav ? "heat-text" : "text-muted hover:text-ink_text"}`}
        >
          {fav ? "♥" : "♡"}
        </button>
      </div>
    </li>
  );
}
