import { afterEach, describe, expect, it, vi } from "vitest";
import { apiRequest } from "@/lib/api-client";

describe("apiRequest CSRF and error handling", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    document.cookie = "cadence_csrf=; Max-Age=0; path=/";
  });

  it("attaches X-CSRF-Token cookie header on state-changing requests and uses include credentials", async () => {
    document.cookie = "cadence_csrf=test_csrf_token_value_12345678901234; path=/";
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify({ id: "t1" }), {
        status: 201,
        headers: { "Content-Type": "application/json" },
      })
    );

    const data = await apiRequest<{ id: string }>("/trackers", {
      method: "POST",
      body: { title: "Ship v1" },
    });

    expect(data.id).toBe("t1");
    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [, init] = fetchSpy.mock.calls[0];
    expect(init?.credentials).toBe("include");
    expect((init?.headers as Headers).get("X-CSRF-Token")).toBe(
      "test_csrf_token_value_12345678901234"
    );
  });

  it("normalizes structured backend errors into ApiError", async () => {
    document.cookie = "cadence_csrf=test_csrf_token_value_12345678901234; path=/";
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: {
            code: "invalid_credentials",
            message: "Invalid email or password.",
            details: [],
            request_id: "req_abc",
          },
        }),
        { status: 401, headers: { "Content-Type": "application/json" } }
      )
    );

    await expect(
      apiRequest("/auth/login", { method: "POST", body: { email: "a@b.com", password: "x" }, skipAuthRefresh: true })
    ).rejects.toMatchObject({
      status: 401,
      code: "invalid_credentials",
      message: "Invalid email or password.",
    });
  });
});
