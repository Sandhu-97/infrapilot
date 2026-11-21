import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";

import JobDetail from "./JobDetail";

const running = {
  id: "job-1",
  group_id: "group-1",
  type: "provision",
  status: "running",
  created_at: "2026-11-17T10:00:00Z",
  finished_at: null,
  log: "provisioning group lab\nterraform init: succeeded\n",
};

const finished = {
  ...running,
  status: "succeeded",
  log: "provisioning group lab\nterraform init: succeeded\nansible: succeeded\n",
};

function stubSequence(responses: unknown[]) {
  let index = 0;
  const fetchMock = vi.fn(async () => {
    const body = responses[Math.min(index, responses.length - 1)];
    index += 1;
    return new Response(JSON.stringify(body), { status: 200 });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function renderPage(pollMs: number) {
  return render(
    <MemoryRouter initialEntries={["/jobs/job-1"]}>
      <Routes>
        <Route path="/jobs/:id" element={<JobDetail pollMs={pollMs} />} />
      </Routes>
    </MemoryRouter>,
  );
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows the job's log and status", async () => {
  stubSequence([running]);

  renderPage(50);

  expect(await screen.findByText(/terraform init: succeeded/)).toBeTruthy();
  expect(screen.getByText(/running/)).toBeTruthy();
});

it("polls until the job finishes, then stops", async () => {
  const fetchMock = stubSequence([running, finished]);

  renderPage(5);

  expect(await screen.findByText(/ansible: succeeded/)).toBeTruthy();

  const callsAtFinish = fetchMock.mock.calls.length;
  await waitFor(() => expect(fetchMock.mock.calls.length).toBe(callsAtFinish), { timeout: 100 });
  await new Promise((resolve) => setTimeout(resolve, 40));
  expect(fetchMock.mock.calls.length).toBe(callsAtFinish);
});

it("tells the user when the job cannot be loaded", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("nope", { status: 404 })));

  renderPage(50);

  expect(await screen.findByText(/could not load/i)).toBeTruthy();
});
