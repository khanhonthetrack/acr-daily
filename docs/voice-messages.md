# Voice messages (the post-race interview)

After a daily or a ranked stage, the app's POST-RACE INTERVIEW is one window with three steps, one after
the other: 1 OF 3 a question (NEXT), 2 OF 3 a voice message (NEXT, recorded or not), 3 OF 3 a line of text (SEND).
Every driver of the same daily (or the same ranked stage) gets the same question, so TV's poll adds them up.
After any other event's stage there is only the line of text. This page says what happens to the voice message. The
app's voice step only says "Record your impressions for TV".

Over the stage the interview sits top left, under the timer. The comment key (F9, or the one picked in SETTINGS › Timer
› Keys in the game; a wheel's COMMENT button too) records or stops the voice message, or, on the text tab, opens the box
to type in.

## Recording

- The microphone is the one picked in SETTINGS › Microphone (the same one CODRIVER uses), at its volume.
- 20 seconds at most. LISTEN AS TEAM RADIO plays it back the way TV will. DELETE throws it away.
- It is kept on your PC (`%APPDATA%\ACR Daily\interview`) until it is sent, and nothing leaves your PC before you press
  SEND.

## Where it is played

- On ACR DAILY TV, for everyone watching that daily, as team radio: Jimmie, the reporter at the stage, introduces it, and
  the card shows your name, flag, team and the daily.
- A ranked stage's: on RANKED TV, for everyone watching that stage, the same way.
- If you watch TV within 10 minutes of sending it, yours is played to you first.
- A message can be hidden by the admin (`/api/admin/comments`): it is then never played again.

## When it is deleted

The server code is `server/src/comments.js` (`COMMENT_VOICE`, `voiceCleanup`):

| Message on | Deleted |
| --- | --- |
| A daily | As soon as the daily is over (midnight UTC). It is refused and no longer served from then, and removed by the cron within 5 minutes. |
| A time trial stage | When its week is over. |
| A ranked stage | Three days after it was sent. |

Apps that played it keep a team-radio copy in `%APPDATA%\ACR Daily\commentary-radio` (overwritten as new messages come).

## Be friendly

Everyone watching hears it. Insults, hate and anything you wouldn't say on a live broadcast get the message hidden and
can get the account banned.
