import { useCallback, useEffect, useState } from "react";
import HomeShell from "./HomeShell.jsx";
import TicketList from "./TicketList.jsx";
import TicketPanel from "./TicketPanel.jsx";

export default function EmployeeHome({ user, token }) {
  const [ticketDraft, setTicketDraft] = useState(null);
  const [ticketCreatedForIndex, setTicketCreatedForIndex] = useState(null);
  const [tickets, setTickets] = useState([]);
  const [ticketsLoading, setTicketsLoading] = useState(true);
  const [ticketsError, setTicketsError] = useState("");
  const [autoChatQuestion, setAutoChatQuestion] = useState(null);

  const loadTickets = useCallback(async () => {
    setTicketsLoading(true);
    setTicketsError("");

    try {
      const response = await fetch("/api/tickets/mine", {
        headers: { Authorization: `Bearer ${token}` },
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Failed to load tickets");
      }

      const data = await response.json();
      setTickets(data.tickets || []);
    } catch (err) {
      setTicketsError(err.message);
      setTickets([]);
    } finally {
      setTicketsLoading(false);
    }
  }, [token]);

  useEffect(() => {
    loadTickets();
  }, [loadTickets]);

  function handleRequestTicket(draft) {
    setTicketDraft(draft);
    setTicketCreatedForIndex(null);
  }

  function handleCloseTicket() {
    setTicketDraft(null);
  }

  function handleTicketSuccess(messageIndex) {
    if (messageIndex != null) {
      setTicketCreatedForIndex(messageIndex);
    }
    setTicketDraft(null);
    loadTickets();
  }

  function handleRaiseManualTicket() {
    setTicketDraft({
      manual: true,
      title: "",
      messageIndex: null,
      sessionId: null,
      assistantResponse: null,
    });
    setTicketCreatedForIndex(null);
  }

  function handleTicketQuestionBlur(question) {
    setAutoChatQuestion({ question, nonce: Date.now() });
  }

  return (
    <HomeShell
      user={user}
      token={token}
      onRequestTicket={handleRequestTicket}
      ticketCreatedForIndex={ticketCreatedForIndex}
      autoChatQuestion={autoChatQuestion}
      onAutoChatQuestionHandled={() => setAutoChatQuestion(null)}
    >
      <main className="hr-home-page employee-home">
        <header className="hr-home-header">
          <h1>Welcome back</h1>
          <p></p>
          <p className="subtitle">
            Ask HR policy questions in the chat or manage your support tickets below.
          </p>
        </header>

        <section className="card hr-home-card employee-card">
          <TicketList
            tickets={tickets}
            loading={ticketsLoading}
            error={ticketsError}
            token={token}
            onUpdated={loadTickets}
          />
          {!ticketDraft && (
            <button type="button" className="employee-raise-ticket-button" onClick={handleRaiseManualTicket}>
              Raise ticket
            </button>
          )}
        </section>

        <section className="card hr-home-card employee-card">
          <h2>{ticketDraft ? "Raise a ticket" : "Getting started"}</h2>
          {ticketDraft ? (
            <TicketPanel
              draft={ticketDraft}
              token={token}
              onClose={handleCloseTicket}
              onSuccess={handleTicketSuccess}
              onQuestionBlur={ticketDraft.manual ? handleTicketQuestionBlur : undefined}
            />
          ) : (
            <p className="help-text">
              Use the chat assistant on the right to ask HR policy questions. If you need help
              from HR directly, raise a ticket from the list above.
            </p>
          )}
        </section>
      </main>
    </HomeShell>
  );
}
