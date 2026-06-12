import { useState } from "react";

function formatTicketDate(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString();
}

function StarRating({ rating }) {
  return (
    <span className="ticket-list-stars" aria-label={`${rating} out of 5 stars`}>
      {[1, 2, 3, 4, 5].map((value) => (
        <span key={value} className={value <= rating ? "ticket-list-star-active" : "ticket-list-star"}>
          ★
        </span>
      ))}
    </span>
  );
}

function statusLabel(status) {
  if (status === "responded") return "HR responded";
  if (status === "closed") return "Closed";
  return "Open";
}

export default function TicketList({ tickets, loading, error, token, onUpdated }) {
  const [activeTicketId, setActiveTicketId] = useState(null);
  const [comment, setComment] = useState("");
  const [actionError, setActionError] = useState("");
  const [actionLoading, setActionLoading] = useState(false);

  async function handleClose(ticketId) {
    setActionLoading(true);
    setActionError("");

    try {
      const response = await fetch(`/api/tickets/${ticketId}/close`, {
        method: "PATCH",
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Failed to close ticket");
      }
      setActiveTicketId(null);
      setComment("");
      onUpdated?.();
    } catch (err) {
      setActionError(err.message);
    } finally {
      setActionLoading(false);
    }
  }

  async function handleComment(ticketId) {
    if (!comment.trim()) return;

    setActionLoading(true);
    setActionError("");

    try {
      const response = await fetch(`/api/tickets/${ticketId}/comment`, {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ comment: comment.trim() }),
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Failed to send comment");
      }
      setComment("");
      setActiveTicketId(null);
      onUpdated?.();
    } catch (err) {
      setActionError(err.message);
    } finally {
      setActionLoading(false);
    }
  }

  return (
    <section className="ticket-list-section">
      <header className="ticket-list-header">
        <h2 className="ticket-list-title">My Tickets</h2>
        <span className="ticket-list-count">{tickets.length}</span>
      </header>

      {loading && <p className="ticket-list-message">Loading tickets…</p>}
      {error && <p className="ticket-list-error">{error}</p>}
      {actionError && <p className="ticket-list-error">{actionError}</p>}

      {!loading && !error && tickets.length === 0 && (
        <p className="ticket-list-message">You have no active tickets.</p>
      )}

      {!loading && !error && tickets.length > 0 && (
        <ul className="ticket-list">
          {tickets.map((ticket) => (
            <li key={ticket.ticket_id} className="ticket-list-item">
              <div className="ticket-list-item-top">
                <p className="ticket-list-item-title">{ticket.title}</p>
                <span className={`ticket-list-status ticket-list-status-${ticket.status}`}>
                  {statusLabel(ticket.status)}
                </span>
              </div>
              <p className="ticket-list-item-feedback">{ticket.feedback}</p>

              {ticket.hr_response && (
                <div className="ticket-list-hr-response">
                  <p className="ticket-list-hr-response-label">HR response</p>
                  <p>{ticket.hr_response}</p>
                </div>
              )}

              {ticket.employee_comment && (
                <div className="ticket-list-employee-comment">
                  <p className="ticket-list-hr-response-label">Your follow-up</p>
                  <p>{ticket.employee_comment}</p>
                </div>
              )}

              <div className="ticket-list-item-meta">
                <StarRating rating={ticket.rating} />
                <time className="ticket-list-date" dateTime={ticket.created_at}>
                  {formatTicketDate(ticket.created_at)}
                </time>
              </div>

              {ticket.status === "responded" && (
                <div className="ticket-list-actions">
                  <button
                    type="button"
                    className="ticket-list-close-button"
                    onClick={() => handleClose(ticket.ticket_id)}
                    disabled={actionLoading}
                  >
                    Mark as closed
                  </button>
                  <button
                    type="button"
                    className="ticket-list-followup-toggle"
                    onClick={() =>
                      setActiveTicketId((current) =>
                        current === ticket.ticket_id ? null : ticket.ticket_id
                      )
                    }
                    disabled={actionLoading}
                  >
                    Not satisfied? Add comment
                  </button>
                  {activeTicketId === ticket.ticket_id && (
                    <div className="ticket-list-followup-form">
                      <textarea
                        className="ticket-field-textarea"
                        rows={3}
                        placeholder="Tell HR what still needs to be addressed…"
                        value={comment}
                        onChange={(event) => setComment(event.target.value)}
                        disabled={actionLoading}
                      />
                      <button
                        type="button"
                        className="ticket-form-submit"
                        onClick={() => handleComment(ticket.ticket_id)}
                        disabled={actionLoading || !comment.trim()}
                      >
                        Send follow-up
                      </button>
                    </div>
                  )}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
