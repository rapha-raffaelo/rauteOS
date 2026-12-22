import React from "react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, it } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { ThemeSwitch } from "./shell.jsx";

it("switches between Hell and Dunkel and remembers it", () => {
  document.documentElement.setAttribute("data-theme", "light");
  localStorage.removeItem("raute-glass-theme");
  render(<ThemeSwitch />);
  const button = screen.getByRole("button", { name: "Dunkler Modus" });
  expect(button.getAttribute("aria-pressed")).toBe("false");
  fireEvent.click(button);
  expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
  expect(localStorage.getItem("raute-glass-theme")).toBe("dark");
  expect(button.getAttribute("aria-pressed")).toBe("true");
  fireEvent.click(button);
  expect(document.documentElement.getAttribute("data-theme")).toBe("light");
  expect(localStorage.getItem("raute-glass-theme")).toBe("light");
});

const baseTemplate = readFileSync(resolve(process.cwd(), "../newspulse/src/newspulse/web/templates/base.html"), "utf8");
const themeBootstrap = baseTemplate.match(/<script>([\s\S]*?)<\/script>/)[1];

it.each([
  [null, "light"],
  ["dark", "dark"],
  ["light", "light"],
  ["invalid", "light"],
])("starts in Liquid Glass unless an explicit theme preference exists (%s)", (stored, expected) => {
  const element = document.createElement("html");
  new Function("document", "localStorage", themeBootstrap)(
    { documentElement: element },
    { getItem: () => stored },
  );
  expect(element.getAttribute("data-theme")).toBe(expected);
});

it("keeps the light default when browser storage is unavailable", () => {
  const element = document.createElement("html");
  new Function("document", "localStorage", themeBootstrap)(
    { documentElement: element },
    { getItem: () => { throw new Error("Storage blocked"); } },
  );
  expect(element.getAttribute("data-theme")).toBe("light");
  expect(baseTemplate).toContain('data-theme="light"');
});

it('does not import the old prototype theme into the approved light design', () => {
  const element = document.createElement('html');
  new Function('document', 'localStorage', themeBootstrap)(
    {documentElement: element},
    {getItem: key => key === 'raute-theme' ? 'dark' : null},
  );
  expect(element.getAttribute('data-theme')).toBe('light');
});
