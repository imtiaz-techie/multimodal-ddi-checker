import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import LoginPage from "../pages/LoginPage.jsx";

const login = vi.fn();
vi.mock("../auth.jsx", () => ({ useAuth: () => ({ login, user: null }) }));

describe("<LoginPage>", () => {
  it("submits credentials and shows server errors", async () => {
    login.mockRejectedValueOnce(new Error("Incorrect email or password."));
    render(<MemoryRouter><LoginPage /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "a@b.com" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "Secret123" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("Incorrect email or password."));
    expect(login).toHaveBeenCalledWith("a@b.com", "Secret123");
    expect(screen.getByRole("note")).toHaveTextContent("does not replace");
  });
});
