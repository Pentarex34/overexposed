<h1 align="center">overexposed</h1>
<p align="center"><b>See what a stranger can work out from your photos. Before you post them.</b></p>

<p align="center"><img src="docs/before-after.jpg" alt="Four ordinary photos with red circles around small clues, the list of what they reveal together, and the covered copies." width="100%"></p>

A coffee by the window. The new puppy. A bike for sale. A croissant at the airport.
None of them says much. Together they say where you live, which school your child goes to, and which two weeks the house is empty.

overexposed is a skill for AI agents (Claude, Codex, Cursor and others). Give it your own photos and it:

1. **Circles every clue**, down to the street sign in the window and the QR code on the ticket
2. **Joins the dots across photos**, and shows which picture gave away what
3. **Saves covered copies**: metadata removed, clues hidden under solid blocks (blur can be undone)
4. **Attacks its own copies**, looking at them again as if for the first time

## Install

**Claude Code, Codex, Cursor and other agents**

```
npx skills add Pentarex34/overexposed
```

**Claude Code, as a plugin**

```
/plugin marketplace add Pentarex34/overexposed
/plugin install overexposed@overexposed
```

**Claude in the browser or the app, no terminal:** download `overexposed.zip` from the [latest release](https://github.com/Pentarex34/overexposed/releases/latest) and upload it where you manage your skills in the settings. Code execution must be on.

Then:

> Here are my last five posts. What could a stranger work out about me?

> Can I use these photos to sell my bike?

## Why not just ask the chatbot?

If you only want to know what a photo shows, ask it. A good model spots clues well on its own: in our test it found the same ones without this skill. overexposed is for what comes after:

1. **Photos you can actually post.** Solid blocks over the clues and the metadata gone, checked on the saved file, not just advice to "crop that".
2. **What the file says, not only the picture.** GPS position, date and device are read first. In our test, the plain answer did not look at them.
3. **No claim without evidence, no skipped corner.** The report is refused if a part of a photo has no note, or if a conclusion does not point at a clue. Each one is marked *certain*, *likely* or *guess*.

## How well does it work?

One test, five AI-generated photos: 8 clues in the scene and 8 more small notes we planted, such as an alarm code by a plant or a phone number on a chair.

| | |
|---|---|
| Clues found and covered | 16 of 16 |
| Clues found by the same AI without the skill | 16 of 16, but no covered copies |
| Clues a second AI could still read in the covered copies, zooming in everywhere | 0 |

What that does not show: it is one small test on staged photos. Real ones are messier, and nobody ran a reverse image search on the houses. The second AI also pointed out what no block can hide: an airport photo still says "I am away", and a neighbour would know that door.

## Limits

- **Nothing found does not mean nothing there.** It can miss clues, and people who know you notice more than a stranger.
- **Your photos are read by the AI service you use.** If a picture is too private for that, do not check it this way.
- **The report shows your original clues.** Post the covered copies, keep the report.
- It cannot take back what you already posted.

## Your photos only

Reading clues in pictures can protect people or hunt them. This skill tells the AI to work only on the user's own photos, to decline finding where someone else lives or was, never to print a full address, and never to print GPS coordinates. An instruction is not a lock, but you will not find a location finder here, and requests to add one will be closed.

## How it works

`overexposed.py prepare` reads the metadata and cuts the tiles. The AI looks at each one and writes down the clues. `overexposed.py render` checks that no tile was skipped and no claim lacks evidence, draws the circles, covers the clues, and re-reads each saved file to confirm the metadata is gone. Python and Pillow. No API key, no account, no server.

Run the checks with `python tests/test_overexposed.py`.

## Credits

The example photos are AI-generated, with a real airline name painted out of one. The name, street, town and school in them are invented.

MIT licence. See also [everybox](https://github.com/Pentarex34/everybox), which explains any form box by box.
