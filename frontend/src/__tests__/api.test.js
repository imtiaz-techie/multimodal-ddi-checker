import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError, setToken, setUnauthorizedHandler } from "../api.js";

function mockFetch(status, body) {
  global.fetch = vi.fn().mockResolvedValue({
    ok: status >= 200 && status < 300,
    status,
    json: () => Promise.resolve(body),
  });
}

describe("api()", () => {
  afterEach(() => {
    setToken(null);
    vi.restoreAllMocks();
  });

  it("sends the bearer token and JSON body", async () => {
    setToken("abc");
    mockFetch(200, { ok: true });
    await api("/patients", { method: "POST", body: { a: 1 } });
    const [url, opts] = global.fetch.mock.calls[0];
    expect(url).toBe("/api/patients");
    expect(opts.headers.Authorization).toBe("Bearer abc");
    expect(opts.body).toBe('{"a":1}');
  });

  it("clears the token and notifies on 401", async () => {
    setToken("expired");
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    mockFetch(401, { detail: "Not authenticated" });
    await expect(api("/auth/me")).rejects.toBeInstanceOf(ApiError);
    expect(handler).toHaveBeenCalled();
    expect(sessionStorage.getItem("rxlens_token")).toBeNull();
  });

  it("formats validation errors into a readable message", async () => {
    mockFetch(422, { detail: [{ loc: ["body", "password"], msg: "too short" }] });
    await expect(api("/auth/register", { method: "POST", body: {} })).rejects.toThrow("password: too short");
  });

  it("keeps structured error detail for medicine suggestions", async () => {
    mockFetch(422, { detail: { message: "Medicine could not be confirmed.", candidates: [{ name: "seclo" }] } });
    const err = await api("/patients/1/medications", { method: "POST", body: {} }).catch((e) => e);
    expect(err.message).toBe("Medicine could not be confirmed.");
    expect(err.detail.candidates[0].name).toBe("seclo");
  });
});
