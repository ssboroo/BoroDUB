import { expect, it } from "vitest";
import en from "../src/locales/en.json";
import mn from "../src/locales/mn.json";

it("RainyDUB contains every Mongolian UI entry and preserves interpolation and tags", () => {
  let total = 0;
  function check(a: unknown, b: unknown, name: string) {
    if (typeof a === "string") {
      const tokens = (s: string) => (s.match(/{{[^{}]+}}|<\/?b>/g) || []).sort();
      expect(typeof b, name).toBe("string");
      expect((b as string).trim().length, name).toBeGreaterThan(0);
      expect(tokens(b as string), name).toEqual(tokens(a));
      total++;
      return;
    }
    expect(Array.isArray(a), name).toBe(Array.isArray(b));
    for (const [k,v] of Object.entries(a as object)) check(v,(b as Record<string,unknown>)[k],name+"."+k);
  }
  check(en,mn,"mn");
  expect(total).toBeGreaterThan(1300);
  expect(mn.app.name).toBe("RainyDUB");
  expect(mn.mode).toBeDefined();
});
