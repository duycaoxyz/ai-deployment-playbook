#!/usr/bin/env python3
"""site-lint: flag "AI-generated look" patterns in a website's source.

Web design anti-slop linter.

usage: site-lint [--summary] [--max N] [--md] [--no-launch] [--strict-launch] PATH...
  --md             also scan plain .md files (skipped by default: they are usually
                   internal docs, not site copy; .mdx is always scanned)
  --no-launch      skip the launch checks
  --strict-launch  launch warnings also make the exit code 1
Exit 1 if a design rule is flagged, 0 if clean. It is a grep: expect some false
positives, and it cannot judge layout (3 cards in a row, bento grids).

Launch checks (added 2026-10-29) are printed as warnings and do not change the exit
code unless --strict-launch: Google-hosted fonts, session replay scripts, email
templates without unsubscribe or sender address, paid plans without renewal terms,
signup without an age question, file uploads without a copyright/DMCA page.
AI crawler checks (added 2026-11-22): no robots.txt, robots.txt that blocks the AI answer crawlers
(OAI-SearchBot, ChatGPT-User, Claude-SearchBot, PerplexityBot, Bingbot, ...) or everyone, no sitemap,
and an index.html whose body is an empty app shell (text only appears after JavaScript runs).
AI image check (added 2026-11-22): images whose metadata says they were AI-generated (IPTC
trainedAlgorithmicMedia or "Made with Google AI"), loudest when the copy claims
the photos are the business's own work. Resizing usually strips this metadata, so also run
site-lint on the folder of ORIGINAL uploads.
What each means and how to fix it: references/launch-check.md in the skill.
"""
import os, re, sys

EXTS = {".html", ".htm", ".css", ".scss", ".js", ".jsx", ".ts", ".tsx", ".vue",
        ".svelte", ".astro", ".mdx", ".php", ".ejs", ".hbs", ".njk", ".liquid"}
COPY_EXTS = {".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte", ".astro", ".md",
             ".mdx", ".php", ".ejs", ".hbs", ".njk", ".liquid"}
SKIP_DIRS = {"node_modules", "dist", "build", ".next", ".nuxt", ".svelte-kit", ".git",
             "vendor", "coverage", ".cache", ".turbo", ".output", "out", "venv", ".venv",
             "__pycache__", ".astro", "public/vendor"}
SKIP_FILE = re.compile(r"\.min\.(js|css)$|(^|/)(package-lock|pnpm-lock|yarn)\b|\.map$|CHANGELOG|LICENSE", re.I)

