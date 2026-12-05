"use client";

// Historique IA — relire les packs marketing déjà générés.
// Les générations étaient journalisées en base sans aucun moyen de les consulter.

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Pack = {
  product?: string;
  angles?: { name: string; rationale: string; audience: string }[];
  scripts?: { angle: string; hook: string; probleme: string; solution: string; promesse: string; cta: string }[];
  facebook_ads?: { primary_text: string; headline: string; description: string }[];
  tiktok_hooks?: string[];
  whatsapp_message?: string;
};
type Entry = {
  id: string;
  created_at: string;
  model?: string | null;
  tokens_used?: number | null;
  product_name?: string | null;
  target_country?: string | null;
  tone?: string | null;
  pack?: Pack | null;
};

const COUNTRY: Record<string, string> = {
  SN: "Sénégal", CI: "Côte d'Ivoire", CM: "Cameroun", CG: "Congo", ML: "Mali", MA: "Maroc",
};

function when(iso: string): string {
  const d = new Date(iso);
  return isNaN(d.getTime())
    ? ""
    : d.toLocaleString("fr-FR", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

export default function HistoriqueIaPage() {
  const [items, setItems] = useState<Entry[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);

  useEffect(() => {
    (async () => {
      try {
        setItems(await api<Entry[]>("/ai/history"));
      } catch (e: any) {
        setError(e.message || "Chargement impossible.");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  return (
    <div className="max-w-4xl">
      <header className="mb-6">
        <h1 className="font-display text-2xl md:text-3xl flex items-center gap-2">
          <span className="heat-text">⟲</span> Historique IA
        </h1>
        <p className="text-muted mt-1">Retrouvez les packs marketing que vous avez générés.</p>
      </header>

      {error && <div className="card p-4 border-heat2/40 text-heat2 text-sm mb-4">{error}</div>}

      {loading && (
        <div className="space-y-3">
          {Array.from({ length: 4 }).map((_, i) => <div key={i} className="card h-20 animate-pulse" />)}
        </div>
      )}

      {!loading && items && items.length > 0 && (
        <ul className="space-y-3">
          {items.map((e) => (
            <li key={e.id} className="card p-4">
              <button
                onClick={() => setOpen(open === e.id ? null : e.id)}
                className="w-full text-left flex items-center gap-3"
              >
                <div className="min-w-0 flex-1">
                  <p className="font-display line-clamp-1">{e.product_name || "(produit non nommé)"}</p>
                  <p className="text-xs text-muted mt-1">
                    {when(e.created_at)}
                    {e.target_country && ` · ${COUNTRY[e.target_country] || e.target_country}`}
                    {e.tone && ` · ton ${e.tone}`}
                    {e.tokens_used ? ` · ${e.tokens_used} tokens` : ""}
                  </p>
                </div>
                <span className="text-muted shrink-0">{open === e.id ? "▲" : "▼"}</span>
              </button>

              {open === e.id && e.pack && (
                <div className="mt-4 pt-4 border-t border-line space-y-4">
                  {e.pack.angles && e.pack.angles.length > 0 && (
                    <section>
                      <h3 className="font-display text-sm mb-2">Angles</h3>
                      <div className="grid sm:grid-cols-2 gap-2">
                        {e.pack.angles.map((a, i) => (
                          <div key={i} className="bg-ink border border-line rounded-xl p-3">
                            <p className="heat-text text-sm font-display">{a.name}</p>
                            <p className="text-xs mt-1">{a.rationale}</p>
                          </div>
                        ))}
                      </div>
                    </section>
                  )}

                  {e.pack.scripts && e.pack.scripts.length > 0 && (
                    <section>
                      <h3 className="font-display text-sm mb-2">Scripts</h3>
                      <div className="space-y-2">
                        {e.pack.scripts.map((s, i) => (
                          <div key={i} className="bg-ink border border-line rounded-xl p-3 text-sm space-y-0.5">
                            {([["Hook", s.hook], ["Problème", s.probleme], ["Solution", s.solution],
                               ["Promesse", s.promesse], ["CTA", s.cta]] as const)
                              .filter(([, v]) => v)
                              .map(([k, v]) => (
                                <p key={k}><span className="text-brand">{k} : </span>{v}</p>
                              ))}
                          </div>
                        ))}
                      </div>
                    </section>
                  )}

                  {e.pack.whatsapp_message && (
                    <section>
                      <h3 className="font-display text-sm mb-2">Message WhatsApp</h3>
                      <p className="bg-ink border border-line rounded-xl p-3 text-sm whitespace-pre-wrap">
                        {e.pack.whatsapp_message}
                      </p>
                    </section>
                  )}

                  {e.pack.tiktok_hooks && e.pack.tiktok_hooks.length > 0 && (
                    <section>
                      <h3 className="font-display text-sm mb-2">Hooks TikTok</h3>
                      <ul className="space-y-1">
                        {e.pack.tiktok_hooks.map((h, i) => (
                          <li key={i} className="bg-ink border border-line rounded-xl px-3 py-2 text-sm">{h}</li>
                        ))}
                      </ul>
                    </section>
                  )}

                  <CopyButton text={JSON.stringify(e.pack, null, 2)} />
                </div>
              )}
            </li>
          ))}
        </ul>
      )}

      {!loading && items && items.length === 0 && !error && (
        <div className="card p-8 text-center">
          <p className="font-display text-lg">Aucune génération pour l'instant</p>
          <p className="text-muted text-sm mt-2">
            Vos packs apparaîtront ici dès votre première génération depuis
            <span className="text-ink_text"> IA Marketing</span>.
          </p>
        </div>
      )}
    </div>
  );
}

function CopyButton({ text }: { text: string }) {
  const [done, setDone] = useState(false);
  return (
    <button
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setDone(true);
          setTimeout(() => setDone(false), 1500);
        } catch { /* presse-papier indisponible */ }
      }}
      className="text-xs border border-line rounded-lg px-2.5 py-1 hover:border-brand transition-colors"
    >
      {done ? "✓ Copié" : "Copier le pack"}
    </button>
  );
}
