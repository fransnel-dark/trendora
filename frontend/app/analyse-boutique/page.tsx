"use client";

// Analyse Boutique — révèle l'envers d'une boutique Shopify concurrente à
// partir de ses données publiques. Branchée sur POST /api/shopify/analyze.
// Accepte un paramètre ?url=<domaine> pour pré-remplir et lancer l'analyse
// (utile depuis une carte de la page Recherche).

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Product = {
  title?: string | null;
  handle?: string | null;
  price_min?: number | null;
  price_max?: number | null;
  image_url?: string | null;
  position?: number | null;
};
type Collection = { title?: string | null; handle?: string | null; count?: number | null };
type Store = {
  domain: string;
  store_name?: string | null;
  theme_name?: string | null;
  currency?: string | null;
  detected_apps: string[];
  product_count?: number | null;
  collections: Collection[];
  best_sellers: Product[];
  analyzed_at?: string | null;
  is_tracked?: boolean;
  country?: string | null;
};

const nf = new Intl.NumberFormat("fr-FR");
const isCod = (name: string) => /\bcod\b|livraison/i.test(name);

function priceLabel(p: Product): string | null {
  if (p.price_min == null && p.price_max == null) return null;
  const min = p.price_min ?? p.price_max!;
  const max = p.price_max ?? p.price_min!;
  return min === max ? nf.format(min) : `${nf.format(min)} – ${nf.format(max)}`;
}

function formatDate(iso?: string | null): string | null {
  if (!iso) return null;
  const d = new Date(iso);
  if (isNaN(d.getTime())) return null;
  return d.toLocaleString("fr-FR", {
    day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit",
  });
}

