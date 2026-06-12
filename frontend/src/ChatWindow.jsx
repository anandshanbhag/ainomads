import { useCallback, useEffect, useRef, useState } from "react";
import ChatMarkdown from "./ChatMarkdown.jsx";

const PERSONA_LABELS = {
  employee: "Employee Support",
  hr_admin: "Chat Assistant",
};

const ROLE_LABELS = {
  user: "You",
  assistant: "Assistant",
};

function formatCitations(citations) {
  if (!citations?.length) return "";
  const lines = citations.map((citation) => {
    const source = citation.source_filename || citation.policy_id || "Source";
    const section = citation.section_title ? ` — ${citation.section_title}` : "";
    return `- ${source}${section}`;
  });
  return `\n\nSources:\n${lines.join("\n")}`;
}

function formatMessageForCopy(message) {
  const label = ROLE_LABELS[message.role] || message.role;
  return `${label}:\n${message.content}${formatCitations(message.citations)}`;
}

function formatChatForCopy(messages) {
  return messages.map(formatMessageForCopy).join("\n\n---\n\n");
}

async function copyToClipboard(text) {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text);
    return;
  }

  const textarea = document.createElement("textarea");
  textarea.value = text;
  textarea.setAttribute("readonly", "");
  textarea.style.position = "fixed";
  textarea.style.opacity = "0";
  document.body.appendChild(textarea);
  textarea.select();
  document.execCommand("copy");
  document.body.removeChild(textarea);
}

function CopyIcon() {
  return (
    <svg className="chat-copy-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <rect x="8" y="8" width="12" height="12" rx="2" fill="none" stroke="currentColor" strokeWidth="1.75" />
      <path
        d="M6 16H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
      />
    </svg>
  );
}

