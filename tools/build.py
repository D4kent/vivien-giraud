#!/usr/bin/env python3
"""Génère les pages statiques du site à partir de content/site.json.

Lancé automatiquement par GitHub (.github/workflows/pages-statiques.yml) à chaque modification
du contenu, et à la main avec :  python3 tools/build.py

Ce qu'il fabrique :
  - films/<slug>/index.html   une fiche par film publié (lisible sans JavaScript, partageable, indexable)
  - mentions-legales/index.html   seulement si « mentions.publier » est coché ET les champs obligatoires remplis
  - sitemap.xml               la liste des pages à indexer
  - index.html                la liste des films est aussi écrite « en dur » entre <!--films:debut--> et <!--films:fin-->
                              (pour Google et les navigateurs sans JavaScript ; le script de la page la remplace ensuite)

Uniquement la bibliothèque standard de Python : rien à installer.
"""
import datetime
import html
import json
import re
import shutil
import unicodedata
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
C = json.loads((ROOT / "content/site.json").read_text(encoding="utf-8"))
SITE = (C.get("seo", {}).get("url") or "https://d4kent.github.io/vivien-giraud/").rstrip("/") + "/"
MAIL = C.get("contact", {}).get("email") or "viviengiraudbdx@gmail.com"
CTA = C.get("contact", {}).get("cta") or "Parlons de votre projet"
TODAY = datetime.date.today().isoformat()
e = lambda s: html.escape(str(s or ""), quote=True)


def slugify(s):
    """Même règle que dans index.html : « Le Catch en France » → « le-catch-en-france »."""
    s = unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def yt_id(s):
    s = str(s or "")
    m = re.search(r"(?:v=|youtu\.be/|embed/|shorts/|live/)([\w-]{11})", s)
    return m.group(1) if m else (s if re.fullmatch(r"[\w-]{11}", s) else "")


def media(p, depth):
    """Chemin d'un fichier envoyé (« /uploads/x y.mp4 ») vu depuis une page à `depth` dossiers de profondeur."""
    if not p:
        return ""
    if re.match(r"https?:", p):
        return p
    return "../" * depth + "/".join(quote(part) for part in p.lstrip("/").split("/"))


def iso_duration(d):
    """« 4:12 » ou « 1:02:30 » → « PT4M12S » (format attendu par Google) ; sinon rien."""
    m = re.fullmatch(r"\s*(?:(\d+):)?(\d{1,2}):(\d{2})\s*", str(d or ""))
    if not m:
        return ""
    h, mi, s = m.groups()
    return "PT" + (f"{int(h)}H" if h else "") + f"{int(mi)}M{int(s)}S"


films = []
for v in C.get("videos", []):
    vid = yt_id(v.get("lien"))
    if not vid or v.get("publie") is False:
        continue
    films.append({**v, "id": vid, "slug": v.get("slug") or slugify(v.get("titre", ""))})


