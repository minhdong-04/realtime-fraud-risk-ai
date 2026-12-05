import "@/lib/suppress-hydration";
import "./globals.css";
import { Be_Vietnam_Pro, JetBrains_Mono } from "next/font/google";
import { Navbar } from "@/components/Navbar";
import { NotificationProvider } from "@/components/NotificationProvider";
import { AuthProvider } from "@/components/AuthProvider";
import { ClientOnly } from "@/components/ClientOnly";

const beVietnamPro = Be_Vietnam_Pro({
  subsets: ["vietnamese", "latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-sans",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["vietnamese", "latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-mono",
  display: "swap",
});

/**
 * {
 *   func   : RootLayout
 *   desc   : Khung giao dien goc bao boc toan bo he thong, tai font Be Vietnam Pro va JetBrains Mono qua next/font
 *   input  : children (React.ReactNode)
 *   output : JSX.Element
 *   loop   : 0 loops
 * }
 */
export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="vi"
      className={`dark ${beVietnamPro.variable} ${jetbrainsMono.variable}`}
      suppressHydrationWarning
    >
      <head>
        <title>SentinelRisk AI — Real-Time Fraud Detection Platform</title>
        <meta
          name="description"
          content="Nền tảng phát hiện gian lận và đánh giá rủi ro giao dịch thời gian thực với AI giải thích được (SHAP)"
        />
      </head>
      <body
        className="min-h-screen bg-[#0B111B] text-[#F1F5F9] antialiased selection:bg-[#0E7490] selection:text-[#F1F5F9] relative overflow-x-hidden font-sans"
        suppressHydrationWarning
      >
        <ClientOnly>
          <AuthProvider>
            <NotificationProvider>
              <div className="relative z-10" suppressHydrationWarning>
                <a
                  href="#main-content"
                  className="sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-50 focus:px-4 focus:py-2 focus:rounded-lg focus:bg-[#0E7490] focus:text-white focus:text-sm focus:font-semibold"
                >
                  Bỏ qua đến nội dung chính
                </a>
                <Navbar />
                <main
                  id="main-content"
                  className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8"
                  suppressHydrationWarning
                >
                  {children}
                </main>
              </div>
            </NotificationProvider>
          </AuthProvider>
        </ClientOnly>
      </body>
    </html>
  );
}
