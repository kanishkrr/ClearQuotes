import { useState, useEffect, useRef } from "react"
import "./App.css"

// Vite only exposes variables that start with VITE_. Falls back to the local API.
const API = import.meta.env.VITE_API_URL || "http://localhost:8000"

function todayIso() {
  const now = new Date()
  const month = String(now.getMonth() + 1).padStart(2, "0")
  const day = String(now.getDate()).padStart(2, "0")
  return `${now.getFullYear()}-${month}-${day}`
}

function formatDate(value) {
  if (!value) return ""
  const [year, month, day] = String(value).slice(0, 10).split("-")
  if (!year || !month || !day) return String(value)
  return `${month}/${day}/${year}`
}

// Same steps as get_uplight_count and get_moving_head_count in pricing.py.
function scaledUplightCount(headcount) {
  const guests = Number(headcount)
  if (!Number.isFinite(guests) || guests <= 100) return 20
  if (guests >= 300) return 40
  const raw = 20 + ((guests - 100) / 200) * 20
  return Math.round(raw / 5) * 5
}

function scaledMovingHeadCount(headcount) {
  const guests = Number(headcount)
  if (!Number.isFinite(guests) || guests <= 150) return 2
  if (guests >= 300) return 6
  const raw = 2 + ((guests - 150) / 150) * 4
  return Math.round(raw / 2) * 2
}

function evenCount(count) {
  const value = Number(count)
  if (!Number.isFinite(value)) return count
  if (value % 2 === 0) return value
  return value + 1
}

function QuoteCard({ quote }) {
  // A new quote uses "client". A saved quote uses the column name "client_name".
  const quoteName = quote.client != null ? quote.client : quote.client_name
  return (
    <div className="card">
      <h2>Quote #{quote.id}: {quoteName}</h2>
      {quote.event_date && (
        <div className="row muted"><span>Event date</span><span>{formatDate(quote.event_date)}</span></div>
      )}
      <ul>
        {quote.line_items.map((item) => (
          <li key={item.item} className="row">
            <span>{item.qty} x {item.item}</span>
            <span>${item.cost}</span>
          </li>
        ))}
      </ul>
      {quote.technicians != null && (
        <div className="row muted"><span>Technicians</span><span>{quote.technicians}</span></div>
      )}
      <div className="row muted"><span>Equipment</span><span>${quote.equipment_cost}</span></div>
      <div className="row muted"><span>Labor</span><span>${quote.labor_cost}</span></div>
      <div className="row total"><span>Total</span><span>${quote.total_cost}</span></div>
    </div>
  )
}