I = re.I
RULES = [
    # (id, regex, flags, copy_only)
    ("font:inter/geist/space-grotesk", r"\b(Inter|Geist(?:\s*Sans)?|Space[\s_+-]?Grotesk)\b", 0, False),
    ("icons:lucide", r"lucide", I, False),
    ("icons:sparkle", r"\bSparkles?\b|✨", 0, False),
    ("copy:em-dash", r"—|&mdash;|&#8212;", 0, True),
    ("copy:not-x-its-y", r"\b(it'?s|this is|that'?s|isn'?t)\s+not\s+(just\s+)?(about\s+)?\w+[^.\n]{0,40}[,;—-]\s*(it'?s|but)\b|\bnot just\b[^.\n]{0,50}\bbut\b", I, True),
    ("copy:emoji", r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF]", 0, True),
    ("copy:fake-testimonial", r"lorem ipsum|John Doe|Jane Doe|Sarah (?:K|J|M)\.|\b(?:CEO|Founder),?\s+(?:Acme|Company|TechCorp)|placeholder testimonial|trusted by \d[\d,]*\+", I, True),
    ("style:glass", r"backdrop-filter|backdrop-blur|glassmorph|liquid.?glass", I, False),
    ("style:big-radius", r"rounded-(?:2xl|3xl|\[(?:1[6-9]|[2-9]\d)px\]|\[[1-9](?:\.\d+)?rem\])|border-radius:\s*(?:1[6-9]|[2-9]\d)px|border-radius:\s*[1-9](?:\.\d+)?rem", I, False),
    ("style:heavy-shadow", r"\bshadow-(?:lg|xl|2xl)\b|box-shadow:[^;]*,[^;]*,|drop-shadow-(?:lg|xl|2xl)", I, False),
    ("style:left-stripe", r"border-l-(?:[4-8])\b|border-left:\s*[3-9]px\s+solid|border-left-width:\s*[3-9]px", I, False),
    ("colour:purple/violet", r"\b(?:from|via|to|bg|text)-(?:purple|violet|fuchsia|indigo)-\d{3}\b|#(?:7c3aed|8b5cf6|a855f7|6d28d9|9333ea|a78bfa|c084fc)\b", I, False),
    ("colour:claude-terracotta", r"#(?:d97757|da7756|c96442|cc785c|c15f3c|bd5d3a|d4a27f|e07a5f|c2410c|ea580c)\b|\bterracotta\b|\b(?:bg|text|from|to|border)-(?:orange-(?:6|7|8)00)\b", I, False),
    ("colour:claude-cream", r"#(?:f0eee6|faf9f5|f5f4ed|faf6ef|f5f0e8|fdf6e3|f4f1ea|efe9dd)\b|\b(?:bg-(?:stone|amber)-50)\b", I, False),
    ("font:default-ai-serif", r"\b(?:Fraunces|Playfair(?:\s*Display)?|Instrument[\s_+-]?Serif)\b", 0, False),
    ("type:eyebrow-label", r"\buppercase\b[^\n]{0,60}\btracking-(?:wide|wider|widest|\[0?\.[1-9])|\btracking-(?:wider|widest|\[0?\.[1-9]\d*em\])[^\n]{0,60}\buppercase\b|letter-spacing:\s*(?:0?\.[1-9]\d*em|[2-9](?:\.\d+)?px)", I, False),
    ("colour:gradient", r"bg-gradient-to-|linear-gradient\([^)]*,[^)]*,[^)]*,|conic-gradient|radial-gradient", I, False),
    ("colour:neon", r"#(?:0ff|0f0|f0f|00ffff|00ff00|ff00ff|39ff14|ccff00|00ff9[0-9a-f])\b|\bneon\b", I, False),
    ("colour:pure-white-bg", r"(?:background(?:-color)?:\s*(?:#fff\b|#ffffff\b|white\b|rgb\(255,\s*255,\s*255\)))|\bbg-white\b", I, False),
    ("decor:orbs/dot-grid", r"\borbs?\b|\bblob\b|dot-?grid|radial-gradient\([^)]*1px", I, False),
    ("motion:hover-lift", r"hover:(?:scale-|-?translate-y|animate-)|:hover[^{]*\{[^}]*transform", I, False),
    ("motion:animated-arrow", r"animate-bounce|group-hover:translate-x|arrow[^\n]{0,40}animate|animate[^\n]{0,40}arrow", I, False),
    ("mock:terminal-window", r"terminal-?(?:window|header|dots)|traffic-?light|#ff5f5[67]", I, False),
    # 2026-11-28, from Hallmark gates 10a/34/63 (rewritten): template punctuation and CSS hygiene
    ("copy:middot-meta", r"\w \u00b7 \w[^\n]{0,60} \u00b7 \w|&middot;[^\n]{0,60}&middot;", 0, True),
    ("copy:glued-arrow", r"[A-Za-z]\s*(?:\u2192|&rarr;|&#8594;)\s*</(?:a|button)>", 0, True),
    ("css:transition-all", r"transition:\s*all\b|\btransition-all\b", I, False),
    ("css:100vw", r"\bwidth:\s*100vw|\bw-screen\b", I, False),
    ("pattern:check-bullets", r"\bCheck(?:Circle|Circle2|mark)?Icon\b|<Check(?:Circle2?)?\b|list-style[^;]*✓|✓|✔|&check;", 0, False),
]
RULES = [(rid, re.compile(rx, fl), co) for rid, rx, fl, co in RULES]

