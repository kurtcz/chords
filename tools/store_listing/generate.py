#!/usr/bin/env python3
"""Generate fastlane store metadata from tools/store_listing/listings_*.py.

Writes:
  fastlane/metadata/android/<play-locale>/{title,short_description,full_description}.txt
  fastlane/metadata/android/<play-locale>/images/{icon,featureGraphic}.png  (from icon512.png and
    branding/store/google-play-feature/<lang>.png, rendered by feature.py)
  fastlane/metadata/android/<play-locale>/images/phoneScreenshots/*.png  (the same English
    branding/store/google-play-phone/*.png in every locale; git-ignored copies)
  fastlane/metadata/ios/<asc-locale>/{name,subtitle,promotional_text,keywords,description}.txt
  fastlane/screenshots/<asc-locale>/*.png  (the same English branding/store/app-store-* screenshots
    in every locale, numbered in ASC_SHOT_ORDER; git-ignored copies)

Run from anywhere:  python3 tools/store_listing/generate.py
"""
import importlib.util
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = ROOT / "fastlane" / "metadata"
FEATURE_DIR = ROOT / "branding" / "store" / "google-play-feature"
PHONE_DIR = ROOT / "branding" / "store" / "google-play-phone"
SHOTS_OUT = ROOT / "fastlane" / "screenshots"

# App Store screenshot sets (deliver tells the devices apart by pixel size) and the order they
# appear in on the store: deliver uploads each device's screenshots sorted by file name.
ASC_SHOT_DIRS = ["app-store-iphone-6.9", "app-store-iphone-6.3", "app-store-ipad-13"]
ASC_SHOT_ORDER = ["chord", "tuner", "metronome", "shape", "key", "circle", "progressions", "settings"]

# language -> (Google Play locales, App Store Connect locales)
LOCALES = {
    "en": (["en-US", "en-GB", "en-AU", "en-CA", "en-IN"], ["en-US", "en-GB", "en-AU", "en-CA"]),
    "ar": (["ar"], ["ar-SA"]),
    "bg": (["bg"], []),
    "ca": (["ca"], ["ca"]),
    "cs": (["cs-CZ"], ["cs"]),
    "da": (["da-DK"], ["da"]),
    "de": (["de-DE"], ["de-DE"]),
    "el": (["el-GR"], ["el"]),
    "es": (["es-ES", "es-419", "es-US"], ["es-ES", "es-MX"]),
    "et": (["et"], []),
    "fi": (["fi-FI"], ["fi"]),
    "fr": (["fr-FR", "fr-CA"], ["fr-FR", "fr-CA"]),
    "he": (["iw-IL"], ["he"]),
    "hi": (["hi-IN"], ["hi"]),
    "hr": (["hr"], ["hr"]),
    "hu": (["hu-HU"], ["hu"]),
    "id": (["id"], ["id"]),
    "it": (["it-IT"], ["it"]),
    "ja": (["ja-JP"], ["ja"]),
    "ko": (["ko-KR"], ["ko"]),
    "lt": (["lt"], []),
    "lv": (["lv"], []),
    "ms": (["ms"], ["ms"]),
    "nb": (["no-NO"], ["no"]),
    "nl": (["nl-NL"], ["nl-NL"]),
    "pl": (["pl-PL"], ["pl"]),
    "pt-BR": (["pt-BR"], ["pt-BR"]),
    "pt": (["pt-PT"], ["pt-PT"]),
    "ro": (["ro"], ["ro"]),
    "ru": (["ru-RU"], ["ru"]),
    "sk": (["sk"], ["sk"]),
    "sl": (["sl"], []),
    "sr": (["sr"], []),
    "sv": (["sv-SE"], ["sv"]),
    "th": (["th"], ["th"]),
    "tr": (["tr-TR"], ["tr"]),
    "uk": (["uk"], ["uk"]),
    "vi": (["vi"], ["vi"]),
    "zh-Hans": (["zh-CN"], ["zh-Hans"]),
    "zh-Hant": (["zh-TW", "zh-HK"], ["zh-Hant"]),
}

# App Store names are unique per locale; where "Chord Expert" is taken by another app,
# that App Store locale gets a longer name (Google Play titles are not affected).
ASC_NAMES = {
    "en-US": "Chord Expert: Guitar & Ukulele",
}

# App Store Connect wants these for every localization, not just the primary one.
PRIVACY_URL = "https://github.com/kurtcz/chords/blob/master/PRIVACY.md"
SUPPORT_URL = "https://chordexpert.freeforums.net/"

LIMITS = {"name": 30, "subtitle": 30, "short": 80, "promo": 170, "keywords": 100, "desc": 4000}


