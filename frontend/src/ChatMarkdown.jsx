import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

function CodeBlock({ inline, className, children, ...props }) {
  if (inline) {
    return (
      <code className="chat-md-code-inline" {...props}>
        {children}
      </code>
    );
  }

  return (
    <pre className="chat-md-pre">
      <code className={className ? `chat-md-code-block ${className}` : "chat-md-code-block"} {...props}>
        {children}
      </code>
    </pre>
  );
}

const markdownComponents = {
  p: ({ children }) => <p className="chat-md-p">{children}</p>,
  h1: ({ children }) => <h3 className="chat-md-heading chat-md-h1">{children}</h3>,
  h2: ({ children }) => <h4 className="chat-md-heading chat-md-h2">{children}</h4>,
  h3: ({ children }) => <h5 className="chat-md-heading chat-md-h3">{children}</h5>,
  h4: ({ children }) => <h6 className="chat-md-heading chat-md-h4">{children}</h6>,
  ul: ({ children }) => <ul className="chat-md-list chat-md-ul">{children}</ul>,
  ol: ({ children }) => <ol className="chat-md-list chat-md-ol">{children}</ol>,
  li: ({ children }) => <li className="chat-md-li">{children}</li>,
  strong: ({ children }) => <strong className="chat-md-strong">{children}</strong>,
  em: ({ children }) => <em className="chat-md-em">{children}</em>,
  blockquote: ({ children }) => <blockquote className="chat-md-blockquote">{children}</blockquote>,
  hr: () => <hr className="chat-md-hr" />,
  a: ({ href, children }) => (
    <a className="chat-md-link" href={href} target="_blank" rel="noreferrer">
      {children}
    </a>
  ),
  table: ({ children }) => (
    <div className="chat-md-table-wrap">
      <table className="chat-md-table">{children}</table>
    </div>
  ),
  thead: ({ children }) => <thead className="chat-md-thead">{children}</thead>,
  tbody: ({ children }) => <tbody className="chat-md-tbody">{children}</tbody>,
  tr: ({ children }) => <tr className="chat-md-tr">{children}</tr>,
  th: ({ children }) => <th className="chat-md-th">{children}</th>,
  td: ({ children }) => <td className="chat-md-td">{children}</td>,
  code: CodeBlock,
};

export default function ChatMarkdown({ content }) {
  if (!content?.trim()) {
    return null;
  }

  return (
    <div className="chat-markdown">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
        {content}
      </ReactMarkdown>
    </div>
  );
}
