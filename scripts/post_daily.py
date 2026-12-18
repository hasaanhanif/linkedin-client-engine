"""Schedule two distinct illustrated LinkedIn posts per day through Buffer."""
import argparse
from datetime import datetime, timedelta, timezone, date
from difflib import SequenceMatcher
import json
import os
from pathlib import Path
import re
import subprocess
import time
from zoneinfo import ZoneInfo

from common import buffer_graphql, generate_with_gemini, required

ROOT = Path(__file__).resolve().parent.parent
HISTORY = ROOT / "data" / "post_history.json"
DOCS_MEDIA = ROOT / "docs" / "media"
LOCAL_TZ = ZoneInfo("Asia/Karachi")
SLOTS = [("UK", "Europe/London", 9), ("US", "America/New_York", 12)]
SERVICES = [
    ("WordPress", ["mobile quote requests", "product page delivery details", "service area pages", "failed form notifications", "booking availability", "checkout friction", "site speed", "trust on a landing page"]),
    ("n8n AI Automation", ["routing enquiries with human review", "duplicate CRM entries", "brief extraction", "support escalation", "missed follow-ups", "appointment reminders", "order exceptions", "handover notes"]),
    ("Data Analytics", ["lead quality by source", "quote acceptance", "booked versus attended calls", "repeat orders", "profit by product", "ageing deals", "capacity planning", "campaign tracking"]),
    ("Full-Stack Development", ["client approval portals", "booking conflicts", "stock availability", "order tracking", "permissions for client files", "a searchable catalogue", "project handoffs", "customer onboarding"]),
]
BUYERS = ["a design agency owner", "a local home services director", "a small online shop owner", "a B2B services founder", "a training provider", "a specialist distributor", "a consultancy owner"]
ANGLES = ["a five-minute diagnostic", "a before/after example", "a costly exception to test", "a decision between two designs", "a small prototype to try", "a simple buying checklist"]