# Launch checks (2026-10-29). Line rules: (id, regex, note)
LAUNCH_LINE = [
    ("launch:google-fonts", re.compile(r"fonts\.(?:googleapis|gstatic)\.com|fonts\.bunny\.net|use\.typekit\.net", I),
     "self-host the font files (visitor IPs go to the font host otherwise)"),
    ("launch:session-replay", re.compile(r"hotjar|fullstory|logrocket|clarity\.ms|mouseflow|smartlook|inspectlet|luckyorange"
     r"|contentsquare|openreplay|sessionstack|highlight\.run|\brrweb\b|posthog", I),
     "records what visitors do; load only after consent and mask inputs (PostHog: check session recording is off or gated)"),
]
L_CONSENT = re.compile(r"consent|cookiebot|onetrust|cookieyes|klaro|iubenda|usercentrics|\bcmp\b", I)
L_EMAIL_FILE = re.compile(r"(?:^|[/_.-])(?:e?mails?|newsletters?)(?:[/_.-]|$)", I)
L_EMAIL_LIB = re.compile(r"@react-email/|<mjml|from ['\"]mjml|maizzle", I)
L_UNSUB = re.compile(r"unsubscribe|opt[- ]?out|email preferences|manage (?:your )?(?:email )?preferences|\{\{\s*unsubscribe|%unsubscribe|list-unsubscribe", I)
L_SENDER = re.compile(r"pty\.? ltd|\bA[BC]N\b|\bp\.?o\.? box\b|\b\d{1,5}\s+\w+(?:\s\w+)?\s(?:st|street|rd|road|ave|avenue|lane|ln|blvd|drive|dr|parade|pde|place|pl|way)\b|\{\{\s*(?:company_)?(?:postal_)?address", I)
L_PAID = re.compile(r"(?:\$|€|£|AUD|USD)\s?\d[\d,.]*\s*(?:/|per\s)\s*(?:mo|month|yr|year|week|wk)\b|\b(?:billed|charged)\s+(?:monthly|annually|yearly|weekly)|stripe\.(?:com/|redirectToCheckout|checkout)|checkout\.sessions|lemonsqueezy|paddle\.(?:com|js)|chargebee", I)
L_PAID_CTA = re.compile(r"subscribe|start (?:your )?(?:free )?trial|upgrade|checkout|buy now|get (?:pro|premium|started)|choose plan|select plan|join now", I)
L_RENEW = re.compile(r"renew|recurring|auto[- ]?renew|cancel (?:any ?time|at any time|online)|until (?:you )?cancel|billed (?:monthly|annually|yearly|every)", I)
L_SIGNUP = re.compile(r"sign ?up|create (?:an |your )?account|register|join (?:now|free)", I)
L_PASSWORD = re.compile(r"type=[\"']?password|name=[\"']?password|signUp\(|createUser|auth\.signUp|createUserWithEmailAndPassword|supabase\.auth", I)
L_AGE = re.compile(r"date of birth|birth ?date|birthday|\bdob\b|\bage\b|years? (?:old|of age)|(?:13|16|18) or older|over (?:13|16|18)|at least (?:13|16|18)|\b18\+", I)
L_UPLOAD = re.compile(r"type=[\"']?file\b|multer|formidable|busboy|uploadthing|<Dropzone|react-dropzone|\bfilepond\b|createUploadUrl|presignedPost|getSignedUrl\([^)]*put", I)
L_DMCA = re.compile(r"dmca|copyright agent|designated agent|copyright (?:infringement|complaint)|takedown|notice and take ?down", I)

def files(paths, exts):
    for p in paths:
        if os.path.isfile(p):
            yield p; continue
        for root, dirs, fs in os.walk(p):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
            for f in fs:
                fp = os.path.join(root, f)
                if os.path.splitext(f)[1].lower() in exts and not SKIP_FILE.search(fp):
                    yield fp

# Answer crawlers fetch pages to answer people's questions; blocking them lowers the site's odds in AI answers.
# Training crawlers (GPTBot, ClaudeBot, anthropic-ai, Google-Extended, CCBot) only feed model training: the
# sites often block those on purpose at the CDN layer, so they are not flagged.
AI_BOTS = ("oai-searchbot", "chatgpt-user", "claude-searchbot", "claude-user", "perplexitybot",
           "perplexity-user", "bingbot")

def walk_all(paths):
    for root in paths:
        if os.path.isfile(root): yield root; continue
        for d, dirs, fs in os.walk(root):
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
            for f in fs: yield os.path.join(d, f)

def robots_blocked(txt):
    """Agents a robots.txt shuts out of the whole site ('Disallow: /'), lower-case; '*' = everyone."""
    blocked, group, rules_seen = set(), [], False
    for raw in txt.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line: continue
        k, v = (x.strip() for x in line.split(":", 1)); k = k.lower()
        if k == "user-agent":
            if rules_seen: group, rules_seen = [], False
            group.append(v.lower())
        elif k in ("disallow", "allow"):
            rules_seen = True
            if k == "disallow" and v == "/": blocked.update(group)
    return blocked

