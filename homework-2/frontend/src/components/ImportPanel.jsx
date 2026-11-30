import { useState } from 'react';

import { importTickets } from '../api/client.js';
import { useAlive } from '../hooks.js';
import { FILE_EXTENSIONS, fileProblem } from '../validation.js';
import { Field } from './Field.jsx';
import { Loading } from './LoadState.jsx';
import { ShowMore } from './ShowMore.jsx';

export function ImportPanel({ notify, onShowTickets }) {
  const [file, setFile] = useState(null);
  const [autoClassify, setAutoClassify] = useState(false);
  const [problem, setProblem] = useState(null);
  const [summary, setSummary] = useState(null);
  const [busy, setBusy] = useState(false);
  const alive = useAlive();

  function reject(message) {
    setProblem(message);
    notify('error', `Nothing was imported. ${message}`);
  }

  function choose(event) {
    setFile(event.target.files[0] ?? null);
    setProblem(null);
  }

  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    setSummary(null);
    setProblem(null);
    const found = fileProblem(file);
    if (found) {
      reject(found);
      document.getElementById('import-file').focus();
      return;
    }

    setBusy(true);
    try {
      // Read first: fetch reports a file that was changed on disk as a network failure.
      const content = await file.arrayBuffer().catch(() => null);
      if (!content) {
        reject('The file could not be read. Choose it again.');
        return;
      }
      const result = await importTickets(file.name, new Blob([content]), autoClassify);
      if (alive.current) setSummary(result);
      notify(
        result.failed ? 'error' : 'success',
        `Imported ${result.successful} of ${result.total} tickets.` +
          (result.failed ? ` ${result.failed} failed.` : ''),
      );
    } catch (failure) {
      const messages = (failure.details ?? []).map(({ message }) => message);
      // Only a rejection proves that nothing was imported.
      if (failure.status >= 400 && failure.status < 500) reject([failure.message, ...messages].join(' — '));
      else notify('error', failure.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="import-title">
      <h1 id="import-title">Import tickets</h1>
      <form onSubmit={submit} noValidate aria-labelledby="import-title">
        <Field
          id="import-file"
          label="File"
          hint="CSV, JSON or XML, up to 5 MB and 10,000 records"
          error={problem}
          required
        >
          {(control) => (
            <input
              {...control}
              type="file"
              accept={FILE_EXTENSIONS.join(',')}
              onChange={choose}
              disabled={busy}
            />
          )}
        </Field>
        <label className="check">
          <input
            type="checkbox"
            checked={autoClassify}
            onChange={(event) => setAutoClassify(event.target.checked)}
          />{' '}
          Classify automatically; categories and priorities in the file are kept
        </label>
        <div className="actions">
          <button type="submit" className="primary" disabled={busy}>
            {busy ? 'Importing…' : 'Import'}
          </button>
        </div>
      </form>
      {busy && <Loading>Importing…</Loading>}
      {summary && <Summary summary={summary} onShowTickets={onShowTickets} />}
    </section>
  );
}

function Summary({ summary, onShowTickets }) {
  return (
    <section aria-labelledby="summary-title">
      <h2 id="summary-title">Result</h2>
      <dl className="totals">
        <div>
          <dt>Total</dt>
          <dd>{summary.total}</dd>
        </div>
        <div>
          <dt>Successful</dt>
          <dd>{summary.successful}</dd>
        </div>
        <div>
          <dt>Failed</dt>
          <dd>{summary.failed}</dd>
        </div>
      </dl>
      {summary.failed > 0 && (
        <>
          <h3>Failed records</h3>
          <ShowMore items={summary.errors}>
            {(visible) => (
              <ul className="failures">
                {visible.map(({ record, details }) => (
                  <li key={record}>
                    <strong>Record {record}</strong>
                    <ul>
                      {details.map(({ field, message }, index) => (
                        <li key={index}>
                          <code>{field}</code>: {message}
                        </li>
                      ))}
                    </ul>
                  </li>
                ))}
              </ul>
            )}
          </ShowMore>
        </>
      )}
      <button type="button" onClick={onShowTickets}>
        Show all tickets
      </button>
    </section>
  );
}
