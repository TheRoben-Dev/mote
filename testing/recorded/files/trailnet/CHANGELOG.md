# Changelog

All notable changes to TrailNet. Versions follow [semantic versioning](https://semver.org).

## Unreleased

- A new icon: a potion. If TrailNet is on your home screen, remove it and add it again to see it there.

## 0.8.0 (2026-12-23)

- 281 new guides: Star Rail now has 160, and Zenless Zone Zero 129. There's one for nearly every character and agent, and others on
  combat, gear, teams, bosses, endgame and what to spend your daily energy on. All are drafts: written by AI from the games' own
  texts and tables, with their sources listed, and not reviewed by a person yet.
- Guides has search, topics and portraits, and remembers where you were when you go back. Guides beyond your progress are counted at the
  end and not listed one by one.

## 0.7.0 (2026-12-23)

- Lore: the games' own texts, for reading slowly. About 1,000 books, letters, archive entries and character stories from Honkai: Star
  Rail, and about 250 agent files, Hollow manual pages, films and letters from Zenless Zone Zero. Your server downloads them with the
  next sync. Five short introductions for Zenless are written by AI, and marked as drafts.
- A text opens once you've finished the part of the main story it belongs to. What can't be placed in the story isn't shown at all.
- Mark texts as finished to keep your place on every device. They work offline, and search finds them by title and subject.
- Achievements, a new page for every game, with an overview on the start page.
- Red Dead Redemption 2: connect your public Steam profile once, and your achievements fill in by themselves and stay up to date. No login. A
  profile you entered under Sync before is used right away.
- Honkai: Star Rail and Zenless Zone Zero don't publish which achievements you have, so you tick those yourself, one by one or a whole group at once.
- You can tick any achievement by hand. Steam never removes your ticks.
- Achievements that would give the story away stay hidden, and so do the ones Star Rail itself keeps secret.
- Games with many pages show More instead of the full row on windows narrower than about 1200 pixels.

## 0.6.0 (2026-12-23)

- Red Dead Redemption 2, the first game with a map instead of builds. It needs no pictures, and its first sync takes seconds.
- Map: dinosaur bones, dreamcatchers, rock carvings, legendary animals and fish, orchids, chests and more. Filter them, tick them off
  and let the map find the nearest one left. It works by touch, mouse or keyboard, offline, and there's a list with the same things.
- Checklist: all goals the game counts for 100%. What you tick on the map and under Wildlife counts along.
- Wildlife: where 143 animals, birds, fish and plants live, and the best places to look.
- Sync: read your public Steam achievements, or the name of a PC save, to set your story progress. No login, and the save stays on
  your computer.
- Graves, the south-west of the map and later places and missions stay hidden until you've reached them.

## 0.5.0 (2026-12-23)

- The bar at the bottom on phones no longer scrolls sideways. It has Home, Build check, Farm next, Characters (Agents in Zenless
  Zone Zero) and More, which opens the other pages. Tablets get the same places at the top.
- The bar is lower, with less empty space under it on iPhones, and pages fade out before they reach it.

## 0.4.0 (2026-12-23)

- Zenless Zone Zero, with the same pages as Star Rail: build check from your public showcase, Farm next, Upgrades, Teams, Agents,
  pull calculator and planner, news, reminders, progress and three draft guides.
- The build check uses the recommendations the game itself shows for each agent. Those exist up to version 3.2 for now, so newer agents
  have stats and channels but no score yet.
- Teams picks squads of three whose Additional Abilities work together, up to three squads at once. For Shiyu Defense and Deadly
  Assault you enter the weaknesses, because no permitted source has them.
- Channel dates and events come from the game's own notices.
- The first sync takes longer and needs about 100 MB more for the new pictures.

## 0.3.0 (2026-12-23)

After the update, open Build check and press Refresh once. That fills in your trace levels for Upgrades.

- Upgrades: pick a character and a goal, and see the materials, EXP and Credits it still takes, less what you already have.
  Trailblaze Power is estimated from runs you count yourself, because no official source says how much they drop.
- Imports now keep the level of every trace.
- Speed targets: the build check shows how many turns a character gets, the next speed worth having, and what's missing to a
  target you pick. A few characters come with one from the source. A missed target costs points and shows up in Fix first.
- Build history: each refresh that changes something keeps the version before it. The build check shows how the score moved
  and which relics did it.
- Pull planner: pick the banners you're saving for, enter what you have and earn, and see your chance on each. It carries your
  pull count and guarantee from one banner to the next, and also takes banners that aren't announced yet.
- Banners and their dates come from the game's own notices, light cones included, instead of a file kept by hand.
- Fixed: Ellen and Astra Yao share the normal pull count and guarantee. The calculator treated them as a separate collaboration.
- Teams keeps showing the current endgame cycle when the game data already lists several later ones.
- Reminders: one notification a day, at the time you choose, about events that are about to end, endgame resets and warps
  you planned or marked. Switch them on per device under Settings, Reminders. They never name anything beyond your trail.

## 0.2.1 (2026-12-23)

- Game data syncs right after an update, so new sources no longer stay empty for up to 12 hours.
- A source that hasn't had its first sync says so, instead of claiming that an attempt failed.
- `trailnetctl sync` shows what it does and what failed. A sync with problems is tried again after an hour.
- The Updates page shows newly synced data within seconds, without a reload.

## 0.2.0 (2026-12-23)

- Teams: picks teams from the characters you own for the current Memory of Chaos, Pure Fiction and Apocalyptic Shadow, for
  Echo of War bosses and caverns, or for any weaknesses you choose. Each pick says why, and nobody is in two teams at once.
- A friendlier look in blue and purple, with soft light that follows the time of day, portraits everywhere and a new logo.
- On phones, a game's pages sit in a bar at the bottom of the screen.
- The start pages show what to do next, and the build check sums up each character in a sentence.
- A News page with the game's own notices, and every event with the time it has left. Story you haven't reached stays hidden.
- The showcase import is tested with a real account, and the first 4.8 banner dates come from the game's own notice.

## 0.1.0 (2026-12-22)

First version, with Honkai: Star Rail.

- Build check from your public showcase, with every score explained and the best fixes first.
- Farm next, characters, and a pull calculator with exact odds.
- Profiles and progress that sync between devices and work offline.
- Five guides, all drafts until reviewed. Whatever you haven't reached is hidden.
- Automatic updates that go back by themselves if something fails.
