import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import ProfileForm from "./ProfileForm";

afterEach(cleanup);

it("offers every profile as a toggle", () => {
  render(<ProfileForm onChange={() => {}} />);

  for (const name of ["nginx", "java", "docker", "git", "node", "redis", "postgresql"]) {
    expect(screen.getByLabelText(name)).toBeTruthy();
  }
});

it("reports a selected profile with no settings", () => {
  const onChange = vi.fn();
  render(<ProfileForm onChange={onChange} />);

  fireEvent.click(screen.getByLabelText("nginx"));

  expect(onChange).toHaveBeenLastCalledWith({ nginx: {} });
});

it("shows the Java version only once Java is selected", () => {
  const onChange = vi.fn();
  render(<ProfileForm onChange={onChange} />);

  expect(screen.queryByLabelText("Version")).toBeNull();
  fireEvent.click(screen.getByLabelText("java"));

  expect(onChange).toHaveBeenLastCalledWith({ java: { version: "21" } });
  expect(screen.getByLabelText("Version")).toBeTruthy();
});

it("reports a changed Java version", () => {
  const onChange = vi.fn();
  render(<ProfileForm onChange={onChange} />);

  fireEvent.click(screen.getByLabelText("java"));
  fireEvent.change(screen.getByLabelText("Version"), { target: { value: "17" } });

  expect(onChange).toHaveBeenLastCalledWith({ java: { version: "17" } });
});

it("drops a profile's settings when it is deselected", () => {
  const onChange = vi.fn();
  render(<ProfileForm onChange={onChange} />);

  fireEvent.click(screen.getByLabelText("java"));
  fireEvent.click(screen.getByLabelText("java"));

  expect(onChange).toHaveBeenLastCalledWith({});
});
