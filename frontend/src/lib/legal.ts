// PRV-04: grievance contact (DPDP). Public values set per deployment (VITE_GRIEVANCE_*); until
// the owner sets them, the pages say the contact will be published before launch.
export const GRIEVANCE_NAME = import.meta.env.VITE_GRIEVANCE_NAME || ''
export const GRIEVANCE_EMAIL = import.meta.env.VITE_GRIEVANCE_EMAIL || ''
export const GRIEVANCE_PENDING = 'The grievance officer and contact address will be published here before launch.'

// AGPL-3.0 section 13: everyone who uses MeetWise over a network can get its source. A deployment
// that runs modified code must point VITE_SOURCE_URL at the source of that modified version.
export const SOURCE_URL = import.meta.env.VITE_SOURCE_URL || 'https://github.com/Breaktroughf1/meetwise'
