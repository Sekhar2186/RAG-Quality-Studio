import type { Metadata } from "next";
import type { ReactNode } from "react";

import Navbar from "@/components/Navbar";

import {
  AssessmentProvider,
} from "@/context/AssessmentContext";
import { ToastProvider } from "@/context/ToastContext";

import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "RAG Quality Studio",
    template: "%s | RAG Quality Studio",
  },
  description:
    "Independent RAG evaluation, failure intelligence, optimization and deployment readiness assessment.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: ReactNode;
}>) {
  return (
    <html lang="en" data-scroll-behavior="smooth">
      <body>
        <ToastProvider>
          <AssessmentProvider>
            <div className="min-h-screen flex flex-col">
              <Navbar />

              <main className="mx-auto w-full min-h-[calc(100vh-64px)] max-w-[1800px] flex-1 p-4 md:p-6 xl:p-8">
                {children}
              </main>
            </div>
          </AssessmentProvider>
        </ToastProvider>
      </body>
    </html>
  );
}