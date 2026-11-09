import { Route, Routes } from 'react-router'

function Home() {
  return (
    <main className="mx-auto max-w-3xl p-6">
      <h1 className="text-2xl font-semibold">MeetWise</h1>
      <p className="mt-2 text-slate-600">Evidence-backed meeting notes.</p>
    </main>
  )
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
    </Routes>
  )
}
