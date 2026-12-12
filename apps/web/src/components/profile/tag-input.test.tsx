import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it } from "vitest";

import { addTag, TagInput } from "./tag-input";

function Harness({ initial = [] as string[] }) {
  const [tags, setTags] = useState(initial);
  return (
    <>
      <TagInput value={tags} onChange={setTags} />
      <output>{tags.join("|")}</output>
    </>
  );
}

describe("TagInput", () => {
  it("adds tags on Enter and comma, ignoring case duplicates", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    const input = screen.getByLabelText("Tags");

    await user.type(input, "backend{Enter}python,Backend{Enter}");

    expect(screen.getByRole("status")).toHaveTextContent("backend|python");
    expect(input).toHaveValue("");
  });

  it("removes the last tag with Backspace and any tag with its button", async () => {
    const user = userEvent.setup();
    render(<Harness initial={["a", "b", "c"]} />);

    await user.click(screen.getByLabelText("Tags"));
    await user.keyboard("{Backspace}");
    expect(screen.getByRole("status")).toHaveTextContent("a|b");

    await user.click(screen.getByRole("button", { name: "Remove tag a" }));
    expect(screen.getByRole("status")).toHaveTextContent(/^b$/);
  });

  it("addTag trims and skips blanks", () => {
    const tags = ["x"];
    expect(addTag(tags, "  ")).toBe(tags);
    expect(addTag(tags, " y ")).toEqual(["x", "y"]);
  });
});
