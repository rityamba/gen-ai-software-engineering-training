// Mirrors FR-5. The server remains the authority: nothing here may be stricter than its rules.

export const MAX_TAGS = 50;
export const MAX_FILE_BYTES = 5 * 1024 * 1024;
export const FILE_EXTENSIONS = ['.csv', '.json', '.xml'];

const EMAIL_LENGTH = 254;
// Characters beyond ASCII are left to the server, except spaces and invisible ones.
const LOCAL_ATOM = /^[\w!#$%&'*+\-/=?^`{|}~\u0080-\u{10FFFF}]+$/u;
const INVISIBLE = /[\p{White_Space}\p{Cc}\p{Cs}]/u;
const ASCII_LABEL = /^(?!(?!xn)..--)[a-z\d](?:[a-z\d-]{0,61}[a-z\d])?$/i;
// The server also takes the dots of other scripts.
const DOT = /[.。．｡]/u;
const RESERVED = ['arpa', 'invalid', 'local', 'localhost', 'onion', 'test'];

// The server trims exactly these characters; String.trim() differs in a few.
const SURROUNDING_SPACE = /^\p{White_Space}+|\p{White_Space}+$/gu;

export const trim = (text) => text.replace(SURROUNDING_SPACE, '');

// Characters, not UTF-16 units: an emoji counts once, as on the server.
export const length = (text) => [...text].length;

function isEmail(text) {
  const parts = text.split('@');
  if (parts.length !== 2 || INVISIBLE.test(text) || length(text) > EMAIL_LENGTH) return false;
  const [local, domain] = parts;
  if (!local.split('.').every((atom) => LOCAL_ATOM.test(atom))) return false;

  const labels = domain.toLowerCase().split(DOT);
  if (labels.length < 2 || RESERVED.includes(labels.at(-1))) return false;
  const isAscii = (text) => /^[\0-\x7f]*$/.test(text);
  if (!isAscii(domain)) return labels.every((name) => !isAscii(name) || ASCII_LABEL.test(name));
  return labels.every((name) => ASCII_LABEL.test(name)) && /[a-z]$/.test(domain.toLowerCase());
}

const RULES = {
  customer_id: { required: true },
  customer_name: { required: true },
  customer_email: { required: true },
  subject: { required: true, max: 200 },
  description: { required: true, min: 10, max: 2000 },
  assigned_to: {},
  browser: {},
};

function textProblem(field, value) {
  const { required, min, max } = RULES[field];
  const text = trim(value);
  if (!text) return required ? 'This field is required' : null;
  if (!text.isWellFormed()) return 'Must be valid text';
  if (field === 'customer_email' && !isEmail(text)) return 'Must be a valid email address';
  if (min && length(text) < min) return `Must have at least ${min} characters`;
  if (max && length(text) > max) return `Must have at most ${max} characters`;
  return null;
}

/** One tag per line; blank lines are skipped (D39). */
export const parseTags = (text) => text.split('\n').map(trim).filter(Boolean);

function tagsProblem(text) {
  const tags = parseTags(text);
  if (tags.length > MAX_TAGS) return `Must have at most ${MAX_TAGS} tags`;
  return tags.every((tag) => tag.isWellFormed()) ? null : 'Must be valid text';
}

/** Message by field, for the fields that have a problem. */
export function validateTicket(values) {
  const problems = Object.keys(RULES).map((field) => [field, textProblem(field, values[field])]);
  problems.push(['tags', tagsProblem(values.tags)]);
  return Object.fromEntries(problems.filter(([, message]) => message));
}

export function fileProblem(file) {
  if (!file) return 'Choose a file';
  // The server reports the size first (D28).
  if (file.size > MAX_FILE_BYTES) return 'Too large: the limit is 5 MB';
  const name = file.name.toLowerCase();
  if (!FILE_EXTENSIONS.some((extension) => name.endsWith(extension))) {
    return 'Unsupported format: use a .csv, .json or .xml file';
  }
  return null;
}