export default function AnalyseBoutiquePage() {
  const [url, setUrl] = useState("");
  const [store, setStore] = useState<Store | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function analyze(target?: string) {
    const value = (target ?? url).trim();
    if (!value) return;
    setLoading(true);
    setError(null);
    setStore(null);
    try {
      const res = await api<Store>("/shopify/analyze", {
        method: "POST",
        body: JSON.stringify({ url: value }),
      });
      setStore(res);
    } catch (e: any) {
      // 422 renvoyé si la boutique est introuvable / non-Shopify
      setError(
        e.message?.includes("non-Shopify") || e.message?.includes("introuvable")
          ? "Boutique introuvable ou non-Shopify (les endpoints publics sont absents)."
          : e.message || "L'analyse a échoué. Vérifiez l'URL et réessayez."
      );
    } finally {
      setLoading(false);
    }
  }

  // Pré-remplissage via ?url=… (lien depuis la page Recherche, par ex.)
  useEffect(() => {
    const u = new URLSearchParams(window.location.search).get("url");
    if (u) {
      setUrl(u);
      analyze(u);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const codApps = store?.detected_apps.filter(isCod) ?? [];

  return (
    <div className="max-w-5xl">
      <header className="mb-6">
        <h1 className="font-display text-2xl md:text-3xl flex items-center gap-2">
          <span className="heat-text">◍</span> Analyse Boutique
        </h1>
        <p className="text-muted mt-1">
          Collez l'URL d'une boutique Shopify : applications, thème, best-sellers et collections.
        </p>
      </header>

      {/* Saisie URL */}
      <div className="card p-5 mb-5">
        <div className="flex gap-2">
          <input
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && analyze()}
            placeholder="ex : maboutique.com  ou  https://nom.myshopify.com"
            className="flex-1 bg-ink border border-line rounded-xl px-3 py-2.5 outline-none focus:border-brand"
          />
          <button
            onClick={() => analyze()}
            disabled={loading || !url.trim()}
            className="heat-gradient text-ink font-medium rounded-xl px-5 py-2.5 whitespace-nowrap disabled:opacity-50"
          >
            {loading ? "Analyse…" : "Analyser"}
          </button>
        </div>
        <p className="text-xs text-muted mt-2">
          Veille concurrentielle sur données publiques (catalogue & page d'accueil de la boutique).
        </p>
      </div>

      {/* Erreur */}
      {error && (
        <div className="card p-4 border-heat2/40 text-heat2 text-sm mb-4">{error}</div>
      )}

      {/* Chargement */}
      {loading && (
        <div className="space-y-4">
          <div className="card p-5 h-28 animate-pulse" />
          <div className="card p-5 h-40 animate-pulse" />
        </div>
      )}

      {/* État initial */}
      {!loading && !store && !error && (
        <div className="card p-8 text-center">
          <p className="font-display text-lg">Espionnez n'importe quelle boutique Shopify</p>
          <p className="text-muted text-sm mt-2 max-w-md mx-auto">
            Découvrez les applications qu'elle utilise (avis, upsell, COD…), son thème,
            le nombre de produits, ses best-sellers et ses collections — pour vous en inspirer.
          </p>
        </div>
      )}

      {/* Résultats */}
      {!loading && store && (
        <div className="space-y-4">
          {/* Vue d'ensemble */}
          <div className="card p-5">
            <div className="flex items-start justify-between gap-4 flex-wrap">
              <div className="min-w-0">
                <h2 className="font-display text-xl truncate">{store.store_name || store.domain}</h2>
                <a
                  href={`https://${store.domain}`} target="_blank" rel="noopener noreferrer"
                  className="text-brand text-sm hover:underline"
                >
                  {store.domain} ↗
                </a>
              </div>
              {formatDate(store.analyzed_at) && (
                <span className="text-xs text-muted">Analysé le {formatDate(store.analyzed_at)}</span>
              )}
            </div>

            <TrackControl domain={store.domain} initialTracked={!!store.is_tracked}
              initialCountry={store.country || ""} />

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-4">
              <Stat label="Produits" value={store.product_count != null ? nf.format(store.product_count) : "—"} />
              <Stat label="Applications" value={String(store.detected_apps.length)} />
              <Stat label="Collections" value={String(store.collections.length)} />
              <Stat label="Thème" value={store.theme_name || "—"} />
            </div>

            {codApps.length > 0 && (
              <p className="text-xs text-good mt-3">
                ✓ Paiement à la livraison détecté ({codApps.join(", ")}) — adapté au marché africain.
              </p>
            )}
          </div>

          {/* Applications détectées */}
          <div className="card p-5">
            <h3 className="font-display text-lg mb-3">Applications détectées</h3>
            {store.detected_apps.length === 0 ? (
              <p className="text-muted text-sm">
                Aucune application reconnue (boutique discrète, ou signatures non présentes sur la home).
              </p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {store.detected_apps.map((app) => (
                  <span
                    key={app}
                    className={`text-sm px-3 py-1 rounded-full ${
                      isCod(app) ? "heat-gradient text-ink font-medium" : "border border-line text-ink_text"
                    }`}
                  >
                    {app}
                  </span>
                ))}
              </div>
            )}
          </div>

          {/* Best-sellers */}
          {store.best_sellers.length > 0 && (
            <div className="card p-5">
              <div className="flex items-center justify-between mb-4">
                <h3 className="font-display text-lg">Produits mis en avant</h3>
                <span className="text-xs text-muted">heuristique : variantes + nouveautés</span>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-4">
                {store.best_sellers.map((p, i) => (
                  <ProductCard key={p.handle || i} product={p} rank={i + 1} domain={store.domain} />
                ))}
              </div>
              <p className="text-xs text-muted mt-3">
                Prix indiqués dans la devise de la boutique.
              </p>
            </div>
          )}

          {/* Collections */}
          {store.collections.length > 0 && (
            <div className="card p-5">
              <h3 className="font-display text-lg mb-3">Collections</h3>
              <div className="flex flex-wrap gap-2">
                {store.collections.map((c, i) => (
                  <span key={c.handle || i} className="text-sm border border-line rounded-lg px-3 py-1.5">
                    {c.title || c.handle}
                    {c.count != null && <span className="text-muted"> · {c.count}</span>}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/* ---------------------------------------------------------------- */

function TrackControl({
  domain, initialTracked, initialCountry,
}: {
  domain: string; initialTracked: boolean; initialCountry: string;
}) {
  const [tracked, setTracked] = useState(initialTracked);
  const [country, setCountry] = useState(initialCountry);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function toggle() {
    setBusy(true);
    setError(null);
    const next = !tracked;
    try {
      await api("/shopify/track", {
        method: "POST",
        body: JSON.stringify({ domain, country: country || null, tracked: next }),
      });
      setTracked(next);
    } catch (e: any) {
      setError(e.message || "Impossible de modifier le suivi.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-line pt-4">
      <select
        value={country}
        onChange={(e) => setCountry(e.target.value)}
        disabled={busy}
        className="bg-ink border border-line rounded-xl px-3 py-2 text-sm outline-none focus:border-brand"
      >
        <option value="">Pays non précisé</option>
        {TRACK_COUNTRIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>

      <button
        onClick={toggle}
        disabled={busy}
        className={`rounded-xl px-4 py-2 text-sm font-medium transition-colors disabled:opacity-50 ${
          tracked ? "border border-good text-good" : "heat-gradient text-ink"
        }`}
      >
        {busy ? "…" : tracked ? "✓ Suivie — cliquer pour retirer" : "Suivre cette boutique"}
      </button>

      <span className="text-xs text-muted">
        {tracked
          ? "Son catalogue sera relevé toutes les 6 h et alimentera le Radar Produits."
          : "Ajoutez-la à l'annuaire pour détecter ses produits gagnants dans le temps."}
      </span>

      {error && <span className="text-xs text-heat2 w-full">{error}</span>}
    </div>
  );
}

const TRACK_COUNTRIES: [string, string][] = [
  ["SN", "Sénégal"], ["CI", "Côte d'Ivoire"], ["CM", "Cameroun"], ["CG", "Congo"],
  ["ML", "Mali"], ["BF", "Burkina Faso"], ["BJ", "Bénin"], ["TG", "Togo"],
  ["GA", "Gabon"], ["MA", "Maroc"],
];

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-ink border border-line rounded-xl p-3">
      <p className="text-muted text-xs">{label}</p>
      <p className="font-display text-lg mt-1 truncate" title={value}>{value}</p>
    </div>
  );
}

function ProductCard({ product, rank, domain }: { product: Product; rank: number; domain: string }) {
  const price = priceLabel(product);
  const href = product.handle ? `https://${domain}/products/${product.handle}` : `https://${domain}`;
  return (
    <a
      href={href} target="_blank" rel="noopener noreferrer"
      className="group bg-ink border border-line rounded-xl overflow-hidden hover:border-brand transition-colors"
    >
      <div className="relative aspect-square bg-surface2 overflow-hidden">
        <span className="absolute top-2 left-2 z-10 text-[11px] font-display heat-gradient text-ink rounded-full w-6 h-6 flex items-center justify-center">
          {rank}
        </span>
        {product.image_url ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={product.image_url}
            alt={product.title || "produit"}
            loading="lazy"
            className="w-full h-full object-cover group-hover:scale-105 transition-transform"
            onError={(e) => { (e.currentTarget as HTMLImageElement).style.display = "none"; }}
          />
        ) : (
          <div className="w-full h-full flex items-center justify-center text-muted text-xs">
            sans image
          </div>
        )}
      </div>
      <div className="p-3">
        <p className="text-sm line-clamp-2 leading-snug">{product.title || "(sans titre)"}</p>
        {price && <p className="heat-text font-display text-sm mt-1">{price}</p>}
      </div>
    </a>
  );
}
