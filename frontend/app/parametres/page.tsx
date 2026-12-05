"use client";

// Paramètres — abonnement & quotas. Branché sur GET /api/billing/subscription,
// GET /api/billing/plans et POST /api/billing/checkout. Le paiement se fait sur
// la page hébergée du fournisseur (Mobile Money : Wave, Orange Money…).

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Sub = {
  plan: string; plan_name: string;
  ai_credits_used: number; ai_credits_limit: number;
  searches_used: number; searches_limit: number; store_analyses_limit: number;
};
type Plan = {
  id: string; name: string; price_fcfa: number; price_usd: number;
  ai_credits: number; searches: number; store_analyses: number;
  features: string[]; current: boolean;
};
type PlansResp = { plans: Plan[]; providers: string[]; currency: string };

const nf = new Intl.NumberFormat("fr-FR");
const PROVIDER_LABEL: Record<string, string> = {
  paystack: "Mobile Money / Carte — Paystack",
  flutterwave: "Mobile Money / Carte — Flutterwave",
};

export default function ParametresPage() {
  const [sub, setSub] = useState<Sub | null>(null);
  const [plansResp, setPlansResp] = useState<PlansResp | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [chosen, setChosen] = useState<string | null>(null); // plan en cours de choix de paiement
  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState<{ kind: "ok" | "cancel"; msg: string } | null>(null);

  async function loadAll() {
    setLoading(true);
    setError(null);
    try {
      const [s, p] = await Promise.all([
        api<Sub>("/billing/subscription"),
        api<PlansResp>("/billing/plans"),
      ]);
      setSub(s);
      setPlansResp(p);
    } catch (e: any) {
      setError(e.message || "Chargement impossible.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    const paiement = new URLSearchParams(window.location.search).get("paiement");
    if (paiement === "succes") setBanner({ kind: "ok", msg: "Paiement reçu. Votre plan sera activé dès confirmation du fournisseur." });
    else if (paiement === "annule") setBanner({ kind: "cancel", msg: "Paiement annulé." });
    loadAll();
  }, []);

  async function startCheckout(plan: string, provider: string) {
    setBusy(true);
    setError(null);
    try {
      const res = await api<{ checkout_url: string }>("/billing/checkout", {
        method: "POST",
        body: JSON.stringify({ plan, provider }),
      });
      window.location.href = res.checkout_url; // redirection vers la page hébergée
    } catch (e: any) {
      setError(e.message || "Impossible d'initialiser le paiement.");
      setBusy(false);
    }
  }

  return (
    <div className="max-w-5xl">
      <header className="mb-6">
        <h1 className="font-display text-2xl md:text-3xl flex items-center gap-2">
          <span className="heat-text">⚙</span> Abonnement &amp; quotas
        </h1>
        <p className="text-muted mt-1">Gérez votre plan et suivez votre consommation du mois.</p>
      </header>

      {banner && (
        <div className={`card p-4 mb-4 text-sm ${banner.kind === "ok" ? "border-good/40 text-good" : "border-line text-muted"}`}>
          {banner.msg}
        </div>
      )}
      {error && <div className="card p-4 border-heat2/40 text-heat2 text-sm mb-4">{error}</div>}

      {loading && (
        <div className="space-y-4">
          <div className="card h-28 animate-pulse" />
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {Array.from({ length: 4 }).map((_, i) => <div key={i} className="card h-72 animate-pulse" />)}
          </div>
        </div>
      )}

      {!loading && sub && (
        <div className="card p-5 mb-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-muted">Plan actuel</p>
              <p className="font-display text-xl heat-text">{sub.plan_name}</p>
            </div>
          </div>
          <div className="grid sm:grid-cols-2 gap-5 mt-4">
            <UsageBar label="Générations IA" used={sub.ai_credits_used} limit={sub.ai_credits_limit} />
            <UsageBar label="Recherches de pubs" used={sub.searches_used} limit={sub.searches_limit} />
          </div>
          <p className="text-xs text-muted mt-4">Les quotas se réinitialisent chaque mois.</p>
        </div>
      )}

      {!loading && plansResp && (
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {plansResp.plans.map((plan) => (
            <PlanCard
              key={plan.id}
              plan={plan}
              currency={plansResp.currency}
              providers={plansResp.providers}
              chosen={chosen === plan.id}
              busy={busy}
              onChoose={() => setChosen(plan.id)}
              onCancelChoose={() => setChosen(null)}
              onPay={(provider) => startCheckout(plan.id, provider)}
            />
          ))}
        </div>
      )}
    </div>
  );
}

/* ---------------------------------------------------------------- */

function UsageBar({ label, used, limit }: { label: string; used: number; limit: number }) {
  const unlimited = limit === -1;
  const pct = unlimited ? 0 : Math.min(100, Math.round((used / Math.max(1, limit)) * 100));
  const near = !unlimited && pct >= 80;
  return (
    <div>
      <div className="flex items-center justify-between text-sm mb-1.5">
        <span className="text-muted">{label}</span>
        <span className={near ? "text-heat2" : "text-ink_text"}>
          {used} / {unlimited ? "∞" : nf.format(limit)}
        </span>
      </div>
      <div className="h-2 rounded-full bg-ink overflow-hidden">
        <div
          className={`h-full rounded-full ${unlimited ? "bg-good" : "heat-gradient"}`}
          style={{ width: unlimited ? "100%" : `${pct}%` }}
        />
      </div>
    </div>
  );
}

function PlanCard({
  plan, currency, providers, chosen, busy, onChoose, onCancelChoose, onPay,
}: {
  plan: Plan; currency: string; providers: string[]; chosen: boolean; busy: boolean;
  onChoose: () => void; onCancelChoose: () => void; onPay: (provider: string) => void;
}) {
  const isFree = plan.price_fcfa === 0;
  return (
    <div className={`card p-5 flex flex-col ${plan.current ? "border-brand" : ""}`}>
      <div className="flex items-center justify-between">
        <p className="font-display text-lg">{plan.name}</p>
        {plan.current && <span className="text-[11px] text-brand border border-brand rounded-full px-2 py-0.5">actuel</span>}
      </div>

      <p className="mt-2">
        {isFree ? (
          <span className="font-display text-2xl">Gratuit</span>
        ) : (
          <>
            <span className="font-display text-2xl heat-text">{nf.format(plan.price_fcfa)}</span>
            <span className="text-muted text-sm"> {currency}/mois</span>
          </>
        )}
      </p>

      <ul className="mt-4 space-y-1.5 flex-1">
        {plan.features.map((f, i) => (
          <li key={i} className="text-sm flex gap-2"><span className="text-good">✓</span><span>{f}</span></li>
        ))}
      </ul>

      <div className="mt-5">
        {plan.current ? (
          <button disabled className="w-full rounded-xl px-4 py-2.5 text-sm border border-line text-muted cursor-default">
            Plan actuel
          </button>
        ) : isFree ? (
          <button disabled className="w-full rounded-xl px-4 py-2.5 text-sm border border-line text-muted cursor-default">
            Offert
          </button>
        ) : chosen ? (
          <div className="space-y-2">
            {providers.length === 0 && (
              <p className="text-xs text-muted text-center">Paiement bientôt disponible.</p>
            )}
            {providers.map((p) => (
              <button
                key={p}
                onClick={() => onPay(p)}
                disabled={busy}
                className="w-full heat-gradient text-ink font-medium rounded-xl px-3 py-2 text-sm disabled:opacity-50"
              >
                {busy ? "Redirection…" : PROVIDER_LABEL[p] || p}
              </button>
            ))}
            <button onClick={onCancelChoose} className="w-full text-xs text-muted hover:text-ink_text">annuler</button>
          </div>
        ) : (
          <button
            onClick={onChoose}
            className="w-full heat-gradient text-ink font-medium rounded-xl px-4 py-2.5 text-sm"
          >
            Choisir {plan.name}
          </button>
        )}
      </div>
    </div>
  );
}
