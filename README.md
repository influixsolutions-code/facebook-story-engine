# Facebook Story Engine

**A small app that writes Facebook stories in my own voice, makes a matching image for each one, and publishes them to my Page.**

`Built in spring 2026` · the posts below are from April 2026

https://github.com/user-attachments/assets/b8a27631-be4c-451d-8675-c3c6ce362c97

I run a Facebook Page with stories about recent Romanian history: life in the '80s, old factories, winters under the regime.
This app writes those posts. I pick an idea, it writes a finished story the way I write, makes a photo-real image to go with it,
and when I press the button it posts both to the Page.

**Result:** eight of the posts it made reached **2.2 million views**, and the Page is paid through Facebook's own monetisation.
The best post reached **1.5 million views** and earned **$80** on its own.

![Two of the posts, from Facebook's own insights](docs/results.jpg)

![The dashboard](docs/01-dashboard.png)

## How it works

It goes in four steps, and the app shows you where you are.

**1. Ideas.** Type a topic, or leave it empty. You get ten short story ideas in the style of your best posts.
Ideas you have already seen are never repeated. Pick the ones you like.

![Picking ideas](docs/02-ideas.png)

**2. Story.** For every idea you picked, you get a finished post of 500 to 700 words, ready to publish.
It learns the voice from a few real posts you paste in (the rhythm, the type of opening line, how the story builds),
without copying any of them.

**3. Image.** A portrait image (3:4, the shape that works best in the Facebook feed) is made for each story,
from a detailed photo description the app writes itself. You choose the quality, from a cheap draft to "Ultra",
or no image at all.

![A finished story next to its image](docs/03-story-image.png)

**4. Publish.** You see a preview of the post exactly as it will look on Facebook, and nothing is posted until
you press **Publish now**.

![The publish preview](docs/04-publish.png)

**Settings** hold your OpenAI key, the model, the example posts the app learns your voice from, and your Facebook Page.
Keys are saved only on your own computer and never shown in full again.

![Settings](docs/05-settings.png)

It works on a phone too.

![The app on a phone](docs/06-mobile.png)

The stories are in Romanian, because that is the Page's audience. The app itself is in English.

### A rule written into the instructions

Recent Romanian history is a legally sensitive subject. The instructions the model follows require an objective,
informative tone: it must not promote or excuse a totalitarian regime, and it must not swing into one-sided
propaganda the other way either. No hatred, no calls to illegal action, no defamation. The rule is part of every
request, so every story is held to it.

## Run it

You need Python 3.10 or newer.

**On Windows:** double-click `run.bat`. The first time it sets itself up (about a minute), then it opens in your browser.
After that you can use `desktop-shortcut.bat` to get an icon that starts it silently, and `stop.bat` to stop it.

**Anywhere else:**

```bash
python -m venv .venv
source .venv/bin/activate        # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py                    # opens http://127.0.0.1:5000
```

**Just want to look around?** Start it in demo mode (`run-demo.bat`, or `DEMO=1 python app.py`).
It uses sample content, needs no keys, and sends nothing to OpenAI or Facebook. The screenshots above were taken in demo mode.

**Your keys.** Add them in the app under Settings, or put them in a `.env` file (copy `.env.example`):

| Setting | What it is |
| --- | --- |
| `OPENAI_API_KEY` | Your OpenAI key, for the stories and the images |
| `FB_PAGE_ID` | Your Page ID (your Page → About → Page transparency) |
| `FB_PAGE_TOKEN` | A Page access token with the `pages_manage_posts` permission (from Graph API Explorer) |

Keys saved in the app live in `~/.story-engine/config.json` on your computer, never in this folder.
`.env` is ignored by git.

## Tech, briefly

- **Python and Flask** for a small local web server; plain HTML, CSS and JavaScript for the interface (no build step).
- **OpenAI API:** a chat model writes the ideas, the story and the image description, and always answers in strict JSON;
  `gpt-image-2` makes the portrait image.
- **Facebook Graph API** to check the Page connection and to post the photo with the story as its caption
  (or a text-only post).
- **Packaging for one person:** a silent Windows launcher starts the server with no console window, so whoever uses it never sees Python.

| File | What is inside |
| --- | --- |
| [`app.py`](app.py) | The server, the writing instructions and the four steps |
| [`facebook.py`](facebook.py) | Publishing to the Page |
| [`demo.py`](demo.py) | Sample content for demo mode |
| [`templates/`](templates), [`static/`](static) | The interface |