# ---------- gabarit commun aux pages secondaires ----------
STYLE = """
@font-face{font-family:Anton;font-weight:400;font-display:swap;src:url(%(r)sfonts/anton-400.woff2) format("woff2")}
@font-face{font-family:"Inter Tight";font-weight:300;font-display:swap;src:url(%(r)sfonts/inter-tight-300.woff2) format("woff2")}
@font-face{font-family:"Inter Tight";font-weight:400;font-display:swap;src:url(%(r)sfonts/inter-tight-400.woff2) format("woff2")}
:root{color-scheme:dark;--ink:#f2f0ec;--dim:#8a8781;--rec:#ff3b2f;--gut:max(3vw,16px)}
*{box-sizing:border-box}
body{margin:0;background:#000;color:var(--ink);font:16px/1.6 "Inter Tight",system-ui,sans-serif;-webkit-font-smoothing:antialiased}
a{color:inherit}
:focus-visible{outline:2px solid var(--ink);outline-offset:4px}
.wrap{max-width:1280px;margin:0 auto;padding:0 var(--gut)}
header .wrap{display:flex;justify-content:space-between;align-items:center;gap:16px;height:64px;font-size:14px}
header a{text-decoration:none;opacity:.75}header a:hover{opacity:1}
header .brand{font-weight:600;opacity:1}
.dot{display:inline-block;width:.15em;height:.15em;border-radius:50%%;background:var(--rec);margin-left:.04em}
h1{margin:clamp(24px,5vw,64px) 0 8px;font:400 clamp(40px,7vw,96px)/1 Anton,"Inter Tight",sans-serif;text-transform:uppercase;letter-spacing:.005em}
.sub{margin:0 0 clamp(24px,4vw,40px);color:var(--dim);font-size:clamp(16px,1.6vw,19px)}
.sec{margin:0 0 16px;font-size:13px;font-weight:400;color:var(--rec)}
.frame{position:relative;aspect-ratio:16/9;background:#0b0b0b center/cover no-repeat;overflow:hidden}
.frame iframe{position:absolute;inset:0;width:100%%;height:100%%;border:0}
.consent{position:absolute;inset:0;display:grid;place-items:center;background:#0008}
.consent>div{display:flex;flex-direction:column;align-items:center;gap:16px;max-width:min(92%%,520px);padding:22px;text-align:center;background:#000d;font-size:14px;line-height:1.5;color:#d6d3cd}
.consent p{margin:0}
.btns{display:flex;flex-wrap:wrap;justify-content:center;gap:10px}
.btns a,.btns button{display:inline-flex;align-items:center;gap:10px;min-height:44px;padding:12px 22px;border:1px solid var(--ink);border-radius:40px;background:#000b;color:var(--ink);font:inherit;text-decoration:none;cursor:pointer}
/* mobile first : une colonne sur téléphone, deux à partir de 601 px */
dl{display:grid;grid-template-columns:1fr;gap:2px;margin:clamp(28px,4vw,48px) 0 0;max-width:80ch}
dt{color:var(--dim);font-size:14px}dd{margin:0 0 12px;color:#d6d3cd}
.cta{display:inline-flex;align-items:center;gap:10px;min-height:44px;margin:clamp(32px,5vw,56px) 0 0;border-bottom:1px solid var(--rec);text-decoration:none}
.cta::after{content:"→";color:var(--rec)}
.more{margin:clamp(56px,8vw,96px) 0 0;padding:0;list-style:none;display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%%,240px),1fr));gap:8px 28px}
.more a{display:block;padding:8px 0;text-decoration:none;opacity:.75}.more a:hover{opacity:1}
.more em{font-style:normal;color:var(--dim)}
.text{max-width:72ch}.text h2{margin:40px 0 8px;font-size:15px;font-weight:400;color:var(--rec)}.text p{margin:0 0 10px;color:#d6d3cd}
footer .wrap{display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px;padding-block:48px 24px;color:var(--dim);font-size:13px}
@media(min-width:601px){dl{grid-template-columns:max-content 1fr;gap:10px 28px}dd{margin-bottom:0}}
"""


def page(depth, title, description, canonical, body, og_image="", jsonld=None, robots=""):
    r = "../" * depth
    ld = f'\n<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>' if jsonld else ""
    og = f'\n<meta property="og:image" content="{e(og_image)}">' if og_image else ""
    rb = f'\n<meta name="robots" content="{robots}">' if robots else ""
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#000000">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">{rb}
<link rel="canonical" href="{e(canonical)}">
<meta property="og:type" content="website">
<meta property="og:locale" content="fr_FR">
<meta property="og:site_name" content="Vivien Giraud">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{e(canonical)}">{og}
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/png" sizes="32x32" href="{r}favicon-32.png?v=2">
<link rel="apple-touch-icon" href="{r}apple-touch-icon.png?v=2">
<link rel="preload" as="font" type="font/woff2" href="{r}fonts/anton-400.woff2" crossorigin>
<style>{STYLE % {"r": r}}</style>{ld}
</head>
<body>
<header><div class="wrap"><a class="brand" href="{r}">Vivien Giraud</a><a href="{r}#works">← Toutes les réalisations</a></div></header>
<main class="wrap">
{body}
</main>
<footer><div class="wrap"><span>{e(C.get("pied_de_page", {}).get("gauche", "© Vivien Giraud"))}</span><a href="mailto:{e(MAIL)}">{e(MAIL)}</a></div></footer>
</body>
</html>
"""


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")
        print("écrit :", path.relative_to(ROOT))


# ---------- fiches des films ----------
films_dir = ROOT / "films"
keep = {f["slug"] for f in films}
if films_dir.exists():  # fiches de films retirés ou dépubliés : supprimées (pages générées, aucun média)
    for d in films_dir.iterdir():
        if d.is_dir() and d.name not in keep:
            shutil.rmtree(d)
            print("supprimé :", d.relative_to(ROOT))

PERSON = {"@type": "Person", "@id": SITE + "#vivien", "name": "Vivien Giraud", "url": SITE}
for f in films:
    url = f"{SITE}films/{f['slug']}/"
    poster = media(f.get("affiche"), 2)
    poster_abs = SITE + f["affiche"].lstrip("/") if f.get("affiche") and not f["affiche"].startswith("http") else (f.get("affiche") or f"https://i.ytimg.com/vi/{f['id']}/maxresdefault.jpg")
    bg = poster or f"https://i.ytimg.com/vi/{f['id']}/maxresdefault.jpg"
    who = " — ".join(x for x in [f.get("artiste"), f.get("annee")] if x)
    title = f"{f['titre']}{' — ' + f['artiste'] if f.get('artiste') else ''} | Vivien Giraud, réalisateur à Bordeaux"
    desc = f.get("resume") or f"« {f['titre']} »{' (' + who + ')' if who else ''} : un film de Vivien Giraud, réalisateur, vidéaste et photographe à Bordeaux."
    rows = [("Résumé", f.get("resume")), ("Contexte", f.get("contexte")), ("Client", f.get("client")), ("Rôle", f.get("role")),
            ("Crédits", " · ".join(x for x in (f.get("credits") or []) if x)), ("Durée", f.get("duree"))]
    dl = "".join(f"<dt>{k}</dt><dd>{e(v)}</dd>" for k, v in rows if v)
    others = "".join(f'<li><a href="../{o["slug"]}/">{e(o["titre"])}{" <em>— " + e(o["artiste"]) + "</em>" if o.get("artiste") else ""}</a></li>' for o in films if o is not f)
    watch = f"https://www.youtube.com/watch?v={f['id']}"
    body = f"""<h1>{e(f['titre'])}<span class="dot" aria-hidden="true"></span></h1>