def load():
    listings = {}
    for path in sorted(HERE.glob("listings_*.py")):
        spec = importlib.util.spec_from_file_location(path.stem, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for lang, data in module.LISTINGS.items():
            if lang in listings:
                sys.exit(f"{lang} defined twice ({path.name})")
            listings[lang] = data
    return listings


def check(listings):
    errors = []
    for lang, data in listings.items():
        data.setdefault("name", "Chord Expert")
        data["desc"] = data["desc"].strip() + "\n"
        for field, limit in LIMITS.items():
            if field not in data:
                errors.append(f"{lang}: missing {field}")
                continue
            value = data[field].strip() if field != "desc" else data[field]
            size = len(value)
            if field == "keywords":
                size = len(value.encode("utf-8"))  # App Store counts keyword bytes
                if ", " in value:
                    errors.append(f"{lang}: keywords must not have spaces after commas")
            if size > limit:
                errors.append(f"{lang}: {field} is {size} > {limit}: {value[:60]}…")
    missing = set(LOCALES) - set(listings)
    unknown = set(listings) - set(LOCALES)
    errors += [f"{lang}: no text" for lang in sorted(missing)]
    errors += [f"{lang}: no locale mapping" for lang in sorted(unknown)]
    asc_locales = {loc for _, asc in LOCALES.values() for loc in asc}
    for loc, name in ASC_NAMES.items():
        if loc not in asc_locales:
            errors.append(f"ASC_NAMES: unknown App Store locale {loc}")
        if len(name) > LIMITS["name"]:
            errors.append(f"ASC_NAMES: {loc} name is {len(name)} > {LIMITS['name']}")
    return errors


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + "\n", encoding="utf-8")


def main():
    listings = load()
    errors = check(listings)
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    # What's New is written per release, not generated: keep it across regeneration.
    notes = {f.parent.name: f.read_text(encoding="utf-8") for f in (OUT / "ios").glob("*/release_notes.txt")}
    for sub in ("android", "ios"):
        shutil.rmtree(OUT / sub, ignore_errors=True)
    shutil.rmtree(SHOTS_OUT, ignore_errors=True)
    asc_shots = []
    for folder in ASC_SHOT_DIRS:
        pngs = {p.stem.split("-", 1)[1]: p for p in (ROOT / "branding" / "store" / folder).glob("*.png")}
        if sorted(pngs) != sorted(ASC_SHOT_ORDER):
            sys.exit(f"{folder}: screenshots {sorted(pngs)} do not match ASC_SHOT_ORDER")
        device = folder.removeprefix("app-store-")
        for i, name in enumerate(ASC_SHOT_ORDER, 1):
            asc_shots.append((pngs[name], f"{i:02d}-{name}-{device}.png"))
    for lang, (play, asc) in LOCALES.items():
        d = listings[lang]
        for loc in play:
            base = OUT / "android" / loc
            write(base / "title.txt", d["name"])
            write(base / "short_description.txt", d["short"])
            write(base / "full_description.txt", d["desc"])
            images = base / "images"
            images.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / "icon512.png", images / "icon.png")
            shutil.copyfile(FEATURE_DIR / f"{lang}.png", images / "featureGraphic.png")
            # A translated listing keeps its own screenshots, so every locale gets the new ones.
            shots = images / "phoneScreenshots"
            shots.mkdir(exist_ok=True)
            for png in sorted(PHONE_DIR.glob("*.png")):
                shutil.copyfile(png, shots / png.name)
        for loc in asc:
            base = OUT / "ios" / loc
            write(base / "name.txt", ASC_NAMES.get(loc, d["name"]))
            write(base / "subtitle.txt", d["subtitle"])
            write(base / "promotional_text.txt", d["promo"])
            write(base / "keywords.txt", d["keywords"])
            write(base / "description.txt", d["desc"])
            write(base / "privacy_url.txt", PRIVACY_URL)
            write(base / "support_url.txt", SUPPORT_URL)
            if loc in notes:
                write(base / "release_notes.txt", notes[loc])
            # Every locale gets its own copy, so none falls back to the primary language's set.
            shots = SHOTS_OUT / loc
            shots.mkdir(parents=True, exist_ok=True)
            for src, name in asc_shots:
                shutil.copyfile(src, shots / name)
    plays = sum(len(p) for p, _ in LOCALES.values())
    ascs = sum(len(a) for _, a in LOCALES.values())
    print(f"{len(listings)} languages -> {plays} Google Play and {ascs} App Store locales in {OUT}")


if __name__ == "__main__":
    main()
