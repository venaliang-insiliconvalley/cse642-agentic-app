import { useEffect, useRef, useState } from "react";

const sessionId = crypto.randomUUID();

export default function Ask() {
  const [prompt, setPrompt] = useState("What should I consider when planning a move to Silicon Valley?");
  const [answer, setAnswer] = useState("");
  const [status, setStatus] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(null);
  const source = useRef(null);

  useEffect(() => {
    fetch("/api/health").then((r) => r.json()).then(setStatus).catch(() => setStatus({ ok: false }));
    return () => source.current?.close();
  }, []);

  function ask() {
    source.current?.close();
    setAnswer("");
    setError("");
    setSaved(null);
    setBusy(true);
    const url = `/api/chat?session_id=${sessionId}&prompt=${encodeURIComponent(prompt)}`;
    const es = new EventSource(url);
    source.current = es;
    es.addEventListener("token", (e) => setAnswer((a) => a + e.data));
    es.addEventListener("done", (e) => { es.close(); setBusy(false); setSaved(JSON.parse(e.data).saved); });
    es.addEventListener("failure", (e) => { es.close(); setBusy(false); setError(e.data); });
    es.onerror = () => { es.close(); setBusy(false); setError("The request could not complete. The chat may be busy or its request limit reached. Try again later, or refresh the page."); };
  }

  return (
    <div className="page">
      <nav>
        <a href="/">← Home</a>
        <span>Vena · Chat preview</span>
      </nav>
      <h1>Ask a question</h1>
      <p>This chat does not yet search a CSTU knowledge base or verify current school information. Source-backed guidance is planned.</p>
      <p>Your question and recent conversation are sent to the AI provider. Questions and replies are stored for this preview. Do not include private documents or sensitive personal details.</p>
      <p role="status">{!status ? "Checking chat availability…" : !status.ok ? "Backend unavailable. Start the backend to use the chat." : status.llm === "live" ? `${status.provider === "openai" ? "OpenAI" : "OpenRouter"} · ${status.model} · Key configured. Send a question to test the connection.` : "Demo mode · Replies are samples, not answers to your question."}</p>
      <label htmlFor="chat-prompt">Your question</label>
      <textarea id="chat-prompt" value={prompt} onChange={(e) => setPrompt(e.target.value)} rows={3} maxLength={2000} />
      <button onClick={ask} disabled={busy || !prompt.trim() || !status?.ok}>{busy ? "Responding…" : "Ask"}</button>
      <p aria-live="polite" style={{ whiteSpace: "pre-wrap" }}>{answer}</p>
      {error && <p role="alert">{error}</p>}
      {status && (
        <p style={{ color: "#5d6a6e", fontSize: "0.9rem" }}>
          Backend: {status.ok ? "connected" : "not reachable"} · Database: {status.db ? "connected" : "unavailable"} · This reply saved: {saved === null ? "not yet" : saved ? "yes" : "no"} · Replies: {status.llm === "live" ? "model configured" : "sample (no API key)"}
        </p>
      )}
    </div>
  );
}
