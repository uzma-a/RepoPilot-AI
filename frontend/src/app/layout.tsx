import Link from "next/link";
import "./globals.css";

export const metadata = { title: "RepoPilot AI" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="mx-auto max-w-4xl px-4 py-6 font-sans">
        <header className="mb-6 border-b border-zinc-300 pb-3 dark:border-zinc-700">
          <Link href="/" className="font-mono text-lg font-bold">RepoPilot AI</Link>
          <Link href="/evaluation" className="float-right text-sm underline">Evaluation</Link>
          <p className="text-sm text-zinc-500">Code answers with file and line evidence</p>
        </header>
        {children}
      </body>
    </html>
  );
}