<p class="sub">{e(who)}</p>
<div class="frame" id="frame" style="background-image:url('{e(bg)}')">
  <div class="consent"><div>
    <p>Cette vidéo est hébergée par YouTube. En la lançant ici, YouTube peut déposer des cookies sur votre appareil.</p>
    <div class="btns"><button type="button" id="ytOk" hidden><span aria-hidden="true">▶</span> Lire la vidéo</button><a href="{watch}" target="_blank" rel="noopener">Ouvrir sur YouTube ↗</a></div>
  </div></div>
</div>
{f'<dl>{dl}</dl>' if dl else ''}
<a class="cta" href="mailto:{e(MAIL)}?subject={quote('Projet — ' + f['titre'])}">{e(CTA)}</a>
{f'<h2 class="sec" style="margin-top:clamp(56px,8vw,96px)">Autres réalisations</h2><ul class="more" style="margin-top:0">{others}</ul>' if others else ''}
<script>
/* lecteur YouTube chargé seulement après accord (mémorisé sur cet appareil, comme sur l'accueil) */
{{const b=document.getElementById("ytOk"),fr=document.getElementById("frame");
const play=()=>{{fr.innerHTML='<iframe src="https://www.youtube-nocookie.com/embed/{f['id']}?rel=0" allow="autoplay; encrypted-media; fullscreen; picture-in-picture" allowfullscreen title="{e(f['titre'])}"></iframe>';}};
let ok=false;try{{ok=localStorage.getItem("vg-youtube")==="oui"}}catch{{}}
if(ok)play();else{{b.hidden=false;b.onclick=()=>{{try{{localStorage.setItem("vg-youtube","oui")}}catch{{}}play();fr.querySelector("iframe").focus()}};}}}}
</script>"""
    ld = None
    if f.get("date_publication"):  # VideoObject seulement avec une vraie date de mise en ligne
        ld = {"@context": "https://schema.org", "@type": "VideoObject", "name": f["titre"], "description": desc,
              "thumbnailUrl": [poster_abs, f"https://i.ytimg.com/vi/{f['id']}/hqdefault.jpg"],
              "uploadDate": f["date_publication"], "embedUrl": f"https://www.youtube.com/embed/{f['id']}", "url": url,
              "creator": PERSON}
        if iso_duration(f.get("duree")):
            ld["duration"] = iso_duration(f.get("duree"))
    write(films_dir / f["slug"] / "index.html", page(2, title, desc, url, body, poster_abs, ld))

# ---------- mentions légales (seulement si complètes et validées) ----------
M = C.get("mentions", {})
REQUIRED = ["nom", "statut", "adresse", "directeur_publication", "hebergeur"]
ml = ROOT / "mentions-legales" / "index.html"
mentions_ok = bool(M.get("publier")) and all(M.get(k) for k in REQUIRED)
if mentions_ok:
    lines = [("Éditeur du site", " — ".join(x for x in [M.get("nom"), M.get("statut")] if x)),
             ("Numéro SIRET", M.get("siret")), ("Adresse", M.get("adresse")), ("Téléphone", M.get("telephone")),
             ("Contact", MAIL), ("Directeur de la publication", M.get("directeur_publication")), ("Hébergement", M.get("hebergeur"))]
    rows = "".join(f"<p><span style='color:var(--dim)'>{k} :</span> {e(v)}</p>" for k, v in lines if v)
    body = f"""<h1>Mentions légales<span class="dot" aria-hidden="true"></span></h1>
