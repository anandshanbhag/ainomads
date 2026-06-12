import ChatWindow from "./ChatWindow.jsx";

export default function HomeShell({
  user,
  token,
  children,
  onRequestTicket,
  ticketCreatedForIndex,
  autoChatQuestion,
  onAutoChatQuestionHandled,
}) {
  return (
    <div className="home-split">
      <div className="home-split-main">{children}</div>
      <ChatWindow
        persona={user.persona}
        token={token}
        onRequestTicket={onRequestTicket}
        ticketCreatedForIndex={ticketCreatedForIndex}
        autoChatQuestion={autoChatQuestion}
        onAutoChatQuestionHandled={onAutoChatQuestionHandled}
      />
    </div>
  );
}
