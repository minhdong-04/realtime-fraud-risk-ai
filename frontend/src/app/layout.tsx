import "@/lib/suppress-hydration";
import "./globals.css";
import { Source_Sans_3, Source_Code_Pro } from "next/font/google";
import { Navbar } from "@/components/Navbar";
import { NotificationProvider } from "@/components/NotificationProvider";
import { AuthProvider } from "@/components/AuthProvider";
import { ThemeProvider } from "@/components/ThemeProvider";
import { ClientOnly } from "@/components/ClientOnly";

const sourceSans = Source_Sans_3({
  subsets: ["vietnamese", "latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-sans",
  display: "swap",
});

const sourceCodePro = Source_Code_Pro({
  subsets: ["vietnamese", "latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-mono",
  display: "swap",
});

const THEME_INIT_SCRIPT = `(function(){try{if(localStorage.getItem("sentinel_theme")==="dark"){document.documentElement.classList.add("dark");}}catch(e){}})();`;

/**
 * Khung giao diện gốc tải Source Sans 3 + Source Code Pro và khởi tạo chế độ Sáng mặc định (kèm chuyển đổi Tối trung tính).
 */
export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="vi"
      className={`${sourceSans.variable} ${sourceCodePro.variable}`}
      suppressHydrationWarning
    >
      <head>
        <title>SentinelRisk AI — Real-Time Fraud Detection Platform</title>
        <meta
          name="description"
          content="Nền tảng phát hiện gian lận và đánh giá rủi ro giao dịch thời gian thực với AI giải thích được (SHAP)"
        />
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body
        className="min-h-screen bg-bg text-text-primary antialiased relative overflow-x-hidden font-sans"
        suppressHydrationWarning
      >
        <ClientOnly>
          <ThemeProvider>
            <AuthProvider>
              <NotificationProvider>
                <div className="relative z-10" suppressHydrationWarning>
                  <a
                    href="#main-content"
                    className="sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-50 focus:px-4 focus:py-2 focus:rounded-md focus:bg-accent focus:text-white focus:text-sm focus:font-semibold"
                  >
                    Bỏ qua đến nội dung chính
                  </a>
                  <Navbar />
                  <main
                    id="main-content"
                    className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-7"
                    suppressHydrationWarning
                  >
                    {children}
                  </main>
                </div>
              </NotificationProvider>
            </AuthProvider>
          </ThemeProvider>
        </ClientOnly>
      </body>
    </html>
  );
}
