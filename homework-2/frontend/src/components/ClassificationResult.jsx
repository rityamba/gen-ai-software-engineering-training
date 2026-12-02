import { label, percent } from '../options.js';
import { Time } from './Badge.jsx';

/** The suggestion of the rules. The ticket's own category and priority are in force (D26). */
export function ClassificationResult({ classification }) {
  if (!classification) return <p>This ticket has not been classified.</p>;

  const { category, priority, confidence, reasoning, keywords_found: keywords } = classification;
  const manual = classification.source === 'manual';
  return (
    <>
      <p>
        {manual ? (
          <>
            <span className="badge badge-manual">Manual</span> Category or priority was set by an
            agent on <Time value={classification.overridden_at} />.
          </>
        ) : (
          <>
            <span className="badge">Automatic</span> The rules suggested these values.
          </>
        )}
      </p>
      <dl className="facts">
        <dt>Suggested category</dt>
        <dd>{category ? label(category) : 'None'}</dd>
        <dt>Suggested priority</dt>
        <dd>{priority ? label(priority) : 'None'}</dd>
        <dt>Confidence</dt>
        <dd>
          <meter min="0" max="1" value={confidence} aria-label="Confidence" /> {percent(confidence)}
        </dd>
        <dt>Reasoning</dt>
        <dd>{reasoning}</dd>
        <dt>Keywords found</dt>
        <dd>{keywords.length ? keywords.join(', ') : 'None'}</dd>
        {classification.classified_at && (
          <>
            <dt>Classified</dt>
            <dd>
              <Time value={classification.classified_at} />
            </dd>
          </>
        )}
      </dl>
    </>
  );
}
