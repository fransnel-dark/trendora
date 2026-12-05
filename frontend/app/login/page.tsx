"use client";

// Connexion / Inscription via Supabase Auth (email + mot de passe).
// Après connexion réussie, redirection vers le dashboard.

import { useState } from "react";
import { useRouter } from "next/navigation";
import { supabase } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  async function submit() {
    if (!email.trim() || !password) return;
    setLoading(true);
    setError(null);
    setInfo(null);
    try {
      if (mode === "signin") {
        const { error } = await supabase.auth.signInWithPassword({ email, password });
        if (error) throw error;
        router.replace("/dashboard");
      } else {
        const { data, error } = await supabase.auth.signUp({
          email,
          password,
          options: { data: { full_name: fullName } },
        });
        if (error) throw error;
        if (data.session) {
          router.replace("/dashboard");
        } else {
          // Confirmation d'email activée côté Supabase
          setInfo("Compte créé. Vérifiez votre boîte mail pour confirmer, puis connectez-vous.");
          setMode("signin");
        }
      }
    } catch (e: any) {
      setError(e.message || "Échec de l'authentification.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center px-4">
      <div className="w-full max-w-sm">
        {/* Logo */}
        <div className="flex items-center justify-center gap-2 mb-7">
          <span className="w-8 h-8 rounded-lg heat-gradient flex items-center justify-center text-ink font-display">T</span>
          <span className="font-display text-2xl">Trendora</span>
        </div>

        <div className="card p-6">
          <h1 className="font-display text-xl mb-1">
            {mode === "signin" ? "Connexion" : "Créer un compte"}
          </h1>
          <p className="text-muted text-sm mb-5">
            {mode === "signin"
              ? "Accédez à votre tableau de bord."
              : "Quelques secondes pour démarrer."}
          </p>

          <div className="space-y-3">
            {mode === "signup" && (
              <input
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Nom complet"
                className="w-full bg-ink border border-line rounded-xl px-3 py-2.5 outline-none focus:border-brand"
              />
            )}
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && submit()}
              placeholder="Email"
              className="w-full bg-ink border border-line rounded-xl px-3 py-2.5 outline-none focus:border-brand"
            />
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && submit()}
              placeholder="Mot de passe"
              className="w-full bg-ink border border-line rounded-xl px-3 py-2.5 outline-none focus:border-brand"
            />

            <button
              onClick={submit}
              disabled={loading || !email.trim() || !password}
              className="w-full heat-gradient text-ink font-medium rounded-xl px-4 py-2.5 disabled:opacity-50 transition-opacity"
            >
              {loading ? "Patientez…" : mode === "signin" ? "Se connecter" : "S'inscrire"}
            </button>
          </div>

          {error && <p className="text-heat2 text-sm mt-3">{error}</p>}
          {info && <p className="text-good text-sm mt-3">{info}</p>}

          <p className="text-sm text-muted mt-5 text-center">
            {mode === "signin" ? "Pas encore de compte ?" : "Déjà inscrit ?"}{" "}
            <button
              onClick={() => { setMode(mode === "signin" ? "signup" : "signin"); setError(null); setInfo(null); }}
              className="text-brand hover:underline"
            >
              {mode === "signin" ? "Créer un compte" : "Se connecter"}
            </button>
          </p>
        </div>
      </div>
    </div>
  );
}
