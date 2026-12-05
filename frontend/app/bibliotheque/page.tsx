"use client";

// Bibliothèque produits — catalogue curé par catégorie, avec angles + scripts
// pré-générés et publicités similaires. Branché sur GET /api/products et
// GET /api/products/{id}. Bouton « Générer le pack IA » vers /ia-marketing.

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type LibItem = {
  id: string;
  name: string;
  slug?: string | null;
  category?: string | null;
  description?: string | null;
  suggested_price?: number | null;
  cost_price?: number | null;
  images: string[];
  trend_score?: number | null;
  angles_count: number;
  scripts_count: number;
  related_count: number;
};
type Angle = { name?: string; rationale?: string; audience?: string };
type Script = {
  angle?: string; hook?: string; probleme?: string; solution?: string;
  promesse?: string; cta?: string; duree_estimee_sec?: number;
};
type RelatedAd = {
  id: string; headline?: string | null; page_name?: string | null;
  winning_score?: number | null; countries: string[]; days_active?: number | null;
  shopify_domain?: string | null; landing_url?: string | null;
};
type Detail = {
  id: string; name: string; category?: string | null; description?: string | null;
  cost_price?: number | null; suggested_price?: number | null; images: string[];
  marketing_angles: Angle[]; ad_scripts: Script[]; related_ads: RelatedAd[]; trend_score?: number | null;
};

const CATS: [string, string][] = [
  ["", "Tout"], ["sante", "Santé"], ["beaute", "Beauté"], ["maison", "Maison"],
  ["fitness", "Fitness"], ["automobile", "Auto"], ["tech", "Tech"],
];
const CAT_LABEL: Record<string, string> = {
  sante: "Santé", beaute: "Beauté", maison: "Maison", automobile: "Automobile",
  fitness: "Fitness", mode: "Mode", tech: "Tech", autre: "Autre",
};
const FLAGS: Record<string, string> = {
  SN: "🇸🇳", CI: "🇨🇮", CM: "🇨🇲", CG: "🇨🇬", ML: "🇲🇱", BF: "🇧🇫", MA: "🇲🇦",
  BJ: "🇧🇯", TG: "🇹🇬", GA: "🇬🇦", GN: "🇬🇳",
};
const flag = (c: string) => FLAGS[c] || c;
const nf = new Intl.NumberFormat("fr-FR");

