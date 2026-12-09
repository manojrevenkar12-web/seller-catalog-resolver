import { useCallback, useEffect, useState } from "react";

/* Shapes of dashboard/public/data/results.json as `scr export` writes it. Only the fields the dashboard shows. */
export interface DesignRow {
  listings: number; category_accuracy: number; facet_coverage: number; facet_precision: number; wrong_values_per_1k: number;
  findable_share: number; cost_per_1k_eur: number; review_hours_per_1k: number; reader_share: number; vision_share: number;
  reviewed_share: number; missing_per_1k?: number; facets_filled?: number; facets_corrected?: number;
}
export interface MatchRow {
  precision: number; recall: number; attached_to_existing_page: number; attached_when_identifiable: number;
  new_listings_in_mixed_clusters_per_1k: number; review_hours: number; blocked_by_guard: number; held_as_variant: number;
  pairs_reviewed: number; listings_corrected: number;
}
export interface WeekRow { week: number; cohort: string; listings: number; auto_share: number; category_accuracy: number; cost_per_1k_eur: number }
export interface Facet { value: string | number; confidence: number; source: string; evidence: string[]; note: string | null }
export interface Example {
  title: string; description: string; seller_category: string; language: string;
  truth: { category: string; facets: Record<string, string | number> };
  resolved: {
    category: { code: string; confidence: number; runner_up: string; seller_category_agrees: boolean | null };
    facets: Record<string, Facet>; open: { facet: string; best_guess: string | number | null; confidence: number; evidence: string[] }[];
    missing: string[]; route: string;
  };
}
export interface Claim { id: string; text: string; holds: boolean }
export interface Results {
  split: string; names: Record<string, string>; match_names: Record<string, string>;
  results: {
    seed: number; listings: number; stream_listings: number; products: number; sellers: number; weeks: number; wave_week: number;
    readable_share: number; designs: Record<string, DesignRow>; matching: Record<string, MatchRow>;
    weekly: Record<string, WeekRow[]>; sweep: Record<string, DesignRow>;
    compare: Record<string, { findable_diff: number; findable_ci: number[] }>;
    flywheel: { importer_last_week_accuracy: Record<string, number>; importer_auto_share_last_two_weeks: Record<string, number> };
  };
  claims: { held: number; total: number; claims: Claim[] } | null;
  examples: Example[];
}

export type Load<T> = { state: "loading" } | { state: "error"; message: string } | { state: "empty" } | { state: "ready"; data: T };

export function useJson<T>(path: string, isEmpty: (d: T) => boolean = () => false): Load<T> & { retry: () => void } {
  const [load, setLoad] = useState<Load<T>>({ state: "loading" });
  const [attempt, setAttempt] = useState(0);
  const retry = useCallback(() => setAttempt((a) => a + 1), []);
  useEffect(() => {
    let live = true;
    setLoad({ state: "loading" });
    fetch(path)
      .then(async (r) => {
        if (r.status === 404) { if (live) setLoad({ state: "empty" }); return; }
        if (!r.ok) throw new Error(`${path} answered HTTP ${r.status}`);
        const data = (await r.json()) as T;
        if (live) setLoad(isEmpty(data) ? { state: "empty" } : { state: "ready", data });
      })
      .catch((e: Error) => { if (live) setLoad({ state: "error", message: e.message }); });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, attempt]);
  return { ...load, retry } as Load<T> & { retry: () => void };
}

export const pct = (x: number, d = 0) => `${(100 * x).toFixed(d)}%`;
export const eur = (x: number) => `€${x.toFixed(2)}`;

export const FACET_LABEL: Record<string, string> = {
  voltage_v: "Voltage", battery_ah: "Battery", chuck_mm: "Chuck", torque_nm: "Torque", power_w: "Power", disc_mm: "Disc",
  blade_mm: "Blade", weight_g: "Weight", length_mm: "Length", diameter_mm: "Diameter", thread_m: "Thread", pieces: "Pack size",
  section_mm2: "Cross-section", cut_width_mm: "Cutting width", pressure_bar: "Pressure", volume_ml: "Volume", lumen: "Luminous flux",
  colour_temp_k: "Colour temperature", socket: "Cap", sockets: "Sockets", width_mm: "Width", height_mm: "Height",
  colour: "Colour", material: "Material", finish: "Finish",
};
const UNIT: Record<string, string> = {
  voltage_v: " V", battery_ah: " Ah", chuck_mm: " mm", torque_nm: " Nm", power_w: " W", disc_mm: " mm", blade_mm: " mm",
  weight_g: " g", length_mm: " mm", diameter_mm: " mm", section_mm2: " mm²", cut_width_mm: " mm", pressure_bar: " bar",
  volume_ml: " ml", lumen: " lm", colour_temp_k: " K", width_mm: " mm", height_mm: " mm", pieces: " pcs",
};
export function fmtFacet(name: string, v: string | number | null | undefined): string {
  if (v == null) return "—";
  if (name === "thread_m") return `M${v}`;
  if (typeof v === "string") return v.replace("_", " ");
  return `${Number.isInteger(v) ? v : v.toFixed(1)}${UNIT[name] ?? ""}`;
}
export const catLabel = (c: string) => c.replace(/_/g, " ");
export const SOURCE_LABEL: Record<string, string> = { small_model: "small model", reader: "LLM, grounded", photo: "VLM, photo", reviewer: "reviewer" };
