"use client";

// Favoris — les publicités et produits sauvegardés depuis les autres pages.
// Branché sur GET /api/favorites (données jointes) et DELETE /api/favorites/{id}.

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
  africa_potential?: number | null;
  category?: string | null;
};
type Product = {
  id: string;
  name: string;
  slug?: string | null;
  category?: string | null;
  suggested_price?: number | null;
  images?: string[];
  trend_score?: number | null;
};
type Favorite = {
  id: string;
  note?: string | null;
  created_at: string;
  ad?: Ad | null;
  product?: Product | null;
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
const nf = new Intl.NumberFormat("fr-FR");

function addedOn(iso: string): string | null {
  const d = new Date(iso);
  return isNaN(d.getTime()) ? null : d.toLocaleDateString("fr-FR", { day: "2-digit", month: "2-digit", year: "numeric" });
}

export default function FavorisPage() {
  const [favs, setFavs] = useState<Favorite[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const res = await api<Favorite[]>("/favorites");
      setFavs(res);
    } catch (e: any) {
      setError(e.message || "Impossible de charger les favoris.");
      setFavs(null);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { load(); }, []);

  async function remove(id: string) {
    const prev = favs ?? [];
    setFavs(prev.filter((f) => f.id !== id)); // optimiste
    try {
      await api(`/favorites/${id}`, { method: "DELETE" });
    } catch {
      setFavs(prev); // rollback si l'API échoue
    }
  }

  const count = favs?.length ?? 0;

  return (
    <div className="max-w-5xl">
      <header className="mb-6">
        <h1 className="font-display text-2xl md:text-3xl flex items-center gap-2">
          <span className="heat-text">♥</span> Favoris
        </h1>
        <p className="text-muted mt-1">
          {loading ? "Chargement…" : count > 0 ? `${count} élément${count > 1 ? "s" : ""} sauvegardé${count > 1 ? "s" : ""}.` : "Vos pubs et produits mis de côté."}
        </p>
      </header>

      {error && <div className="card p-4 border-heat2/40 text-heat2 text-sm mb-4">{error}</div>}

      {loading && (
        <div className="space-y-3">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="card p-4 h-24 animate-pulse" />
          ))}
        </div>
      )}

      {!loading && favs && favs.length > 0 && (
        <ul className="space-y-3">
          {favs.map((f) => (
            <li key={f.id}>
              {f.ad ? (
                <AdFavCard ad={f.ad} note={f.note} added={addedOn(f.created_at)} onRemove={() => remove(f.id)} />
              ) : f.product ? (
                <ProductFavCard product={f.product} note={f.note} added={addedOn(f.created_at)} onRemove={() => remove(f.id)} />
              ) : (
                <div className="card p-4 text-muted text-sm flex items-center justify-between">
                  <span>Élément indisponible (supprimé de la base).</span>
                  <RemoveBtn onClick={() => remove(f.id)} />
                </div>
              )}
            </li>
          ))}
        </ul>
      )}

      {!loading && favs && favs.length === 0 && !error && (
        <div className="card p-8 text-center">
          <p className="font-display text-lg">Aucun favori pour l'instant</p>
          <p className="text-muted text-sm mt-2">
            Touchez le <span className="heat-text">♥</span> sur une publicité depuis
            <span className="text-ink_text"> Recherche</span> ou
            <span className="text-ink_text"> Produits Gagnants</span> pour la retrouver ici.
          </p>
        </div>
      )}
    </div>
  );
}

/* ---------------------------------------------------------------- */

function RemoveBtn({ onClick }: { onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      title="Retirer des favoris"
      aria-label="Retirer des favoris"
      className="shrink-0 text-muted hover:text-heat2 transition-colors text-lg leading-none px-1"
    >
      ✕
    </button>
  );
}

