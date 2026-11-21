import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

const push = vi.hoisted(() => vi.fn());

vi.mock("react-router-dom", async (importOriginal) => {
  const actual = await importOriginal<typeof import("react-router-dom")>();
  return { ...actual, useNavigate: () => push };
});

import NewGroup from "./NewGroup";

const config = {
  region: "eu-central-1",
  allowed_instance_types: ["t3.micro", "t3.small"],
  instance_count: { min: 1, max: 5 },
  volume_gb: { min: 8, max: 16 },
};

const profiles = [
  {
    name: "nginx",
    default_port: 80,
    schema: {
      type: "object",
      properties: {
        listen_port: { type: "integer", minimum: 1, maximum: 65535, default: 80 },
        server_name: { type: "string", default: "infrapilot.local" },
      },
    },
  },
];

function stubApi(onPost?: (body: unknown) => Response) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      if (init?.method === "POST" && onPost) {
        return onPost(JSON.parse(String(init.body)));
      }
      const path = new URL(url, "http://api").pathname;
      const routes: Record<string, unknown> = {
        "/api/config": config,
        "/api/profiles": profiles,
      };
      return new Response(JSON.stringify(routes[path]), { status: 200 });
    }),
  );
}

function renderPage() {
  return render(
    <MemoryRouter>
      <NewGroup />
    </MemoryRouter>,
  );
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  push.mockReset();
});

it("posts the whole form, including the profile parameters", async () => {
  let posted: unknown = null;
  stubApi((body) => {
    posted = body;
    return new Response(JSON.stringify({ id: "group-1", job_id: "job-1" }), { status: 201 });
  });

  renderPage();

  fireEvent.change(await screen.findByLabelText("Group name"), { target: { value: "lab" } });
  fireEvent.change(screen.getByLabelText("Instance count"), { target: { value: "2" } });
  fireEvent.click(screen.getByLabelText("nginx"));

  fireEvent.click(screen.getByRole("button", { name: /create group/i }));

  await waitFor(() => expect(push).toHaveBeenCalledWith("/groups/group-1"));
  expect(posted).toEqual({
    name: "lab",
    instance_type: "t3.micro",
    instance_count: 2,
    volume_gb: 8,
    inbound_rules: [
      { port: 22, cidr: "0.0.0.0/0" },
      { port: 80, cidr: "0.0.0.0/0" },
    ],
    profiles: { nginx: { listen_port: 80, server_name: "infrapilot.local" } },
  });
});

it("shows the API's field error next to the field", async () => {
  stubApi(
    () =>
      new Response(
        JSON.stringify({
          detail: { field: "name", message: "a group with this name already exists" },
        }),
        { status: 422 },
      ),
  );

  renderPage();

  fireEvent.change(await screen.findByLabelText("Group name"), { target: { value: "lab" } });
  fireEvent.click(screen.getByRole("button", { name: /create group/i }));

  expect(await screen.findByText(/already exists/i)).toBeTruthy();
});

it("offers the instance types and volume range the API allows", async () => {
  stubApi();

  renderPage();

  const type = (await screen.findByLabelText("Instance type")) as HTMLSelectElement;
  expect(Array.from(type.options).map((option) => option.value)).toEqual(["t3.micro", "t3.small"]);
  const volume = screen.getByLabelText("Volume (GB)") as HTMLInputElement;
  expect(volume.min).toBe("8");
  expect(volume.max).toBe("16");
});