function CheckIcon() {
  return (
    <svg className="chat-copy-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path
        d="M5 12.5 10 17.5 19 8"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function DownloadIcon() {
  return (
    <svg className="chat-copy-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path
        d="M12 4v10m0 0 4-4m-4 4-4-4"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M5 20h14"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
      />
    </svg>
  );
}

function ThumbsUpIcon() {
  return (
    <svg className="chat-feedback-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path
        d="M7 10v12"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function ThumbsDownIcon() {
  return (
    <svg className="chat-feedback-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path
        d="M17 14V2"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M9 18.12 10 14H4.17a2 2 0 0 1-1.92-2.56l2.33-8A2 2 0 0 1 6.5 2H20a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-2.76a2 2 0 0 0-1.79 1.11L12 22a3.13 3.13 0 0 1-3-3.88Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

const CHAT_REQUEST_TIMEOUT_MS = 120_000;

export default function ChatWindow({
  persona,
  token,
  onRequestTicket,
  ticketCreatedForIndex,
  autoChatQuestion,
  onAutoChatQuestionHandled,
}) {
  const isEmployee = persona === "employee";
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState(null);
  const [error, setError] = useState("");
  const [copiedKey, setCopiedKey] = useState(null);
  const [downloadingKey, setDownloadingKey] = useState(null);
  const messagesContainerRef = useRef(null);
  const copyTimeoutRef = useRef(null);
  const pendingRequestsRef = useRef(0);
  const sendMessageRef = useRef(null);

  useEffect(() => {
    const container = messagesContainerRef.current;
    if (!container) return;
    container.scrollTo({ top: container.scrollHeight, behavior: "smooth" });
  }, [messages, loading]);

  useEffect(() => {
    return () => {
      if (copyTimeoutRef.current) {
        clearTimeout(copyTimeoutRef.current);
      }
    };
  }, []);

  useEffect(() => {
    if (ticketCreatedForIndex == null) return;
    setMessages((prev) =>
      prev.map((message, index) =>
        index === ticketCreatedForIndex
          ? { ...message, feedback: "down", ticketCreated: true }
          : message
      )
    );
  }, [ticketCreatedForIndex]);

  function handleFeedback(index, feedback) {
    setMessages((prev) =>
      prev.map((message, messageIndex) =>
        messageIndex === index ? { ...message, feedback } : message
      )
    );
  }

  function handleCreateTicket(message, index) {
    if (!message.userQuestion || !onRequestTicket) return;
    onRequestTicket({
      title: message.userQuestion,
      sessionId,
      assistantResponse: message.content,
      messageIndex: index,
    });
  }

  function showCopiedFeedback(key) {
    if (copyTimeoutRef.current) {
      clearTimeout(copyTimeoutRef.current);
    }
    setCopiedKey(key);
    copyTimeoutRef.current = setTimeout(() => setCopiedKey(null), 2000);
  }

  async function handleCopyMessage(index) {
    const message = messages[index];
    if (!message) return;

    try {
      await copyToClipboard(formatMessageForCopy(message));
      showCopiedFeedback(`message-${index}`);
    } catch {
      setError("Failed to copy message");
    }
  }

  async function handleCopyChat() {
    if (!messages.length) return;

    try {
      await copyToClipboard(formatChatForCopy(messages));
      showCopiedFeedback("all");
    } catch {
      setError("Failed to copy chat");
    }
  }

  async function handleDownloadCitation(citation) {
    if (!citation?.s3_key) return;

    setError("");
    setDownloadingKey(citation.s3_key);

    try {
      const response = await fetch("/api/chat/download-url", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ s3_key: citation.s3_key }),
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Failed to generate download link");
      }

      const data = await response.json();
      const link = document.createElement("a");
      link.href = data.url;
      link.download = data.filename || citation.source_filename || "document";
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    } catch (err) {
      setError(err.message);
    } finally {
      setDownloadingKey(null);
    }
  }

  const sendMessage = useCallback(
    async (text) => {
      const trimmed = text.trim();
      if (!trimmed) return false;

      setError("");
      setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
      pendingRequestsRef.current += 1;
      setLoading(true);

      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), CHAT_REQUEST_TIMEOUT_MS);

      try {
        const headers = { "Content-Type": "application/json" };
        if (token) {
          headers.Authorization = `Bearer ${token}`;
        }

        const response = await fetch("/api/chat", {
          method: "POST",
          headers,
          signal: controller.signal,
          body: JSON.stringify({
            message: trimmed,
            employee_id: "emp-001",
            session_id: sessionId,
          }),
        });

        if (!response.ok) {
          const data = await response.json().catch(() => ({}));
          throw new Error(data.detail || "Failed to send message");
        }

        const data = await response.json();
        setSessionId(data.session_id);
        setMessages((prev) => [
          ...prev,
          {
            role: "assistant",
            content: data.response,
            citations: data.citations || [],
            userQuestion: trimmed,
            feedback: null,
            ticketCreated: false,
          },
        ]);
        return true;
      } catch (err) {
        if (err.name === "AbortError") {
          setError("The assistant took too long to respond. Please try again.");
        } else {
          setError(err.message || "Failed to send message");
        }
        return false;
      } finally {
        clearTimeout(timeoutId);
        pendingRequestsRef.current = Math.max(0, pendingRequestsRef.current - 1);
        if (pendingRequestsRef.current === 0) {
          setLoading(false);
        }
      }
    },
    [sessionId, token]
  );

  sendMessageRef.current = sendMessage;

  useEffect(() => {
    if (!autoChatQuestion?.question?.trim()) return;

    void sendMessageRef.current?.(autoChatQuestion.question).then(() => {
      onAutoChatQuestionHandled?.();
    });
  }, [autoChatQuestion?.nonce, onAutoChatQuestionHandled]);

  async function handleSubmit(event) {
    event.preventDefault();
    const text = input.trim();
    if (!text || loading) return;

    setInput("");
    await sendMessage(text);
  }

  return (
    <aside className="chat-panel" aria-label="Chat assistant">
      <header className="chat-panel-header">
        <div className="chat-panel-header-row">
          <p className="chat-panel-persona">{PERSONA_LABELS[persona] || "Support Assistant"}</p>
          <button
            type="button"
            className={`chat-copy-all-button${copiedKey === "all" ? " is-copied" : ""}`}
            onClick={handleCopyChat}
            disabled={messages.length === 0}
            aria-label={copiedKey === "all" ? "Chat copied" : "Copy entire chat"}
            title={copiedKey === "all" ? "Copied!" : "Copy chat"}
          >
            {copiedKey === "all" ? <CheckIcon /> : <CopyIcon />}
          </button>
        </div>
      </header>

      <div className="chat-messages" ref={messagesContainerRef}>
        {messages.length === 0 && !loading && (
          <p className="chat-empty">Send a message to start the conversation.</p>
        )}
        {messages.map((message, index) => (
          <div
            key={`${message.role}-${index}`}
            className={`chat-bubble-row chat-bubble-row-${message.role} chat-bubble-enter`}
          >
            <div className={`chat-bubble chat-bubble-${message.role}`}>
              {message.role === "assistant" ? (
                <ChatMarkdown content={message.content} />
              ) : (
                <p className="chat-plain-text">{message.content}</p>
              )}
              {message.citations?.length > 0 && (
                <ul className="chat-citations">
                  {message.citations.map((citation) => (
                    <li key={citation.chunk_id || citation.policy_id} className="chat-citation-item">
                      <span className="chat-citation-label">
                        {citation.source_filename || citation.policy_id}
                        {citation.section_title ? ` — ${citation.section_title}` : ""}
                      </span>
                      {citation.s3_key && (
                        <button
                          type="button"
                          className="chat-citation-download"
                          onClick={() => handleDownloadCitation(citation)}
                          disabled={downloadingKey === citation.s3_key}
                          aria-label={`Download ${citation.source_filename || citation.policy_id}`}
                          title="Download source document"
                        >
                          <DownloadIcon />
                        </button>
                      )}
                    </li>
                  ))}
                </ul>
              )}
              {isEmployee && message.role === "assistant" && (
                <div className="chat-feedback-row">
                  <button
                    type="button"
                    className={`chat-feedback-button chat-feedback-button-up${
                      message.feedback === "up" ? " chat-feedback-button-active" : ""
                    }`}
                    onClick={() => handleFeedback(index, "up")}
                    aria-label="Helpful response"
                    title="Helpful"
                  >
                    <ThumbsUpIcon />
                  </button>
                  <button
                    type="button"
                    className={`chat-feedback-button chat-feedback-button-down${
                      message.feedback === "down" ? " chat-feedback-button-active" : ""
                    }`}
                    onClick={() => handleFeedback(index, "down")}
                    aria-label="Not helpful response"
                    title="Not helpful"
                  >
                    <ThumbsDownIcon />
                  </button>
                  {message.feedback === "down" && !message.ticketCreated && onRequestTicket && (
                    <button
                      type="button"
                      className="chat-create-ticket-button"
                      onClick={() => handleCreateTicket(message, index)}
                    >
                      Create ticket
                    </button>
                  )}
                  {message.ticketCreated && (
                    <span className="chat-ticket-created-label">Ticket submitted</span>
                  )}
                </div>
              )}
            </div>
            <button
              type="button"
              className={`chat-copy-message-button${copiedKey === `message-${index}` ? " is-copied" : ""}`}
              onClick={() => handleCopyMessage(index)}
              aria-label={
                copiedKey === `message-${index}`
                  ? "Message copied"
                  : `Copy ${message.role === "user" ? "your" : "assistant"} message`
              }
              title={copiedKey === `message-${index}` ? "Copied!" : "Copy message"}
            >
              {copiedKey === `message-${index}` ? <CheckIcon /> : <CopyIcon />}
            </button>
          </div>
        ))}
        {loading && (
          <div className="chat-bubble chat-bubble-assistant chat-bubble-loading chat-bubble-enter">
            <span className="chat-thinking-dots">
              Thinking<span className="chat-dot">.</span>
              <span className="chat-dot">.</span>
              <span className="chat-dot">.</span>
            </span>
          </div>
        )}
      </div>

      {error && <p className="chat-error">{error}</p>}

      <form className="chat-input-form" onSubmit={handleSubmit}>
        <input
          type="text"
          className="chat-input"
          placeholder="Type your question…"
          value={input}
          onChange={(event) => setInput(event.target.value)}
          disabled={loading}
        />
        <button type="submit" className="chat-send-button" disabled={loading || !input.trim()}>
          Send
        </button>
      </form>
    </aside>
  );
}
