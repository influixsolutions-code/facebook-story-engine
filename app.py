"""
Facebook Story Engine
=====================

A small Flask app that runs on your own computer:

  1. Ideas    - ten short story ideas in the voice of your best posts
  2. Story    - a finished 500-700 word post for each idea you pick
  3. Image    - a matching photo-real portrait image
  4. Publish  - straight to your Facebook Page, only when you press the button

Keys are never stored in this repository. They come from environment
variables (OPENAI_API_KEY, FB_PAGE_ID, FB_PAGE_TOKEN) or from the in-app
Settings, which saves them on your own machine in ~/.story-engine/config.json.

Run with DEMO=1 to click through the whole flow with sample content and no keys.
In demo mode nothing is sent to OpenAI or Facebook.
"""

import json
import os
import time
from pathlib import Path

import facebook
from flask import Flask, jsonify, render_template, request

from openai import OpenAI

# Pre-import OpenAI submodules on the main thread at startup. Otherwise two
# parallel requests (story + image) can deadlock on Python's import lock.
try:
    import openai.resources.images  # noqa: F401
    import openai.resources.chat.completions  # noqa: F401
except Exception:
    pass

try:
    from dotenv import load_dotenv

    # Only this folder's .env, never one from a parent folder.
    load_dotenv(Path(__file__).resolve().with_name(".env"))
except Exception:
    pass

import demo

app = Flask(__name__)

DEMO = os.environ.get("DEMO", "").strip().lower() in ("1", "true", "yes", "on")

# ---------------------------------------------------------------------------
# Seed examples: the author's own viral posts. The model learns the voice from these.
# Edit them in Settings to teach it your own voice.
# ---------------------------------------------------------------------------
DEFAULT_EXAMPLES = """
Dacă aveai 20 de ani în România anilor '80, nu te gândeai unde pleci în vacanță. Te gândeai dacă prinzi pâine. Stăteai ore întregi la coadă pentru lapte, ulei, orice. În apartamente era frig, lumina se oprea, televizorul era puțin și controlat. Dar cel mai greu era tăcerea: nu puteai spune ce gândești, nu știai cine te aude. Oamenii au învățat să se adapteze, dar toți își doreau același lucru: o viață normală, fără frică, fără lipsuri.

În Sectorul 3 din București, în spatele unor hale aparent obișnuite, funcționa în anii '80 Uzina Mecanică București, o unitate strategică unde se produceau tancuri TR-77 și TR-85. Producția mergea și la export, inclusiv în zone de conflict, în timp ce populația se confrunta cu lipsuri și restricții. Contrastul dintre capacitatea industrială și viața de zi cu zi era uriaș. După 1989, comenzile au căzut, iar o mare parte din sistem s-a transformat sau a dispărut.

În fiecare noapte, Nicolae Ceaușescu avea pregătită o valiză de protocol pentru situații neprevăzute, într-un sistem bazat pe control total și verificare continuă. În paralel, oamenii obișnuiți trăiau cu improvizație și lipsuri. Două realități coexistau fără să se întâlnească: una a securității absolute, alta a nesiguranței cotidiene.

Nu pot să cred că spun asta, dar am visat că am făcut o poză cu Ceaușescu pe o stradă veche, complet goală. Atmosfera devenea tot mai apăsătoare, prezența lui părea imposibil de explicat, iar la final, după ce poza părea reală, m-am trezit brusc. Finalul rămâne ambiguu: doar vis sau altceva?
""".strip()

DEFAULT_MODEL = "gpt-4o"
IMAGE_MODEL = "gpt-image-2"
IMAGE_SIZE = "1024x1536"  # portrait, close to 3:4


# ---------------------------------------------------------------------------
# Settings saved on your own machine (never inside the project folder)
# ---------------------------------------------------------------------------
CONFIG_DIR = Path(os.environ.get("STORY_ENGINE_HOME") or (Path.home() / ".story-engine"))
CONFIG_PATH = CONFIG_DIR / "config.json"
CONFIG_KEYS = ("api_key", "model", "examples", "fb_page_id", "fb_token")


