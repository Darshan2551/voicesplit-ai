export const api = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export type Action = "keep" | "remove" | "mute" | "tone";
export type Audience = {
  name: string;
  rules: Record<string, "keep" | "remove">;
  enabled: boolean;
};
export type Row = {
  id: number;
  start: number;
  end: number;
  text: string;
  gap: boolean;
  review_required?: boolean;
  category?: string;
  sensitivity?: string;
  reason?: string;
  actions?: Action[];
};
export type Output = { name: string; index: number; warnings: string[] };
export type Result = {
  rows: Row[];
  outputs: Output[];
  error: string;
  stage: string;
  message: string;
};
export const clock = (s: number) =>
  Math.floor(s / 60) + ":" + String(Math.floor(s) % 60).padStart(2, "0");
export const label = {
  keep: "Keep",
  remove: "Cut",
  mute: "Mute",
  tone: "Tone",
};
export async function request(
  path: string,
  token = "",
  opts: RequestInit = {},
) {
  const response = await fetch(api + path, {
    ...opts,
    cache: "no-store",
    headers: {
      ...opts.headers,
      ...(token ? { Authorization: "Bearer " + token } : {}),
    },
  });
  if (!response.ok)
    throw new Error(
      (await response.json().catch(() => null))?.detail ||
        "The server could not process this request.",
    );
  return response;
}