function App() {
  // ---------- PART 1: memory (state) ----------
  const [clientName, setClientName] = useState("")
  const [eventDate, setEventDate] = useState("")
  const [headcount, setHeadcount] = useState(100)
  const [hours, setHours] = useState(5)
  // Blank and not specified means pricing scales the count from headcount.
  const [uplightCount, setUplightCount] = useState("")
  const [uplightsSpecified, setUplightsSpecified] = useState(false)
  const [movingHeadCount, setMovingHeadCount] = useState("")
  const [movingHeadsSpecified, setMovingHeadsSpecified] = useState(false)
  const [videoWall, setVideoWall] = useState("none")
  const [miles, setMiles] = useState(0)

  const [message, setMessage] = useState("")
  const [parsing, setParsing] = useState(false)
  // Field names the model couldn't fill. Highlighted until the person edits them.
  const [needsReview, setNeedsReview] = useState([])
  const [locationText, setLocationText] = useState("")
  const [notes, setNotes] = useState("")

  const [openedQuote, setOpenedQuote] = useState(null) // saved quote opened into the right column
  const [savedQuotes, setSavedQuotes] = useState([]) // list from GET /quotes
  const [quoteQuery, setQuoteQuery] = useState("")
  const [error, setError] = useState("")
  const [saving, setSaving] = useState(false)
  // Stays locked after a save. The request returns before a second click lands, so the
  // in-flight flag alone was already false and the API stored another identical quote.
  const saveLock = useRef(false)
  const savedSnapshot = useRef("")

  // ---------- PART 2: functions ----------

  function fieldClass(name) {
    if (needsReview.includes(name)) {
      return "field needs-review"
    }
    return "field"
  }

  // Drop the highlight once the person has looked at that box.
  function markReviewed(field) {
    setNeedsReview((current) => current.filter((name) => name !== field))
  }

  function formSnapshot(movingOverride) {
    return JSON.stringify({
      clientName,
      eventDate,
      headcount,
      hours,
      uplightCount,
      uplightsSpecified,
      movingHeadCount: movingOverride != null ? String(movingOverride) : movingHeadCount,
      movingHeadsSpecified,
      videoWall,
      miles,
    })
  }

  // A second click of the same form does nothing. Editing a field allows another save.
  useEffect(() => {
    if (!saveLock.current || !savedSnapshot.current) return
    if (formSnapshot() !== savedSnapshot.current) {
      saveLock.current = false
      savedSnapshot.current = ""
      setSaving(false)
    }
  })

  // GET /quotes: load every saved quote from the database
  async function loadQuotes() {
    try {
      const res = await fetch(`${API}/quotes`)
      if (!res.ok) {
        return
      }
      const data = await res.json()
      // A failed response must not replace the list with something that isn't an array.
      if (Array.isArray(data)) {
        setSavedQuotes(data)
      }
    } catch {
      // The form still works when the API is down. The list stays as it was.
    }
  }

  // run loadQuotes once, when the page first opens
  useEffect(() => {
    loadQuotes()
  }, [])

  // POST /quotes/parse: fill the form from a pasted message. Does not price or save.
  async function fillFromMessage() {
    setError("")
    setParsing(true)
    try {
      const res = await fetch(`${API}/quotes/parse`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: message }),
      })

      if (!res.ok) {
        // Leave every form field as it is so the quote can still be typed by hand.
        setError("Couldn't read that message. Fill in the form by hand.")
        return
      }

      const data = await res.json()
      if (data.client_name != null) setClientName(data.client_name)
      if (data.event_date != null) setEventDate(String(data.event_date).slice(0, 10))
      if (data.headcount != null) setHeadcount(data.headcount)
      if (data.hours != null) setHours(data.hours)
      if (data.uplight_count != null) {
        setUplightsSpecified(true)
        setUplightCount(String(data.uplight_count))
      } else {
        setUplightsSpecified(false)
        setUplightCount("")
      }
      if (data.moving_head_count != null) {
        setMovingHeadsSpecified(true)
        setMovingHeadCount(String(evenCount(data.moving_head_count)))
      } else {
        setMovingHeadsSpecified(false)
        setMovingHeadCount("")
      }
      if (data.video_wall != null) setVideoWall(data.video_wall)

      // Hint and notes describe this message. A new message replaces them.
      setLocationText(data.location_text || "")
      setNotes(data.notes || "")
      setNeedsReview(data.missing_fields || [])
    } catch {
      setError("Couldn't read that message. Fill in the form by hand.")
    } finally {
      setParsing(false)
    }
  }

  // POST /quotes: send the form, get a quote back
  async function getQuote(e) {
    e.preventDefault()          // stop the browser from reloading the page on submit
    if (saveLock.current) return
    saveLock.current = true

    setError("")

    if (eventDate < todayIso()) {
      saveLock.current = false
      setError("Event date cannot be in the past.")
      return
    }

    setSaving(true)

    let movingToSend = null
    if (movingHeadsSpecified && movingHeadCount !== "") {
      movingToSend = evenCount(movingHeadCount)
      if (String(movingToSend) !== String(movingHeadCount)) {
        setMovingHeadCount(String(movingToSend))
      }
    }

    let saved = false
    try {
      const res = await fetch(`${API}/quotes`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          client_name: clientName,
          event_date: eventDate,
          headcount: Number(headcount),          // input boxes give text; API wants numbers
          hours: Number(hours),
          uplight_count: uplightsSpecified && uplightCount !== "" ? Number(uplightCount) : null,
          moving_head_count: movingToSend,
          video_wall: videoWall,
          distance_miles: Number(miles),
        }),
      })

      if (!res.ok) {              // 422 or 500: show an error instead of crashing
        setError(`Something's wrong with the form (status ${res.status})`)
        return
      }

      const data = await res.json()
      savedSnapshot.current = formSnapshot(movingHeadsSpecified ? movingToSend : null)
      setOpenedQuote(data)        // breakdown goes in the right column, not under the button
      loadQuotes()                // refresh the saved list so the new one shows up
      saved = true
    } finally {
      if (!saved) {
        saveLock.current = false
        setSaving(false)
      }
    }
  }

  // GET /quotes/{id}: show the line items that were stored, not a new price.
  async function openQuote(id) {
    setError("")
    const res = await fetch(`${API}/quotes/${id}`)
    if (!res.ok) {
      setError(`Couldn't load quote #${id}`)
      return
    }
    const data = await res.json()
    setOpenedQuote(data)
  }

  // DELETE /quotes/{id}. Line items are removed with the quote.
  async function deleteQuote(id) {
    if (!window.confirm("Are you sure you want to delete this quote?")) return
    setError("")
    const res = await fetch(`${API}/quotes/${id}`, { method: "DELETE" })
    if (!res.ok) {
      setError(`Couldn't delete quote #${id}`)
      return
    }
    if (openedQuote && openedQuote.id === id) setOpenedQuote(null)
    loadQuotes()
  }

  // Miles only change the truck fee, which only exists when there is a video wall.
  // Also show the box when the message named a place, so the hint has somewhere to sit.
  const showMiles = videoWall !== "none" || locationText !== ""
  const uplightFieldValue = uplightsSpecified ? uplightCount : String(scaledUplightCount(headcount))
  const movingFieldValue = movingHeadsSpecified ? movingHeadCount : String(scaledMovingHeadCount(headcount))
  const quoteSearch = quoteQuery.trim().toLowerCase()
  const visibleQuotes = quoteSearch
    ? savedQuotes.filter((q) => {
        const name = String(q.client_name || "").toLowerCase()
        const city = String(q.city || "").toLowerCase()
        const date = String(q.event_date || "").toLowerCase()
        return name.includes(quoteSearch) || city.includes(quoteSearch) || date.includes(quoteSearch)
      })
    : savedQuotes

  // ---------- PART 3: what to draw ----------
  return (
    <div className="page">
      <h1>Clear Quotes</h1>

      <div className="columns">
      <div className="past-quotes">
      <div className="card">
        <input
          className="quote-search"
          value={quoteQuery}
          onChange={(e) => setQuoteQuery(e.target.value)}
          placeholder="Search name, city, or date"
          aria-label="Search quotes"
        />
        <h2 className="center-label">Previous Quotes</h2>
        <ul>
        {visibleQuotes.map((q) => (
          <li key={q.id} className="row saved-row" onClick={() => openQuote(q.id)}>
            <span>#{q.id} {q.client_name} <span className="muted">({q.headcount} guests{q.event_date ? `, ${formatDate(q.event_date)}` : ""})</span></span>
            <span className="row-actions">
              <span>${q.total_cost}</span>
              <button
                type="button"
                className="delete-quote"
                onClick={(e) => {
                  e.stopPropagation()
                  deleteQuote(q.id)
                }}
              >
                Delete
              </button>
            </span>
          </li>
        ))}
        </ul>
      </div>
      </div>

      <div className="quote-flow">
      <div className="card">
        <h2>Paste client message</h2>
        <label className="field">
          Email, text, or DM
          <textarea
            value={message}
            maxLength={4000}
            onChange={(e) => {
              setMessage(e.target.value)
              const box = e.target
              box.style.height = "120px"
              const border = box.offsetHeight - box.clientHeight
              box.style.height = `${Math.min(box.scrollHeight + border, 300)}px`
            }}
            placeholder="Priya, 200 guests in Princeton, 7pm to 1am, wants a video wall"
          />
        </label>
        <button
          className="fill-button"
          type="button"
          onClick={fillFromMessage}
          disabled={parsing || message.trim().length === 0}
        >
          {parsing ? "Reading message..." : "Fill form from message"}
        </button>
      </div>

      <form onSubmit={getQuote} className="card form">
        <label className={fieldClass("client_name")}>
          Client name
          <input
            value={clientName}
            onChange={(e) => {
              setClientName(e.target.value)
              markReviewed("client_name")
            }}
            required
          />
        </label>

        <label className={fieldClass("event_date")}>
          Event date
          <input
            type="date"
            min={todayIso()}
            value={eventDate}
            onChange={(e) => {
              setEventDate(e.target.value)
              markReviewed("event_date")
            }}
            required
          />
        </label>

        <label className={fieldClass("headcount")}>
          Headcount
          <input
            type="number"
            min="1"
            value={headcount}
            onChange={(e) => {
              setHeadcount(e.target.value)
              markReviewed("headcount")
            }}
          />
        </label>

        <label className={fieldClass("hours")}>
          Hours
          <input
            type="number"
            min="1"
            value={hours}
            onChange={(e) => {
              setHours(e.target.value)
              markReviewed("hours")
            }}
          />
        </label>

        <label className={fieldClass("uplight_count")}>
          Uplights
          <input
            type="number"
            min="0"
            value={uplightFieldValue}
            onChange={(e) => {
              const value = e.target.value
              if (value === "") {
                setUplightsSpecified(false)
                setUplightCount("")
              } else {
                setUplightsSpecified(true)
                setUplightCount(value)
              }
              markReviewed("uplight_count")
            }}
          />
          {!uplightsSpecified && (
            <span className="hint">Scaled for this headcount. Type a number to override.</span>
          )}
        </label>

        <label className={fieldClass("moving_head_count")}>
          Moving heads
          <input
            type="number"
            min="0"
            value={movingFieldValue}
            onChange={(e) => {
              const value = e.target.value
              if (value === "") {
                setMovingHeadsSpecified(false)
                setMovingHeadCount("")
              } else {
                setMovingHeadsSpecified(true)
                setMovingHeadCount(value)
              }
              markReviewed("moving_head_count")
            }}
            onBlur={() => {
              if (!movingHeadsSpecified || movingHeadCount === "") return
              const even = evenCount(movingHeadCount)
              if (String(even) !== String(movingHeadCount)) setMovingHeadCount(String(even))
            }}
          />
          {!movingHeadsSpecified && (
            <span className="hint">Scaled for this headcount. Even counts only.</span>
          )}
        </label>

        <label className={fieldClass("video_wall")}>
          Video wall
          <select
            value={videoWall}
            onChange={(e) => {
              setVideoWall(e.target.value)
              markReviewed("video_wall")
            }}
          >
            <option value="none">None</option>
            <option value="16x9">16x9 ($2,500)</option>
            <option value="8x12">8x12 ($1,750)</option>
          </select>
        </label>

        {showMiles && (
          <label className={fieldClass("distance_miles")}>
            Miles from Edison, NJ
            <input
              type="number"
              min="0"
              value={miles}
              onChange={(e) => {
                setMiles(e.target.value)
                markReviewed("distance_miles")
              }}
            />
            {locationText && (
              <span className="hint">Client said: {locationText}, enter miles from Edison</span>
            )}
          </label>
        )}

        <button type="submit" disabled={saving}>Get quote</button>
      </form>

      {notes && <p className="notes">{notes}</p>}

      {error && <p className="error">{error}</p>}
      </div>

      {openedQuote && (
        <div className="itemized">
          <QuoteCard quote={openedQuote} />
        </div>
      )}
      </div>
    </div>
  )
}

export default App
