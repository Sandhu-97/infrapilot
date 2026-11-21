import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import Dashboard from "./Dashboard";

const config = {
  region: "eu-central-1",
  allowed_instance_types: ["t3.micro", "t3.small"],
  instance_count: { min: 1, max: 5 },
  volume_gb: { min: 8, max: 16 },
};

const group = {
  id: "6f1c2d3e-0000-4000-8000-000000000000",
  name: "lab",
  status: "provisioning",
  instance_count: 2,
  created_at: "2026-11-17T10:00:00Z",
};

function stubApi(routes: Record<string, unknown>) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      const path = new URL(url, "http://api").pathname;
      if (path in routes) {
        return new Response(JSON.stringify(routes[path]), { status: 200 });
      }
      return new Response("not found", { status: 404 });
    }),
  );
}

function renderPage() {
  return render(
    <MemoryRouter>
      <Dashboard />
    </MemoryRouter>,
  );
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("lists groups with their status and links into the group view", async () => {
  stubApi({ "/api/config": config, "/api/groups": [group] });

  renderPage();

  const link = await screen.findByRole("link", { name: /lab/ });
  expect(link.getAttribute("href")).toBe(`/groups/${group.id}`);
  expect(screen.getByText(/provisioning/i)).toBeTruthy();
  expect(screen.getByText(/2 instances/i)).toBeTruthy();
  expect(screen.getByText(/eu-central-1/)).toBeTruthy();
});

it("shows an empty state with a call to action when there are no groups", async () => {
  stubApi({ "/api/config": config, "/api/groups": [] });

  renderPage();

  expect(await screen.findByText(/no groups yet/i)).toBeTruthy();
  expect(screen.getByRole("link", { name: /create group/i }).getAttribute("href")).toBe(
    "/groups/new",
  );
});

it("tells the user when the API cannot be reached", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("boom", { status: 500 })));

  renderPage();

  expect(await screen.findByText(/could not load/i)).toBeTruthy();
});
