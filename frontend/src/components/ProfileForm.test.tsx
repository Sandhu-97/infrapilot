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
  expect(screen.getByLabelText("docker")).toBeTruthy();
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
