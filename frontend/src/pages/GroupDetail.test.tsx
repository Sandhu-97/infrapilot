import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";

const push = vi.hoisted(() => vi.fn());

vi.mock("react-router-dom", async (importOriginal) => {
  const actual = await importOriginal<typeof import("react-router-dom")>();
  return { ...actual, useNavigate: () => push };
});

import GroupDetail from "./GroupDetail";

function group(overrides: Record<string, unknown> = {}) {
  return {
    id: "group-1",
    name: "lab",
    status: "active",
    instance_count: 2,
    created_at: "2026-11-17T10:00:00Z",
    latest_job_id: "job-1",
    instance_type: "t3.micro",
    volume_gb: 8,
    inbound_rules: [{ port: 80, cidr: "0.0.0.0/0" }],
    profiles: { nginx: { listen_port: 80, server_name: "lab.local" } },
    instances: [
      {
        id: "i1",
        ordinal: 1,
        state: "running",
        instance_id: "i-0001",
        private_ip: "10.0.1.11",
        public_ip: "203.0.113.11",
        last_result: {
          status: "succeeded",
          exit_code: 0,
          output: "ok: [203.0.113.11] task nginx : install nginx",
          reason: null,
        },
      },
      {
        id: "i2",
        ordinal: 2,
        state: "stopped",
        instance_id: "i-0002",
        private_ip: "10.0.1.12",
        public_ip: null,
        last_result: {
          status: "failed",
          exit_code: 1,
          output: "fatal: [203.0.113.12]: FAILED! => apt could not find nginx",
          reason: null,
        },
      },
    ],
    ...overrides,
  };
}

type Call = { url: string; method: string; body: unknown };
let calls: Call[] = [];

function stubApi(handler: (call: Call) => Response) {
  calls = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      const call = {
        url: new URL(url, "http://api").pathname,
        method: init?.method ?? "GET",
        body: init?.body ? JSON.parse(String(init.body)) : null,
      };
      calls.push(call);
      return handler(call);
    }),
  );
}

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status });
}

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/groups/group-1"]}>
      <Routes>
        <Route path="/groups/:id" element={<GroupDetail />} />
      </Routes>
    </MemoryRouter>,
  );
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  push.mockReset();
});

it("shows every instance with its state and address", async () => {
  stubApi(() => json(group()));

  renderPage();

  expect(await screen.findByText("203.0.113.11")).toBeTruthy();
  expect(screen.getByText("running")).toBeTruthy();
  expect(screen.getByText("stopped")).toBeTruthy();
});

it("shows the last ansible result and output for each instance", async () => {
  stubApi(() => json(group()));

  renderPage();

  expect(await screen.findByText(/task nginx : install nginx/)).toBeTruthy();
  expect(screen.getByText(/apt could not find nginx/)).toBeTruthy();
  expect(screen.getByText("exit 1")).toBeTruthy();
});

it("links back to the dashboard and to the job", async () => {
  stubApi(() => json(group()));

  renderPage();

  expect((await screen.findByRole("link", { name: /dashboard/i })).getAttribute("href")).toBe("/");
  expect(screen.getByRole("link", { name: /job/i }).getAttribute("href")).toBe("/jobs/job-1");
});

it("re-runs ansible and goes to the new job", async () => {
  stubApi((call) =>
    call.method === "POST" && call.url.endsWith("/rerun")
      ? json({ job_id: "job-2" }, 202)
      : json(group()),
  );

  renderPage();
  fireEvent.click(await screen.findByRole("button", { name: /re-run ansible/i }));

  await waitFor(() => expect(push).toHaveBeenCalledWith("/jobs/job-2"));
});

it("shows a link to the active job when a re-run is refused", async () => {
  stubApi((call) =>
    call.method === "POST"
      ? json({ detail: { job_id: "job-busy", message: "the group already has an active job" } }, 409)
      : json(group()),
  );

  renderPage();
  fireEvent.click(await screen.findByRole("button", { name: /re-run ansible/i }));

  const link = await screen.findByRole("link", { name: /active job/i });
  expect(link.getAttribute("href")).toBe("/jobs/job-busy");
});

it("refreshes instance state from ec2", async () => {
  let current = group();
  stubApi((call) => {
    if (call.method === "POST" && call.url.endsWith("/refresh")) {
      current = group({
        instances: current.instances.map((instance) => ({ ...instance, state: "running" })),
      });
      return json(current);
    }
    return json(current);
  });

  renderPage();
  expect(await screen.findByText("stopped")).toBeTruthy();

  fireEvent.click(screen.getByRole("button", { name: /refresh/i }));

  await waitFor(() => expect(screen.queryByText("stopped")).toBeNull());
  expect(screen.getAllByText("running").length).toBeGreaterThan(1);
});

it("destroys only after the name is typed and sends it to the API", async () => {
  stubApi((call) =>
    call.method === "POST" && call.url.endsWith("/destroy")
      ? json({ job_id: "job-9" }, 202)
      : json(group()),
  );

  renderPage();
  fireEvent.click(await screen.findByRole("button", { name: /^destroy/i }));

  fireEvent.change(screen.getByLabelText(/type the group name/i), { target: { value: "lab" } });
  fireEvent.click(screen.getByRole("button", { name: /^destroy group$/i }));

  await waitFor(() => expect(push).toHaveBeenCalledWith("/jobs/job-9"));
  const destroyCall = calls.find((call) => call.url.endsWith("/destroy"));
  expect(destroyCall?.body).toEqual({ name: "lab" });
});

it("shows the API's message when the typed name is wrong", async () => {
  stubApi((call) =>
    call.method === "POST" && call.url.endsWith("/destroy")
      ? json(
          { detail: { field: "name", message: "the typed name does not match the group name" } },
          422,
        )
      : json(group()),
  );

  renderPage();
  fireEvent.click(await screen.findByRole("button", { name: /^destroy/i }));
  fireEvent.change(screen.getByLabelText(/type the group name/i), { target: { value: "nope" } });
  fireEvent.click(screen.getByRole("button", { name: /^destroy group$/i }));

  expect(await screen.findByText(/does not match the group name/i)).toBeTruthy();
  expect(push).not.toHaveBeenCalled();
});