export default function BibliothequePage() {
  const [cat, setCat] = useState("");
  const [items, setItems] = useState<LibItem[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const qs = cat ? `?category=${cat}` : "";
      const res = await api<LibItem[]>(`/products${qs}`);
      setItems(res);
    } catch (e: any) {
      setError(e.message || "Chargement impossible.");
      setItems(null);
    } finally {
      setLoading(false);
    }
  }

  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { load(); }, [cat]);

  return (
    <div className="max-w-6xl">
      <header className="mb-6">
        <h1 className="font-display text-2xl md:text-3xl flex items-center gap-2">
          <span className="heat-text">❏</span> Bibliothèque produits
        </h1>
        <p className="text-muted mt-1">
          Des produits curés avec angles et scripts prêts à l'emploi pour le marché africain.
        </p>
      </header>

      {/* Filtres catégorie */}
      <div className="flex flex-wrap gap-2 mb-5">
        {CATS.map(([val, label]) => (
          <button
            key={val}
            onClick={() => setCat(val)}
            className={`text-sm rounded-full px-3 py-1.5 border transition-colors ${
              cat === val ? "border-brand text-brand bg-brand/10" : "border-line text-muted hover:text-ink_text"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {error && <div className="card p-4 border-heat2/40 text-heat2 text-sm mb-4">{error}</div>}

      {loading && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-4">
          {Array.from({ length: 8 }).map((_, i) => <div key={i} className="card h-56 animate-pulse" />)}
        </div>
      )}

      {!loading && items && items.length > 0 && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-4">
          {items.map((p) => <ProductCard key={p.id} item={p} onOpen={() => setSelected(p.id)} />)}
        </div>
      )}

      {!loading && items && items.length === 0 && !error && (
        <div className="card p-8 text-center">
          <p className="font-display text-lg">Bibliothèque vide</p>
          <p className="text-muted text-sm mt-2">Remplissez-la avec la commande :</p>
          <code className="inline-block mt-3 text-xs bg-ink border border-line rounded-lg px-3 py-1.5 text-good">
            python -m worker.run --demo
          </code>
        </div>
      )}

      {selected && <DetailModal id={selected} onClose={() => setSelected(null)} />}
    </div>
  );
}

/* ---------------------------------------------------------------- */

function ProductCard({ item, onOpen }: { item: LibItem; onOpen: () => void }) {
  const img = item.images && item.images.length > 0 ? item.images[0] : null;
  return (
    <button
      onClick={onOpen}
      className="card overflow-hidden text-left hover:border-brand transition-colors flex flex-col"
    >
      <div className="relative aspect-square bg-surface2 flex items-center justify-center">
        {item.trend_score != null && (
          <span className="absolute top-2 right-2 text-[11px] font-display heat-gradient text-ink rounded-full px-2 py-0.5">
            {item.trend_score}
          </span>
        )}
        {img ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={img} alt={item.name} className="w-full h-full object-cover"
            onError={(e) => { (e.currentTarget as HTMLImageElement).style.display = "none"; }} />
        ) : (
          <span className="text-muted text-3xl">❏</span>
        )}
      </div>
      <div className="p-3 flex-1 flex flex-col">
        {item.category && (
          <span className="text-[11px] text-muted">{CAT_LABEL[item.category] || item.category}</span>
        )}
        <p className="font-display leading-snug line-clamp-2 mt-0.5">{item.name}</p>
        <div className="mt-auto pt-2 flex items-center justify-between">
          {item.suggested_price != null && (
            <span className="heat-text font-display text-sm">{nf.format(item.suggested_price)}</span>
          )}
          <span className="text-[11px] text-muted">{item.angles_count} angles · {item.scripts_count} scripts</span>
        </div>
      </div>
    </button>
  );
}

function DetailModal({ id, onClose }: { id: string; onClose: () => void }) {
  const [detail, setDetail] = useState<Detail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await api<Detail>(`/products/${id}`);
        if (alive) setDetail(res);
      } catch (e: any) {
        if (alive) setError(e.message || "Impossible de charger la fiche.");
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => { alive = false; };
  }, [id]);

  return (
    <div
      className="fixed inset-0 z-50 bg-black/60 flex items-start md:items-center justify-center p-4 overflow-y-auto"
      onClick={onClose}
    >
      <div
        className="card bg-surface w-full max-w-2xl my-8 p-6 relative"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          onClick={onClose}
          aria-label="Fermer"
          className="absolute top-4 right-4 text-muted hover:text-ink_text text-xl leading-none"
        >
          ✕
        </button>

        {loading && <div className="h-40 animate-pulse" />}
        {error && <p className="text-heat2 text-sm">{error}</p>}

        {detail && (
          <>
            <div className="flex items-start gap-2 pr-8">
              {detail.category && (
                <span className="text-[11px] text-muted border border-line rounded-full px-2 py-0.5 mt-1">
                  {CAT_LABEL[detail.category] || detail.category}
                </span>
              )}
              {detail.trend_score != null && (
                <span className="text-[11px] heat-gradient text-ink rounded-full px-2 py-0.5 font-medium mt-1">
                  tendance {detail.trend_score}
                </span>
              )}
            </div>
            <h2 className="font-display text-2xl mt-2">{detail.name}</h2>
            {detail.description && <p className="text-sm text-muted mt-2">{detail.description}</p>}

            <div className="flex gap-4 mt-3 text-sm">
              {detail.suggested_price != null && (
                <span>Prix conseillé : <span className="heat-text font-display">{nf.format(detail.suggested_price)}</span></span>
              )}
              {detail.cost_price != null && (
                <span className="text-muted">Coût estimé : {nf.format(detail.cost_price)} $</span>
              )}
            </div>

            {/* Angles */}
            {detail.marketing_angles.length > 0 && (
              <section className="mt-5">
                <h3 className="font-display mb-2">Angles marketing</h3>
                <div className="grid sm:grid-cols-2 gap-2">
                  {detail.marketing_angles.map((a, i) => (
                    <div key={i} className="bg-ink border border-line rounded-xl p-3">
                      <p className="heat-text font-display text-sm">{a.name}</p>
                      {a.rationale && <p className="text-xs mt-1">{a.rationale}</p>}
                      {a.audience && <p className="text-[11px] text-muted mt-1">Cible : {a.audience}</p>}
                    </div>
                  ))}
                </div>
              </section>
            )}

            {/* Scripts */}
            {detail.ad_scripts.length > 0 && (
              <section className="mt-5">
                <h3 className="font-display mb-2">Scripts publicitaires</h3>
                <div className="space-y-2">
                  {detail.ad_scripts.map((s, i) => (
                    <div key={i} className="bg-ink border border-line rounded-xl p-3">
                      {s.angle && <p className="text-[11px] text-muted mb-1">Angle : {s.angle}</p>}
                      {([["Hook", s.hook], ["Problème", s.probleme], ["Solution", s.solution],
                         ["Promesse", s.promesse], ["CTA", s.cta]] as const)
                        .filter(([, v]) => v)
                        .map(([label, v]) => (
                          <p key={label} className="text-sm leading-relaxed">
                            <span className="text-brand">{label} : </span>{v}
                          </p>
                        ))}
                    </div>
                  ))}
                </div>
              </section>
            )}

            {/* Pubs similaires */}
            {detail.related_ads.length > 0 && (
              <section className="mt-5">
                <h3 className="font-display mb-2">Publicités similaires</h3>
                <div className="space-y-2">
                  {detail.related_ads.map((ad) => {
                    const url = ad.shopify_domain ? `https://${ad.shopify_domain}` : ad.landing_url || null;
                    return (
                      <div key={ad.id} className="flex items-center gap-3 bg-ink border border-line rounded-xl p-3">
                        <span className="font-display heat-text text-lg w-9 text-center shrink-0">{ad.winning_score ?? "—"}</span>
                        <div className="min-w-0 flex-1">
                          <p className="text-sm line-clamp-1">{ad.headline || ad.page_name || "(sans titre)"}</p>
                          <p className="text-[11px] text-muted">
                            {(ad.countries || []).slice(0, 4).map((c) => <span key={c}>{flag(c)}</span>)}
                            {ad.days_active != null && <span> · {ad.days_active} j actifs</span>}
                          </p>
                        </div>
                        {url && (
                          <a href={url} target="_blank" rel="noopener noreferrer"
                            className="text-brand text-xs hover:underline shrink-0">↗</a>
                        )}
                      </div>
                    );
                  })}
                </div>
              </section>
            )}

            {/* Action IA */}
            <div className="mt-6 flex justify-end">
              <a
                href={`/ia-marketing?product=${detail.id}&name=${encodeURIComponent(detail.name)}`}
                className="heat-gradient text-ink font-medium rounded-xl px-5 py-2.5 inline-flex items-center gap-2"
              >
                <span>✦</span> Générer le pack IA
              </a>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
