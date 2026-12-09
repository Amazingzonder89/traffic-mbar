import type { Metadata, Viewport } from "next";
import { Footer, Header } from "@/components/ui/chrome";
import { getIndex } from "@/lib/data";
import { PrefsProvider, themeScript } from "@/lib/prefs";
import "@/styles/globals.css";

export const metadata: Metadata = {
  title: { default: "traffic.mbar.vn — поток туристов по Вьетнаму", template: "%s — traffic.mbar.vn" },
  description: "Прогноз туристического потока по городам Вьетнама на 7, 30 и 90 дней для кафе, ресторанов и отелей.",
};
export const viewport: Viewport = {
  themeColor: [{ media: "(prefers-color-scheme: light)", color: "#F3F6F7" }, { media: "(prefers-color-scheme: dark)", color: "#0C1A21" }],
};

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const idx = await getIndex();
  return (
    <html lang="ru" suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: themeScript }} /></head>
      <body className="min-h-screen">
        <PrefsProvider>
          <Header cities={idx?.cities ?? []} />
          <main id="main">{children}</main>
          <Footer />
        </PrefsProvider>
      </body>
    </html>
  );
}