function ScoreGauge({ value, size = 60 }: { value: number | null | undefined; size?: number }) {
  const r = 26;
  const c = 2 * Math.PI * r;
  const offset = c * (1 - (value ?? 0) / 100);
  return (
    <svg viewBox="0 0 68 68" width={size} height={size} className="shrink-0">
      <defs>
        <linearGradient id="heatFav" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#FFB020" />
          <stop offset="100%" stopColor="#FF5C7A" />
        </linearGradient>
      </defs>
      <circle cx="34" cy="34" r={r} fill="none" stroke="#252C40" strokeWidth="7" />
      <circle
        cx="34" cy="34" r={r} fill="none" stroke="url(#heatFav)" strokeWidth="7"
        strokeLinecap="round" strokeDasharray={c} strokeDashoffset={offset}
        transform="rotate(-90 34 34)"
      />
      <text x="34" y="38" textAnchor="middle" className="fill-ink_text font-display" fontSize="17">
        {value ?? "—"}
      </text>
    </svg>
  );
}

function AdFavCard({
  ad, note, added, onRemove,
}: {
  ad: Ad; note?: string | null; added: string | null; onRemove: () => void;
}) {
  const shopUrl = ad.shopify_domain ? `https://${ad.shopify_domain}` : ad.landing_url || null;
  return (
    <div className="card p-4 flex items-center gap-4">
      <ScoreGauge value={ad.winning_score} />
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          {ad.category && (
            <span className="text-[11px] text-muted border border-line rounded-full px-2 py-0.5">
              {CAT_LABEL[ad.category] || ad.category}
            </span>
          )}
          {ad.africa_potential != null && (
            <span className={`text-[11px] px-2 py-0.5 rounded-full font-medium ${
              ad.africa_potential >= 70 ? "heat-gradient text-ink" : "border border-brand text-brand"
            }`}>
              Afrique {ad.africa_potential}
            </span>
          )}
        </div>
        <p className="font-display leading-snug mt-1 line-clamp-1">{ad.headline || ad.page_name || "(sans titre)"}</p>
        <p className="text-xs text-muted mt-1 flex flex-wrap items-center gap-x-2">
          <span>{(ad.countries || []).slice(0, 4).map((c) => <span key={c} title={c}>{flag(c)}</span>)}</span>
          {ad.days_active != null && <span>· {ad.days_active} j actifs</span>}
          {ad.variants_count > 1 && <span>· {ad.variants_count} variantes</span>}
          {added && <span>· ajouté le {added}</span>}
        </p>
        {note && <p className="text-xs text-ink_text mt-1 italic">« {note} »</p>}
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
        <RemoveBtn onClick={onRemove} />
      </div>
    </div>
  );
}

function ProductFavCard({
  product, note, added, onRemove,
}: {
  product: Product; note?: string | null; added: string | null; onRemove: () => void;
}) {
  const img = product.images && product.images.length > 0 ? product.images[0] : null;
  return (
    <div className="card p-4 flex items-center gap-4">
      <div className="w-16 h-16 rounded-xl bg-surface2 overflow-hidden shrink-0 flex items-center justify-center">
        {img ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={img} alt={product.name} className="w-full h-full object-cover"
            onError={(e) => { (e.currentTarget as HTMLImageElement).style.display = "none"; }} />
        ) : (
          <span className="text-muted text-[10px]">produit</span>
        )}
      </div>
      <div className="min-w-0 flex-1">
        {product.category && (
          <span className="text-[11px] text-muted border border-line rounded-full px-2 py-0.5">
            {CAT_LABEL[product.category] || product.category}
          </span>
        )}
        <p className="font-display leading-snug mt-1 line-clamp-1">{product.name}</p>
        <p className="text-xs text-muted mt-1 flex flex-wrap items-center gap-x-2">
          {product.suggested_price != null && <span className="heat-text">{nf.format(product.suggested_price)}</span>}
          {product.trend_score != null && <span>· tendance {product.trend_score}</span>}
          {added && <span>· ajouté le {added}</span>}
        </p>
        {note && <p className="text-xs text-ink_text mt-1 italic">« {note} »</p>}
      </div>
      <RemoveBtn onClick={onRemove} />
    </div>
  );
}
