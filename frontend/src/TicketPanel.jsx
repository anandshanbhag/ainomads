import { useEffect, useRef, useState } from "react";

export default function TicketPanel({ draft, token, onClose, onSuccess, onQuestionBlur }) {
  const [title, setTitle] = useState("");
  const [feedback, setFeedback] = useState("");
  const [rating, setRating] = useState(0);
  const [hoverRating, setHoverRating] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [submitted, setSubmitted] = useState(false);
  const lastAskedQuestionRef = useRef("");
  const isManual = Boolean(draft?.manual);

  useEffect(() => {
    setTitle(isManual ? "" : draft?.title || "");
    setFeedback("");
    setRating(0);
    setHoverRating(0);
    setError("");
    setSubmitted(false);
    lastAskedQuestionRef.current = "";
  }, [draft?.manual, draft?.messageIndex, draft?.title, isManual]);

  function handleQuestionBlur() {
    if (!isManual || !onQuestionBlur) return;

    const question = title.trim();
    if (!question || question === lastAskedQuestionRef.current) return;

    lastAskedQuestionRef.current = question;
    onQuestionBlur(question);
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const ticketTitle = title.trim();
    if (!ticketTitle || !feedback.trim() || rating < 1) {
      setError(
        isManual
          ? "Please enter a question, feedback, and star rating."
          : "Please add feedback and select a star rating."
      );
      return;
    }

    setSubmitting(true);
    setError("");

    try {
      const response = await fetch("/api/tickets", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          employee_id: "emp-001",
          session_id: draft.sessionId || null,
          title: ticketTitle,
          feedback: feedback.trim(),
          rating,
          assistant_response: draft.assistantResponse || null,
        }),
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Failed to create ticket");
      }

      setSubmitted(true);
      onSuccess?.(draft.messageIndex);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  if (!draft) {
    return null;
  }

  return (
    <div className="ticket-form" aria-label="Create support ticket">
      <header className="ticket-form-header">
        <h2 className="ticket-form-title">Create Ticket</h2>
        <button type="button" className="ticket-form-close" onClick={onClose} aria-label="Close ticket form">
          ×
        </button>
      </header>

      {submitted ? (
        <div className="ticket-form-success">
          <p>Your ticket has been submitted. HR will follow up soon.</p>
          <button type="button" className="ticket-form-submit" onClick={onClose}>
            Close
          </button>
        </div>
      ) : (
        <form className="ticket-form-body" onSubmit={handleSubmit}>
          <label className="ticket-field">
            <span className="ticket-field-label">Question</span>
            <input
              type="text"
              className={`ticket-field-input${isManual ? " ticket-field-input-editable" : ""}`}
              value={title}
              readOnly={!isManual}
              placeholder={isManual ? "Enter your question or subject" : undefined}
              onChange={(event) => setTitle(event.target.value)}
              onBlur={handleQuestionBlur}
              disabled={submitting}
            />
          </label>

          <label className="ticket-field">
            <span className="ticket-field-label">Feedback</span>
            <textarea
              className="ticket-field-textarea"
              rows={5}
              placeholder="Tell us what went wrong or how we can improve…"
              value={feedback}
              onChange={(event) => setFeedback(event.target.value)}
              disabled={submitting}
            />
          </label>

          <fieldset className="ticket-rating-field">
            <legend className="ticket-field-label">Rating</legend>
            <div className="ticket-star-row">
              {[1, 2, 3, 4, 5].map((value) => (
                <button
                  key={value}
                  type="button"
                  className={`ticket-star-button${
                    value <= (hoverRating || rating) ? " ticket-star-button-active" : ""
                  }`}
                  onClick={() => setRating(value)}
                  onMouseEnter={() => setHoverRating(value)}
                  onMouseLeave={() => setHoverRating(0)}
                  aria-label={`${value} star${value === 1 ? "" : "s"}`}
                  disabled={submitting}
                >
                  ★
                </button>
              ))}
            </div>
          </fieldset>

          {error && <p className="ticket-form-error">{error}</p>}

          <button type="submit" className="ticket-form-submit" disabled={submitting}>
            {submitting ? "Submitting…" : "Submit ticket"}
          </button>
        </form>
      )}
    </div>
  );
}
