"""Canned LLM output for automated tests and sample onboarding (backend/app/samples/sprint-planning.txt).

Mirrors the reference notes at the bottom of the fixture. Quotes are verbatim from the script;
relative dates are left as words for the date resolver, exactly as the real prompt requires.
"""


def demo_notes() -> dict[str, object]:
    return {
        "overview": (
            "The team met to lock the technology stack, split this week's work and plan the "
            "supervisor review. They agreed on FastAPI with React and Vite, chose Supabase over "
            "Firebase, set a 30-minute recording cap for the demo and will demo the "
            "upload-to-notes flow on Saturday. Ravi owns the API spec and the Supabase setup; "
            "Anita owns the wireframes; the slides update still needs an owner."
        ),
        "key_points": [
            {
                "topic": "Technology stack",
                "points": [
                    "FastAPI for the backend because the team knows Python.",
                    "React with Vite for the frontend.",
                    "Supabase chosen for Postgres, auth and storage; Firebase was not adopted.",
                ],
            },
            {
                "topic": "Work split for the week",
                "points": [
                    "Ravi writes the API spec and sets up the Supabase project.",
                    "Anita creates the dashboard and meeting-page wireframes.",
                    "Updating the project slides has no owner yet.",
                ],
            },
            {
                "topic": "Supervisor review",
                "points": [
                    "Demo of the upload-to-notes flow on Saturday the fourteenth.",
                    "Recordings capped at thirty minutes for the demo.",
                ],
            },
        ],
        "decisions": [
            {
                "decision": "Use FastAPI for the backend and React with Vite for the frontend.",
                "evidence": "Okay, so we're agreed: FastAPI for the backend and React with Vite "
                "for the frontend. That's decided.",
                "segment_idx": 3,
            },
            {
                "decision": "Use Supabase (not Firebase) for database, auth and storage.",
                "evidence": "We'll use Supabase, since it gives us Postgres, auth and storage in "
                "one place. Final answer: Supabase.",
                "segment_idx": 6,
            },
            {
                "decision": "Demo the upload-to-notes flow to the supervisor on Saturday the "
                "fourteenth.",
                "evidence": "For the supervisor review, we'll demo the upload-to-notes flow on "
                "Saturday the fourteenth.",
                "segment_idx": 18,
            },
            {
                "decision": "Cap recordings at thirty minutes for the demo.",
                "evidence": "Let's cap it at thirty minutes for the demo.",
                "segment_idx": 22,
            },
        ],
        "action_items": [
            {
                "task": "Write the API spec for the upload and meeting endpoints",
                "owner": "Ravi",
                "due_date": None,
                "due_date_text": "by Friday",
                "evidence": "Yes, I'll send the API spec by Friday.",
                "segment_idx": 9,
                "confidence": "high",
                "needs_review": False,
            },
            {
                "task": "Create the wireframes for the dashboard and the meeting page",
                "owner": "Anita",
                "due_date": None,
                "due_date_text": "next week sometime",
                "evidence": "Sure, I'll do the wireframes. Probably next week sometime.",
                "segment_idx": 11,
                "confidence": "medium",
                "needs_review": True,
            },
            {
                "task": "Update the project slides with the new architecture diagram",
                "owner": None,
                "due_date": None,
                "due_date_text": None,
                "evidence": "Also, someone should update the project slides with the new "
                "architecture diagram.",
                "segment_idx": 12,
                "confidence": "medium",
                "needs_review": True,
            },
            {
                "task": "Set up the Supabase project and invite the team",
                "owner": "Ravi",
                "due_date": None,
                "due_date_text": "tomorrow",
                "evidence": "Okay, I'll set up Supabase tomorrow.",
                "segment_idx": 16,
                "confidence": "high",
                "needs_review": False,
            },
        ],
        "open_questions": ["Does the supervisor want a written report template as well?"],
    }
