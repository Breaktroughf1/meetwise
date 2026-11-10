import { config } from 'zod'

// Zod v4 probes for `new Function` to JIT-compile parsers. Our CSP forbids eval and enforces
// Trusted Types (audit R-5), so turn the probe off instead of triggering a CSP violation.
config({ jitless: true })
