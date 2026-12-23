#!/usr/bin/env python3
"""Wedding newsletter: render an issue with the site-styled template and send
it through Mailgun (never through Gmail).

  preview  ISSUE                      render to out/ISSUE.html to look at
  send     ISSUE --test               send one copy to TEST_TO
  send     ISSUE --guests guests.csv  dry run: list who would get it
  send     ISSUE --guests guests.csv --for-real
                                      really send (asks you to confirm)

Settings come from tools/newsletter/.env (see .env.example). Standard library
only, no pip install needed.
"""

from __future__ import annotations

import argparse
import base64
import csv
import html
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
SITE_URL = "https://www.beatriceandjoseph.wedding"
LOCAL_ASSETS = "http://localhost:8000"

SANS = "Jost,'Helvetica Neue',Helvetica,Arial,sans-serif"
SERIF = "'Cormorant Garamond',Georgia,'Times New Roman',serif"

# the fixed wording around a letter, picked by the issue's "lang:" line
WORDS = {
    "en": {
        "date_line": "1st May 2027 · Château de Mairy",
        "why": "You're receiving this because you're invited to our wedding.",
        "questions": "Questions? Just reply to this email.",
        "stop": "Stop these updates",
        "stop_subject": "Please stop the wedding updates",
        "text_footer": "Reply to this email with any questions, or to stop these updates.",
        "website": "Visit our website",
        "kicker": "Wedding news",
        "closing": "See you in Champagne!",
        "signature": "With love, Beatrice & Joseph",
        "no_name": "there",
    },
    "fr": {
        "date_line": "1er mai 2027 · Château de Mairy",
        "why": "Vous recevez cet e-mail car vous êtes invités à notre mariage.",
        "questions": "Une question\u00a0? Répondez simplement à cet e-mail.",
        "stop": "Ne plus recevoir ces nouvelles",
        "stop_subject": "Merci de ne plus m'envoyer les nouvelles du mariage",
        "text_footer": "Répondez à cet e-mail pour toute question, ou pour ne plus recevoir ces nouvelles.",
        "website": "Visiter notre site",
        "kicker": "Nouvelles du mariage",
        "closing": "À très vite en Champagne\u00a0!",
        "signature": "Avec tout notre amour, Beatrice & Joseph",
        "no_name": "à vous",
    },
}


# ---------------------------------------------------------------- settings

def load_env() -> dict:
    env = {}
    path = HERE / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                env[key.strip()] = value.strip().strip('"').strip("'")
    env.update({k: v for k, v in os.environ.items() if k.startswith(("MAILGUN_", "NEWSLETTER_"))})
    return env


def need(env: dict, key: str) -> str:
    value = env.get(key, "")
    if not value:
        sys.exit(f"Missing {key} in tools/newsletter/.env (see .env.example)")
    return value


# ---------------------------------------------------------------- issue files