def ai_crawl_checks(paths, lhits):
    """2026-11-22 (Duy, from the Ramp AEO write-up): can AI answer engines read this site at all?"""
    robots, sitemap, gen_robots, shells = [], False, False, []
    for fp in walk_all(paths):
        name = os.path.basename(fp).lower()
        if name == "robots.txt": robots.append(fp)
        elif re.match(r"sitemap.*\.xml$", name) or re.match(r"sitemap\.(ts|js|mjs|xml\.ts|xml\.js)$", name): sitemap = True
        elif re.match(r"robots\.(ts|js|mjs|txt\.ts|txt\.js)$", name): gen_robots = True
        elif name == "index.html":
            try: txt = open(fp, encoding="utf-8", errors="replace").read(400_000)
            except OSError: continue
            body = re.search(r"<body[^>]*>(.*)</body>", txt, re.S | re.I)
            if body and re.search(r"<div[^>]+id=[\"'](root|app|__next|svelte)[\"'][^>]*>\s*</div>", body.group(1), re.I):
                text = re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", body.group(1), flags=re.S | re.I)
                if len(" ".join(text.split())) < 200: shells.append(fp)
        if not sitemap and name.endswith((".js", ".ts", ".mjs", ".json", ".toml", ".yaml", ".yml")) and os.path.getsize(fp) < 300_000:
            try:
                if re.search(r"sitemap", open(fp, encoding="utf-8", errors="replace").read(), re.I): sitemap = True
            except OSError: pass
    if not robots and not gen_robots:
        lhits["launch:no-robots-txt"] = [("(project)", 0, "no robots.txt and no robots route: say who may crawl, and point to the sitemap")]
    for fp in robots:
        try: b = robots_blocked(open(fp, encoding="utf-8", errors="replace").read())
        except OSError: continue
        hit = sorted(b & set(AI_BOTS))
        if "*" in b: lhits.setdefault("launch:robots-blocks-ai", []).append((fp, 0, "'User-agent: *' + 'Disallow: /' blocks every crawler, AI answer engines included"))
        elif hit: lhits.setdefault("launch:robots-blocks-ai", []).append((fp, 0, "blocks AI answer crawler(s) " + ", ".join(hit) + ": the site loses ground in their answers (training bots like GPTBot are fine to block)"))
    if not sitemap:
        lhits["launch:no-sitemap"] = [("(project)", 0, "no sitemap.xml or sitemap generator")]
    for fp in shells:
        lhits.setdefault("launch:client-rendered-only", []).append((fp, 0, "body is an empty app container: crawlers that do not run JavaScript see no text (prerender or server-render)"))

IMG_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".avif", ".heic", ".tif", ".tiff")
AI_IMG_MARK = re.compile(rb"trainedAlgorithmicMedia|compositeWithTrainedAlgorithmicMedia|Made with Google AI", re.I)   # not bare C2PA: real cameras sign photos too
OWN_WORK_CLAIM = re.compile(r"our own (recent )?(work|photos|jobs)|not stock|rather than stock|real photos of|photos of our (actual|real) work|genuine photos", re.I)

def ai_image_checks(paths, lhits, claim_files):
    """Catch AI-generated hero photos placed under copy claiming the images are real work."""
    found = []
    for fp in walk_all(paths):
        if not fp.lower().endswith(IMG_EXTS): continue
        try:
            with open(fp, "rb") as fh: head = fh.read(4_000_000)
        except OSError: continue
        m = AI_IMG_MARK.search(head)
        if m: found.append((fp, m.group(0).decode("latin-1")))
    if not found: return
    claim = f" The copy claims the photos are real work ({claim_files[0]}): remove the image or the claim." if claim_files else ""
    lhits["launch:ai-generated-image"] = [(fp, 0, f"metadata says AI-generated ({mark}).{claim}") for fp, mark in found]

