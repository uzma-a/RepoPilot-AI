"use client";
import { useEffect, useState } from "react";

export default function Home() {
  const [status, setStatus] = useState("Checking services…");

  useEffect(() => {
    fetch("/api/v1/health")
      .then((r) => r.json())
      .then((h: { checks: Record<string, boolean> }) =>
        setStatus(Object.entries(h.checks).map(([k, v]) => `${k}: ${v ? "up" : "down"}`).join(", ")))
      .catch(() => setStatus("The API is unreachable. Check that the api service is running."));
  }, []);

  return (
    <main>
      <h1>RepoPilot AI</h1>
      <p role="status">{status}</p>
    </main>
  );
}
