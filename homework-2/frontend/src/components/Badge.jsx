import { label } from '../options.js';

export function Badge({ value }) {
  return <span className={`badge badge-${value}`}>{label(value)}</span>;
}

export function Time({ value }) {
  return <time dateTime={value}>{new Date(value).toLocaleString()}</time>;
}