def load_config():
    try:
        if CONFIG_PATH.exists():
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def save_config(data):
    """Merge `data` into the saved settings. None = leave as is, "" = clear."""
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        current = load_config()
        for k in CONFIG_KEYS:
            if k in data and data[k] is not None:
                if data[k] == "":
                    current.pop(k, None)
                else:
                    current[k] = data[k]
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(current, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def _setting(name, env_name, given=""):
    """First what the request sent, then the environment, then saved settings."""
    return (
        str(given or "").strip()
        or os.environ.get(env_name, "").strip()
        or str(load_config().get(name) or "").strip()
    )


def _hint(secret):
    """Show only the last four characters of a key, never the key itself."""
    secret = secret or ""
    return f"…{secret[-4:]}" if len(secret) > 8 else ("set" if secret else "")


# ---------------------------------------------------------------------------
# OpenAI helpers
# ---------------------------------------------------------------------------
def _client(api_key):
    key = _setting("api_key", "OPENAI_API_KEY", api_key)
    if not key:
        raise RuntimeError("No OpenAI key yet. Add it in Settings, or set OPENAI_API_KEY.")
    return OpenAI(api_key=key)


def _system_prompt():
    return (
        "Ești expert în storytelling viral pentru Facebook (limba română). "
        "Primești exemple reale de la autor și generezi conținut nou care păstrează ADN-ul lui: "
        "ritm, voce, nișă, tip de hook, progresia emoțională și stilul narativ, fără copiere aproape identică.\n\n"
        "Regulă legală obligatorie (România): păstrează ton obiectiv și informativ pe subiecte sensibile. "
        "Nu promova, nu glorifica, nu justifica și nu instiga ideologii totalitare (inclusiv comunism/fascism), "
        "dar nici nu transforma textul în propagandă partizană opusă. Evită îndemnuri ilegale, ură, violență sau defăimare.\n\n"
        "Respectă structura tipică din exemple:\n"
        "1) Hook contextual puternic (prima frază taie scroll-ul).\n"
        "2) Dezvoltare în propoziții scurte, clare, ușor de citit cu voce tare.\n"
        "3) Escaladare graduală a tensiunii/greutății.\n"
        "4) Contrast clar (putere/sistem vs viața reală a oamenilor).\n"
        "5) Moment de reflecție (ce era cu adevărat greu / ce a rămas în oameni).\n"
        "6) Închidere memorabilă cu întrebare finală SAU CTA social natural.\n\n"
        "Pentru exemple documentar-istorice: păstrează fir cronologic (context -> dezvoltare -> impact -> schimbare).\n"
        "Pentru exemple narativ-suspans: atmosferă treptată, tensiune, twist final memorabil.\n\n"
        "Răspunde STRICT JSON valid, fără text în afara JSON-ului."
    )


def _json_completion(*, model, api_key, user_prompt):
    client = _client(api_key)
    resp = client.chat.completions.create(
        model=(model or DEFAULT_MODEL).strip(),
        messages=[
            {"role": "system", "content": _system_prompt()},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.9,
        response_format={"type": "json_object"},
    )
    content = (resp.choices[0].message.content or "").strip()
    if not content:
        raise RuntimeError("The model returned nothing.")
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}")
        if start != -1 and end != -1:
            data = json.loads(content[start : end + 1])
        else:
            raise RuntimeError("The model did not answer in JSON.")
    if not isinstance(data, dict):
        raise RuntimeError("The model answered in an unexpected format.")
    return data


def _norm(s):
    return " ".join((s or "").lower().split())


# ---------------------------------------------------------------------------
# Image prompt rules (detailed, cinematic, vertical 3:4)
# ---------------------------------------------------------------------------
IMAGE_PROMPT_RULES = (
    "Reguli pentru image_prompt (FOARTE IMPORTANT):\n"
    "- Scris DOAR în engleză.\n"
    "- Trebuie să fie un prompt DETALIAT și BOGAT (aprox. 200-350 cuvinte), pe mai multe paragrafe scurte, "
    "în stilul unui fotograf profesionist care descrie scena complet. NU un singur rând scurt.\n"
    "- Format/încadrare OBLIGATORIE: imagine VERTICALĂ (portrait), aspect ratio 3:4. "
    "Menționează explicit: 'vertical 3:4 portrait composition'.\n"
    "- Începe cu o frază de ansamblu: tipul de fotografie + subiectul + locul/epoca românească + momentul zilei "
    "+ estetică (ex: 'A realistic cinematic vertical 3:4 photograph of ..., professional photography aesthetic, "
    "sharp detail, rich tonal range, natural color grading').\n"
    "- Apoi descrie pe secțiuni clare, fiecare 1-3 fraze:\n"
    "  * Composition: încadrarea verticală 3:4, unde stă subiectul în cadru.\n"
    "  * Foreground: detalii concrete în prim-plan.\n"
    "  * Mid-ground: ce e în plan mediu.\n"
    "  * Background: fundalul și contextul (oraș/sat/peisaj românesc, epocă).\n"
    "  * Sky & Lighting: lumina (golden hour / lumină naturală difuză), direcția, atmosfera.\n"
    "  * Atmospheric details: ceață, praf, abur, textură, uzură, mici detalii care dau realism.\n"
    "  * Technical: ca pe un aparat full-frame modern (ex: Canon EOS R5 / Nikon Z9), obiectiv (ex: 35mm sau 50mm), "
    "diafragmă (ex: f/8-f/11), ISO 100, procesare HDR ușoară dar naturală.\n"
    "  * Style: referință la fotografie realistă (photojournalism, Magnum Photos style, sau fotografi reali de gen).\n"
    "- Detalii vizuale concrete și specifice perioadei/locului (haine, obiecte, arhitectură, vehicule de epocă unde e cazul).\n"
    "- Imagine ULTRA-realistă, clară, de impact, dar naturală. Culori naturale sau muted warm tones. FĂRĂ alb-negru.\n"
    "- FĂRĂ sânge, răni grafice, foc/flăcări, dezastre naturale sau scene șocante.\n"
    "- FĂRĂ text în imagine, fără watermark, fără logo, fără semnături.\n"
    "- Dacă apar animale, fă-le impunătoare și ieșite din comun (vibe imperial, ușor SF), păstrând realismul fotografic.\n"
    "- Termină promptul cu fraze care întăresc realismul, exact așa: "
    "'A real photograph. Not an illustration. Not a film still. Not a fantasy render. no text'\n"
)


# ---------------------------------------------------------------------------
# Step 1: ideas
# ---------------------------------------------------------------------------
def generate_ideas(*, examples, topic, model, api_key, count=10, exclude=None):
    n = max(1, min(int(count), 20))
    topic = (topic or "").strip()
    examples = (examples or "").strip() or DEFAULT_EXAMPLES
    banned = [x.strip() for x in (exclude or []) if str(x).strip()]

    user = (
        f"Generează {n} idei scurte de povești care pot deveni virale pe Facebook"
        + (f" pe tema: {topic}." if topic else ".")
        + "\n\n"
        "Format JSON exact:\n"
        '{\n'
        '  "ideas": [\n'
        '    { "title": "idee foarte scurtă (max 8-10 cuvinte)" }\n'
        "  ]\n"
        "}\n\n"
        "IMPORTANT: doar titluri/idei scurte, fără hook-uri, fără paragrafe, fără poveste.\n"
        "Condiții: originale, diferite între ele, în aceeași nișă ca exemplele.\n\n"
        + (
            "NU repeta aceste idei deja folosite:\n"
            + "\n".join(f"- {x}" for x in banned[:120])
            + "\n\n"
            if banned
            else ""
        )
        + "Exemplele autorului:\n"
        f"{examples}"
    )

    data = _json_completion(model=model, api_key=api_key, user_prompt=user)
    raw = data.get("ideas")
    if not isinstance(raw, list) or not raw:
        raw = data.get("topics") or data.get("hooks")
    if not isinstance(raw, list) or not raw:
        raise RuntimeError("The model did not return a list of ideas.")

    out, seen = [], set()
    banned_norm = {_norm(x) for x in banned}
    for item in raw[:n]:
        title = ""
        if isinstance(item, dict):
            title = str(item.get("title") or "").strip()
        elif isinstance(item, str):
            title = item.strip()
        if not title:
            continue
        sig = _norm(title)
        if sig in seen or sig in banned_norm:
            continue
        seen.add(sig)
        out.append({"title": title})
    if not out:
        raise RuntimeError("No usable ideas came back. Try again.")
    return out


# ---------------------------------------------------------------------------
# Step 2: story + image prompt
# ---------------------------------------------------------------------------
def generate_story(*, examples, title, model, api_key, exclude=None):
    examples = (examples or "").strip() or DEFAULT_EXAMPLES
    title = (title or "").strip()
    if not title:
        raise RuntimeError("Pick an idea first.")
    avoid = [x.strip() for x in (exclude or []) if str(x).strip()]

    user = (
        "Generează EXACT o singură poveste pentru ideea de mai jos.\n\n"
        "Format JSON exact:\n"
        '{\n'
        '  "story": "text final gata de copiat pe Facebook, fără numerotare, 500-700 cuvinte",\n'
        '  "image_prompt": "prompt detaliat în engleză pentru generator de imagini, ultra-realist, vertical 3:4"\n'
        "}\n\n"
        "Reguli pentru story:\n"
        "- Păstrează tonul și nișa exemplelor.\n"
        "- Text AMPLU și detaliat: 500-700 de cuvinte, ca cititorul să stea mai mult și să citească tot.\n"
        "- Dezvoltă bogat: context istoric, date concrete (ani, cifre, locuri, nume unde e cazul), evoluție cronologică, mai multe paragrafe.\n"
        "- Împarte textul în mai multe paragrafe scurte; separă paragrafele cu o linie care conține doar caracterul „·” (punct median), exact ca în stilul exemplelor virale.\n"
        "- Hook puternic în prima frază, escaladare graduală, final memorabil/reflexiv.\n"
        "- NU inventa cifre false ca fapte sigure: dacă o cifră e aproximativă, marcheaz-o ('aproximativ', 'în jur de').\n"
        "- Fraze clare, ritm bun, ușor de citit cu voce tare.\n\n"
        + IMAGE_PROMPT_RULES
        + "\n"
        + (
            "NU repeta sau parafraza prea aproape aceste povești:\n"
            + "\n\n---\n\n".join(avoid[:40])
            + "\n\n"
            if avoid
            else ""
        )
        + f"Ideea selectată: {title}\n\n"
        "Exemplele autorului:\n"
        f"{examples}"
    )

    data = _json_completion(model=model, api_key=api_key, user_prompt=user)
    if isinstance(data.get("story"), str):
        story = data.get("story", "").strip()
        image_prompt = str(data.get("image_prompt") or "").strip()
    else:
        raw = data.get("stories") if isinstance(data.get("stories"), list) else []
        first = raw[0] if raw and isinstance(raw[0], dict) else {}
        story = str(first.get("story") or "").strip()
        image_prompt = str(first.get("image_prompt") or "").strip()
    if not story:
        raise RuntimeError("The model did not return a story.")
    return {"title": title, "story": story, "image_prompt": image_prompt}


# ---------------------------------------------------------------------------
# Step 3: image (portrait)
# ---------------------------------------------------------------------------
def generate_image(*, prompt, api_key, quality="medium"):
    prompt = (prompt or "").strip()
    if not prompt:
        raise RuntimeError("There is no image prompt for this story.")
    if quality not in ("low", "medium", "high", "auto"):
        quality = "medium"
    client = _client(api_key)
    resp = client.images.generate(
        model=IMAGE_MODEL,
        prompt=prompt,
        size=IMAGE_SIZE,
        quality=quality,
        n=1,
    )
    item = resp.data[0]
    b64 = getattr(item, "b64_json", None)
    if b64:
        return {"b64": b64}
    url = getattr(item, "url", None)
    if url:
        return {"url": url}
    raise RuntimeError("The model did not return an image.")



# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
def _ok(**kw):
    return jsonify({"ok": True, **kw})


def _err(e, code=400):
    return jsonify({"ok": False, "error": str(e)}), code


@app.route("/")
def index():
    return render_template("index.html", demo=DEMO)


@app.post("/api/ideas")
def api_ideas():
    data = request.get_json(force=True, silent=True) or {}
    try:
        if DEMO:
            time.sleep(1.4)
            return _ok(ideas=demo.ideas(int(data.get("count") or 10), data.get("exclude") or []))
        ideas = generate_ideas(
            examples=data.get("examples") or "",
            topic=data.get("topic") or "",
            model=data.get("model") or DEFAULT_MODEL,
            api_key=data.get("api_key") or "",
            count=int(data.get("count") or 10),
            exclude=data.get("exclude") or [],
        )
        return _ok(ideas=ideas)
    except Exception as e:
        return _err(e)


@app.post("/api/story")
def api_story():
    data = request.get_json(force=True, silent=True) or {}
    try:
        if DEMO:
            time.sleep(1.8)
            return _ok(**demo.story(data.get("title") or ""))
        result = generate_story(
            examples=data.get("examples") or "",
            title=data.get("title") or "",
            model=data.get("model") or DEFAULT_MODEL,
            api_key=data.get("api_key") or "",
            exclude=data.get("exclude") or [],
        )
        return _ok(**result)
    except Exception as e:
        return _err(e)


@app.post("/api/stories")
def api_stories():
    """Story + image prompt for several selected ideas at once."""
    data = request.get_json(force=True, silent=True) or {}
    titles = data.get("titles") or []
    if not isinstance(titles, list) or not titles:
        return _err("Pick at least one idea first.")
    if DEMO:
        time.sleep(2.2)
        return _ok(results=[demo.story(str(t)) for t in titles[:20]])
    results, done = [], []
    try:
        for t in titles[:20]:
            r = generate_story(
                examples=data.get("examples") or "",
                title=str(t),
                model=data.get("model") or DEFAULT_MODEL,
                api_key=data.get("api_key") or "",
                exclude=done,
            )
            results.append(r)
            done.append(r["story"])
        return _ok(results=results)
    except Exception as e:
        if results:
            return _ok(results=results, warning=str(e))
        return _err(e)


@app.post("/api/image")
def api_image():
    data = request.get_json(force=True, silent=True) or {}
    try:
        if DEMO:
            time.sleep(2.0)
            return _ok(url=demo.image_url())
        out = generate_image(
            prompt=data.get("prompt") or "",
            api_key=data.get("api_key") or "",
            quality=(data.get("quality") or "medium"),
        )
        return _ok(**out)
    except Exception as e:
        return _err(e)


@app.get("/api/defaults")
def api_defaults():
    return jsonify({"examples": DEFAULT_EXAMPLES, "model": DEFAULT_MODEL})


@app.get("/api/config")
def api_get_config():
    """What the Settings panel shows. Keys never leave the server, only a hint."""
    cfg = load_config()
    # Demo mode never reads or reveals real keys, not even their last characters.
    key = "" if DEMO else _setting("api_key", "OPENAI_API_KEY")
    token = "" if DEMO else _setting("fb_token", "FB_PAGE_TOKEN")
    return jsonify(
        {
            "demo": DEMO,
            "has_api_key": bool(key),
            "api_key_hint": _hint(key),
            "model": str(cfg.get("model") or "") or DEFAULT_MODEL,
            "examples": str(cfg.get("examples") or "") or DEFAULT_EXAMPLES,
            "fb_page_id": "" if DEMO else _setting("fb_page_id", "FB_PAGE_ID"),
            "has_fb_token": bool(token),
            "fb_token_hint": _hint(token),
        }
    )


@app.post("/api/config")
def api_save_config():
    """Save settings on this computer. An empty key field means "keep the saved one"."""
    data = request.get_json(force=True, silent=True) or {}
    update = {
        "model": data.get("model"),
        "examples": data.get("examples"),
        "fb_page_id": data.get("fb_page_id"),
        "api_key": (data.get("api_key") or None),
        "fb_token": (data.get("fb_token") or None),
    }
    if data.get("clear_api_key"):
        update["api_key"] = ""
    if data.get("clear_fb_token"):
        update["fb_token"] = ""
    return jsonify({"ok": save_config(update)})


def _fb_credentials(data):
    page_id = _setting("fb_page_id", "FB_PAGE_ID", data.get("fb_page_id"))
    token = _setting("fb_token", "FB_PAGE_TOKEN", data.get("fb_token"))
    return page_id, token


@app.post("/api/fb-check")
def api_fb_check():
    """Confirm the token really opens this Page. Reads only, posts nothing."""
    data = request.get_json(force=True, silent=True) or {}
    if DEMO:
        time.sleep(0.8)
        return _ok(page=demo.PAGE_NAME, demo=True)
    try:
        page_id, token = _fb_credentials(data)
        info = facebook.check_token(page_id, token)
        return _ok(page=info.get("name") or page_id)
    except Exception as e:
        return _err(e)


@app.post("/api/publish")
def api_publish():
    """Post the story (and its image, if there is one) to the Page."""
    data = request.get_json(force=True, silent=True) or {}
    caption = str(data.get("caption") or "")
    image = str(data.get("image") or "")
    if DEMO:
        time.sleep(1.6)
        return _ok(url="", demo=True, post_id="demo_post")
    try:
        page_id, token = _fb_credentials(data)
        if not page_id or not token:
            raise facebook.FacebookError("Add your Page ID and Page token in Settings first.")
        if image.startswith("data:") or (image and not image.startswith("http")):
            img_bytes, ext = facebook.parse_data_url(image)
            result = facebook.publish_photo(
                page_id=page_id, token=token, image_bytes=img_bytes, ext=ext, caption=caption
            )
        elif image.startswith("http"):
            result = facebook.publish_photo_url(
                page_id=page_id, token=token, url=image, caption=caption
            )
        else:
            result = facebook.publish_text(page_id=page_id, token=token, message=caption)
        return _ok(url=facebook.post_url(page_id, result), post_id=result.get("post_id") or result.get("id"))
    except Exception as e:
        return _err(e)


if __name__ == "__main__":
    import webbrowser
    from threading import Timer

    port = int(os.environ.get("PORT", "5000"))
    url = f"http://127.0.0.1:{port}"

    def _open():
        try:
            webbrowser.open(url)
        except Exception:
            pass

    if os.environ.get("WERKZEUG_RUN_MAIN") != "true" and not os.environ.get("NO_BROWSER"):
        Timer(1.2, _open).start()
    print(f"\n  Story Engine is running on {url}" + ("  (demo mode)" if DEMO else "") + "\n")
    app.run(host="127.0.0.1", port=port, debug=False)
