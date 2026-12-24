import { useState } from "react";
import { Link } from "react-router-dom";
import "./AssistantPage.css";

const examples = [
  "Three-bedroom houses in Ann Arbor under $550,000 with 2 baths",
  "Condos in Detroit, prioritize newer construction",
  "What cities are available?",
];
const labels = {
  beds: "beds min", baths: "baths min", minPrice: "price min", maxPrice: "price max",
  minYear: "built since", maxYear: "built through", minSqft: "sq ft min", maxSqft: "sq ft max",
  propertyType: "type", excludeType: "exclude", zipcode: "ZIP",
};
const money = n => "$" + n.toLocaleString("en-US");
const format = (k, v) => {
  if (k === "garage") return v ? "Garage" : "No garage";
  if (k === "preferredCity") return v ? "Preferred city" : "Outside preferred city";
  if (k === "newer") return "Built " + v;
  if (k === "lot") return v + " acres";
  if (k === "larger") return v + " sq ft";
  if (k === "cheaper") return money(v);
  return (labels[k] || k) + " · " + (k.includes("Price") ? money(v) : v);
};
function facts(values) {
  return Object.entries(values || {}).filter(([, v]) => v != null).map(([k, v]) => format(k, v));
}

export default function AssistantPage() {
  const [text, setText] = useState("");
  const [last, setLast] = useState("");
  const [answer, setAnswer] = useState(null);
  const [session, setSession] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  function reset() {
    setText(""); setSession(""); setAnswer(null); setError(""); setLast("");
  }
  async function submit(event) {
    event.preventDefault();
    if (!text.trim() || busy) return;
    setBusy(true);
    setError("");
    try {
      const response = await fetch("/api/agent", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...(session && { "X-Session": session }) },
        body: JSON.stringify({ message: text.trim() }),
      });
      if (!response.ok) throw new Error(response.status === 401 ?
        "Your session expired. Start a new search." : "Search unavailable. Check the local agent.");
      const data = await response.json();
      setSession(response.headers.get("X-Session"));
      setLast(text); setText(""); setAnswer(data);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="assistant page">
      <div className="demo-label">Michigan &nbsp; / &nbsp; Synthetic listings &nbsp; / &nbsp; {answer?.stats?.model === 'offline-rules-v1' ? 'Offline rules' : 'Local search'}</div>
      <h1>Find your next home</h1>
      <form onSubmit={submit}>
        <label htmlFor="request">{session ? "Refine this search" : "Describe what matters to you"}</label>
        <div className="request-row">
          <input required id="request" maxLength={1000} value={text} disabled={busy}
            placeholder={session ? "Only show me houses with garages" : examples[0]}
            onChange={event => setText(event.target.value)} />
          <button disabled={busy || !text.trim()}>{busy ? "Searching…" : "Search"}</button>
        </div>
        <div className="suggestions">
          {session ? <button type="button" onClick={reset} disabled={busy}>Start a new search</button> :
            examples.map(q => <button key={q} type="button" onClick={() => setText(q)}>{q}</button>)}
        </div>
      </form>
      {error && <p role="alert" className="error-message">{error}</p>}
      {answer && !error && <section aria-live="polite">
        <p className="last-query">{last}</p>
        <h2>{answer.total > 0 ? answer.total.toLocaleString() + " matches" : answer.message}</h2>
        <div className="constraints">
          {facts(answer.state.hard).map(v => <span key={v}>{v}</span>)}
          {[answer.state.preferCity, ...answer.state.prefer].filter(Boolean).map(v =>
            <span key={v}>Prefer {v}</span>)}
        </div>
        {answer.unverified?.length > 0 && <p>Cannot verify {answer.unverified.join(" or ")}.
          Lot size and city do not establish yard size or proximity.</p>}
        {answer.filters && <p>{answer.filters.locations.map(l => l.city).join(", ")}.
          Search by city, ZIP, price, beds, baths, area, year, garage, type or status.</p>}
        {answer.results.map(({property: p, preferences}, i) =>
          <Link key={p.L_ListingID} className="match" to={"/property/" + p.L_ListingID}>
            <span className="position">{i + 1}</span>
            <div><strong>{p.L_Address}, {p.L_City}</strong>
              <div>{p.L_Type_} · {p.L_Keyword2} beds · {p.LM_Dec_3} baths · {p.LM_Int2_3} sq ft
                &nbsp;· Built {p.YearBuilt} · {p.GarageYN ? "Garage" : "No garage"}</div>
              <small>{p.L_ListingID} · {p.StandardStatus} {facts(preferences).join(" · ")}</small>
            </div>
            <strong>{money(p.L_SystemPrice)}</strong>
          </Link>)}
      </section>}
    </main>
  );
}
