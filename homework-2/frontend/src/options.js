// The values of the specification's ticket model.

export const CATEGORIES = [
  'account_access',
  'technical_issue',
  'billing_question',
  'feature_request',
  'bug_report',
  'other',
];
export const PRIORITIES = ['urgent', 'high', 'medium', 'low'];
export const STATUSES = ['new', 'in_progress', 'waiting_customer', 'resolved', 'closed'];
export const DEVICE_TYPES = ['desktop', 'mobile', 'tablet'];

export function label(value) {
  const text = value.replaceAll('_', ' ');
  return text[0].toUpperCase() + text.slice(1);
}

export const percent = (confidence) => `${Math.round(confidence * 100)}%`;
