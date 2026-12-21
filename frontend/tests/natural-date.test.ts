import { describe, expect, it } from "vitest";
import { formatMinutesCompact, parseNaturalTaskInput } from "@/lib/natural-date";

describe("natural date task input parser", () => {
  const anchor = new Date(2026, 11, 19, 10, 0, 0); // Sat Dec 19, 2026

  it("parses tomorrow with explicit time and cleans title", () => {
    const res = parseNaturalTaskInput("Submit report tomorrow at 5 PM", anchor);
    expect(res.cleanTitle).toBe("Submit report");
    expect(res.dueIso).not.toBeNull();
    expect(res.displayLabel).toContain("Dec 20, 2026");
    expect(res.displayLabel).toContain("5:00 PM");
  });

  it("parses relative day offsets", () => {
    const res = parseNaturalTaskInput("Follow up in 3 days at 9am", anchor);
    expect(res.cleanTitle).toBe("Follow up");
    expect(res.displayLabel).toContain("Dec 22, 2026");
  });

  it("returns null dueIso when no date expression is present", () => {
    const res = parseNaturalTaskInput("Refactor auth middleware", anchor);
    expect(res.cleanTitle).toBe("Refactor auth middleware");
    expect(res.dueIso).toBeNull();
  });

  it("formats compact durations", () => {
    expect(formatMinutesCompact(45)).toBe("45m");
    expect(formatMinutesCompact(120)).toBe("2h");
    expect(formatMinutesCompact(135)).toBe("2h 15m");
  });
});