def main(argv):
    summary, maxn, md, paths = False, 8, False, []
    launch, strict = True, False
    lhits, proj = {}, {"age": False, "dmca": False}
    signup_files, upload_files, claim_files = [], [], []
    it = iter(argv)
    for a in it:
        if a == "--summary": summary = True
        elif a == "--max": maxn = int(next(it))
        elif a == "--md": md = True
        elif a == "--no-launch": launch = False
        elif a == "--strict-launch": strict = True
        elif a in ("-h", "--help"): print(__doc__); return 0
        else: paths.append(a)
    if not paths: print(__doc__); return 2
    hits = {}
    legal = {"privacy": False, "terms": False}
    public_markup = False
    for fp in files(paths, EXTS | ({".md"} if md else set())):
        try:
            if os.path.getsize(fp) > 1_500_000: continue
            txt = open(fp, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        ext = os.path.splitext(fp)[1].lower()
        low = txt.lower()
        if ext in COPY_EXTS: public_markup = True
        if ext in COPY_EXTS and OWN_WORK_CLAIM.search(txt): claim_files.append(fp)
        if re.search(r"privacy", low): legal["privacy"] = True
        if re.search(r"terms(?: of (?:service|use)|[-_ ]?and[-_ ]?conditions)?|/terms|/tos\b", low): legal["terms"] = True
        if launch:
            consent_here = bool(L_CONSENT.search(txt))
            if L_AGE.search(txt): proj["age"] = True
            if L_DMCA.search(txt): proj["dmca"] = True
            if L_SIGNUP.search(txt) and L_PASSWORD.search(txt): signup_files.append(fp)
            if L_UPLOAD.search(txt): upload_files.append(fp)
            if L_EMAIL_LIB.search(txt) or (L_EMAIL_FILE.search(fp) and re.search(r"<table\b", txt, I)):
                if ext in COPY_EXTS | {".js", ".ts"}:
                    if not L_UNSUB.search(txt):
                        lhits.setdefault("launch:email-no-unsubscribe", []).append((fp, 0, "marketing email template without an unsubscribe link"))
                    if not L_SENDER.search(txt):
                        lhits.setdefault("launch:email-no-sender-address", []).append((fp, 0, "no company name/ABN or postal address (copy it from entities.md)"))
            if ext in COPY_EXTS and L_PAID.search(txt) and L_PAID_CTA.search(txt) and not L_RENEW.search(txt):
                lhits.setdefault("launch:no-renewal-terms", []).append((fp, 0, "paid plan + subscribe/checkout button, no renewal/cancel terms in the same file"))
        seen_launch = set()   # line checks report once per file
        for n, line in enumerate(txt.splitlines(), 1):
            if len(line) > 2000: continue
            if launch:
                for rid, rx, note in LAUNCH_LINE:
                    m = rx.search(line) if rid not in seen_launch else None
                    if m:
                        seen_launch.add(rid)
                        tag = " [consent code in file: check it gates this]" if rid == "launch:session-replay" and consent_here else ""
                        snip = line[max(0, m.start() - 40):m.end() + 60].strip()
                        lhits.setdefault(rid, []).append((fp, n, snip + tag))
            for rid, rx, copy_only in RULES:
                if copy_only and ext not in COPY_EXTS: continue
                if rx.search(line):
                    hits.setdefault(rid, []).append((fp, n, line.strip()[:140]))
    if public_markup:
        for k, v in legal.items():
            if not v: hits.setdefault(f"legal:no-{k}-link", []).append(("(project)", 0, f"no mention of {k} anywhere in source"))
    if launch:
        if signup_files and not proj["age"]:
            lhits["launch:signup-no-age-question"] = [(f, 0, "account signup, and no age question anywhere in the project") for f in signup_files]
        if upload_files and not proj["dmca"]:
            lhits["launch:uploads-no-dmca"] = [(f, 0, "user file upload, and no copyright/DMCA takedown page anywhere") for f in upload_files]
        if public_markup: ai_crawl_checks(paths, lhits)
        ai_image_checks(paths, lhits, claim_files)
    total = sum(len(v) for v in hits.values())
    for rid in sorted(hits, key=lambda r: -len(hits[r])):
        h = hits[rid]
        print(f"{rid:32s} {len(h)}")
        if not summary:
            for fp, n, s in h[:maxn]:
                print(f"    {fp}:{n}: {s}")
            if len(h) > maxn: print(f"    ... {len(h) - maxn} more")
    print(f"site-lint: {total} hit(s) across {len(hits)} rule(s)" if total else "site-lint: clean")
    ltotal = sum(len(v) for v in lhits.values())
    if launch and ltotal:
        print(f"\nlaunch checks (warnings; references/launch-check.md says what each means and how to fix it):")
        for rid in sorted(lhits, key=lambda r: -len(lhits[r])):
            h = lhits[rid]
            print(f"{rid:32s} {len(h)}")
            if not summary:
                for fp, n, s in h[:maxn]:
                    print(f"    {fp}{':' + str(n) if n else ''}: {s}")
                if len(h) > maxn: print(f"    ... {len(h) - maxn} more")
        print(f"launch: {ltotal} warning(s) across {len(lhits)} check(s)")
    elif launch:
        print("launch: clean")
    return 1 if total or (strict and ltotal) else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
