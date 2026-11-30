import { label as toLabel } from '../options.js';

/** A labelled control with its error. `children` receives the attributes of the control. */
export function Field({ id, label, error, hint, required = false, className = '', children }) {
  const notes = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ');
  return (
    <div className={`field ${className}`}>
      <label htmlFor={id}>
        {label}
        {required && <span aria-hidden="true"> *</span>}
      </label>
      {children({
        id,
        name: id,
        'aria-invalid': error ? true : undefined,
        'aria-required': required || undefined,
        'aria-describedby': notes || undefined,
      })}
      {hint && (
        <p id={`${id}-hint`} className="hint">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="error">
          {error}
        </p>
      )}
    </div>
  );
}

/** `empty` is the text of the option for no value; without it there is no such option. */
export function Select({ values, empty, ...props }) {
  return (
    <select {...props}>
      {empty && <option value="">{empty}</option>}
      {values.map((value) => (
        <option key={value} value={value}>
          {toLabel(value)}
        </option>
      ))}
    </select>
  );
}
