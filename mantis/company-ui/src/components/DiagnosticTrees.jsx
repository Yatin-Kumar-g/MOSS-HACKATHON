import { useEffect, useState } from 'react';
import api, { errorMessage } from '../api/axios';

const template = JSON.stringify({
  root: 'status',
  nodes: {
    status: { type: 'question', text: 'Is the status light on?', options: { Yes: 'on', No: 'off' } },
    on: { type: 'leaf', diagnosis: 'The product has power.', action: 'Check the status light pattern.', reference: 'Replace with manual page and section' },
    off: { type: 'leaf', diagnosis: 'The product may be out of power.', action: 'Follow the charging instructions.', reference: 'Replace with manual page and section' },
  },
}, null, 2);

export default function DiagnosticTrees({ productId }) {
  const [trees, setTrees] = useState([]);
  const [symptom, setSymptom] = useState('');
  const [manual, setManual] = useState('');
  const [treeJson, setTreeJson] = useState(template);
  const [mode, setMode] = useState('manual');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const endpoint = `/products/${productId}/trees`;

  useEffect(() => {
    const controller = new AbortController();
    api.get(endpoint, { signal: controller.signal })
      .then(({ data }) => setTrees(data))
      .catch(err => { if (!controller.signal.aborted) setError(errorMessage(err, 'Could not load diagnostic trees.')); });
    return () => controller.abort();
  }, [endpoint]);

  async function save(event) {
    event.preventDefault();
    setError('');
    setNotice('');
    setBusy(true);
    try {
      const { data } = mode === 'manual'
        ? await api.post(endpoint, { symptom, tree: JSON.parse(treeJson) })
        : await api.post(`${endpoint}/generate`, { symptom, manual_text: manual });
      setTrees(current => [data, ...current]);
      setNotice('Draft saved. Review the questions and outcomes before publishing.');
      setSymptom('');
      setManual('');
    } catch (err) {
      setError(errorMessage(err, err instanceof SyntaxError ? 'The tree must be valid JSON.' : 'Could not save the diagnostic tree.'));
    } finally {
      setBusy(false);
    }
  }

  async function changeStatus(tree, status) {
    setError('');
    setNotice('');
    setBusy(true);
    try {
      await api.put(`${endpoint}/${tree.id}`, { status });
      const { data } = await api.get(endpoint);
      setTrees(data);
      setNotice(status === 'published' ? 'Tree published to customer chat.' : 'Tree archived.');
    } catch (err) {
      setError(errorMessage(err, 'Could not update the diagnostic tree.'));
    } finally {
      setBusy(false);
    }
  }

  function revise(tree) {
    setMode('manual');
    setSymptom(tree.symptom || '');
    try {
      setTreeJson(JSON.stringify(JSON.parse(tree.tree_json), null, 2));
    } catch {
      setTreeJson(tree.tree_json || template);
    }
    document.getElementById('tree-symptom')?.focus();
  }

  return (
    <section className="mt-6 rounded-2xl border border-violet-300/20 bg-white/[.04] p-5 text-slate-200" aria-labelledby="diagnostic-title">
      <h2 id="diagnostic-title" className="mb-3 text-xl font-bold">Diagnostic trees</h2>
      <p className="mb-4 text-sm text-slate-400">Published trees guide customers through questions and show a manual reference with each outcome.</p>
      <form onSubmit={save} className="space-y-3">
        <fieldset disabled={busy} className="space-y-3">
          <label className="block text-sm">Draft method
            <select className={fieldClass} value={mode} onChange={e => setMode(e.target.value)}>
              <option value="manual">Write or paste JSON</option>
              <option value="ai">Generate with Gemini</option>
            </select>
          </label>
          <label className="block text-sm">Customer symptom
            <input id="tree-symptom" className={fieldClass} value={symptom} onChange={e => setSymptom(e.target.value)} required minLength={3} maxLength={200} placeholder="Bluetooth pairing" />
          </label>
          {mode === 'manual' ? (
            <label className="block text-sm">Tree JSON
              <textarea className={fieldClass + ' font-mono'} rows={10} spellCheck={false} value={treeJson} onChange={e => setTreeJson(e.target.value)} required />
            </label>
          ) : (
            <label className="block text-sm">Manual excerpt (optional)
              <textarea className={fieldClass} rows={4} maxLength={24000} value={manual} onChange={e => setManual(e.target.value)} placeholder="Leave blank to search uploaded PDFs for this symptom." />
            </label>
          )}
          <button type="submit" className={buttonClass}>{busy ? 'Working…' : 'Save draft'}</button>
        </fieldset>
      </form>
      {error && <p className="mt-3 text-sm text-red-300" role="alert">{error}</p>}
      {notice && <p className="mt-3 text-sm text-emerald-300" role="status">{notice}</p>}
      <div className="mt-5 space-y-3">
        {trees.length === 0 && <p className="text-sm text-slate-400">No diagnostic trees yet.</p>}
        {trees.map(tree => (
          <article key={tree.id} className="rounded-xl border border-white/10 p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-semibold">{tree.symptom}</h3>
              <span className="text-sm capitalize text-violet-300">{tree.status} · v{tree.version}</span>
            </div>
            <details className="my-2 text-sm">
              <summary className="cursor-pointer text-slate-300">Review tree</summary>
              <pre className="mt-2 max-h-72 overflow-auto whitespace-pre-wrap break-words text-slate-400">{formatTree(tree.tree_json)}</pre>
            </details>
            <div className="flex flex-wrap gap-2">
              <button type="button" className={buttonClass} onClick={() => revise(tree)} disabled={busy}>Revise as draft</button>
              {tree.status === 'published' ? (
                <button type="button" className={buttonClass} onClick={() => changeStatus(tree, 'archived')} disabled={busy}>Archive</button>
              ) : (
                <button type="button" className={buttonClass} onClick={() => changeStatus(tree, 'published')} disabled={busy}>Publish</button>
              )}
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

function formatTree(value) {
  try {
    return JSON.stringify(JSON.parse(value), null, 2);
  } catch {
    return value;
  }
}

const fieldClass = 'mt-1 block w-full rounded-lg border border-violet-300/20 bg-[#111120] p-2 text-slate-200';
const buttonClass = 'rounded-lg border border-violet-300/30 bg-violet-600/30 px-3 py-2 text-sm text-violet-100 disabled:opacity-50';