<div class="text">{rows}
<h2>Données personnelles</h2>
<p>Ce site ne comporte ni formulaire, ni outil de mesure d'audience, ni publicité. Aucune donnée personnelle n'y est collectée.</p>
<p>Les vidéos sont hébergées par YouTube (Google). Un lecteur YouTube n'est chargé qu'après votre accord, donné en cliquant sur « Lire la vidéo » ; YouTube peut alors déposer des cookies. Cet accord est enregistré uniquement dans votre navigateur.</p>
<p><button type="button" id="retire" style="font:inherit;color:inherit;background:none;border:1px solid var(--ink);border-radius:40px;padding:10px 20px;cursor:pointer">Retirer mon accord YouTube</button> <span id="retireMsg" role="status"></span></p>
<h2>Propriété intellectuelle</h2>
<p>Les films, photographies et textes de ce site sont la propriété de leur auteur. Toute reproduction sans autorisation est interdite.</p>
</div>
<script>document.getElementById("retire").onclick=()=>{{try{{localStorage.removeItem("vg-youtube")}}catch{{}}document.getElementById("retireMsg").textContent="C'est fait : les vidéos ne se chargeront plus sans votre accord."}};</script>"""
    write(ml, page(1, "Mentions légales | Vivien Giraud", "Mentions légales et données personnelles du site de Vivien Giraud.", SITE + "mentions-legales/", body))
elif ml.exists():
    ml.unlink()
    print("retiré : mentions-legales/index.html (non validées ou incomplètes)")

# ---------- sitemap ----------
urls = [SITE] + [f"{SITE}films/{f['slug']}/" for f in films] + ([SITE + "mentions-legales/"] if mentions_ok else [])
sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + \
     "".join(f"  <url><loc>{u}</loc></url>\n" for u in urls) + "</urlset>\n"
write(ROOT / "sitemap.xml", sm)

# ---------- liste des films « en dur » dans l'accueil ----------
idx = ROOT / "index.html"
src = idx.read_text(encoding="utf-8")
items = "".join(
    f'<li><a href="films/{f["slug"]}/" data-i="{i}"><span class="thumb"><img src="{e(media(f.get("affiche"), 0) or "https://i.ytimg.com/vi/" + f["id"] + "/hqdefault.jpg")}" alt="{e(f.get("alt") or f["titre"] + (" — " + f["artiste"] if f.get("artiste") else "") + " — film de Vivien Giraud")}" loading="lazy" decoding="async"></span>'
    f'<span class="cap1"><span class="t">{e(f["titre"])}{" <em>— " + e(f["artiste"]) + "</em>" if f.get("artiste") else ""}</span><span class="y">{e(f.get("annee"))}</span></span></a></li>'
    for i, f in enumerate(films))
new = re.sub(r"<!--films:debut-->.*?<!--films:fin-->", lambda m: f"<!--films:debut-->{items}<!--films:fin-->", src, flags=re.S)
# le nom en grand est aussi écrit en dur : la page ne « saute » pas quand le contenu arrive (CLS)
acc = C.get("accueil", {})
if acc.get("nom"):
    new = re.sub(r'(<span class="txt">)[^<]*(<span class="dot")', lambda m: m.group(1) + e(acc["nom"]) + m.group(2), new, count=1)
if acc.get("auteur"):
    new = re.sub(r'(<span class="sr-only" id="vtAuthor">)[^<]*(</span>)', lambda m: m.group(1) + e(acc["auteur"]) + " — " + m.group(2), new, count=1)
write(idx, new)
