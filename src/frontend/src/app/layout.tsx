import type { Metadata } from "next";
import { Geist_Mono } from "next/font/google";
import "./globals.css";

const fontMono = Geist_Mono({
  variable: "--font-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "GarminLens",
  description: "Local-first Garmin swim analytics",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className={`${fontMono.variable} antialiased min-h-screen`}>
        {children}
      </body>
    </html>
  );
}
