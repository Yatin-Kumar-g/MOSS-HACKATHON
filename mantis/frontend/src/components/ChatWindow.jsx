import { useEffect, useRef, useState } from 'react';
import api, { documentUrl, errorMessage } from '../api/axios';

export default function ChatWindow({ productId }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [session, setSession] = useState(null);
  const [symptoms, setSymptoms] = useState([]);
  const [error, setError] = useState('');
  const inputRef = useRef(null);
  const transcriptRef = useRef(null);
  const latest = messages.at(-1);
  const choices = messages.length ? latest?.options || [] : symptoms;

  useEffect(() => {
    const controller = new AbortController();
    api.get(`/chat/${productId}/symptoms`, { signal: controller.signal })
      .then(({ data }) => setSymptoms(data))
      .catch(() => {});
    return () => controller.abort();
  }, [productId]);

  useEffect(() => {
    const transcript = transcriptRef.current;
    transcript?.scrollTo({ top: transcript.scrollHeight, behavior: 'smooth' });
  }, [messages, loading]);

  async function send(message) {
    const text = message.trim();
    if (!text || loading) return;
    setInput('');
    setError('');
    setLoading(true);
    setMessages(current => [...current, { role: 'user', content: text }]);

    try {
      const { data } = await api.post(`/chat/${productId}`, {
        message: text,
        session_id: session?.id,
        session_token: session?.token,
      });
      setSession({ id: data.session_id, token: data.session_token });
      setMessages(current => [...current, {
        role: 'assistant',
        content: data.response,
        options: data.options,
        sources: data.sources,
        media: data.media_url,
      }]);
    } catch (err) {
      setMessages(current => current.slice(0, -1));
      setInput(text);
      setError(errorMessage(err, 'The assistant is unavailable. Try sending your message again.'));
    } finally {
      setLoading(false);
    }
  }

  function reset() {
    setMessages([]);
    setInput('');
    setError('');
    setSession(null);
    inputRef.current?.focus();
  }

  return (
    <section className="flex h-[560px] min-w-0 flex-col overflow-hidden rounded-2xl border border-violet-300/20 bg-white/[.03]" aria-labelledby="chat-title">
      <header className="flex items-center justify-between gap-3 border-b border-violet-300/20 bg-violet-500/10 px-4 py-3">
        <div>
          <h2 id="chat-title" className="font-bold text-slate-100">Mantis Support</h2>
          <p className="text-xs text-slate-400">Guided troubleshooting and manual search</p>
        </div>
        {messages.length > 0 && (
          <button type="button" className="rounded-lg border border-violet-300/30 px-3 py-1.5 text-xs text-violet-200 disabled:opacity-50" disabled={loading} onClick={reset}>
            New chat
          </button>
        )}
      </header>
      <div ref={transcriptRef} role="log" aria-label="Support conversation" className="flex flex-1 flex-col gap-3 overflow-y-auto p-4">
        {!messages.length && (
          <p className="max-w-[90%] self-start rounded-xl bg-white/[.06] p-3 text-sm leading-relaxed text-slate-200">
            Describe what’s happening with your product or pick a guided walkthrough below.
          </p>
        )}
        {messages.map((message, index) => (
          <div key={index} className={`max-w-[92%] break-words rounded-xl p-3 text-sm leading-relaxed ${message.role === 'user' ? 'self-end bg-violet-700 text-white' : 'self-start bg-white/[.06] text-slate-200'}`}>
            <p className="whitespace-pre-wrap">{message.content}</p>
            {message.sources?.length > 0 && (
              <ul className="mt-2 space-y-1">
                {message.sources.map(source => (
                  <li key={`${source.file_path}-${source.page}`}>
                    <a className="text-violet-300 underline" href={documentUrl(source, source.page)} target="_blank" rel="noopener noreferrer">
                      {source.name} · page {source.page}
                    </a>
                  </li>
                ))}
              </ul>
            )}
            {message.media && (
              <a className="mt-2 block text-violet-300 underline" href={documentUrl({ external_url: message.media })} target="_blank" rel="noopener noreferrer">Open support media</a>
            )}
          </div>
        ))}
        {loading && <p className="text-sm text-slate-400">Checking support materials…</p>}
      </div>
      <div className="space-y-2 border-t border-violet-300/20 p-3">
        {!loading && choices.length > 0 && (
          <div className="flex max-h-28 flex-wrap gap-2 overflow-y-auto" aria-label="Suggested replies">
            {choices.map(choice => (
              <button key={choice} type="button" className="rounded-lg border border-violet-300/30 px-3 py-1.5 text-sm text-violet-200 hover:bg-violet-400/20" onClick={() => send(choice)}>
                {choice}
              </button>
            ))}
          </div>
        )}
        {error && <p className="text-sm text-red-300" role="alert">{error}</p>}
        <form className="flex gap-2" onSubmit={event => { event.preventDefault(); send(input); }}>
          <input ref={inputRef} id="chat-input" aria-label="Describe your issue" className="min-w-0 flex-1 rounded-lg border border-violet-300/20 bg-white/[.04] px-3 py-2 text-sm text-white"
            value={input} onChange={event => setInput(event.target.value)} maxLength={2000} placeholder="Describe your issue…" disabled={loading} />
          <button type="submit" className="rounded-lg bg-violet-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50" disabled={loading || !input.trim()}>
            Send
          </button>
        </form>
      </div>
    </section>
  );
}
