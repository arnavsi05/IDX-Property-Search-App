import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import AssistantPage from "./AssistantPage";

test("keeps the session across turns and clears it on reset", async () => {
  const old = global.fetch;
  global.fetch = jest.fn().mockResolvedValue({
    ok: true, headers: { get: () => "demo-token" },
    json: async () => ({
      state: { hard: { city: "Troy" }, prefer: [] },
      results: [], message: "No matches",
    }),
  });
  try {
    render(<MemoryRouter><AssistantPage /></MemoryRouter>);
    const send = text => {
      fireEvent.change(screen.getByRole("textbox"), { target: { value: text } });
      fireEvent.click(screen.getByRole("button", { name: "Search" }));
    };
    send("Troy");
    expect(await screen.findByText("No matches")).toBeInTheDocument();
    send("under $10");
    expect(await screen.findByText("under $10")).toBeInTheDocument();
    expect(global.fetch.mock.calls[1][1].headers["X-Session"]).toBe("demo-token");
    fireEvent.click(screen.getByText("Start a new search"));
    expect(screen.queryByText("No matches")).not.toBeInTheDocument();
  } finally {
    global.fetch = old;
  }
});
