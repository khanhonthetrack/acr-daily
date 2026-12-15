# Profile, rating and credits

PROFILE in the game (its PROFILE, CALENDAR, ACHIEVEMENTS, SHOP and CUSTOMIZE tabs) and the website's driver pages.

## Driver pages

Every driver has a page at `/d/<steamId>` (`/me` for your own), linked from every name on the timing sheets. It shows
the rating and world rank with their history, the licence held, career numbers (dailies, wins, podiums, best place,
kilometres, favourite car and rally, 1V1 record), the last 20 dailies, championships, cups and achievements.

On your own page you can set:

- **a name of your own**, shown everywhere instead of your Steam name: 3 to 20 characters, unique (compared without
  case, spaces or punctuation, so nobody can pose as someone else), one change a week;
- **a picture** instead of Steam's (cut to 256 × 256 in the browser);
- **a flag** (any country, or none), which the game's driver profile no longer overrides once picked;
- **your Twitch account**, which gives a purple name and badge to subscribers of ACR Daily's channel.

Your Steam id stays your identity. The admin can put a name or picture back to Steam's.

## Rating and ranking

A rating like iRacing's iRating, with everyone starting at 1500. Only the two official dailies count (and the matches
of the cups that started by the Mini Challenge of 22 November 2026; no cup since). 1V1s, events, ranked sessions,
REMIX and CODRIVER aren't rated: friends or a second account could farm them.

Each daily is rated once its day is over, as one race of everyone on its board: finishers by place, every DNF last
together. Each pair of drivers gives the chance one finishes ahead of the other from both ratings, and a driver's change
is (drivers beaten − expected − a small fudge) × 200 ÷ the field, the formula as the sim-racing community reconstructed
it. `/ranking` lists everyone with a rating, best first, and by country. Code: `server/src/rating.js`.

## Teams

`/teams` and `/t/<id>`. A team has a name, a coloured tag of 2 to 4 letters or digits shown next to its drivers' names
on the timing sheets and the live map, a captain and up to three managers. One team per driver, no limit on drivers.
The captain hands out the invite code, removes drivers, edits the team and can pass the captaincy on; if the captain
leaves, the longest-serving member takes over. Team names and tags can use Trackmania-style formatting (`$f00` for a
colour, `$o` bold, `$i` italic...). Team competitions are in [competitions.md](competitions.md#team-competitions).

## Achievements

Badges in the style of Steam's, in bronze, silver, gold and platinum: finishing and winning dailies, streaks of days,
distance driven, every rally, rain, snow, fog and dusk, clean runs, 1V1s and cups, official championships, rating
milestones, teams, Twitch support and more. Each shows when it was unlocked and how rare it is. Once unlocked it stays.
They're checked every 10 minutes. `server/src/achievements.js`.

## Credits

Points earned and spent inside ACR Daily, shown with a gold coin. They can only ever be earned: they can't be bought,
cashed out or given to another driver. That's deliberate, because credits that could be bought would make the wager
daily gambling. `server/src/credits.js`, `/credits` on the website.

| Earned | |
|---|---|
| Welcome | 50 on your first day |
| Daily bonus | 50 each day you open the app or the website |
| SS1 | 50 for finishing the free daily |
| Time trial | 50 per stage finished, once a week |
| REMIX | 50 for a finish |
| CODRIVER daily | 100 each for the driver and the co-driver |
| Winnings | SS2, the time trial's TT2 pot, 1V1 stakes, cup pots, and prizes on official cups and special events |

| Spent | |
|---|---|
| SS2 | A stake of 100 before your first run. The house puts in 100 too. After the day, the faster half (rounded up) get 200 back, the rest lose their stake, and whatever is left goes to the winner. If nobody finishes, stakes come back. |
| TT2 | An entry fee of 200. After the week, the top half of the board get their fee back plus a share of the others' fees, more for each place higher up. No time set: the fee comes back. |
| 1V1 | A stake of 0 to 1,000 each; the winner takes both. |
| Cups | An entry fee of up to 1,000, set by the cup's maker. |
| The shop | Looks, and a daily of your own (below). |

## The shop

- **Looks**: a colour for your name on the timing sheets and your dot on the live map, a badge next to your name, a
  frame round your picture on the live map. Bought once and kept; one of each worn at a time. Nothing in the shop
  changes a time.
- **A daily of your own**: for 10,000 credits, pick SS1's stage, car, weather and time of day for a date 2 to 60 days
  ahead. The card says who set it.

`server/src/shop.js`, the shop section of `/credits`.

## Inbox

Notices from ACR Daily (a challenge came in, a cup match is ready, a result, a report's status) and short one-to-one
messages between drivers (500 characters, 30 an hour). You can block a driver (no messages or challenges from them) or
report a message. Messages aren't end-to-end encrypted: they're kept as written for 180 days and the site's admins can
read them, which is how a report is checked. The inbox says so on the website and in the app. `server/src/social.js`.

## Calendar

PROFILE › CALENDAR lists every event you're in: championship rounds, rallies, 1V1s, cup matches and rounds, team
matches, ranked sessions, special events and custom events. Subscribe to it in Google Calendar, Outlook or Apple
Calendar in one click and it keeps itself up to date as you enter events and as their times change. It never shows an
event's stages.

The feed is a private address (`/cal/<token>.ics`) only you know. If you share it by mistake, NEW LINK makes another
and the old one stops working. On the website it's on your driver page (`/calendar` goes there).
`server/src/calendar.js`.
