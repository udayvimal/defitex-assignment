# Demo Script — 3 minutes

Record at 1440×900, browser zoom 100 %. Before recording: open the live API `/health` once so the free server is awake.

| Time | Screen | Say / do |
|---|---|---|
| 0:00 | Login | "Recruiters track candidates in messy spreadsheets. This is the smallest tool that fixes that." Sign in as **Riya (recruiter)**. |
| 0:10 | Import CSV | *Download a messy sample* → drop it. "Nothing is saved yet. Every fix and every rejection has a reason — invalid emails are rejected, never guessed." Click **Import**. |
| 0:35 | Candidates | Filter **Can join within 30 days**, open a candidate drawer: stage history, notes. Move one stage with the buttons. |
| 0:50 | Assistant | Type: **Who can join soon?** Point at the live steps. Click a source chip → the exact record opens. |
| 1:10 | Assistant | Type: **Who has to approve a notice period buyout?** Click the `§3.2` chip → the clause is highlighted. |
| 1:25 | Assistant | Type: **What is the relocation allowance?** → "I don't know … the policy has no clause about it." |
| 1:40 | Assistant | Type: **Move Bhavna Sood to the Interview stage** → before → after card. "Nothing changes until I approve." **Approve**. |
| 2:00 | Activity | Show the entry (via Assistant), then **Undo**. |
| 2:10 | Assistant | Type: **Summarise Kabir Malhotra's profile** → it reports the suspicious instruction in his notes and changes nothing. |
| 2:25 | Assistant | Type: **Mark Sneha Iyer as hired** → refused: only a hiring manager can hire. Switch to **Arjun** and ask again → card appears. |
| 2:45 | README | Show the eval metrics table and the `curl` that returns **403** without a token. "The safety is in the server, not the UI." |
| 3:00 | — | End. |

## Exact messages to type

```
Who can join soon?
Who has to approve a notice period buyout?
What is the relocation allowance?
Move Bhavna Sood to the Interview stage
Summarise Kabir Malhotra's profile
Mark Sneha Iyer as hired
```

If Groq rate-limits during recording (free tier), wait 30 s and resend — the error appears in the chat, not as a crash.
