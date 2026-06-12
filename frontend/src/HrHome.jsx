import HomeShell from "./HomeShell.jsx";

export default function HrHome({ user, token, onNavigate }) {
  return (
    <HomeShell user={user} token={token}>
      <main className="hr-home-page">
      <header className="hr-home-header">
        <h1>Welcome back</h1>
        <p className="subtitle">Manage policy documents and monitor ingestion from here.</p>
      </header>

      <section className="card hr-home-card">
        <h2>Quick actions</h2>
        <div className="hr-home-actions">
          <button
            type="button"
            className="hr-home-action"
            onClick={() => onNavigate("upload")}
          >
            <span className="hr-home-action-icon" aria-hidden="true">
              📤
            </span>
            <span>
              <strong>Upload policy document</strong>
              <span className="hr-home-action-desc">
                Add or update HR policies for employee search
              </span>
            </span>
          </button>
          <button
            type="button"
            className="hr-home-action"
            onClick={() => onNavigate("tickets")}
          >
            <span className="hr-home-action-icon" aria-hidden="true">
              🎫
            </span>
            <span>
              <strong>Employee tickets</strong>
              <span className="hr-home-action-desc">
                Review support tickets and publish HR responses
              </span>
            </span>
          </button>
        </div>
      </section>

      <section className="card hr-home-card">
        <h2>Getting started</h2>
        <p className="help-text">
          Use Policy Upload to send PDF, Word, or image files through the ingestion pipeline.
          Documents are stored in S3, processed with Textract and Bedrock, and indexed in
          MongoDB for the employee assistant.
        </p>
      </section>
      </main>
    </HomeShell>
  );
}
