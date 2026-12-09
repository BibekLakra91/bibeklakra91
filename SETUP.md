# Terminal-style GitHub profile card

A neofetch-style profile card for your GitHub profile: an ASCII portrait on the
left, your details on the right, and live GitHub stats refreshed every day.
It has a dark and a light version, and GitHub shows the one that matches each
visitor's theme.

```
bibek@lakra ------------------------------------------
. OS: .............. Windows 11, Ubuntu 24.04, Android 15
. Uptime: ...................... 26 years, 11 months, 8 days
...
- GitHub Stats ----------------------------------------------
. Repos: ........... 42 | Stars: ..................... 17
. Lines of Code on GitHub: .. 120,000 ( 150,000++, 30,000-- )
```

Everything personal lives in **`profile.toml`**. You shouldn't need to touch
anything else. Don't edit `README.md` directly: it is regenerated on every
run. To add your own Markdown below the card (an intro, badges, a quote),
put it in **`extra.md`** and it is appended as-is.

## Setup (about 5 minutes)

1. **Create your profile repository.** On GitHub, create a public repository
   named exactly like your username (for example `bibeklakra91/bibeklakra91`).
   GitHub shows its `README.md` on your profile page.
   If it already exists, its current README will be replaced.
2. **Copy these files into it**: `profile.toml`, `requirements.txt`,
   `scripts/`, `assets/`, `.github/` (and `.gitignore`).
3. **Edit `profile.toml`.** Set `github` to your username, then replace
   every placeholder value. Delete any row you don't want.
4. **Add your photo.** Replace `assets/photo.png` with a head-and-shoulders
   photo (any size; a plain background works best). Or set
   `[art] source = "avatar"` to use your GitHub avatar, or `"blackhole"` for
   generated art with no photo.
5. **Push.** The workflow runs on every push that changes `profile.toml`,
   `assets/` or `scripts/`, and once a day. It writes `dark_mode.svg`,
   `light_mode.svg` and `README.md` and commits them.
6. **Check it ran.** Open the repo's **Actions** tab. To run it by hand,
   choose **refresh profile card**, then **Run workflow**.

The workflow only needs the built-in `GITHUB_TOKEN`, so there are no
secrets to add. If the commit step fails with a permission error, go to
**Settings, Actions, General, Workflow permissions** and choose
**Read and write permissions**.

## Preview locally

Requires Python 3.11 or later.

```bash
pip install -r requirements.txt
python scripts/build.py --offline   # no network, stats show as 0
python scripts/build.py             # live stats (set GH_TOKEN to avoid rate limits)
```

Open `dark_mode.svg` in a browser to see the result. To try portrait settings
quickly:

```bash
python scripts/ascii_art.py assets/photo.png --width 40 --height 32 --contrast 1.4 --crop 0.8
```

## Tuning the portrait

| Setting in `[art]` | Effect |
| --- | --- |
| `crop = 0.8` | zooms in on the centre of the photo (good for full-body shots) |
| `contrast = 1.5` | punchier features; lower it if the face is blown out |
| `invert = true` | use this if the face comes out as a negative |
| `width = 36` | narrower art (the card's width follows automatically) |
| `source = "file"` | uses your own hand-made ASCII from `assets/art.txt`, unchanged |

The art is always exactly as tall as the info panel, so adding or removing
rows also resizes the portrait.

## Stats

| Stat | Source |
| --- | --- |
| Repos, Followers | your public GitHub profile |
| Stars | stars on your own repositories (forks excluded) |
| Contributions (1y) | your contribution graph for the last year |
| Lines of Code | lines you added and deleted in your own non-fork repos, from GitHub's contributor statistics |

Remove a name from `[stats] show` to hide it. Lines of code are cached in
`cache/loc.json` and only recalculated for repos you've pushed to since the
last run. GitHub computes these numbers in the background. If they aren't
ready yet, that run fails without changing anything and the next run fills
them in; it never publishes a partial count.

## Why an SVG?

GitHub removes all colours, CSS and scripts from README HTML, so coloured text
is only possible inside an image. The trade-off is that links inside an image
can't be clicked, so the links you list under `[footer]` appear as normal
links underneath the card. On phones the card shrinks to fit the screen width,
so it stays readable without sideways scrolling, but the text gets small.