def load_history():
    if not HISTORY.exists():
        return []
    data = json.loads(HISTORY.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise RuntimeError("History file must contain a JSON list.")
    return data


def save_history(rows):
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    HISTORY.write_text(json.dumps(rows[-100:], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def slot_number(now):
    return int(now.astimezone(LOCAL_TZ).hour >= 18)


def choose_topic(now):
    day = (now.date() - date(2026, 11, 16)).days
    slot = slot_number(now)
    index = (day + 2 * (day // 28 + slot)) % 4
    service, topics = SERVICES[index]
    return service, topics[(day // 4 + slot * 3) % len(topics)], ANGLES[(day // 2 + slot) % len(ANGLES)]


def build_prompt(now, history):
    service, focus, angle = choose_topic(now)
    market = SLOTS[slot_number(now)][0]
    buyer = BUYERS[(now.toordinal() + 3 * slot_number(now)) % len(BUYERS)]
    recent = [item.get("text", "")[:140] for item in history[-18:]]
    return f"""Write one English LinkedIn post for Muhammad Hasaan Hanif, an independent developer.
Reach {buyer} in the {market}, using local spelling and familiar business vocabulary.
Service: {service}. Topic: {focus}. Angle: {angle}. Choose one realistic business moment.
Write like a thoughtful practitioner talking to one busy buyer. Your first line must put
the reader in a specific situation: a customer hesitating at a field, a lost order, a report
that hides a decision. Pick one. Avoid recycled openings such as "Imagine", "Ever wonder",
"Most businesses", and "In today's". Include one concrete detail worth saving or sharing. Give a specific test,
sample wording, or small design change they can try. Explain why it matters to their business.
Use short, natural paragraphs, 550-950 characters total. Make the relevance to {service} clear. Avoid a stock sales pitch.
End with one low-pressure next step. Invite an enquiry about a precise deliverable I can build,
or invite a relevant connection around a concrete problem. Vary the wording and hook.
No engagement bait, generic AI slogans, filler, emoji, markdown, hashtags, links or fake urgency.
NEVER invent clients, proof, personal history, case studies, numbers, testimonials, results,
prices, guarantees or credentials. Clearly frame examples as hypothetical. No sensitive data.
Return only JSON with keys post, headline, steps. headline is an intriguing 3-7 word question
or statement specific to this problem, max 40 characters. steps is an array of exactly three
[short action, detail] pairs forming a useful diagnostic diagram that works on its own.
Each action is 2-4 words (max 22 characters). Each detail is a highly specific instruction
or example (max 43 characters). Match the caption. Use plain English, no numbering.
Before finalising, read the post as a prospective buyer. Rewrite any vague line that would
also fit another service. The image should teach one memorable idea even if nobody opens the
post. Keep each diagram label concrete, concise and visually distinct. Avoid repeating a CTA.
Avoid these previous hooks and ideas: {json.dumps(recent, ensure_ascii=False)}"""


# Original starting examples, each paired with a concrete visual walkthrough.
START = {
    "2026-12-20-US": {
        "headline": "Which channel books more calls?",
        "steps": [["Group leads", "Separate search and referrals"], ["Count booked calls", "Compare the same period"], ["Check lead quality", "Look at which calls became work"]],
        "post": """Would you spend more on the channel that brought in 40 leads or the one that brought in 16?

Imagine a small agency reviewing a month of inquiries. Search brought 40 leads and four booked calls. Referrals brought 16 leads and eight calls.

A dashboard sorted by lead volume puts search first. Sort by booked calls and the story changes.

Before moving any budget, add two more columns for cost and signed work. Give both groups the same time to convert and count each potential customer once.

If your reports stop at form submissions, message me the names of your CRM and analytics tools. I can help you plan a dashboard that follows an inquiry through to a sale."""
    },

    "2026-12-18-US": {
        "headline": "Can a customer get a quote on mobile?",
        "steps": [["Choose a service", "Example: fix a leaking faucet"], ["Check the ZIP code", "Confirm the address is in range"], ["Request a callback", "Show when to expect a reply"]],
        "post": """Try requesting a quote on your own website with one thumb.

Imagine a homeowner looking at a leak under the kitchen sink. They find your plumbing business on Google, tap “Get a quote” and land on a blank message box.

What should they type? Do you even cover their ZIP code?

On a WordPress site, I’d start with a service selector, check the service area, then ask for a callback number. The confirmation should say when someone will respond.

One last test matters just as much. Submit a request from your phone and check that it reaches the person who handles bookings.

If you run a local service business, send me your website URL and the job you most want to book. I can suggest where to simplify the quote process."""
    },
    "2026-12-19-UK": {
        "headline": "Which design did they approve?",
        "steps": [["Show one version", "Open the current proof, with its date"], ["Record the decision", "Tie approval to that exact version"], ["Lock the handover", "Flag later edits for a fresh review"]],
        "post": """A client replies “Approved” on Friday. On Monday, the team spots two different PDFs in the email thread.

Which one goes to print?

For a design studio, that’s a useful test of whether a client portal is worth building. Start with one job and trace how a proof moves from upload to sign-off.

A small web app could show the latest proof, save each decision against its version and flag any change made after approval. The production team would see exactly which file was cleared.

If this happens at your agency, I’d be happy to talk through a full-stack build. Send me the step where your team usually has to chase a decision."""
    },
    "2026-12-19-US": {
        "headline": "One lead. Two sales calls?",
        "steps": [["Find a match", "Look up the email in your CRM"], ["Compare the request", "Retry or a new job?"], ["Alert one owner", "Flag unclear cases for review"]],
        "post": """A prospect submits your form twice. Do two sales reps call them?

Here’s a quick test for a service business. Send the same sample inquiry twice, then submit a different request using the same email address.

Check your CRM. You want one contact, a record of both real requests and a clear owner for each next step.

In n8n, I’d check the submission ID first, then look up the contact. An AI step can summarize the request for a rep. If the match is unclear, let someone review it before merging records or sending a reply.

Want to connect your WordPress form to your CRM? Message me the two tools you use and where duplicate work starts."""
    },
}


def validate_post(text, history):
    if not isinstance(text, str):
        raise ValueError("Gemini post wasn't a string")
    text = text.strip()
    if len(text) < 450 or len(text) > 1700:
        raise ValueError(f"Post length {len(text)} outside safe range 450–1700 characters")
    if text.lower().startswith("our client") or any(x in text.lower() for x in ("[your", "[company", "lorem ipsum", "```", "as an ai", "my client", " our client", "i built", "i helped")):
        raise ValueError("Post contains unverified anecdote or placeholder; review required")
    if re.search(r"(?:\d+(?:\.\d+)?\s*%|\$\s*\d+|\b\d+x\b)", text, re.IGNORECASE):
        raise ValueError("Post makes an unverified quantified claim; review required")
    for prior in history[-30:]:
        old = prior.get("text", "")
        if old and SequenceMatcher(None, old[:400], text[:400]).ratio() > 0.80:
            raise ValueError("Post too similar to a recent post")
    return text


def media_url_for(path: Path):
    rel = path.relative_to(ROOT).as_posix()
    return f"https://raw.githubusercontent.com/hasaanhanif/linkedin-client-engine/main/{rel}"


def diagram(path, service, headline, steps, seq):
    """Render exact workflow labels and sequence at a mobile-readable scale."""
    from PIL import Image, ImageDraw, ImageFont
    if len(steps) != 3 or not headline or len(headline) > 52:
        raise ValueError("Expected a short headline and three actions")
    for pair in steps:
        if len(pair) != 2 or not all(isinstance(s, str) and s.strip() and "\n" not in s for s in pair):
            raise ValueError("Malformed diagram step")
    ink, paper = "#101a2b", "#f9f8f1"
    bg, fg, accent, card, sub = [
        (ink, paper, "#c9fa58", "#1d2c43", "#d2deef"),
        ("#f7f2e9", ink, "#ff9769", "#ffffff", "#465069"),
        ("#122f31", "#fbf6df", "#7ce4cf", "#204442", "#cdf3df"),
        ("#eeeeff", ink, "#a99bff", "#ffffff", "#45446a"),
    ][seq % 4]
    img = Image.new("RGB", (1080, 1350), bg)
    d = ImageDraw.Draw(img)

    def font(size, bold=True):
        return ImageFont.truetype("DejaVuSans" + ("-Bold" if bold else "") + ".ttf", size)

    def line(x, y, text, size, limit, color=fg, bold=True, anchor="lm"):
        while size >= 27:
            f = font(size, bold)
            if d.textlength(text, font=f) <= limit:
                d.text((x, y), text, font=f, fill=color, anchor=anchor)
                return
            size -= 1
        raise ValueError("Caption too long for graphic")

    d.rounded_rectangle((65, 58, 122, 115), 16, fill=accent)
    for i in range(3):
        d.rounded_rectangle((77+i*12, 90-8*i, 84+i*12, 101), 3, fill=ink)
    line(143, 87, service.upper(), 30, 650)
    line(1014, 87, "FIELD NOTES", 27, 235, sub, anchor="rm")
    words = headline.split()
    for size in range(98, 53, -2):
        f = font(size)
        rows = [""]
        for word in words:
            candidate = (rows[-1] + " " + word).strip()
            if d.textlength(candidate, font=f) <= 948:
                rows[-1] = candidate
            else:
                rows.append(word)
        if len(rows) <= 3 and max(d.textlength(t, font=f) for t in rows) <= 948:
            break
    else:
        raise ValueError("Headline will not fit")
    for i, row in enumerate(rows):
        line(62, 302 + (i-(len(rows)-1)/2)*size*1.08, row, size, 954)
    def finish():
        d.line((65, 1208, 1015, 1208), fill=sub, width=2)
        line(65, 1274, "Muhammad Hasaan Hanif", 33, 550)
        line(1015, 1274, "Connect on LinkedIn", 29, 370, sub, False, "rm")
        path.parent.mkdir(parents=True, exist_ok=True)
        img.save(path, optimize=True)

    def panel(box, colour, radius=30):
        d.rounded_rectangle(box, radius, fill=colour)

    def arrow(x, y, colour):
        d.line((x-24, y, x+22, y), fill=colour, width=6)
        d.line((x+4, y-18, x+22, y, x+4, y+18), fill=colour, width=6)

    if path.stem == "2026-12-18-US":
        # A functional wireframe for the mobile quote journey.
        panel((85, 501, 1012, 1156), "#081e21", 49)
        panel((67, 483, 994, 1138), paper, 49)
        panel((431, 508, 630, 521), ink, 7)
        line(122, 589, "Request a quote", 56, 630, ink)
        line(935, 589, "DEMO", 27, 150, "#416466", True, "rm")
        line(122, 687, "What needs fixing?", 33, 750, ink)
        panel((122, 729, 938, 815), "#e1ebe7", 17)
        line(153, 771, "Leaking faucet", 38, 610, ink, False)
        d.line((851, 762, 869, 780, 887, 762), fill=ink, width=5)
        line(122, 879, "Service ZIP code", 33, 740, ink)
        panel((122, 921, 382, 1040), "#e1ebe7", 20)
        line(252, 981, "10001", 46, 212, ink, True, "mm")
        panel((407, 921, 938, 1040), accent, 20)
        line(448, 981, "Check coverage", 39, 370, ink)
        arrow(868, 981, ink)
        line(124, 1086, "Next step: choose a callback time", 30, 800, "#3c585a", False)
        return finish()

    if path.stem == "2026-12-19-UK":
        # Illustrate the version history the post proposes.
        line(66, 514, "EXAMPLE   /   CLIENT PROOF PORTAL", 29, 906, sub)
        for n, (version, status, shade) in enumerate([
            ("Proof_v2.pdf", "Replaced", "#e3e6eb"), ("Proof_v3.pdf", "Approved", "#aff2c9")
        ]):
            y = 565+n*203
            panel((65, y, 1015, y+177), card, 28)
            panel((98, y+23, 212, y+154), [ink,"#284c44"][n], 9)
            d.ellipse((116, y+46, 192, y+122), fill=[accent,"#bef065"][n])
            d.polygon([(100, y+147),(155, y+84),(210,y+147)], fill=paper)
            line(244, y+66, version, 45, 405, ink)
            line(244, y+124, ["Thursday","Friday"][n], 32, 385, sub, False)
            panel((677, y+47, 974, y+130), shade, 42)
            line(826, y+89, status, 35, 255, ink, True, "mm")
        panel((65, 1000, 1015, 1136), ink)
        line(116,1067,"New edit?",43,300,paper)
        arrow(444,1068,accent)
        line(533,1067,"Request approval",42,438,paper)
        return finish()

    if path.stem == "2026-12-19-US" or (seq % 5 == 1 and service == "n8n AI Automation" and all(len(pair[1]) <= 34 and len(pair[0]) <= 19 for pair in steps)):
        # Flow nodes use the exact decisions described in the copy.
        for i, (label, detail) in enumerate(steps):
            y = 577+i*236
            x = 82 if i != 1 else 245
            if i < 2:
                start, end = (202, 880) if not i else (880, 202)
                d.line((start,y+72,start,y+118,end,y+118,end,y+160),fill=fg,width=6)
                d.polygon([(end-18,y+146),(end+18,y+146),(end,y+168)],fill=fg)
            panel((x,y-82,x+753,y+82), accent if i == 1 else card, 31)
            if i == 1:
                d.polygon([(x+73,y-37),(x+110,y),(x+73,y+37),(x+36,y)],fill=ink)
                line(x+73,y,"?",35,50,accent,True,"mm")
            else:
                d.ellipse((x+39,y-34,x+107,y+34),fill=accent)
                arrow(x+73,y,ink)
            line(x+144,y-28,label,46,584,ink if i == 1 else fg)
            line(x+144,y+31,detail,32,588,ink if i == 1 else sub,False)
        return finish()

    if path.stem == "2026-12-20-US":
        line(67, 503, "ILLUSTRATIVE DATA   /   BOOKED CALLS", 30, 937, sub)
        for i, (src, leads, calls) in enumerate([("Search", 40, 4), ("Referrals", 16, 8)]):
            y = 578+214*i
            line(65, y, src, 45, 360)
            line(1014, y, f"{calls} calls from {leads} leads", 36, 575, fg, False, "rm")
            panel((65,y+53,1014,y+128),card,18)
            panel((65,y+53,65+int(949*calls/leads),y+128),accent,18)
            line(65+int(949*calls/leads)+22,y+92,f"{calls/leads:.0%}",35,124,fg)
        line(66,1050,"Call booking rate",51,900)
        line(67,1123,"Booked calls divided by inquiries",39,930,sub,False)
        return finish()

    if seq % 5 in (0, 3):
        # A browser-style checklist for web projects and dashboard reviews.
        panel((80,514,1015,1145), accent, 43)
        panel((62,496,997,1127), card, 43)
        for pos in [115,151,187]:
            d.ellipse((pos,538,pos+19,557),fill=fg)
        line(948,548,"PROJECT CHECKLIST",27,460,sub,True,"rm")
        d.line((62,600,995,600), fill=sub, width=2)
        for i, (label, detail) in enumerate(steps):
            y = 686+167*i
            panel((108,y-40,188,y+40),accent,20)
            d.line((126,y,142,y+17,170,y-16),fill=ink,width=7)
            line(224,y-28,label,48,730)
            line(225,y+32,detail,35,729,sub,False)
        return finish()

    for i, (label, detail) in enumerate(steps):
        y = 593 + i*228
        offset = i*42 if seq % 3 == 1 else 0
        x = 65 + offset
        if seq % 3 == 2:
            d.line((65, y-103, 1015, y-103), fill=sub, width=2)
        else:
            d.rounded_rectangle((x, y-94, 1015, y+94), 32, fill=card)
        cx = x+88
        if seq % 3 == 0:
            if i < 2:
                d.line((cx,y+45,cx,y+134), fill=accent, width=5)
            if i > 0:
                d.line((cx,y-94,cx,y-45), fill=accent, width=5)
            d.ellipse((cx-51,y-51,cx+51,y+51), fill=accent)
        else:
            d.rounded_rectangle((cx-51,y-51,cx+51,y+51), 22, fill=accent)
        line(cx, y, f"0{i+1}", 41, 92, ink, anchor="mm")
        line(x+175, y-30, label, 55, 800-x)
        line(x+177, y+36, detail, 37, 800-x, sub, False)
    finish()


def prepare(when, key, history):
    service = choose_topic(when)[0]
    path = DOCS_MEDIA / (key + ".png")
    for attempt in range(3):
        try:
            result = START.get(key) or generate_with_gemini(build_prompt(when, history))
            text = validate_post(result["post"], history)
            if re.search(r"https?://|www\.|guaranteed|\d+%|\[insert|\*\*|£\d", text, re.I):
                raise ValueError("Review copy before sending")
            headline = result["headline"].strip()
            diagram(path, service, headline, result["steps"], when.toordinal() + 2*slot_number(when))
            return text, path
        except (ValueError, KeyError, TypeError, RuntimeError):
            if attempt == 2 or key in START:
                raise
            time.sleep(6 * (attempt + 1))


def create_buffer_post(text, channel_id, image_url, due):
    query = """mutation CreatePost($input: CreatePostInput!) {
      createPost(input: $input) {
        ... on PostActionSuccess { post { id text dueAt assets { id mimeType } } }
        ... on MutationError { message }
      }
    }"""
    payload = {
        "text": text,
        "channelId": channel_id,
        "schedulingType": "automatic",
        "mode": "customScheduled",
        "dueAt": due,
    }
    if image_url:
        payload["assets"] = [{"image": {"url": image_url}}]
    result = buffer_graphql(query, {"input": payload})
    response = result.get("createPost") or {}
    if response.get("message") or not response.get("post", {}).get("id"):
        raise RuntimeError("Buffer didn't accept the post: " + str(response.get("message", response)))
    return response["post"]


def commit_docs_media():
    subprocess.run(["git", "config", "user.name", "github-actions[bot]"], check=False)
    subprocess.run(["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"], check=False)
    subprocess.run(["git", "add", "docs/media"], check=False)
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
        print("No media file changes to commit.")
        return
    subprocess.run(["git", "commit", "-m", "Add generated LinkedIn media"], check=True)
    branch = os.environ.get("GITHUB_REF_NAME", "main")
    subprocess.run(["git", "pull", "--rebase", "origin", branch], check=True)
    subprocess.run(["git", "push", "origin", f"HEAD:{branch}"], check=True)


def record(history):
    save_history(history)
    subprocess.run(["git", "add", "data/post_history.json"], check=True)
    subprocess.run(["git", "commit", "-m", "Record scheduled LinkedIn post"], check=True)
    branch = os.environ.get("GITHUB_REF_NAME", "main")
    subprocess.run(["git", "pull", "--rebase", "origin", branch], check=True)
    subprocess.run(["git", "push", "origin", f"HEAD:{branch}"], check=True)


def upcoming(now):
    for offset in range(3):
        target = now.date() + timedelta(days=offset)
        for market, tz, hour in SLOTS:
            when = datetime.combine(target, datetime.min.time(), ZoneInfo(tz)).replace(hour=hour)
            when = when.astimezone(LOCAL_TZ)
            if timedelta(minutes=25) < when-now <= timedelta(hours=36):
                yield when, f"{target.isoformat()}-{market}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["preview", "publish"], default="preview")
    publish = parser.parse_args().mode == "publish"
    if publish:
        if os.environ.get("AUTO_POST_ENABLED", "false").lower() != "true":
            raise RuntimeError("Publishing is switched off")
        channel = required("BUFFER_CHANNEL_ID")
        from hashlib import sha256
        if sha256(channel.encode()).hexdigest() != "bc4a93a2f0b65d613b18c4f885b64732bc6719c25124191cdfd5676897d743d4":
            raise RuntimeError("Unexpected channel. Check LinkedIn destination.")
    history = load_history()
    failed = []
    for when, key in upcoming(datetime.now(LOCAL_TZ)):
        due = when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        if any(row.get("slot") == key or row.get("due_at") == due for row in history):
            continue
        try:
            text, path = prepare(when, key, history)
        except Exception as exc:
            print("Unable to prepare", key, type(exc).__name__)
            failed.append(key)
            continue
        print(key, due, text, sep="\n")
        if not publish:
            continue
        commit_docs_media()
        url = media_url_for(path)
        time.sleep(6)
        created = create_buffer_post(text, channel, url, due)
        history.append({
            "date": when.date().isoformat(), "status": "queued", "slot": key,
            "service": choose_topic(when)[0], "buffer_post_id": created["id"],
            "due_at": created.get("dueAt"), "text": text, "image_url": url,
            "image_source": "workflow-diagram",
        })
        record(history)
        if not created.get("assets"):
            raise RuntimeError("Review missing image in Buffer before publishing")
        print("Queued with image:", key, created.get("dueAt"))
    if failed:
        raise RuntimeError("Check skipped slots: " + ", ".join(failed))


if __name__ == "__main__":
    main()