def read_issue(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    meta = {}
    match = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not match:
        sys.exit(f"{path} must start with a --- header --- block (see issues/example.md)")
    for line in match.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    for key in ("subject", "title"):
        if not meta.get(key):
            sys.exit(f"{path}: the header needs a '{key}:' line")
    meta["lang"] = meta.get("lang", "en").lower()
    if meta["lang"] not in WORDS:
        sys.exit(f"{path}: lang must be one of {', '.join(WORDS)}")
    return meta, match.group(2).strip()


def inline(text: str) -> str:
    text = html.escape(text, quote=False)
    text = re.sub(r"\[(.+?)\]\((\S+?)\)",
                  lambda m: f'<a href="{html.escape(m.group(2))}" style="color:#1f45c8;">{m.group(1)}</a>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)
    return text


def body_to_html(body: str) -> str:
    out = []
    for block in re.split(r"\n\s*\n", body):
        block = block.strip()
        if not block:
            continue
        lines = block.splitlines()
        button = re.fullmatch(r"\[\[(.+?)\]\]\((\S+?)\)", block)
        if button:
            label, url = html.escape(button.group(1)), html.escape(button.group(2))
            out.append(
                '<table role="presentation" align="center" cellpadding="0" cellspacing="0" border="0" style="margin:6px auto 22px;">'
                '<tr><td style="border-radius:999px;background:#1d1c1a;">'
                f'<a href="{url}" style="display:inline-block;padding:13px 26px;font-family:{SANS};font-size:12px;'
                'font-weight:600;letter-spacing:2px;text-transform:uppercase;color:#ffffff;text-decoration:none;">'
                f"{label}</a></td></tr></table>")
        elif block.startswith("### "):
            out.append(f'<p style="margin:26px 0 4px;font-family:{SANS};font-size:11px;font-weight:600;'
                       f'letter-spacing:2px;text-transform:uppercase;color:#d8283b;">{inline(block[4:])}</p>')
        elif block.startswith("## "):
            out.append(f'<h2 style="margin:6px 0 10px;font-family:{SERIF};font-weight:500;font-size:28px;'
                       f'line-height:1.2;color:#1d1c1a;">{inline(block[3:])}</h2>')
        elif all(l.startswith("- ") for l in lines):
            items = "".join(f'<li style="margin:0 0 6px;">{inline(l[2:])}</li>' for l in lines)
            out.append(f'<ul style="margin:0 0 18px;padding-left:22px;">{items}</ul>')
        elif all(l.startswith(">") for l in lines):
            inner = inline(" ".join(l.lstrip("> ").strip() for l in lines))
            out.append('<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
                       'style="margin:4px 0 20px;"><tr><td style="background:#ffffff;border:1px solid #e6dfd1;'
                       f'border-left:4px solid #2f7be0;border-radius:6px;padding:14px 18px;">{inner}</td></tr></table>')
        else:
            # a line that is all bold gets a line of its own, sized so about 70 characters fit
            parts = [f'<span style="display:block;font-size:15px;">{inline(l.strip())}</span>'
                     if len(lines) > 1 and re.fullmatch(r"\*\*[^*]+\*\*", l.strip()) else inline(l) for l in lines]
            out.append(f'<p style="margin:0 0 16px;">{" ".join(parts)}</p>')
    return "\n".join(out)


def body_to_text(body: str) -> str:
    text = re.sub(r"\[\[(.+?)\]\]\((\S+?)\)", r"\1: \2", body)
    text = re.sub(r"\[(.+?)\]\((\S+?)\)", r"\1 (\2)", text)
    text = re.sub(r"^#{2,3} ", "", text, flags=re.M)
    text = re.sub(r"^> ?", "", text, flags=re.M)
    return text.replace("**", "").replace("*", "")


def photo_list(meta: dict, key: str = "photos") -> list[tuple[str, str]]:
    """photos: a.jpg | alt text ; b.jpg | alt text"""
    photos = []
    for item in filter(str.strip, meta.get(key, "").split(";")):
        name, _, alt = item.partition("|")
        photos.append((name.strip(), alt.strip()))
    return photos


def render(meta: dict, body: str, asset_base: str, unsubscribe_url: str, first_name: str) -> tuple[str, str]:
    words = WORDS[meta["lang"]]
    body = body.replace("{first_name}", first_name)
    image = meta.get("image", "header-chateau.jpg")
    image_block = ""
    if image.lower() != "none":
        alt = html.escape(meta.get("image_alt", "Château de Mairy"))
        image_block = (f'<tr><td style="padding:0;"><img src="{asset_base}/static/email/{html.escape(image)}" '
                       f'width="600" alt="{alt}" style="display:block;width:100%;max-width:600px;height:auto;border:0;" /></td></tr>')
    photos = photo_list(meta)
    if photos:
        width = 100 // len(photos)
        cells = "".join(
            f'<td width="{width}%" valign="top" style="padding:0 4px;"><img src="{asset_base}/static/email/{html.escape(name)}" '
            f'width="{520 // len(photos) - 8}" alt="{html.escape(alt)}" '
            'style="display:block;width:100%;height:auto;border:0;border-radius:4px;" /></td>'
            for name, alt in photos)
        image_block += ('<tr><td style="padding:6px 36px 0;"><table role="presentation" width="100%" cellpadding="0" '
                        f'cellspacing="0" border="0"><tr>{cells}</tr></table></td></tr>')
    closing = meta.get("closing", words["closing"])
    signature = meta.get("signature", words["signature"])
    closing_photo = ""
    for name, alt in photo_list(meta, "closing_photo"):
        closing_photo += (f'<img src="{asset_base}/static/email/{html.escape(name)}" width="380" alt="{html.escape(alt)}" '
                          'style="display:block;width:100%;max-width:380px;height:auto;margin:0 auto 14px;border:0;" />')
    footer_button = ""
    if meta.get("footer_button", "yes").lower() not in ("no", "none"):
        footer_button = (
            '<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:22px auto 0;"><tr>'
            f'<td style="border-radius:999px;background:#1d1c1a;"><a href="{SITE_URL}" style="display:inline-block;'
            f'padding:13px 26px;font-family:{SANS};font-size:12px;font-weight:600;letter-spacing:2px;'
            'text-transform:uppercase;color:#ffffff;text-decoration:none;">' + words["website"] + '</a></td></tr></table>')
    values = {
        "lang": meta["lang"],
        **{key: html.escape(words[key], quote=False) for key in ("date_line", "why", "questions", "stop")},
        "closing_photo": closing_photo,
        "closing": html.escape(closing),
        "signature": html.escape(signature),
        "footer_button": footer_button,
        "subject": html.escape(meta["subject"]),
        "preheader": html.escape(meta.get("preheader", "")),
        "kicker": html.escape(meta.get("kicker", words["kicker"])),
        "title": html.escape(meta["title"]),
        "image_block": image_block,
        "body": body_to_html(body),
        "asset_base": asset_base,
        "unsubscribe_url": html.escape(unsubscribe_url),
    }
    page = (HERE / "template.html").read_text(encoding="utf-8")
    page = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], page)
    text = (f"{meta['title']}\n\n{body_to_text(body)}\n\n{closing}\n{signature}\n"
            f"{SITE_URL}\n\n{words['why']} {words['text_footer']}\n")
    return page, text


