"""Sample content for DEMO=1, so the whole flow can be clicked through without keys.

Everything here is written for the demo. No real people, no real Page.
Nothing in demo mode talks to OpenAI or Facebook.
"""

import random

PAGE_NAME = "Your Page (demo)"

IDEAS = [
    "Iarna lui '85: căldura venea doar două ore",
    "Coada de la pâine care începea la 4 dimineața",
    "Televizorul de două ore pe seară",
    "Blocul în care toți știau tot despre toți",
    "Primii blugi aduși pe ascuns din Iugoslavia",
    "Vacanța la mare cu trenul de noapte",
    "Cartela de benzină și duminicile fără mașini",
    "Satul care a dispărut sub lacul de acumulare",
    "Bunica și borcanele din cămară, 1987",
    "Ziua în care s-a oprit lumina în tot cartierul",
    "Fabrica unde lucra jumătate de oraș",
    "Scrisorile care ajungeau deja deschise",
    "Revelionul cu lumânări și radio pe unde scurte",
    "Uniforma de școală și cravata de pionier",
]

STORY = """Dacă ai trăit iarna lui 1985 într-un bloc din România, știi cum suna frigul. Nu era doar o temperatură. Era un zgomot: caloriferele reci care pocneau noaptea, geamurile care se aburau pe dinăuntru, respirația care se vedea în bucătărie.
·
Căldura venea, dacă venea, în jurul orei șase seara. Două ore, uneori mai puțin. Oamenii știau programul pe de rost și își organizau viața în jurul lui. Se spăla vasele atunci. Se făcea baie atunci. Copiii își făceau temele lângă calorifer, cu mănușile pe mâini.
·
Gazul la aragaz avea o flacără mică, albastră, aproape transparentă. Mâncarea se gătea greu. Multe familii țineau cuptorul deschis ca să încălzească bucătăria, deși toată lumea știa că e periculos.
·
Seara, în apartamente, se dormea îmbrăcat. Pături peste pături, căciuli pe cap, o sticlă cu apă caldă la picioare pentru cine avea noroc. Dimineața, gheața de pe interiorul geamului avea forme de ferigă.
·
Și totuși, în aceleași blocuri, vecinii își împărțeau ce aveau. O cană de ceai fierbinte. Un reșou împrumutat. Un loc la masă pentru copilul de la etajul trei, ai cărui părinți lucrau în tura de noapte.
·
Cei care au trecut prin iarna aceea nu vorbesc des despre ea. Dar dacă îi întrebi, își amintesc exact: ora la care venea căldura, mirosul de gaz, lumina galbenă a becului de 40 de wați.
·
Tu ce îți amintești din iernile acelea? Sau ce ți-au povestit părinții?"""

IMAGE_PROMPT = (
    "A realistic cinematic vertical 3:4 photograph of a row of 1980s Romanian concrete "
    "apartment blocks on a winter evening, professional photography aesthetic, sharp detail, "
    "rich tonal range, natural color grading.\n\n"
    "Composition: vertical 3:4 portrait composition, the tallest block on the right third, a "
    "narrow snowy path leading the eye into the frame.\n"
    "Foreground: trampled snow, a child's wooden sled, footprints frozen into ice.\n"
    "Mid-ground: a few lit kitchen windows, warm yellow 40-watt bulbs, condensation on the glass.\n"
    "Background: more blocks fading into blue dusk haze, a single street lamp.\n"
    "Sky & Lighting: deep blue hour, cold ambient light, warm practical light from the windows.\n"
    "Atmospheric details: breath-like fog, light snowfall, worn plaster, rusted balcony rails.\n"
    "Technical: Canon EOS R5, 35mm lens, f/8, ISO 100, gentle natural HDR.\n"
    "Style: documentary photojournalism, Magnum Photos style.\n\n"
    "A real photograph. Not an illustration. Not a film still. Not a fantasy render. no text"
)


def ideas(count=10, exclude=None):
    used = {str(x).strip() for x in (exclude or [])}
    pool = [t for t in IDEAS if t not in used]
    if not pool:
        pool = IDEAS[:]
        random.shuffle(pool)
    return [{"title": t} for t in pool[: max(1, min(int(count), 10))]]


def story(title):
    return {"title": title or IDEAS[0], "story": STORY, "image_prompt": IMAGE_PROMPT}


def image_url():
    return "/static/demo/winter-blocks.svg"
