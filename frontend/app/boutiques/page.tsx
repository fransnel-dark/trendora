"use client";

// Boutiques suivies — l'annuaire qu'observe le radar.
// Shopify et WooCommerce exposent tous deux leur catalogue publiquement ;
// c'est ce qui rend le suivi possible sans clé ni autorisation.

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Store = {
  id: string;
  domain: string;
  store_name?: string | null;
  country?: string | null;
  is_tracked: boolean;
  product_count?: number | null;
  crawl_count: number;
  last_crawled_at?: string | null;
  detected_apps: string[];
};
type BulkResult = { added: string[]; already: string[]; invalid: string[] };

const COUNTRIES: [string, string][] = [
  ["SN", "Sénégal"], ["CI", "Côte d'Ivoire"], ["CM", "Cameroun"], ["CG", "Congo"],
  ["ML", "Mali"], ["BF", "Burkina Faso"], ["BJ", "Bénin"], ["TG", "Togo"],
  ["GA", "Gabon"], ["MA", "Maroc"],
];
const FLAGS: Record<string, string> = {
  SN: "🇸🇳", CI: "🇨🇮", CM: "🇨🇲", CG: "🇨🇬", ML: "🇲🇱", BF: "🇧🇫", MA: "🇲🇦",
  BJ: "🇧🇯", TG: "🇹🇬", GA: "🇬🇦", GN: "🇬🇳",
};
const isCod = (a: string) => /\bcod\b|livraison/i.test(a);

function when(iso?: string | null): string {
  if (!iso) return "jamais relevée";
  const d = new Date(iso);
  return isNaN(d.getTime())
    ? "jamais relevée"
    : d.toLocaleString("fr-FR", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
}

export default function BoutiquesPage() {
  const [stores, setStores] = useState<Store[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [bulk, setBulk] = useState("");
  const [bulkCountry, setBulkCountry] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<BulkResult | null>(null);

  async function load() {
    try {
      setStores(await api<Store[]>("/shopify/tracked"));
    } catch (e: any) {
      setError(e.message || "Chargement impossible.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { load(); }, []);

  async function addBulk() {
    if (!bulk.trim()) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const res = await api<BulkResult>("/shopify/track/bulk", {
        method: "POST",
        body: JSON.stringify({ domains: bulk, country: bulkCountry || null }),
      });
      setResult(res);
      if (res.added.length) setBulk("");
      await load();
    } catch (e: any) {
      setError(e.message || "L'ajout a échoué.");
    } finally {
      setBusy(false);
    }
  }

  async function untrack(domain: string) {
    const prev = stores ?? [];
    setStores(prev.filter((s) => s.domain !== domain));
    try {
      await api("/shopify/track", {
        method: "POST",
        body: JSON.stringify({ domain, tracked: false }),
      });
    } catch {
      setStores(prev); // rollback
    }
  }

  const count = stores?.length ?? 0;

  return (
    <div className="max-w-4xl">
      <header className="mb-6">
        <h1 className="font-display text-2xl md:text-3xl flex items-center gap-2">
          <span className="heat-text">▦</span> Boutiques suivies
        </h1>
        <p className="text-muted mt-1">
          L'annuaire qu'observe le radar. Plus il est fourni, plus le signal
          « vendu par plusieurs boutiques » devient fiable.
        </p>
      </header>

      {/* Ajout en masse */}
      <div className="card p-5 mb-6">
        <h2 className="font-display mb-1">Ajouter plusieurs boutiques</h2>
        <p className="text-muted text-sm mb-3">
          Collez un domaine par ligne. Les URL complètes et les virgules sont acceptées.
        </p>
        <textarea
          value={bulk}
          onChange={(e) => setBulk(e.target.value)}
          rows={6}
          placeholder={"maboutique.com\nhttps://autre-boutique.sn/collections/all\nencore-une.ci"}
          className="w-full bg-ink border border-line rounded-xl px-3 py-2.5 outline-none focus:border-brand font-mono text-sm"
        />
        <div className="flex flex-wrap items-center gap-3 mt-3">
          <select
            value={bulkCountry}
            onChange={(e) => setBulkCountry(e.target.value)}
            className="bg-ink border border-line rounded-xl px-3 py-2 text-sm outline-none focus:border-brand"
          >
            <option value="">Pays non précisé</option>
            {COUNTRIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <button
            onClick={addBulk}
            disabled={busy || !bulk.trim()}
            className="heat-gradient text-ink font-medium rounded-xl px-5 py-2 text-sm disabled:opacity-50"
          >
            {busy ? "Ajout…" : "Ajouter à l'annuaire"}
          </button>
          <span className="text-xs text-muted">
            La plateforme (Shopify ou WooCommerce) est reconnue au premier relevé.
          </span>
        </div>

        {result && (
          <div className="mt-4 text-sm space-y-1">
            {result.added.length > 0 && (
              <p className="text-good">✓ {result.added.length} boutique(s) ajoutée(s) : {result.added.join(", ")}</p>
            )}
            {result.already.length > 0 && (
              <p className="text-muted">Déjà suivies : {result.already.join(", ")}</p>
            )}
            {result.invalid.length > 0 && (
              <p className="text-heat2">Lignes ignorées : {result.invalid.join(", ")}</p>
            )}
          </div>
        )}
      </div>

      {error && <div className="card p-4 border-heat2/40 text-heat2 text-sm mb-4">{error}</div>}

      <div className="flex items-center justify-between mb-3 text-sm text-muted">
        <span>{loading ? "Chargement…" : `${count} boutique${count > 1 ? "s" : ""} suivie${count > 1 ? "s" : ""}`}</span>
      </div>

      {loading && (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, i) => <div key={i} className="card h-20 animate-pulse" />)}
        </div>
      )}

      {!loading && stores && stores.length > 0 && (
        <ul className="space-y-3">
          {stores.map((s) => (
            <li key={s.id} className="card p-4 flex items-center gap-4">
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  {s.country && <span>{FLAGS[s.country] || s.country}</span>}
                  <a href={`https://${s.domain}`} target="_blank" rel="noopener noreferrer"
                    className="font-display hover:text-brand truncate">{s.domain}</a>
                  {s.detected_apps.some(isCod) && (
                    <span className="text-[10px] heat-gradient text-ink rounded-full px-2 py-0.5">COD</span>
                  )}
                </div>
                <p className="text-xs text-muted mt-1">
                  {s.product_count != null ? `${s.product_count} produits` : "catalogue non relevé"}
                  {` · ${s.crawl_count} relevé${s.crawl_count > 1 ? "s" : ""}`}
                  {` · ${when(s.last_crawled_at)}`}
                </p>
              </div>
              <button
                onClick={() => untrack(s.domain)}
                title="Retirer de l'annuaire"
                className="text-muted hover:text-heat2 text-lg leading-none px-1"
              >
                ✕
              </button>
            </li>
          ))}
        </ul>
      )}

      {!loading && stores && stores.length === 0 && !error && (
        <div className="card p-8 text-center">
          <p className="font-display text-lg">Annuaire vide</p>
          <p className="text-muted text-sm mt-2 max-w-md mx-auto">
            Collez quelques domaines ci-dessus, ou passez par
            <span className="text-ink_text"> Analyse Boutique</span> pour en examiner une
            avant de la suivre.
          </p>
        </div>
      )}
    </div>
  );
}
