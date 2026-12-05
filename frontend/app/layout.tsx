import type { Metadata } from "next";
import { Inter, Space_Grotesk } from "next/font/google";
import AuthGate from "@/components/AuthGate";
import type { ReactNode } from "react";
import "./globals.css";

const sans = Inter({ subsets: ["latin"], variable: "--font-sans" });
const display = Space_Grotesk({ subsets: ["latin"], variable: "--font-display" });

export const metadata: Metadata = {
  title: "Trendora — Intelligence e-commerce africaine",
  description: "Trouvez des produits gagnants et espionnez les pubs en Afrique francophone.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="fr" className={`${sans.variable} ${display.variable}`}>
      <body>
        <AuthGate>{children}</AuthGate>
      </body>
    </html>
  );
}
