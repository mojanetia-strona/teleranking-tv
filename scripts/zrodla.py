"""Pobieranie źródeł operatora i wyliczanie różnic BEZ AI (darmowe).

Stan źródeł trzymamy w data/zrodla-stan/<slug>.json: dla każdego adresu lista linii tekstu
(krótkie linie wprost, np. nazwy kanałów; długie tylko jako skrót, żeby nie kopiować cudzych tekstów do repo).
"""
import hashlib
import html as htmlmod
import io
import json
import re
import time
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
KROTKA = 60


def czysty_url(url):
    """Niektóre źródła mają dopisek po adresie, np. 'https://... (FAQ, zakładka Netflix)'."""
    url = re.split(r"\s", url.strip(), maxsplit=1)[0]
    return urllib.parse.quote(url, safe=":/?&=%#+,;@()!$'*~[]")


def pobierz(url):
    """Pobranie z jednym ponowieniem po przerwie (strony operatorów czasem chwilowo odmawiają)."""
    return _pobierz(url) or (time.sleep(5) or _pobierz(url))


def _pobierz(url):
    """(linie, odcisk, linki_pdf) albo None, gdy źródła nie da się odczytać."""
    adres = czysty_url(url)
    try:
        req = urllib.request.Request(adres, headers={"User-Agent": UA, "Accept-Language": "pl-PL,pl;q=0.9"})
        with urllib.request.urlopen(req, timeout=25) as r:
            raw = r.read(15_000_000)
            ctype = r.headers.get("Content-Type", "")
        pdfy = {}
        if "pdf" in ctype or raw[:4] == b"%PDF":
            from pypdf import PdfReader
            strony = [(p.extract_text() or "") for p in PdfReader(io.BytesIO(raw)).pages]
            tekst, stary = "\n".join(strony), " ".join(strony)
        else:
            t = raw.decode("utf-8", "ignore")
            t = re.sub(r"(?is)<(script|style|noscript|svg|head)[^>]*>.*?</\1>", " ", t)
            stary = htmlmod.unescape(re.sub(r"(?s)<[^>]+>", " ", t))
            for href, opis in re.findall(r"""(?is)<a\b[^>]*?href=["']([^"']+)["'][^>]*>(.*?)</a>""", t):
                pelny = urllib.parse.urljoin(adres, htmlmod.unescape(href))
                if ".pdf" in pelny.lower():
                    pdfy[pelny] = re.sub(r"\s+", " ", htmlmod.unescape(re.sub(r"(?s)<[^>]+>", " ", opis))).strip()[:150]
            # logotypy kanałów mają nazwę tylko w atrybucie alt
            t = re.sub(r"""(?is)<img\b[^>]*?\balt=["']([^"']*)["'][^>]*>""", r"\n\1\n", t)
            t = re.sub(r"(?i)</?(b|i|em|strong|span|sup|sub|a|font|u|small)\b[^>]*>", " ", t)
            tekst = htmlmod.unescape(re.sub(r"(?s)<[^>]+>", "\n", t))
        stary = re.sub(r"\s+", " ", stary).strip().lower()
        linie, byly = [], set()
        for l in tekst.split("\n"):
            l = re.sub(r"\s+", " ", l).strip()
            if len(l) >= 2 and l.lower() not in byly:
                byly.add(l.lower())
                linie.append(l)
        if sum(map(len, linie)) < 200:
            return None
        odcisk = hashlib.sha256(stary.encode("utf-8")).hexdigest()[:16]  # zgodny ze starym zrodla-hashe.json
        return linie, odcisk, pdfy
    except Exception as e:
        print(f"  nie pobrano {adres[:110]}: {e}", flush=True)
        return None


def klucz(linia):
    l = linia.lower()
    return l if len(l) <= KROTKA else "#" + hashlib.sha256(l.encode("utf-8")).hexdigest()[:10]


def porownaj(urls, stan, stare_hashe):
    """Zwraca (zmiany, nowy_stan, niedostepne).

    zmiany: lista {url, nowe: [linie], zniknely: [krótkie linie], linie: [cały tekst]}
    """
    zmiany, nowy, niedostepne, teksty = [], {}, [], {}
    for url in urls:
        adres = czysty_url(url)
        if adres in nowy or adres in niedostepne:
            continue
        wynik = pobierz(url)
        if wynik is None:
            niedostepne.append(adres)
            if adres in stan:
                nowy[adres] = stan[adres]  # zostaje ostatni znany stan
            continue
        linie, odcisk, pdfy = wynik
        teksty[adres] = linie
        klucze = [klucz(l) for l in linie]
        nowy[adres] = {"linie": klucze, "pdf": sorted(pdfy)}
        if adres in stan:
            byly = set(stan[adres]["linie"])
            nowe = [l for l, k in zip(linie, klucze) if k not in byly]
            zniknely = [k for k in stan[adres]["linie"] if k not in set(klucze) and not k.startswith("#")]
            nowe += [f"[nowy dokument PDF] {pdfy[p]} {p}" for p in pdfy if p not in set(stan[adres]["pdf"])]
        elif stare_hashe.get(url) == odcisk:
            continue  # pierwszy przebieg po zmianie skryptu: strona taka sama jak przy ostatnim sprawdzeniu
        else:
            nowe, zniknely = linie, []
        if nowe or zniknely:
            zmiany.append({"url": adres, "nowe": nowe, "zniknely": zniknely, "linie": linie})
    # linie powtarzające się na wielu podstronach (menu, banery, stopki) to nie zmiana oferty
    licznik = {}
    for z in zmiany:
        for l in set(x.lower() for x in z["nowe"]):
            licznik[l] = licznik.get(l, 0) + 1
    for z in zmiany:
        z["nowe"] = [l for l in z["nowe"] if l.startswith("[nowy dokument PDF]") or licznik[l.lower()] < 5]
    return [z for z in zmiany if z["nowe"] or z["zniknely"]], nowy, niedostepne


def wczytaj_stan(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def zapisz_stan(path, stan):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(stan, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
