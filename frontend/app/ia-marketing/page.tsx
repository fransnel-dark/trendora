"use client";

import { useEffect, useState, type ReactNode } from "react";
import { api } from "@/lib/api";

type Angle = { name: string; rationale: string; audience: string };
type Script = {
  angle: string; hook: string; probleme: string; solution: string;
  promesse: string; cta: string; duree_estimee_sec?: number;
};
type FbAd = { primary_text: string; headline: string; description: string };
type LocalVar = { language: string; hooks: string[]; cta?: string | null };
type Pack = {
  product: string; angles: Angle[]; scripts: Script[];
  facebook_ads: FbAd[]; tiktok_hooks: string[];
  whatsapp_message?: string; local_variations?: LocalVar[];
  compliance_note: string; model: string;
};

const COUNTRIES = [
  ["SN", "Sénégal"], ["CI", "Côte d'Ivoire"], ["CM", "Cameroun"],
  ["CG", "Congo"], ["ML", "Mali"], ["MA", "Maroc"],
];

export default function IaMarketingPage() {
  const [form, setForm] = useState({
    product_name: "", category: "sante", target_country: "SN", tone: "direct", local_language: "",
  });
  const [productId, setProductId] = useState<string | null>(null);
  const [pack, setPack] = useState<Pack | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function generate(opts?: { productId?: string | null }) {
    const pid = opts?.productId !== undefined ? opts.productId : productId;
    if (!pid && !form.product_name.trim()) return;
    setLoading(true); setError(null); setPack(null);
    try {
      // Depuis la bibliothèque (product_id) : le backend hydrate nom + catégorie + description.
      // Sinon : génération libre à partir des champs du formulaire.
      const body = pid
        ? { product_id: pid, target_country: form.target_country, tone: form.tone, language: "fr", local_language: form.local_language || null }
        : { ...form, language: "fr", local_language: form.local_language || null };
      const data = await api<Pack>("/ai/marketing", { method: "POST", body: JSON.stringify(body) });
      setPack(data);
    } catch (e: any) {
      setError(e.message || "La génération a échoué. Réessayez.");
    } finally {
      setLoading(false);
    }
  }

  // Pré-remplissage depuis la bibliothèque : ?product=<id>&name=<nom> → génère directement.
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const pid = params.get("product");
    const name = params.get("name");
    if (pid) {
      setProductId(pid);
      if (name) setForm((f) => ({ ...f, product_name: name }));
      generate({ productId: pid });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function resetToFreeForm() {
    setProductId(null);
    setForm((f) => ({ ...f, product_name: "" }));
    setPack(null);
  }

  return (
    <div className="max-w-5xl">
      <header className="mb-6">
        <h1 className="font-display text-2xl md:text-3xl flex items-center gap-2">
          <span className="heat-text">✦</span> IA Marketing
        </h1>
        <p className="text-muted mt-1">
          Scripts, angles et publicités optimisés pour le marché africain francophone.
        </p>
      </header>

      {/* Formulaire */}
      <div className="card p-5 mb-6">
        {productId && (
          <div className="flex items-center justify-between bg-brand/10 border border-brand/40 rounded-xl px-3 py-2 mb-4 text-sm">
            <span className="text-brand">✦ Depuis la bibliothèque : {form.product_name || "produit sélectionné"}</span>
            <button onClick={resetToFreeForm} className="text-muted hover:text-ink_text text-xs">saisie libre ✕</button>
          </div>
        )}

        <div className="grid md:grid-cols-2 gap-4">
          <label className="flex flex-col gap-1.5 md:col-span-2">
            <span className="text-sm text-muted">Nom du produit</span>
            <input
              value={form.product_name}
              onChange={(e) => setForm({ ...form, product_name: e.target.value })}
              disabled={!!productId}
              placeholder="Ex : Gaine ventre plat, Anti-ronflement…"
              className="bg-ink border border-line rounded-xl px-3 py-2.5 outline-none focus:border-brand disabled:opacity-60"
            />
          </label>

          <label className="flex flex-col gap-1.5">
            <span className="text-sm text-muted">Catégorie</span>
            <select
              value={form.category}
              onChange={(e) => setForm({ ...form, category: e.target.value })}
              disabled={!!productId}
              className="bg-ink border border-line rounded-xl px-3 py-2.5 outline-none focus:border-brand disabled:opacity-60"
            >
              {["sante", "beaute", "maison", "automobile", "fitness", "tech", "mode"].map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </label>

          <label className="flex flex-col gap-1.5">
            <span className="text-sm text-muted">Pays cible</span>
            <select
              value={form.target_country}
              onChange={(e) => setForm({ ...form, target_country: e.target.value })}
              className="bg-ink border border-line rounded-xl px-3 py-2.5 outline-none focus:border-brand"
            >
              {COUNTRIES.map(([code, name]) => <option key={code} value={code}>{name}</option>)}
            </select>
          </label>

          <label className="flex flex-col gap-1.5">
            <span className="text-sm text-muted">Ton</span>
            <select
              value={form.tone}
              onChange={(e) => setForm({ ...form, tone: e.target.value })}
              className="bg-ink border border-line rounded-xl px-3 py-2.5 outline-none focus:border-brand"
            >
              {["direct", "emotionnel", "humoristique"].map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </label>

          <label className="flex flex-col gap-1.5">
            <span className="text-sm text-muted">Langue locale (option)</span>
            <select
              value={form.local_language}
              onChange={(e) => setForm({ ...form, local_language: e.target.value })}
              className="bg-ink border border-line rounded-xl px-3 py-2.5 outline-none focus:border-brand"
            >
              <option value="">Aucune</option>
              <option value="wolof">Wolof</option>
              <option value="nouchi">Nouchi</option>
            </select>
          </label>
        </div>

        <button
          onClick={() => generate()}
          disabled={loading || (!productId && !form.product_name.trim())}
          className="mt-4 heat-gradient text-ink font-medium rounded-xl px-5 py-2.5 disabled:opacity-50 transition-opacity"
        >
          {loading ? "Génération en cours…" : "Générer le pack marketing"}
        </button>
        {error && <p className="text-heat2 text-sm mt-3">{error}</p>}
      </div>

      {/* Résultats */}
      {pack && (
        <div className="space-y-5">
          <div className="flex items-center justify-between">
            <p className="text-sm text-muted">Pack généré pour <span className="text-ink_text">{pack.product}</span></p>
            <CopyButton label="Tout copier" text={buildPackText(pack)} />
          </div>

          <Section title="Angles marketing">
            <div className="grid md:grid-cols-2 gap-3">
              {pack.angles.map((a, i) => (
                <div key={i} className="bg-ink border border-line rounded-xl p-4">
                  <p className="heat-text font-display">{a.name}</p>
                  <p className="text-sm mt-1">{a.rationale}</p>
                  <p className="text-xs text-muted mt-2">Cible : {a.audience}</p>
                </div>
              ))}
            </div>
          </Section>

          <Section title="Scripts publicitaires">
            <div className="space-y-3">
              {pack.scripts.map((s, i) => (
                <div key={i} className="bg-ink border border-line rounded-xl p-4">
                  <p className="text-xs text-muted mb-2">
                    Angle : {s.angle}{s.duree_estimee_sec ? ` · ~${s.duree_estimee_sec}s` : ""}
                  </p>
                  {([["Hook", s.hook], ["Problème", s.probleme], ["Solution", s.solution],
                     ["Promesse", s.promesse], ["CTA", s.cta]] as const).map(([label, val]) => (
                    <p key={label} className="text-sm leading-relaxed">
                      <span className="text-brand">{label} : </span>{val}
                    </p>
                  ))}
                </div>
              ))}
            </div>
          </Section>

          {/* Message WhatsApp — canal clé COD */}
          {pack.whatsapp_message && (
            <Section title="Message WhatsApp (vente COD)">
              <div className="bg-ink border border-line rounded-xl p-4 flex items-start gap-3">
                <p className="text-sm whitespace-pre-wrap flex-1">{pack.whatsapp_message}</p>
                <CopyButton label="Copier" text={pack.whatsapp_message} />
              </div>
            </Section>
          )}

          {/* Variations en langue locale */}
          {pack.local_variations && pack.local_variations.length > 0 && (
            <Section title="Variations en langue locale">
              <div className="space-y-3">
                {pack.local_variations.map((v, i) => (
                  <div key={i} className="bg-ink border border-line rounded-xl p-4">
                    <p className="heat-text font-display text-sm mb-2">{v.language}</p>
                    <ul className="space-y-1">
                      {v.hooks.map((h, j) => <li key={j} className="text-sm">• {h}</li>)}
                    </ul>
                    {v.cta && <p className="text-sm mt-2"><span className="text-brand">CTA : </span>{v.cta}</p>}
                  </div>
                ))}
              </div>
            </Section>
          )}

          <Section title="Publicités Facebook">
            <div className="grid md:grid-cols-2 gap-3">
              {pack.facebook_ads.map((f, i) => (
                <div key={i} className="bg-ink border border-line rounded-xl p-4">
                  <div className="flex justify-end mb-1">
                    <CopyButton label="Copier" text={`${f.primary_text}\n\n${f.headline}\n${f.description}`} />
                  </div>
                  <p className="text-sm whitespace-pre-wrap">{f.primary_text}</p>
                  <p className="font-display mt-3">{f.headline}</p>
                  <p className="text-xs text-muted">{f.description}</p>
                </div>
              ))}
            </div>
          </Section>

          <Section title="Hooks viraux TikTok">
            <ul className="space-y-2">
              {pack.tiktok_hooks.map((h, i) => (
                <li key={i} className="bg-ink border border-line rounded-xl px-4 py-2.5 text-sm">{h}</li>
              ))}
            </ul>
          </Section>

          <p className="text-xs text-muted italic">⚠ {pack.compliance_note}</p>
        </div>
      )}
    </div>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="card p-5">
      <h2 className="font-display text-lg mb-4">{title}</h2>
      {children}
    </section>
  );
}

function CopyButton({ text, label }: { text: string; label: string }) {
  const [done, setDone] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setDone(true);
      setTimeout(() => setDone(false), 1500);
    } catch { /* presse-papier indisponible */ }
  }
  return (
    <button
      onClick={copy}
      className="text-xs border border-line rounded-lg px-2.5 py-1 hover:border-brand transition-colors whitespace-nowrap"
    >
      {done ? "✓ Copié" : label}
    </button>
  );
}

function buildPackText(pack: Pack): string {
  const lines: string[] = [`PACK MARKETING — ${pack.product}`, ""];
  lines.push("ANGLES");
  pack.angles.forEach((a) => lines.push(`- ${a.name} : ${a.rationale} (cible : ${a.audience})`));
  lines.push("", "SCRIPTS");
  pack.scripts.forEach((s) => {
    lines.push(`# ${s.angle}`);
    lines.push(`Hook: ${s.hook}`, `Problème: ${s.probleme}`, `Solution: ${s.solution}`, `Promesse: ${s.promesse}`, `CTA: ${s.cta}`, "");
  });
  if (pack.whatsapp_message) lines.push("WHATSAPP", pack.whatsapp_message, "");
  if (pack.local_variations?.length) {
    lines.push("VARIATIONS LOCALES");
    pack.local_variations.forEach((v) => {
      lines.push(`# ${v.language}`);
      v.hooks.forEach((h) => lines.push(`- ${h}`));
      if (v.cta) lines.push(`CTA: ${v.cta}`);
      lines.push("");
    });
  }
  lines.push("FACEBOOK ADS");
  pack.facebook_ads.forEach((f) => lines.push(f.primary_text, `${f.headline} — ${f.description}`, ""));
  lines.push("TIKTOK HOOKS");
  pack.tiktok_hooks.forEach((h) => lines.push(`- ${h}`));
  return lines.join("\n");
}
