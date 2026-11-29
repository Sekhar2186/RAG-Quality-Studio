import type { Metadata } from "next";
import type { ReactNode } from "react";

import Sidebar from "@/components/Sidebar";
import StudioHeader from "@/components/layout/StudioHeader";

import {
  AssessmentProvider,
} from "@/context/AssessmentContext";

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
        <AssessmentProvider>
          <div className="min-h-screen lg:flex">
            <Sidebar />

            <div className="min-w-0 flex-1">
              <StudioHeader />

              <main className="mx-auto min-h-[calc(100vh-64px)] max-w-[1800px] p-4 md:p-6 xl:p-8">
                {children}
              </main>
            </div>
          </div>
        </AssessmentProvider>
      </body>
    </html>
  );
}