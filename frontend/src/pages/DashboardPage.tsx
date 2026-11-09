import { Link } from 'react-router'

export function DashboardPage() {
  return (
    <section aria-labelledby="dash-title">
      <h1 id="dash-title" className="text-2xl font-semibold">
        Dashboard
      </h1>
      <div className="mt-6 rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
        <p className="text-slate-600">No meetings yet.</p>
        <Link
          to="/meetings/new"
          className="mt-4 inline-block rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
        >
          Upload your first meeting
        </Link>
      </div>
    </section>
  )
}
