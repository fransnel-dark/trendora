"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, supabase } from "@/lib/api";

const NAV = [
  { href: "/dashboard", label: "Dashboard", icon: "▣" },
  { href: "/recherche", label: "Recherche Publicités", icon: "⌕" },
  { href: "/radar", label: "Radar Produits", icon: "◎" },
  { href: "/produits-gagnants", label: "Produits Gagnants", icon: "▲" },
  { href: "/bibliotheque", label: "Bibliothèque", icon: "❏" },
  { href: "/analyse-boutique", label: "Analyse Boutique", icon: "◍" },
  { href: "/boutiques", label: "Boutiques suivies", icon: "▦" },
  { href: "/ia-marketing", label: "IA Marketing", icon: "✦" },
  { href: "/historique-ia", label: "Historique IA", icon: "⟲" },
  { href: "/favoris", label: "Favoris", icon: "♥" },
  { href: "/parametres", label: "Paramètres", icon: "⚙" },
];

type Sub = {
  plan_name: string;
  ai_credits_used: number;
  ai_credits_limit: number;
};

export default function Sidebar() {
  const path = usePathname();
  const router = useRouter();
  const [sub, setSub] = useState<Sub | null>(null);

  // Quota réel du plan courant (remplace l'ancien affichage codé en dur).
  useEffect(() => {
    api<Sub>("/billing/subscription")
      .then(setSub)
      .catch(() => setSub(null)); // hors ligne ou session expirée : on masque le widget
  }, []);

  async function signOut() {
    await supabase.auth.signOut();
    router.replace("/login");
  }

  return (
    <aside className="w-[230px] shrink-0 border-r border-line bg-surface/40 px-3 py-5 hidden md:flex md:flex-col">
      <div className="px-3 mb-7 flex items-center gap-2">
        <div className="h-8 w-8 rounded-xl heat-gradient" />
        <span className="font-display text-xl tracking-tight">Trendora</span>
      </div>

      <nav className="flex flex-col gap-1">
        {NAV.map((item) => {
          const active = path === item.href || path.startsWith(item.href + "/");
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition-colors ${
                active
                  ? "bg-brand/15 text-ink_text"
                  : "text-muted hover:bg-surface2 hover:text-ink_text"
              }`}
            >
              <span className={`w-4 text-center ${active ? "text-brand" : ""}`}>{item.icon}</span>
              {item.label}
            </Link>
          );
        })}
      </nav>

      <div className="mt-auto card p-3 text-xs text-muted">
        {sub ? (
          <>
            <p className="text-ink_text mb-1">
              Plan {sub.plan_name} · {sub.ai_credits_used}/{sub.ai_credits_limit} crédits IA
            </p>
            <div className="h-1.5 w-full rounded-full bg-line overflow-hidden">
              <div
                className="h-full heat-gradient"
                style={{
                  width: `${Math.min(100, Math.round((sub.ai_credits_used / Math.max(1, sub.ai_credits_limit)) * 100))}%`,
                }}
              />
            </div>
          </>
        ) : (
          <p className="text-muted">Chargement du quota…</p>
        )}
      </div>

      <button
        onClick={signOut}
        className="mt-2 text-xs text-muted hover:text-ink_text text-left px-3 py-2 transition-colors"
      >
        ⇥ Déconnexion
      </button>
    </aside>
  );
}
