import { useEffect, useRef, useState } from "react";

const PIPELINE_STEPS = [
  { key: "textract", label: "Extract text", icon: "📄" },
  { key: "clean_chunk", label: "Clean & chunk", icon: "✂️" },
  { key: "metadata", label: "Add metadata", icon: "🏷️" },
  { key: "embed", label: "Generate embeddings", icon: "🧠" },
  { key: "store_mongodb", label: "Store in MongoDB", icon: "💾" },
];

const ACCEPTED_TYPES = ".pdf,.docx,.png,.jpg,.jpeg,.tif,.tiff";

function formatFileSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatUploadedAt(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString();
}

async function readApiResponse(response) {
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return response.json();
  }

  const text = (await response.text()).trim();
  return { detail: text || `Request failed (${response.status})` };
}

export default function HrUpload({ token }) {
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [job, setJob] = useState(null);
  const [error, setError] = useState("");
  const [dragOver, setDragOver] = useState(false);
  const [documents, setDocuments] = useState([]);
  const [documentsLoading, setDocumentsLoading] = useState(true);
  const [documentsError, setDocumentsError] = useState("");
  const [downloadingKey, setDownloadingKey] = useState(null);
  const fileInputRef = useRef(null);

  const loadDocuments = async () => {
    setDocumentsError("");
    setDocumentsLoading(true);
    try {
      const response = await fetch("/api/policies/documents", {
        headers: { Authorization: `Bearer ${token}` },
      });
      const data = await readApiResponse(response);
      if (!response.ok) {
        setDocumentsError(
          typeof data.detail === "string" ? data.detail : "Failed to load uploaded documents"
        );
        return;
      }
      setDocuments(data.documents || []);
    } catch (err) {
      setDocumentsError(err.message);
    } finally {
      setDocumentsLoading(false);
    }
  };

  useEffect(() => {
    loadDocuments();
  }, [token]);

  useEffect(() => {
    if (job?.status === "completed") {
      loadDocuments();
    }
  }, [job?.status, token]);

  useEffect(() => {
    if (!job?.job_id || job.status === "completed" || job.status === "failed") {
      return;
    }

    const interval = setInterval(async () => {
      try {
        const response = await fetch(`/api/policies/jobs/${job.job_id}`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!response.ok) return;
        const data = await response.json();
        setJob(data);
      } catch {
        return;
      }
    }, 2000);

    return () => clearInterval(interval);
  }, [job?.job_id, job?.status, token]);

  function selectFile(nextFile) {
    setFile(nextFile || null);
    setError("");
  }

  function handleDrop(event) {
    event.preventDefault();
    setDragOver(false);
    const dropped = event.dataTransfer.files?.[0];
    if (dropped) selectFile(dropped);
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (!file) return;

    setError("");
    setUploading(true);
    setJob(null);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await fetch("/api/policies/upload", {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: formData,
      });
      const data = await readApiResponse(response);
      if (!response.ok) {
        setError(
          typeof data.detail === "string"
            ? data.detail
            : Array.isArray(data.detail)
              ? data.detail.map((item) => item.msg || item).join(", ")
              : "Upload failed"
        );
        return;
      }
      setJob(data);
      setFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      loadDocuments();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  }

  async function handleDownload(doc) {
    if (!doc?.s3_key) return;

    setDocumentsError("");
    setDownloadingKey(doc.s3_key);

    try {
      const response = await fetch("/api/policies/download-url", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ s3_key: doc.s3_key }),
      });
      const data = await readApiResponse(response);
      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string" ? data.detail : "Failed to generate download link"
        );
      }

      const link = document.createElement("a");
      link.href = data.url;
      link.download = data.filename || doc.filename || "document";
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    } catch (err) {
      setDocumentsError(err.message);
    } finally {
      setDownloadingKey(null);
    }
  }

  const completedSteps = job?.pipeline_steps || [];
  const progressPercent =
    job && PIPELINE_STEPS.length
      ? Math.round((completedSteps.length / PIPELINE_STEPS.length) * 100)
      : 0;

  return (
    <main className="hr-upload-page">
      <div className="hr-upload-shell">
        <header className="hr-upload-header">
          <div>
            <h1>Policy Upload</h1>
            <p></p>
            <p className="subtitle">Upload and ingest HR policy documents</p>
          </div>
        </header>

        <section className="card hr-upload-card hr-documents-card">
          <div className="hr-upload-card-head">
            <h2>Uploaded documents</h2>
            <p className="help-text">Policy files currently stored in S3.</p>
          </div>

          {documentsLoading && (
            <p className="help-text hr-documents-empty">Loading documents…</p>
          )}

          {!documentsLoading && documentsError && (
            <div className="alert alert-error" role="alert">
              {documentsError}
            </div>
          )}

          {!documentsLoading && !documentsError && documents.length === 0 && (
            <p className="help-text hr-documents-empty">No documents uploaded yet.</p>
          )}

          {!documentsLoading && documents.length > 0 && (
            <ul className="hr-documents-list">
              {documents.map((doc) => (
                <li key={doc.s3_key} className="hr-document-item">
                  <div className="hr-document-info">
                    <p className="hr-document-name">{doc.filename}</p>
                    <p className="hr-document-meta">
                      {doc.policy_id}
                      {doc.version ? ` · v${doc.version}` : ""}
                      {doc.size_bytes ? ` · ${formatFileSize(doc.size_bytes)}` : ""}
                      {doc.uploaded_at ? ` · ${formatUploadedAt(doc.uploaded_at)}` : ""}
                    </p>
                  </div>
                  <button
                    type="button"
                    className="hr-document-download"
                    onClick={() => handleDownload(doc)}
                    disabled={downloadingKey === doc.s3_key}
                  >
                    {downloadingKey === doc.s3_key ? "Preparing…" : "Download"}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="card hr-upload-card">
          <div className="hr-upload-card-head">
            <h2>Upload policy document</h2>
            <p className="help-text">
              PDF, Word, or image files are stored in S3, then processed through text extraction,
              chunking,
              metadata enrichment, Titan embeddings, and MongoDB vector storage.
            </p>
          </div>

          <form className="upload-form" onSubmit={handleSubmit}>
            <div
              className={`drop-zone ${dragOver ? "drop-zone-active" : ""} ${file ? "drop-zone-has-file" : ""}`}
              onDragOver={(e) => {
                e.preventDefault();
                setDragOver(true);
              }}
              onDragLeave={() => setDragOver(false)}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  fileInputRef.current?.click();
                }
              }}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept={ACCEPTED_TYPES}
                className="drop-zone-input"
                onChange={(e) => selectFile(e.target.files?.[0] || null)}
                required={!file}
              />

              {file ? (
                <div className="drop-zone-file">
                  <span className="drop-zone-file-icon">📎</span>
                  <div>
                    <p className="drop-zone-file-name">{file.name}</p>
                    <p className="drop-zone-file-meta">{formatFileSize(file.size)}</p>
                  </div>
                  <button
                    type="button"
                    className="drop-zone-clear"
                    onClick={(e) => {
                      e.stopPropagation();
                      selectFile(null);
                      if (fileInputRef.current) fileInputRef.current.value = "";
                    }}
                  >
                    Remove
                  </button>
                </div>
              ) : (
                <div className="drop-zone-empty">
                  <span className="drop-zone-icon">⬆️</span>
                  <p className="drop-zone-title">Drag & drop your file here</p>
                  <p className="drop-zone-hint">or click to browse · PDF, DOCX, PNG, JPG, TIFF</p>
                </div>
              )}
            </div>

            {error && (
              <div className="alert alert-error" role="alert">
                {error}
              </div>
            )}

            <button
              type="submit"
              className="login-button hr-upload-submit"
              disabled={uploading || !file}
            >
              {uploading ? (
                <>
                  <span className="spinner" aria-hidden="true" />
                  Uploading…
                </>
              ) : (
                "Upload & start ingestion"
              )}
            </button>
          </form>
        </section>

        {job && (
          <section className="card hr-status-card">
            <div className="hr-status-head">
              <div>
                <h2>Ingestion status</h2>
                <p className="help-text">
                  {job.policy_id || job.filename || "Policy document"}
                </p>
              </div>
              <span className={`status-badge status-${job.status}`}>{job.status}</span>
            </div>

            <div className="hr-status-meta">
              <div className="meta-item">
                <span className="meta-label">Job ID</span>
                <code className="meta-value">{job.job_id}</code>
              </div>
              {job.s3_key && (
                <div className="meta-item">
                  <span className="meta-label">S3 key</span>
                  <code className="meta-value">{job.s3_key}</code>
                </div>
              )}
              {job.chunk_count > 0 && (
                <div className="meta-item">
                  <span className="meta-label">Chunks indexed</span>
                  <span className="meta-value meta-value-strong">{job.chunk_count}</span>
                </div>
              )}
            </div>

            {(job.status === "processing" || job.status === "pending") && (
              <div className="progress-bar-wrap">
                <div className="progress-bar-track">
                  <div
                    className="progress-bar-fill"
                    style={{ width: `${progressPercent}%` }}
                  />
                </div>
                <span className="progress-bar-label">{progressPercent}% complete</span>
              </div>
            )}

            <ol className="pipeline-stepper">
              {PIPELINE_STEPS.map((step, index) => {
                const completed = completedSteps.includes(step.key);
                const active =
                  job.status === "processing" &&
                  !completed &&
                  index === completedSteps.length;
                const failed = job.status === "failed" && active;

                return (
                  <li
                    key={step.key}
                    className={`pipeline-step-item ${completed ? "done" : ""} ${active ? "active" : ""} ${failed ? "failed" : ""}`}
                  >
                    <div className="pipeline-step-marker">
                      {completed ? "✓" : active ? "…" : index + 1}
                    </div>
                    <div className="pipeline-step-body">
                      <span className="pipeline-step-icon">{step.icon}</span>
                      <span className="pipeline-step-label">{step.label}</span>
                    </div>
                  </li>
                );
              })}
            </ol>

            {job.status === "completed" && (
              <div className="alert alert-success" role="status">
                Policy ingested successfully and is ready for employee search.
              </div>
            )}

            {job.error && (
              <div className="alert alert-error" role="alert">
                {job.error}
              </div>
            )}
          </section>
        )}
      </div>
    </main>
  );
}
