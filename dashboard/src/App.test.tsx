import { fireEvent, render, screen } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";

// The committed export (scr export), so the dashboard is tested against the real data shape.
const results = JSON.parse(readFileSync("public/data/results.json", "utf8"));

function serve(body: unknown, status = 200) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) =>
    url.endsWith("results.json") && body !== null ? new Response(JSON.stringify(body), { status }) : new Response("", { status: 404 })));
}

afterEach(() => vi.unstubAllGlobals());

describe("dashboard", () => {
  it("opens on a resolved listing with evidence marked", async () => {
    serve(results);
    const { container } = render(<App />);
    expect(await screen.findByText("One listing at a time")).toBeTruthy();
    expect(screen.getByRole("article", { name: "Resolved listing" })).toBeTruthy();
    expect(container.querySelectorAll("mark").length).toBeGreaterThan(0);
    fireEvent.click(screen.getAllByRole("button", { name: /wood screw|bolt|led bulb/i })[0]!);
    expect(screen.getByRole("article", { name: "Resolved listing" })).toBeTruthy();
  });

  it("compares designs, matching and weeks", async () => {
    serve(results);
    render(<App />);
    await screen.findByText("One listing at a time");
    fireEvent.click(screen.getByRole("button", { name: "Designs compared" }));
    expect(await screen.findByText("Every design, the same listings")).toBeTruthy();
    expect(screen.getByRole("table", { name: "Designs compared" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Duplicate offers" }));
    expect(await screen.findByText("Same product, one page")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Weeks and claims" }));
    expect(await screen.findByText("New sellers, learned in weeks")).toBeTruthy();
    expect(screen.getByRole("img", { name: /Category accuracy on the bulk importers/ })).toBeTruthy();
  });

  it("has empty and error states with retry", async () => {
    serve(null);
    const { unmount } = render(<App />);
    expect(await screen.findByText("No results yet")).toBeTruthy();
    unmount();
    serve(results, 500);
    render(<App />);
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
  });
});
