// PRV-04: grievance contact (DPDP). Public values set per deployment (VITE_GRIEVANCE_*); until
// the owner sets them, the pages say the contact will be published before launch.
export const GRIEVANCE_NAME = import.meta.env.VITE_GRIEVANCE_NAME || ''
export const GRIEVANCE_EMAIL = import.meta.env.VITE_GRIEVANCE_EMAIL || ''
export const GRIEVANCE_PENDING = 'The grievance officer and contact address will be published here before launch.'
