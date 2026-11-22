import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import ProfileForm, { type Profile } from "./ProfileForm";

const profiles: Profile[] = [
  {
    name: "nginx",
    schema: {
      type: "object",
      properties: {},
    },
  },
  {
    name: "python",
    schema: {
      type: "object",
      properties: {
        version: { type: "string", default: "3.12" },
        pip_packages: { type: "array", default: [] },
      },
    },
  },
  {
    name: "java",
    schema: {
      type: "object",
      properties: {
        version: { type: "string", default: "21" },
      },
    },
  },
  {
    name: "docker",
    schema: {
      type: "object",
      properties: {},
    },
  },
];

afterEach(cleanup);

it("offers every profile as a toggle", () => {
  render(<ProfileForm profiles={profiles} onChange={() => {}} />);

  expect(screen.getByLabelText("nginx")).toBeTruthy();
  expect(screen.getByLabelText("python")).toBeTruthy();
  expect(screen.getByLabelText("java")).toBeTruthy();
  expect(screen.getByLabelText("docker")).toBeTruthy();
});

it("keeps each checkbox inside its profile box", () => {
  render(<ProfileForm profiles={profiles} onChange={() => {}} />);

  expect(screen.getByLabelText("nginx").closest("legend")).toBeNull();
});

it("shows no settings for nginx or docker when selected", () => {
  render(<ProfileForm profiles={profiles} onChange={() => {}} />);

  fireEvent.click(screen.getByLabelText("nginx"));
  fireEvent.click(screen.getByLabelText("docker"));

  expect(screen.queryByLabelText("Listen port")).toBeNull();
  expect(screen.queryByLabelText("Server name")).toBeNull();
  expect(screen.queryByLabelText("Channel")).toBeNull();
  expect(screen.queryByLabelText("Default user")).toBeNull();
});

it("expands Python and Java settings only when selected", () => {
  render(<ProfileForm profiles={profiles} onChange={() => {}} />);

  expect(screen.queryByLabelText("Version")).toBeNull();
  fireEvent.click(screen.getByLabelText("python"));
  expect(screen.getAllByLabelText("Version")).toHaveLength(1);
  fireEvent.click(screen.getByLabelText("java"));
  expect(screen.getAllByLabelText("Version")).toHaveLength(2);
});

it("keeps commas while typing a list field", () => {
  const onChange = vi.fn();
  render(<ProfileForm profiles={profiles} onChange={onChange} />);

  fireEvent.click(screen.getByLabelText("python"));
  const input = screen.getByLabelText("Pip packages") as HTMLInputElement;

  fireEvent.change(input, { target: { value: "requests," } });
  expect(input.value).toBe("requests,");

  fireEvent.change(input, { target: { value: "requests, flask" } });
  expect(input.value).toBe("requests, flask");
  expect(onChange).toHaveBeenLastCalledWith({
    python: { version: "3.12", pip_packages: ["requests", "flask"] },
  });
});

it("reports the selected profile without parameters", () => {
  const onChange = vi.fn();
  render(<ProfileForm profiles={profiles} onChange={onChange} />);

  fireEvent.click(screen.getByLabelText("nginx"));

  expect(onChange).toHaveBeenLastCalledWith({ nginx: {} });
});

it("reports Docker without configurable parameters", () => {
  const onChange = vi.fn();
  render(<ProfileForm profiles={profiles} onChange={onChange} />);

  fireEvent.click(screen.getByLabelText("docker"));

  expect(onChange).toHaveBeenLastCalledWith({ docker: {} });
});

it("drops a profile's parameters when it is deselected", () => {
  const onChange = vi.fn();
  render(
    <ProfileForm
      profiles={profiles}
      initialValue={{ nginx: {} }}
      onChange={onChange}
    />,
  );

  fireEvent.click(screen.getByLabelText("nginx"));

  expect(onChange).toHaveBeenLastCalledWith({});
});
