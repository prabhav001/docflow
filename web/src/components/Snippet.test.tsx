import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import { Snippet } from "./Snippet";

it("marks matches and escapes markup found in documents", () => {
  const html = renderToStaticMarkup(
    <Snippet
      parts={[
        { text: "<img src=x onerror=alert(1)> ", match: false },
        { text: "payroll", match: true },
      ]}
    />,
  );
  expect(html).toContain("<mark>payroll</mark>");
  expect(html).not.toContain("<img");
});
