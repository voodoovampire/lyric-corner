# Lyric Corner

**Synced lyrics for the Spotify desktop app, spelled in satellite photos of Earth.**

Lyric Corner is a small always-on-top window for Windows. It follows the song playing in Spotify and lights up each word as it is sung. Every letter is a real place, photographed by Landsat and found by NASA's [Your Name in Landsat](https://science.nasa.gov/specials/your-name-in-landsat/) team.

![Lyric Corner playing a demo song in six different looks](docs/demo.gif)

No Spotify login or API key is needed.

## Install

1. Download `lyric-corner-app.zip` from the [latest release](../../releases/latest) and extract it.
2. Double-click **START HERE**.

You need Windows 10 or 11, the Spotify desktop app and [Python 3.10 or newer](https://www.python.org/downloads/). The first start downloads a few packages and the letter photos, then puts an icon on your desktop. To update, do the same with a newer zip.

## What it does

- **Word-by-word timing.** Uses word timings from LRCLIB when they are plausible, and otherwise estimates them from the pace of the song. Long breaks show a countdown.
- **Landsat letters.** 117 photos for A–Z and 0–9. Hover over a letter to see where it is, and click it to open the place in Google Maps.
- **Any language.** Korean, Japanese, Chinese, Tamil, Hindi, Telugu and more are spelled by sound, with the original text underneath.
- **35 animation styles.** 23 genres, picked automatically from the song, and 12 moods such as Sleep, Party and Focus.
- **Backgrounds and frames.** Five moving backgrounds and 12 frame choices, including a map sheet, film strip, kolam and retro TV.
- **Ambient mode.** The buttons fade out of the way while the music plays.
- **A seek bar shaped by the song.** Tall where there are words, low in the breaks.
- **Save a line as a picture** for a story or a wallpaper.
- **Clean or original wording** with one click on the eye.

![Six combinations of style, background and frame](docs/styles.jpg)

<details>
<summary>All the frames</summary>

![Ten window frames](docs/frames.jpg)

</details>

<details>
<summary>A saved picture</summary>

<img src="docs/story.jpg" width="300" alt="A lyric line in Landsat letters as a tall picture">

</details>

## How it works

| File in `src/` | Job |
|---|---|
| `lyric_corner.py` | The window, the media controls and the main loop |
| `timing.py` | When each word is sung, and where the pauses are |
| `landsat.py`, `places.py` | The letter photos, their layout and their locations |
| `romanize.py` | Writes other scripts by sound in A–Z |
| `motion.py`, `genre.py` | Animation styles, and choosing one for a song |
| `scenery.py`, `frames.py`, `skin.py` | Background, frame and buttons |
| `wording.py` | Tells original lyrics from clean ones |
| `picture.py` | Saves a line as an image |
| `spotify_account.py` | Optional login for the "save to Liked Songs" button |

The song and its position come from Windows' own media controls. Everything is drawn with Tkinter and Pillow.

## Run from source

On Windows, **START HERE** in the project folder builds the app and installs it. To run the code directly:

```
pip install -r requirements.txt
python src/lyric_corner.py
```

Run the tests and build the one-file app:

```
pip install pytest
python -m pytest
python build.py
```

Pushing a tag such as `v1.0.0` makes GitHub Actions test, build and publish a release.

## Privacy

There is no tracking, and the app has no server of its own.

- The song title and artist are sent to [LRCLIB](https://lrclib.net) for lyrics and to Apple's iTunes Search API for the genre. Letter photos are downloaded from NASA.
- Settings, found lyrics and photos stay in your user folder, in files that start with `.lyric-corner`.
- If you choose to connect Spotify, you log in on Spotify's page. The login token is stored unencrypted in `.lyric-corner-spotify.json` in your user folder. Disconnecting deletes it.

## Known limits

- Windows only, and it follows the Spotify desktop app, not the web player.
- Lyrics come from a community database, so some songs are missing or slightly off. **Lyrics sooner** and **Lyrics later** correct the timing of a song.
- Backgrounds move at a speed set by the style. They do not listen to the audio.
- Automatic spelling can choose a wrong reading, mostly in Japanese and Chinese.

## Credits

- Letter photos: NASA / USGS Landsat, from *Your Name in Landsat* by Ross Walter, Allison Nussbaum and Ginger Butcher
- Lyrics: [LRCLIB](https://lrclib.net)
- Genres: iTunes Search API
- Spelling: [anyascii](https://github.com/anyascii/anyascii), [pykakasi](https://codeberg.org/miurahr/pykakasi) and [pypinyin](https://github.com/mozillazg/python-pinyin)

This is an independent project. It is not made, endorsed or supported by Spotify, NASA, the USGS, Apple or LRCLIB. Song lyrics belong to their owners and are not part of this repository. The demo lines in the pictures were written for this project.

## Licence

[MIT](LICENSE) for the code. The packages it installs are not included here and have their own licences; pykakasi, used for Japanese, is GPL-3.0.
