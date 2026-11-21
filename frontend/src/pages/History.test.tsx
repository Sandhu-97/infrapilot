import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import History from "./History";

const jobs = [
  {
    id: "job-1",
    group_id: "group-1",
    type: "provision",
    status: "succeeded",
    created_at: "2026-11-17T10:00:00Z",
    finished_at: "2026-11-17T10:04:00Z",
  },
];

function renderPage() {
  return render(
    <MemoryRouter>
      <History />
    </MemoryRouter>,
  );
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("lists jobs linking into their detail pages", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify(jobs), { status: 200 })),
  );

  renderPage();

  const link = await screen.findByRole("link", { name: /provision/ });
  expect(link.getAttribute("href")).toBe("/jobs/job-1");
  expect(screen.getByText(/succeeded/)).toBeTruthy();
});

it("offers a way back to the dashboard", () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify([]), { status: 200 })),
  );

  renderPage();

  expect(screen.getByRole("link", { name: /dashboard/i }).getAttribute("href")).toBe("/");
});
