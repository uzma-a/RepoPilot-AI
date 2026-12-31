export async function api<T>(path: string, body?: object): Promise<T> {
  const response = await fetch(`/api/v1${path}`, body && {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(typeof data?.detail === "string" ? data.detail : `Request failed (${response.status})`);
  }
  return data as T;
}

export type Repo = { id: number; name: string; files?: number; symbols?: number; languages?: Record<string, number> };
export const card = "rounded-lg border border-zinc-300 dark:border-zinc-700 p-4";
export const input = "w-full rounded-md border border-zinc-400 dark:border-zinc-600 bg-transparent px-3 py-2";
export const button = "rounded-md bg-indigo-600 px-4 py-2 text-white disabled:opacity-50";
