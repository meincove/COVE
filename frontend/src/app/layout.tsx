import type { Metadata } from "next"
import "./globals.css"
import { ClerkProvider } from "@clerk/nextjs"
import { dark } from "@clerk/themes"

import ModalHost from "@/components/ModalHost"
import { ModalProvider } from "@/context/ModalContext"
import { AuthModalProvider } from "@/context/AuthModalContext"
import AuthModal from "@/components/auth/AuthModal"
import { ThemeProvider } from "@/components/ThemeProvider"
import FloatingChatbot from "@/components/cove-ai/FloatingChatbot"
import AnalyticsInit from "@/components/AnalyticsInit"
import ImageFallback from "@/components/ImageFallback"
import NavbarController from "@/components/Navbar/NavbarController"

export const metadata: Metadata = {
  title: "Cove | AI fashion stylist",
  description: "Describe what you need and Cove's AI stylist finds the outfit, checks sizes and prices, and takes you to checkout.",
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <ClerkProvider appearance={{ baseTheme: dark }}>
      <html lang="en" suppressHydrationWarning className="h-full">
        <body className="h-[100dvh] overflow-hidden antialiased" suppressHydrationWarning>
          <ThemeProvider>
            <AnalyticsInit />
            <ImageFallback />
            <AuthModalProvider>
              <ModalProvider>
                {/* ✅ Single scroll root for the whole app */}
                <div className="tester-frame relative h-[100dvh] w-full overflow-y-auto overflow-x-hidden">
                  <NavbarController>
                    <main className="overflow-visible">{children}</main>
                  </NavbarController>
                </div>

                <FloatingChatbot />
                <ModalHost />
                <AuthModal />
              </ModalProvider>
            </AuthModalProvider>
          </ThemeProvider>
        </body>
      </html>
    </ClerkProvider>
  )
}
