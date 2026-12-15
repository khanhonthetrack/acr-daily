# Voice messages

The post-race interview after a daily or a ranked stage lets you record a short voice message for TV (the app's words:
"Record your impressions for TV"). This page says what happens to it.

## Recording

- It uses the microphone picked in SETTINGS › Microphone, at its level there.
- 20 seconds at most. LISTEN AS TEAM RADIO plays it back the way TV will; DELETE throws it away.
- It stays on your PC (`%APPDATA%\ACR Daily\interview`) until you press SEND. Nothing leaves your PC before that.

## Where it's played

- A daily's message plays on TV for everyone watching that daily, as team radio: Jimmie, the reporter at the stage,
  introduces it, and a card shows your name, flag, team and the daily.
- A ranked stage's message plays on ranked TV for everyone watching that session, the same way.
- If you watch TV within 10 minutes of sending yours, it's played to you first.
- The INTERVIEWS tab under WATCH plays the day's messages once you've driven that daily.
- The admin can hide a message, and it's never played again.

## When it's deleted

| Message on | Deleted |
|---|---|
| A daily | As soon as the daily is over (midnight UTC): refused and no longer served from then, and removed from the server within 5 minutes. |
| A time trial stage | When its week is over. |
| Anything else (a ranked stage) | Three days after it was sent. |

Apps that played a message keep a team-radio copy in `%APPDATA%\ACR Daily\commentary-radio`, overwritten as new ones
come in. Server code: `server/src/comments.js`.

## Be friendly

Everyone watching hears it. Insults, hate and anything you wouldn't say on a live broadcast get the message hidden, and
can get the account banned.