# ---------------------------------------------------------------- sending

def unsubscribe_mailto(reply_to: str, lang: str) -> str:
    return f"mailto:{reply_to}?subject=" + urllib.parse.quote(WORDS[lang]["stop_subject"])


def mailgun_send(env: dict, to: str, subject: str, page: str, text: str, tag: str) -> str:
    region = env.get("MAILGUN_REGION", "eu").lower()
    host = "api.eu.mailgun.net" if region == "eu" else "api.mailgun.net"
    domain = need(env, "MAILGUN_DOMAIN")
    reply_to = need(env, "NEWSLETTER_REPLY_TO")
    fields = [
        ("from", need(env, "NEWSLETTER_FROM")),
        ("to", to),
        ("subject", subject),
        ("html", page),
        ("text", text),
        ("h:Reply-To", reply_to),
        ("o:tag", tag),
        # no click/open tracking: links stay as written and nothing is rewritten
        ("o:tracking", "no"),
        ("o:tracking-clicks", "no"),
        ("o:tracking-opens", "no"),
    ]
    request = urllib.request.Request(
        f"https://{host}/v3/{domain}/messages",
        data=urllib.parse.urlencode(fields).encode(),
        headers={"Authorization": "Basic " + base64.b64encode(f"api:{need(env, 'MAILGUN_API_KEY')}".encode()).decode()},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read().decode()
    except urllib.error.HTTPError as err:
        sys.exit(f"Mailgun refused the message to {to}: HTTP {err.code} {err.read().decode()[:300]}")


def assets_are_live(meta: dict) -> None:
    image = meta.get("image", "header-chateau.jpg")
    names = ["wave.png"] + ([] if image.lower() == "none" else [image])
    names += [name for name, _ in photo_list(meta) + photo_list(meta, "closing_photo")]
    for name in names:
        url = f"{SITE_URL}/static/email/{name}"
        try:
            urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=15)
        except Exception:
            sys.exit(f"{url} isn't live yet. Deploy the site first so the images show in the email.")


