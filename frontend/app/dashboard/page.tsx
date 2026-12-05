// Dashboard — vue d'ensemble. Données de démonstration en attendant le branchement API.
// L'élément signature est la jauge "Score Gagnant" au dégradé chaud.

const STATS = [
  { label: "Pubs suivies (Afrique)", value: "12 480", delta: "+8,2%" },
  { label: "Produits gagnants détectés", value: "327", delta: "+14" },
  { label: "Boutiques analysées", value: "1 905", delta: "+62" },
  { label: "Packs IA générés", value: "8 / 50", delta: "ce mois" },
];

const TOP_ADS = [
  { name: "Gaine ventre plat", country: "🇸🇳 SN", days: 41, score: 92, cat: "Beauté" },
  { name: "Anti-ronflement nasal", country: "🇨🇮 CI", days: 33, score: 87, cat: "Santé" },
  { name: "Lunettes conduite nocturne", country: "🇨🇲 CM", days: 28, score: 81, cat: "Auto" },
  { name: "Masseur cervical", country: "🇲🇦 MA", days: 22, score: 74, cat: "Fitness" },
];

function ScoreGauge({ value }: { value: number }) {
  const r = 52;
  const c = 2 * Math.PI * r;
  const offset = c * (1 - value / 100);
  return (
    <svg viewBox="0 0 140 140" className="w-36 h-36">
      <defs>
        <linearGradient id="heat" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#FFB020" />
          <stop offset="100%" stopColor="#FF5C7A" />
        </linearGradient>
      </defs>
      <circle cx="70" cy="70" r={r} fill="none" stroke="#252C40" strokeWidth="12" />
      <circle
        cx="70" cy="70" r={r} fill="none" stroke="url(#heat)" strokeWidth="12"
        strokeLinecap="round" strokeDasharray={c} strokeDashoffset={offset}
        transform="rotate(-90 70 70)"
      />
      <text x="70" y="66" textAnchor="middle" className="fill-ink_text font-display" fontSize="30">
        {value}
      </text>
      <text x="70" y="86" textAnchor="middle" className="fill-muted" fontSize="11">
        / 100
      </text>
    </svg>
  );
}

export default function DashboardPage() {
  return (
    <div className="max-w-6xl">
      <header className="mb-7">
        <h1 className="font-display text-2xl md:text-3xl">Bonjour 👋</h1>
        <p className="text-muted mt-1">Voici l'activité du marché africain aujourd'hui.</p>
      </header>

      {/* Cartes statistiques */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        {STATS.map((s) => (
          <div key={s.label} className="card p-4">
            <p className="text-muted text-xs">{s.label}</p>
            <p className="font-display text-2xl mt-2">{s.value}</p>
            <p className="text-good text-xs mt-1">{s.delta}</p>
          </div>
        ))}
      </div>

      <div className="grid lg:grid-cols-3 gap-4">
        {/* Produit gagnant du jour (signature) */}
        <div className="card p-5 flex flex-col items-center justify-center text-center">
          <p className="text-muted text-sm mb-3">Produit gagnant du jour</p>
          <ScoreGauge value={92} />
          <p className="font-display text-lg mt-3">Gaine ventre plat</p>
          <p className="text-muted text-xs mt-1">
            Diffusée depuis 41 jours · fort potentiel Afrique
          </p>
        </div>

        {/* Top produits gagnants */}
        <div className="card p-5 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-display text-lg">Top produits gagnants</h2>
            <span className="text-xs text-muted">Filtre : Afrique francophone</span>
          </div>
          <div className="divide-y divide-line">
            {TOP_ADS.map((ad) => (
              <div key={ad.name} className="flex items-center gap-3 py-3">
                <span className="text-sm text-muted w-10">{ad.country}</span>
                <div className="flex-1 min-w-0">
                  <p className="truncate">{ad.name}</p>
                  <p className="text-xs text-muted">{ad.cat} · {ad.days} j actifs</p>
                </div>
                <span className="font-display heat-text text-xl">{ad.score}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
