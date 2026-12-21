import { describe, expect, it } from "vitest";
import { evaluatePasswordStrength, formatDateTime, formatMetricValue, getInitials } from "@/lib/utils";
import { loginSchema, registerSchema, trackerFormSchema } from "@/lib/validation";

describe("validation schemas", () => {
  it("rejects invalid login email and empty password", () => {
    const res = loginSchema.safeParse({ email: "not-an-email", password: "", remember_me: false });
    expect(res.success).toBe(false);
  });

  it("enforces strong password policy, match, and terms acceptance on registration", () => {
    const weak = registerSchema.safeParse({
      full_name: "Alex Morgan",
      email: "alex@example.com",
      password: "weak",
      confirm_password: "weak",
      accept_terms: true,
    });
    expect(weak.success).toBe(false);

    const noTerms = registerSchema.safeParse({
      full_name: "Alex Morgan",
      email: "alex@example.com",
      password: "StrongPassword!2026",
      confirm_password: "StrongPassword!2026",
      accept_terms: false,
    });
    expect(noTerms.success).toBe(false);

    const mismatch = registerSchema.safeParse({
      full_name: "Alex Morgan",
      email: "alex@example.com",
      password: "StrongPassword!2026",
      confirm_password: "OtherPassword!2026",
      accept_terms: true,
    });
    expect(mismatch.success).toBe(false);

    const valid = registerSchema.safeParse({
      full_name: "Alex Morgan",
      email: "alex@example.com",
      password: "StrongPassword!2026",
      confirm_password: "StrongPassword!2026",
      accept_terms: true,
    });
    expect(valid.success).toBe(true);
  });

  it("validates tracker targets as positive numbers", () => {
    const base = {
      title: "Read book",
      priority: "medium" as const,
      status: "not_started" as const,
      metric_unit: "count" as const,
      tag_ids: [],
    };
    expect(trackerFormSchema.safeParse({ ...base, target_value: 0, current_value: 0 }).success).toBe(false);
    expect(trackerFormSchema.safeParse({ ...base, target_value: 300, current_value: 20 }).success).toBe(true);
  });
});

describe("utility formatters", () => {
  it("scores password strength accurately", () => {
    expect(evaluatePasswordStrength("").score).toBe(0);
    expect(evaluatePasswordStrength("abc").label).toBe("Weak");
    expect(evaluatePasswordStrength("StrongPass!2026").label).toBe("Strong");
  });

  it("formats metric units and initials", () => {
    expect(formatMetricValue(2, 10, "count")).toBe("2 / 10");
    expect(formatMetricValue(15, 20, "hours")).toBe("15h / 20h");
    expect(formatMetricValue(1, 1, "boolean")).toBe("Done");
    expect(formatMetricValue(120, 300, "custom", "pages")).toBe("120 / 300 pages");
    expect(getInitials("Alex Morgan")).toBe("AM");
    expect(getInitials("Jordan")).toBe("JO");
  });

  it("formats timestamps in the requested IANA timezone and falls back safely", () => {
    const iso = "2026-12-21T19:00:00Z";
    const ist = formatDateTime(iso, "Asia/Kolkata");
    const utc = formatDateTime(iso, "UTC");
    expect(ist).toContain("Dec 22");
    expect(ist).toContain("00:30");
    expect(utc).toContain("Dec 21");
    expect(formatDateTime("2026-12-21T00:05:00Z", "UTC")).toContain("00:05");
    expect(formatDateTime(null)).toBe("—");
    expect(formatDateTime(iso, "Invalid/Zone")).not.toBe("—");
  });
});
