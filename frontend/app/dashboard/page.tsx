"use client";

// Dashboard — vue d'ensemble, alimentée par GET /api/stats/overview.
// L'élément signature est la jauge « Score Gagnant » au dégradé chaud.

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Ad = {
  id: string;
  headline?: string | null;
  page_name?: string | null;
  countries: string[];
  days_active?: number | null;
  winning_score?: number | null;
  africa_potential?: number | null;
  category?: string | null;
};
type Overview = {
  ads_total: number;
  ads_new_7d: number;
  winning_count: number;
  stores_analyzed: number;
  generations_total: number;
  ai_credits_used: number;
  ai_credits_limit: number;
  plan_name: string;
  best_ad: Ad | null;
  top_ads: Ad[];
};

const nf = new Intl.NumberFormat("fr-FR");
const FLAGS: Record<string, string> = {
  SN: "🇸🇳", CI: "🇨🇮", CM: "🇨🇲", CG: "🇨🇬", ML: "🇲🇱", BF: "🇧🇫", MA: "🇲🇦",
  BJ: "🇧🇯", TG: "🇹🇬", GA: "🇬🇦", GN: "🇬🇳",
};
const CAT_LABEL: Record<string, string> = {
  sante: "Santé", beaute: "Beauté", maison: "Maison", automobile: "Auto",
  fitness: "Fitness", mode: "Mode", tech: "Tech", autre: "Autre",
};

function ScoreGauge({ value }: { value: number | null | undefined }) {
  const r = 52;
  const c = 2 * Math.PI * r;
  const offset = c * (1 - (value ?? 0) / 100);
  return (
    <svg viewBox="0 0 140 140" className="w-36 h-36">
      <defs>
        <linearGradient id="heat" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#FFB020" />
          <stop offset="100%" stopColor="#FF5C7A" />
        </linearGradient>
      </defs>
      <circle cx="70" cy="70" r={r} fill="none" stroke="#252C40" strokeWidth="12" />
      <circle
        cx="70" cy="70" r={r} fill="none" stroke="url(#heat)" strokeWidth="12"
        strokeLinecap="round" strokeDasharray={c} strokeDashoffset={offset}
        transform="rotate(-90 70 70)"
      />
      <text x="70" y="66" textAnchor="middle" className="fill-ink_text font-display" fontSize="30">
        {value ?? "—"}
      </text>
      <text x="70" y="86" textAnchor="middle" className="fill-muted" fontSize="11">
        / 100
      </text>
    </svg>
  );
}

export default function DashboardPage() {
  const [data, setData] = useState<Overview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    (async () => {
      try {
        setData(await api<Overview>("/stats/overview"));
      } catch (e: any) {
        setError(e.message || "Chargement impossible.");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const stats = data
    ? [
        { label: "Pubs suivies (Afrique)", value: nf.format(data.ads_total), delta: data.ads_new_7d > 0 ? `+${data.ads_new_7d} cette semaine` : "aucune nouveauté" },
        { label: "Produits gagnants détectés", value: nf.format(data.winning_count), delta: "score ≥ 70" },
        { label: "Boutiques analysées", value: nf.format(data.stores_analyzed), delta: "cumul" },
        { label: "Packs IA générés", value: `${data.ai_credits_used} / ${data.ai_credits_limit}`, delta: `plan ${data.plan_name}` },
      ]
    : [];

  return (
    <div className="max-w-6xl">
      <header className="mb-7">
        <h1 className="font-display text-2xl md:text-3xl">Bonjour 👋</h1>
        <p className="text-muted mt-1">Voici l'activité du marché africain aujourd'hui.</p>
      </header>

      {error && <div className="card p-4 border-heat2/40 text-heat2 text-sm mb-4">{error}</div>}

      {loading && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
            {Array.from({ length: 4 }).map((_, i) => <div key={i} className="card h-24 animate-pulse" />)}
          </div>
          <div className="grid lg:grid-cols-3 gap-4">
            <div className="card h-72 animate-pulse" />
            <div className="card h-72 lg:col-span-2 animate-pulse" />
          </div>
        </>
      )}

      {!loading && data && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
            {stats.map((s) => (
              <div key={s.label} className="card p-4">
                <p className="text-muted text-xs">{s.label}</p>
                <p className="font-display text-2xl mt-2">{s.value}</p>
                <p className="text-good text-xs mt-1">{s.delta}</p>
              </div>
            ))}
          </div>

          {data.ads_total === 0 ? (
            <div className="card p-8 text-center">
              <p className="font-display text-lg">Aucune publicité en base</p>
              <p className="text-muted text-sm mt-2">
                Lancez le worker de collecte pour remplir la bibliothèque :
              </p>
              <code className="inline-block mt-3 text-xs bg-ink border border-line rounded-lg px-3 py-1.5 text-good">
                python -m worker.run --demo
              </code>
            </div>
          ) : (
            <div className="grid lg:grid-cols-3 gap-4">
              <div className="card p-5 flex flex-col items-center justify-center text-center">
                <p className="text-muted text-sm mb-3">Produit gagnant du jour</p>
                <ScoreGauge value={data.best_ad?.winning_score} />
                <p className="font-display text-lg mt-3 line-clamp-2">
                  {data.best_ad?.headline || data.best_ad?.page_name || "—"}
                </p>
                <p className="text-muted text-xs mt-1">
                  {data.best_ad?.days_active != null && `Diffusée depuis ${data.best_ad.days_active} jours`}
                  {data.best_ad?.africa_potential != null && ` · potentiel Afrique ${data.best_ad.africa_potential}`}
                </p>
              </div>

              <div className="card p-5 lg:col-span-2">
                <div className="flex items-center justify-between mb-4">
                  <h2 className="font-display text-lg">Top produits gagnants</h2>
                  <span className="text-xs text-muted">Filtre : Afrique francophone</span>
                </div>
                <div className="divide-y divide-line">
                  {data.top_ads.map((ad) => (
                    <div key={ad.id} className="flex items-center gap-3 py-3">
                      <span className="text-sm text-muted w-10">
                        {(ad.countries || []).slice(0, 1).map((c) => FLAGS[c] || c)}
                      </span>
                      <div className="flex-1 min-w-0">
                        <p className="truncate">{ad.headline || ad.page_name || "(sans titre)"}</p>
                        <p className="text-xs text-muted">
                          {ad.category ? CAT_LABEL[ad.category] || ad.category : "—"}
                          {ad.days_active != null && ` · ${ad.days_active} j actifs`}
                        </p>
                      </div>
                      <span className="font-display heat-text text-xl">{ad.winning_score ?? "—"}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
