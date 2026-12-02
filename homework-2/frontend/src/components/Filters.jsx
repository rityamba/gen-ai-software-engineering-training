import { CATEGORIES, PRIORITIES, STATUSES } from '../options.js';
import { Field, Select } from './Field.jsx';

const FILTERS = [
  ['category', 'Category', CATEGORIES],
  ['priority', 'Priority', PRIORITIES],
  ['status', 'Status', STATUSES],
];

export function Filters({ filters, onChange }) {
  return (
    <div className="filters" role="search" aria-label="Filter tickets">
      {FILTERS.map(([name, label, values]) => (
        <Field key={name} id={`filter-${name}`} label={label}>
          {(control) => (
            <Select
              {...control}
              values={values}
              empty="All"
              value={filters[name]}
              onChange={(event) => onChange({ ...filters, [name]: event.target.value })}
            />
          )}
        </Field>
      ))}
    </div>
  );
}
