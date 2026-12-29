import assert from "node:assert/strict";
import { test } from "node:test";
// @ts-expect-error Node needs the file extension; the app's TypeScript settings do not allow it
import { resolveImgPath } from "./shared.ts";

test("asks Pexels for a smaller photo, once, and leaves other addresses alone", () => {
  const photo = "https://images.pexels.com/photos/1/a.jpeg";
  const small = resolveImgPath(photo);
  assert.equal(small, `${photo}?auto=compress&cs=tinysrgb&w=800`);
  assert.equal(resolveImgPath(small, 1200), small);
  assert.equal(resolveImgPath("https://example.com/a.jpg"), "https://example.com/a.jpg");
  assert.equal(resolveImgPath("a.png"), "/clothing-images/a.png");
});
