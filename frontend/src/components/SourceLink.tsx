import { SOURCE_URL } from '../lib/legal'

/** AGPL-3.0 section 13: a visible way to get the source of the running version. */
export function SourceLink({ className }: { className: string }) {
  return (
    <a href={SOURCE_URL} target="_blank" rel="noopener noreferrer" className={className}>
      Source code (AGPL-3.0)
    </a>
  )
}
