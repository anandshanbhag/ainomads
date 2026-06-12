import { useCallback, useEffect, useState } from "react";

function formatTicketDate(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString();
}

function statusLabel(status) {
  if (status === "responded") return "Awaiting employee";
  if (status === "closed") return "Closed";
  return "Open";
}

export default function HrTickets({ token }) {
  const [tickets, setTickets] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [hrResponse, setHrResponse] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const selectedTicket = tickets.find((ticket) => ticket.ticket_id === selectedId) || null;

  const loadTickets = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const response = await fetch("/api/tickets", {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Failed to load tickets");
      }
      const data = await response.json();
      const nextTickets = data.tickets || [];
      setTickets(nextTickets);
      setSelectedId((current) => {
        if (current && nextTickets.some((ticket) => ticket.ticket_id === current)) {
          return current;
        }
        return nextTickets[0]?.ticket_id || null;
      });
    } catch (err) {
      setError(err.message);
      setTickets([]);
      setSelectedId(null);
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    loadTickets();
  }, [loadTickets]);

  useEffect(() => {
    setHrResponse(selectedTicket?.hr_response || "");
  }, [selectedTicket?.ticket_id, selectedTicket?.hr_response]);

  async function handleRespond(event) {
    event.preventDefault();
    if (!selectedTicket || !hrResponse.trim()) return;

    setSubmitting(true);
    setError("");

    try {
      const response = await fetch(`/api/tickets/${selectedTicket.ticket_id}/respond`, {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ hr_response: hrResponse.trim() }),
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Failed to save response");
      }

      const updated = await response.json();
      setTickets((prev) =>
        prev.map((ticket) => (ticket.ticket_id === updated.ticket_id ? updated : ticket))
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="hr-tickets-page">
      <header className="hr-tickets-header">
        <div>
          <p className="hr-tickets-eyebrow">Support</p>
          <h1>Employee Tickets</h1>
          <p className="subtitle">Review employee requests and publish HR responses.</p>
        </div>
        <button type="button" className="hr-tickets-refresh" onClick={loadTickets} disabled={loading}>
          Refresh
        </button>
      </header>

      {error && <p className="hr-tickets-error">{error}</p>}

      <div className="hr-tickets-layout">
        <section className="card hr-tickets-list-card">
          <h2>All tickets</h2>
          {loading && <p className="hr-tickets-message">Loading tickets…</p>}
          {!loading && tickets.length === 0 && (
            <p className="hr-tickets-message">No tickets have been raised yet.</p>
          )}
          {!loading && tickets.length > 0 && (
            <ul className="hr-tickets-list">
              {tickets.map((ticket) => (
                <li key={ticket.ticket_id}>
                  <button
                    type="button"
                    className={`hr-tickets-list-item${
                      selectedId === ticket.ticket_id ? " hr-tickets-list-item-active" : ""
                    }`}
                    onClick={() => setSelectedId(ticket.ticket_id)}
                  >
                    <span className="hr-tickets-list-title">{ticket.title}</span>
                    <span className="hr-tickets-list-meta">
                      {ticket.employee_email} · {statusLabel(ticket.status)}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="card hr-tickets-detail-card">
          {!selectedTicket && <p className="hr-tickets-message">Select a ticket to view details.</p>}
          {selectedTicket && (
            <>
              <div className="hr-tickets-detail-head">
                <h2>{selectedTicket.title}</h2>
                <span className={`hr-tickets-status hr-tickets-status-${selectedTicket.status}`}>
                  {statusLabel(selectedTicket.status)}
                </span>
              </div>

              <dl className="hr-tickets-detail-grid">
                <div>
                  <dt>Employee</dt>
                  <dd>{selectedTicket.employee_email}</dd>
                </div>
                <div>
                  <dt>Rating</dt>
                  <dd>{selectedTicket.rating} / 5</dd>
                </div>
                <div>
                  <dt>Created</dt>
                  <dd>{formatTicketDate(selectedTicket.created_at)}</dd>
                </div>
                <div>
                  <dt>Updated</dt>
                  <dd>{formatTicketDate(selectedTicket.updated_at)}</dd>
                </div>
              </dl>

              <div className="hr-tickets-detail-block">
                <h3>Employee feedback</h3>
                <p>{selectedTicket.feedback}</p>
              </div>

              {selectedTicket.employee_comment && (
                <div className="hr-tickets-detail-block hr-tickets-detail-followup">
                  <h3>Employee follow-up</h3>
                  <p>{selectedTicket.employee_comment}</p>
                </div>
              )}

              <form className="hr-tickets-response-form" onSubmit={handleRespond}>
                <label className="ticket-field">
                  <span className="ticket-field-label">HR response</span>
                  <textarea
                    className="ticket-field-textarea"
                    rows={6}
                    placeholder="Write your response to the employee…"
                    value={hrResponse}
                    onChange={(event) => setHrResponse(event.target.value)}
                    disabled={submitting || selectedTicket.status === "closed"}
                  />
                </label>
                <button
                  type="submit"
                  className="ticket-form-submit"
                  disabled={submitting || !hrResponse.trim() || selectedTicket.status === "closed"}
                >
                  {submitting ? "Saving…" : "Save response"}
                </button>
              </form>
            </>
          )}
        </section>
      </div>
    </main>
  );
}
