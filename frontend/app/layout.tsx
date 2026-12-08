import Tr from "./Translation";
import "./globals.css";
import type { Metadata } from "next";
import Link from "next/link";
import localFont from "next/font/local";
import { PortalProvider } from "./PortalContext";
import Brand from "./Brand";
import SiteHeader from "./SiteHeader";

const geist = localFont({
  src: "../node_modules/next/dist/next-devtools/server/font/geist-latin.woff2",
  variable: "--font-geist",
  display: "swap",
});

export const metadata: Metadata = {
  other: {
    "jansetu-release":
      process.env.VERCEL_GIT_COMMIT_SHA ||
      process.env.JANSETU_RELEASE_SHA ||
      "local",
  },
  title: "JanSetu | Citizen Services",
  description:
    "Report local issues, follow your requests and explore citizen services with JanSetu.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className={geist.variable}>
      <body>
        <PortalProvider>
          <a className="skip-link" href="#main-content">
            <Tr>Skip to content</Tr>
          </a>
          <SiteHeader />
          {children}
          <footer className="footer">
            <div className="shell">
              <div className="footer-row">
                <Link href="/" aria-label="JanSetu home">
                  <Brand />
                </Link>
                <nav aria-label="Footer navigation">
                  <Link href="/transparency">
                    <Tr>Transparency</Tr>
                  </Link>
                  <Link href="/about">
                    <Tr>About JanSetu</Tr>
                  </Link>
                  <Link href="/services">
                    <Tr>Services</Tr>
                  </Link>
                  <Link href="/register">
                    <Tr>Create an account</Tr>
                  </Link>
                </nav>
              </div>
              <p>
                <Tr>
                  JanSetu is an independent civic reporting service. Contact the
                  responsible authority for official guidance.
                </Tr>
              </p>
            </div>
          </footer>
        </PortalProvider>
      </body>
    </html>
  );
}