def read_guests(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    guests, seen = [], set()
    for row in rows:
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        if row.get("send", "").lower() not in ("", "yes"):
            continue
        email = row.get("email", "").lower()
        if not email or email in seen:
            continue
        if row.get("unsubscribed", "").lower() in ("yes", "y", "true", "1", "x"):
            continue
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            print(f"  skipping invalid address: {email}")
            continue
        lang = row.get("lang", "").lower() or "en"
        if lang not in WORDS:
            sys.exit(f"{path}: {email} has lang '{lang}', use one of {', '.join(WORDS)} (empty means en)")
        seen.add(email)
        guests.append({"email": email, "lang": lang,
                       "first_name": (row.get("name", "").split() or [WORDS[lang]["no_name"]])[0]})
    return guests


# ---------------------------------------------------------------- commands

def cmd_preview(args, env) -> None:
    meta, body = read_issue(args.issue)
    reply_to = env.get("NEWSLETTER_REPLY_TO", "you@example.com")
    page, text = render(meta, body, LOCAL_ASSETS if args.local else SITE_URL, unsubscribe_mailto(reply_to, meta["lang"]), "Joseph")
    OUT.mkdir(exist_ok=True)
    target = OUT / f"{args.issue.stem}.html"
    target.write_text(page, encoding="utf-8")
    (OUT / f"{args.issue.stem}.txt").write_text(text, encoding="utf-8")
    print(f"Subject: {meta['subject']}\nWrote {target}")


def cmd_send(args, env) -> None:
    meta, body = read_issue(args.issue)
    assets_are_live(meta)
    reply_to = need(env, "NEWSLETTER_REPLY_TO")
    tag = args.issue.stem[:120]

    if args.test:
        to = need(env, "NEWSLETTER_TEST_TO")
        page, text = render(meta, body, SITE_URL, unsubscribe_mailto(reply_to, meta["lang"]), "Joseph")
        print(mailgun_send(env, to, "[TEST] " + meta["subject"], page, text, tag + "-test"))
        print(f"Test sent to {to}")
        return

    if not args.guests:
        sys.exit("Use --test to send to yourself, or --guests guests.csv for the real list.")
    everyone = read_guests(args.guests)
    guests = [g for g in everyone if g["lang"] == meta["lang"]]
    if len(everyone) > len(guests):
        print(f"This issue is in '{meta['lang']}': leaving out {len(everyone) - len(guests)} guests who get another language.")
    log = OUT / f"{args.issue.stem}-sent.txt"
    already = set(log.read_text().split()) if log.exists() else set()
    todo = [g for g in guests if g["email"] not in already]
    print(f"Subject: {meta['subject']}\n{len(guests)} guests, {len(already & {g['email'] for g in guests})} already sent, "
          f"{len(todo)} to send.")
    if not args.for_real:
        for guest in todo:
            print(f"  would send to {guest['email']} (Hi {guest['first_name']})")
        print("Dry run only. Add --for-real to send.")
        return
    if input(f'Type "send {len(todo)}" to send for real: ').strip() != f"send {len(todo)}":
        sys.exit("Not sent.")
    OUT.mkdir(exist_ok=True)
    for i, guest in enumerate(todo, 1):
        page, text = render(meta, body, SITE_URL, unsubscribe_mailto(reply_to, meta["lang"]), guest["first_name"])
        mailgun_send(env, guest["email"], meta["subject"], page, text, tag)
        with log.open("a") as handle:
            handle.write(guest["email"] + "\n")
        print(f"  {i}/{len(todo)} sent to {guest['email']}")
        time.sleep(1)  # gentle pace
    print("Done.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("preview")
    p.add_argument("issue", type=Path)
    p.add_argument("--local", action="store_true", help="load images from the local preview server")
    s = sub.add_parser("send")
    s.add_argument("issue", type=Path)
    s.add_argument("--test", action="store_true")
    s.add_argument("--guests", type=Path)
    s.add_argument("--for-real", action="store_true")
    args = parser.parse_args()
    env = load_env()
    {"preview": cmd_preview, "send": cmd_send}[args.command](args, env)


if __name__ == "__main__":
    main()
