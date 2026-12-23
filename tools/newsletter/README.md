# Wedding newsletter

Newsletters in the website's style, sent through **Mailgun** from
`hello@mail.beatriceandjoseph.wedding`. Your Gmail account never sends anything,
so it can't be rate-limited, flagged or banned. It only receives replies,
through the `Reply-To` header.

## One-time setup

1. **Mailgun account.** Sign up at mailgun.com and pick the Basic plan.
2. **Add the sending domain.** Go to *Sending → Domains → Add new domain*:
   - Domain: `mail.beatriceandjoseph.wedding`
   - Region: **EU**
   - DKIM key length: 2048
3. **Add the DNS records in Squarespace.** Go to *Domains →
   beatriceandjoseph.wedding → DNS → Custom records*, and add each record
   Mailgun shows you. In Squarespace's *Name* field, leave off
   `.beatriceandjoseph.wedding`:
   - SPF: TXT, name `mail`, value `v=spf1 include:mailgun.org ~all`
   - DKIM: TXT, name `<selector>._domainkey.mail`, value from Mailgun
   - MX: name `mail`, values `mxa.eu.mailgun.org` and `mxb.eu.mailgun.org`
     (priority 10). These handle bounces.
   - You can skip the tracking CNAME, because tracking is turned off.

   If Mailgun shows something different from this list, follow Mailgun.

   Don't touch the existing root records. `v=spf1 -all` and the strict DMARC
   `p=reject` stay as they are. They stop anyone from faking emails from the
   domain, and Mailgun's DKIM on `mail.` passes them.
4. Click **Verify DNS settings** in Mailgun. This is often quick but can take
   up to 48 hours.
5. **API key.** Go to *Mailgun → API Security → Add new key*, copy it, then
   create your settings file:

   ```bash
   cp tools/newsletter/.env.example tools/newsletter/.env
   ```

   Fill in `.env`. It's gitignored and never committed.

## Replies

`NEWSLETTER_REPLY_TO` is `hello@mail.beatriceandjoseph.wedding`. A Mailgun route
(Mailgun > Receiving, EU region) forwards that address to both of us, so the
Mailgun account has to stay open for replies to arrive.

## Writing an issue

Copy `issues/example.md`. The header sets the subject, the inbox preview line
(`preheader`), the small red `kicker`, the `title` and the header `image`
(a file in `site/static/email/`, or `none`). Optional header lines: `photos`
(a row of photos, `file.jpg | description ; file2.jpg | description`),
`closing_photo` (one photo above the sign-off), `closing` and `signature` (the sign-off), `footer_button: no`, and
`lang: fr` for a French letter (date line and footer switch to French). The body uses:

| Write | Get |
|---|---|
| `{first_name}` | the guest's first name |
| `**bold**`, `*italic*`, `[text](url)` | the usual |
| `## Heading` | serif heading |
| `### Label` | small red label |
| `- item` lines | a list |
| `> text` | a highlighted note |
| `[[Button text]](url)` | a black pill button |

## Sending

```bash
# 1. look at it (opens fine in any browser)
python3 tools/newsletter/newsletter.py preview tools/newsletter/issues/example.md

# 2. send one copy to yourself
python3 tools/newsletter/newsletter.py send tools/newsletter/issues/example.md --test

# 3. dry run against the guest list (sends nothing)
python3 tools/newsletter/newsletter.py send tools/newsletter/issues/example.md --guests tools/newsletter/guests.csv

# 4. the real thing (asks you to type "send N" first)
python3 tools/newsletter/newsletter.py send tools/newsletter/issues/example.md --guests tools/newsletter/guests.csv --for-real
```

To pick who gets it and in which language, run
`python3 tools/newsletter/guest_editor.py` and open http://localhost:8002. It
edits `guests.csv` and never sends anything.

`guests.csv` is gitignored. A `send` column with `no` skips that guest. It needs an `email` column, and can also have
`name`, `unsubscribed` (put `yes` for anyone who asked to stop) and `lang`.
Put `fr` in `lang` for French guests; empty means English. A `lang: fr` issue only
goes to the `fr` guests, and an English one only to the others.

Each guest gets their own email, with no shared recipient list. Successful
sends are logged in `out/<issue>-sent.txt`, so re-running after an error only
sends to the people who were missed. Click and open tracking is off.
