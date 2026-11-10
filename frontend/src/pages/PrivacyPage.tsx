// Draft privacy notice v0.1 (docs/15-security-privacy-rai.md). To be reviewed before any launch.
export function PrivacyPage() {
  return (
    <main className="mx-auto max-w-2xl p-6">
      <h1 className="text-2xl font-semibold">Privacy Notice (draft v0.1)</h1>
      <div className="mt-4 space-y-3 text-sm leading-6 text-slate-700">
        <p>
          MeetWise turns meeting recordings and transcripts you upload into notes. We collect your
          email, your confirmation that you are 18 or older, and the meetings you upload.
        </p>
        <p>
          Audio is transcribed by AssemblyAI and analysed by Google Gemini (paid API; your content is
          not used to train their models). Files are kept in private storage that only your account
          can access.
        </p>
        <p>
          Audio is deleted 30 days after processing by default. Transcripts and notes stay until you
          delete the meeting. Only upload meetings whose participants know they are being recorded.
        </p>
      </div>
    </main>
  )
}
