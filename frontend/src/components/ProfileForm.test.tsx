import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import ProfileForm, { type Profile } from "./ProfileForm";

const profiles: Profile[] = [
  {
    name: "nginx",
    schema: {
      type: "object",
      properties: {
        listen_port: { type: "integer", minimum: 1, maximum: 65535, default: 80 },
        server_name: { type: "string", default: "infrapilot.local" },
      },
    },
  },
  {
    name: "docker",
    schema: {
      type: "object",
      properties: {
        channel: { type: "string", enum: ["stable", "test"], default: "stable" },
        default_user: { type: "string", default: "ubuntu" },
      },
    },
  },
];

afterEach(cleanup);

it("offers every profile as a toggle", () => {
  render(<ProfileForm profiles={profiles} onChange={() => {}} />);

  expect(screen.getByLabelText("nginx")).toBeTruthy();
  expect(screen.getByLabelText("docker")).toBeTruthy();
});

it("shows the schema fields with their defaults when a profile is selected", () => {
  render(<ProfileForm profiles={profiles} onChange={() => {}} />);

  fireEvent.click(screen.getByLabelText("nginx"));

  const port = screen.getByLabelText("Listen port") as HTMLInputElement;
  expect(port.value).toBe("80");
  expect(screen.getByLabelText("Server name")).toBeTruthy();
  expect(screen.getByText(/default port 80/i)).toBeTruthy();
});

it("renders an enum as a select with the schema's options", () => {
  render(<ProfileForm profiles={profiles} onChange={() => {}} />);

  fireEvent.click(screen.getByLabelText("docker"));

  const channel = screen.getByLabelText("Channel") as HTMLSelectElement;
  expect(Array.from(channel.options).map((option) => option.value)).toEqual(["stable", "test"]);
  expect(screen.queryByText(/default port/i)).toBeNull();
});

it("reports the selected profiles and edited values", () => {
  const onChange = vi.fn();
  render(<ProfileForm profiles={profiles} onChange={onChange} />);

  fireEvent.click(screen.getByLabelText("nginx"));
  fireEvent.change(screen.getByLabelText("Listen port"), { target: { value: "8081" } });

  expect(onChange).toHaveBeenLastCalledWith({
    nginx: { listen_port: 8081, server_name: "infrapilot.local" },
  });
});

it("drops a profile's parameters when it is deselected", () => {
  const onChange = vi.fn();
  render(
    <ProfileForm
      profiles={profiles}
      initialValue={{ nginx: { listen_port: 8081, server_name: "infrapilot.local" } }}
      onChange={onChange}
    />,
  );

  fireEvent.click(screen.getByLabelText("nginx"));

  expect(onChange).toHaveBeenLastCalledWith({});
});
