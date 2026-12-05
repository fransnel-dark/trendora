"use client";

// Garde d'authentification : vérifie la session Supabase et redirige.
// - routes protégées sans session → /login
// - /login avec session → /dashboard
// La barre latérale n'apparaît que sur les routes protégées (pas sur /login).

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { supabase } from "@/lib/api";
import Sidebar from "@/components/Sidebar";

const PUBLIC_ROUTES = ["/login"];

export default function AuthGate({ children }: { children: ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const [ready, setReady] = useState(false);
  const [authed, setAuthed] = useState(false);

  const isPublic = PUBLIC_ROUTES.includes(path);

  useEffect(() => {
    let mounted = true;
    supabase.auth.getSession().then(({ data }) => {
      if (!mounted) return;
      setAuthed(!!data.session);
      setReady(true);
    });
    const { data: sub } = supabase.auth.onAuthStateChange((_event, session) => {
      setAuthed(!!session);
    });
    return () => {
      mounted = false;
      sub.subscription.unsubscribe();
    };
  }, []);

  useEffect(() => {
    if (!ready) return;
    if (!authed && !isPublic) router.replace("/login");
    if (authed && isPublic) router.replace("/dashboard");
  }, [ready, authed, isPublic, router]);

  // Route publique (connexion) : plein écran, sans barre latérale.
  if (isPublic) return <>{children}</>;

  // Route protégée : on attend la vérification de session.
  if (!ready) {
    return <div className="min-h-screen flex items-center justify-center text-muted">Chargement…</div>;
  }
  if (!authed) return null; // redirection vers /login en cours

  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main className="flex-1 min-w-0 px-5 py-6 md:px-8 md:py-8">{children}</main>
    </div>
  );
}
