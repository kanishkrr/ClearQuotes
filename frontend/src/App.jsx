import { useState, useEffect } from "react"

const API = "http://localhost:8000"     // where your FastAPI backend lives

function App() {
  // ---------- PART 1: memory (state) ----------
  const [clientName, setClientName] = useState("")
  const [headcount, setHeadcount] = useState(100)
  const [hours, setHours] = useState(5)
  const [uplights, setUplights] = useState(true)
  const [movingHeads, setMovingHeads] = useState(0)
  const [videoWall, setVideoWall] = useState("none")
  const [miles, setMiles] = useState(0)

  const [quote, setQuote] = useState(null)        // the latest quote (null = none yet)
  const [savedQuotes, setSavedQuotes] = useState([]) // list from GET /quotes
  const [error, setError] = useState("")

  // ---------- PART 2: functions ----------

  // GET /quotes: load every saved quote from the database
  async function loadQuotes() {
    const res = await fetch(`${API}/quotes`)
    const data = await res.json()
    setSavedQuotes(data)
  }

  // run loadQuotes once, when the page first opens
  useEffect(() => {
    loadQuotes()
  }, [])

  // POST /quotes: send the form, get a quote back
  async function getQuote(e) {
    e.preventDefault()          // stop the browser from reloading the page on submit
    setError("")

    const res = await fetch(`${API}/quotes`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        client_name: clientName,
        headcount: Number(headcount),          // input boxes give text; API wants numbers
        hours: Number(hours),
        include_uplights: uplights,
        moving_head_pairs: Number(movingHeads),
        video_wall: videoWall,
        distance_miles: Number(miles),
      }),
    })

    if (!res.ok) {              // 422 or 500: show an error instead of crashing
      setError(`Something's wrong with the form (status ${res.status})`)
      return
    }

    const data = await res.json()
    setQuote(data)              // save it -> screen redraws with the quote
    loadQuotes()                // refresh the saved list so the new one shows up
  }

  // ---------- PART 3: what to draw ----------
  return (
    <div className="page">
      <h1>Clearwater Quote Builder</h1>

      <form onSubmit={getQuote} className="card form">
        <label className="field">
          Client name
          <input value={clientName} onChange={(e) => setClientName(e.target.value)} required />
        </label>

        <label className="field">
          Headcount
          <input type="number" min="1" value={headcount} onChange={(e) => setHeadcount(e.target.value)} />
        </label>

        <label className="field">
          Hours
          <input type="number" min="1" value={hours} onChange={(e) => setHours(e.target.value)} />
        </label>

        <label className="check">
          <input type="checkbox" checked={uplights} onChange={(e) => setUplights(e.target.checked)} />
          Include uplights
        </label>

        <label className="field">
          Moving head pairs
          <input type="number" min="0" value={movingHeads} onChange={(e) => setMovingHeads(e.target.value)} />
        </label>

        <label className="field">
          Video wall
          <select value={videoWall} onChange={(e) => setVideoWall(e.target.value)}>
            <option value="none">None</option>
            <option value="16x9">16x9 ($2,500)</option>
            <option value="8x12">8x12 ($1,750)</option>
          </select>
        </label>

        {/* only show the miles box when a video wall is picked */}
        {videoWall !== "none" && (
          <label className="field">
            Miles from Edison, NJ
            <input type="number" min="0" value={miles} onChange={(e) => setMiles(e.target.value)} />
          </label>
        )}

        <button type="submit">Get quote</button>
      </form>

      {error && <p className="error">{error}</p>}

      {/* only show the quote once we have one */}
      {quote && (
        <div className="card">
          <h2>Quote #{quote.id}: {quote.client}</h2>
          <ul>
            {quote.line_items.map((item) => (
              <li key={item.item} className="row">
                <span>{item.qty} x {item.item}</span>
                <span>${item.cost}</span>
              </li>
            ))}
          </ul>
          <div className="row muted"><span>Technicians</span><span>{quote.technicians}</span></div>
          <div className="row muted"><span>Equipment</span><span>${quote.equipment_cost}</span></div>
          <div className="row muted"><span>Labor</span><span>${quote.labor_cost}</span></div>
          <div className="row total"><span>Total</span><span>${quote.total_cost}</span></div>
        </div>
      )}

      <div className="card">
        <h2>Saved quotes</h2>
        <ul>
        {savedQuotes.map((q) => (
          <li key={q.id} className="row">
            <span>#{q.id} {q.client_name} <span className="muted">({q.headcount} guests, {q.status})</span></span>
            <span>${q.total_cost}</span>
          </li>
        ))}
        </ul>
      </div>
    </div>
  )
}

export default App