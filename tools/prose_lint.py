#!/usr/bin/env python3
"""prose-lint: flag "AI slop" tells in prose (anti-slop writing standard).


usage: prose-lint [--summary] [--max N] [--threshold T] [--all] PATH... | -
  PATH       files or directories (.md .mdx .txt .html .htm .rst .eml); "-" reads stdin
  --summary  counts per rule only
  --max N    example lines shown per rule (default 5)
  --threshold T  fail when weighted hits per 1,000 words exceed T (default 8)
  --all      also scan other text-like extensions (.jsx .tsx .vue .svelte .astro .php ...)

Exit 1 if any "cut" rule hits or density exceeds the threshold, else 0.
Skips fenced/indented code blocks, inline `code`, HTML tags, <script>/<style>, and
lines starting with ">" (quotes) and any line containing "prose-lint: ignore"
(e.g. <!-- prose-lint: ignore --> after a quoted bad example). It is a grep: it judges clusters, not single words.

Files of 200+ prose words also get whole-document "doc:" checks for the over-corrected restrained
style (SKILL.md section 12): mirrored headings, a repeated "One X" slogan, many sentences opening on
a negation, fragment cadence, uniform sentence length and table-first layout. They add to density; none is a CUT rule.

"rhythm:" rules (SKILL.md sections 13, 15, 16) check every file: commas inside headings that are not
lists, "one X, one Y" lists (CUT), other repeated-word lists, method narration, internal notes,
stock sentence templates, staccato triplets and punchline closers.
"""
import os, re, sys

EXTS = {".md", ".mdx", ".txt", ".html", ".htm", ".rst", ".eml"}
ALL_EXTS = EXTS | {".jsx", ".tsx", ".vue", ".svelte", ".astro", ".php", ".ejs",
                   ".hbs", ".njk", ".liquid", ".markdown", ".adoc"}
SKIP_DIRS = {"node_modules", "dist", "build", ".next", ".nuxt", ".git", "vendor",
             "coverage", ".cache", "venv", ".venv", "__pycache__", "out", ".output"}
SKIP_FILE = re.compile(r"CHANGELOG|LICENSE|\.min\.", re.I)

def words(*ws):
    return r"\b(?:" + "|".join(ws) + r")\b"

I = re.I
# (id, level, weight, regex)   level "cut" = always fails; "watch" = counts to density
RULES = [
    # 1. contrast
    ("contrast:not-x-its-y", "cut", 3, re.compile(
        r"(?:\b(?:it|this|that|these|they|he|she|we|you|which)\s*(?:'s|'re|is|are|was|were)\s+not|\b(?:isn't|aren't|wasn't|weren't))\s+(?:just\s+|only\s+|merely\s+|simply\s+|about\s+)*[^.;!?\n]{1,50}?\s*[,;:\u2014\u2013-]\s*(?:it|this|that|they|he|she|we|you)\s*(?:'s|'re|is|are|was|were)\b|\b(?:it|this|that)(?:'s| is) not\s+[^.;!?\n]{1,40}?\.\s+(?:it|this|that)(?:'s| is)\b", I)),
    ("contrast:x-not-y", "watch", 1, re.compile(r"\w+,\s+not\s+(?:a|an|the)?\s*\w+[.!]", I)),
    ("contrast:not-just-but", "cut", 3, re.compile(r"\bnot\s+(?:just|only|merely|simply)\b[^.!?\n]{1,60}?\bbut(?:\s+also)?\b", I)),
    ("contrast:question-isnt", "cut", 3, re.compile(r"\bthe (?:question|point|problem|issue|goal|answer) (?:isn'?t|is not)\b", I)),
    ("contrast:less-x-than-y", "watch", 2, re.compile(r"\b(?:less|not so much)\s+(?:a|an|the)?\s*\w+(?:\s+\w+)?\s+(?:than|as)\s+(?:a|an|the)\b", I)),
    ("contrast:no-x-no-y-just-z", "cut", 3, re.compile(r"\bNo\s+\w+[.,]\s+No\s+\w+[.,]\s+(?:Just|Only)\b")),
    # 2. hype / puffery
    ("puffery:phrase", "cut", 3, re.compile(
        r"\b(?:is|are|was|stands as|serves as)\s+a\s+testament\b|\btestament to\b|\bmarks?\s+a\s+(?:pivotal|turning|watershed|significant)\b|\bindelible mark\b|\brich tapestry\b|\benduring legacy\b|\bsetting the stage for\b|\bdeeply rooted\b|\bplays? a (?:pivotal|crucial|vital|key) role\b", I)),
    ("puffery:stands-serves-as", "watch", 2, re.compile(r"\b(?:stands|serves|functions) as\b", I)),
    ("puffery:intensifier", "watch", 1, re.compile(words(
        "crucial", "vital", "paramount", "groundbreaking", "unprecedented", "revolutionary",
        "game[- ]changer", "game[- ]changing", "transformative", "unlock(?:s|ing)?", "unleash(?:es|ing)?",
        "elevate(?:s|d)?", "supercharge(?:s|d)?", "at its core", "quietly powerful"), I)),
    # 3. sycophancy
    ("sycophancy:opener", "cut", 3, re.compile(
        r"(?:^|[\n.!?]\s*)(?:great|good|excellent|fantastic) question\b|^\s*(?:absolutely|certainly|of course)!|\blove this\b|\bthat'?s a (?:really |very )?(?:insightful|great|excellent) (?:point|way|question)\b|\bi hear you\b|\byou'?re (?:absolutely|totally) right\b", I | re.M)),
    ("sycophancy:therapist", "watch", 2, re.compile(r"\b(?:it sounds like you|what i'?m hearing is)\b", I)),
    ("tone:performed-candour", "watch", 2, re.compile(r"\(and honestly\?\)|\band honestly\?|\bmaybe both\.", I)),
    # 4. rhetorical shapes
    ("shape:throat-clearing", "watch", 2, re.compile(
        r"\bhere'?s the (?:thing|kicker|catch|deal)\b|\blet me be clear\b|\bwhat nobody tells you\b|\bthe part (?:everyone|nobody|most people) miss(?:es)?\b|\bstill with (?:me|us)\?|\bhere'?s (?:the|what'?s) (?:most )?(?:unsettling|interesting|surprising) part\b", I)),
    ("shape:scaffolding", "watch", 2, re.compile(
        r"\blet'?s (?:dive|delve|unpack|break (?:it|this) down|explore)\b|\bpicture this\b|\bin this (?:article|post|guide|piece),? (?:we|i)'?(?:ll| will)\b|\bwithout further ado\b", I)),
    # announcing content instead of showing it (Duy, 19 Oct 2026: "AI slop")
    ("shape:announcement", "cut", 2, re.compile(
        r"\bhere(?: are|'?s| is) (?:the |a |an |our |my |some |your )?(?:headline |key |main |latest |top |quick )?(?:figures|numbers|stats|statistics|results|highlights|points|takeaways|findings|summary|breakdown|overview|update|details|facts|key)\b"
        r"|\b(?:the|this) (?:table|chart|graph|list|section|slide|page|figure|diagram|breakdown|summary)s?(?: (?:below|above|that follows))? (?:shows?|sets? out|outlines?|summari[sz]es?|presents?|covers?|lists?|illustrates?|details?|highlights?)\b"
        r"|\bin this (?:section|slide|page|document|report|note|update|deck),? (?:we|i|you)\b"
        r"|\b(?:below|above) (?:are|is|you'?ll find) (?:the |a |an |our |some )?\w+"
        r"|\bthe following (?:table|list|section|figures|numbers|points|chart|slides?|shows|outlines|sets out)\b"
        r"|\blet'?s (?:take a (?:quick )?look|look at|walk through|run through|go through|review|start with)\b"
        r"|\bas (?:you can see|shown|illustrated|outlined|set out) (?:in|from|by|below|above)\b"
        r"|\bkey (?:points|takeaways|figures) (?:to note|below)\b|^quick update:", I | re.M)),
    ("shape:reveal", "watch", 1, re.compile(r"\b(?:the (?:best|worst|real|kicker|result|catch|twist|secret)(?: part)?)(?::|\?)\s", I)),
    ("shape:rhetorical-qa", "watch", 1, re.compile(r"\b(?:what does (?:this|that) mean|why does (?:this|it) matter|so what)\?\s+(?:it|this|that)\b", I)),
    ("shape:fragment-punch", "watch", 1, re.compile(r"(?:^|[.!?]\s+)(?:That'?s it|That'?s the whole thing|Full stop|Period)\.", re.M)),
    ("shape:ing-tail", "watch", 1, re.compile(
        r",\s+(?:highlighting|underscoring|emphasi[sz]ing|showcasing|reflecting|symboli[sz]ing|fostering|cementing|solidifying|reinforcing|demonstrating|illustrating|signaling|signalling|contributing to)\b", I)),
    ("shape:hedge-assertion", "watch", 2, re.compile(r"\bwhile (?:challenges|risks|questions|obstacles) remain\b", I)),
    ("shape:progressive-reveal", "watch", 2, re.compile(r"\bwhat (?:most (?:people )?|many )?(?:don'?t|do not|fail to) reali[sz]e\b|\bhave you ever (?:wondered|felt|noticed)\b|\bwhat if you could\b", I)),
    ("shape:tricolon-slogan", "watch", 2, re.compile(r"\bNo \w+\. No \w+\. No \w+\.")),
    # 5. vocabulary
    ("vocab:tier1", "watch", 1, re.compile(words(
        "delv(?:e|es|ed|ing)", "tapestry", "underscor(?:e|es|ed|ing)", "showcas(?:e|es|ed|ing)",
        "intricate", "intricacies", "meticulous(?:ly)?", "testament", "realm", "pivotal",
        "multifaceted", "embark(?:s|ed|ing)?", "garner(?:s|ed|ing)?", "interplay", "labyrinth(?:ine)?",
        "symphony", "boasts", "camaraderie", "palpable", "myriad", "plethora", "cornerstone",
        "beacon", "nuanced", "quintessential", "burgeoning", "diverse array"), I)),
    ("vocab:tier2", "watch", 0.5, re.compile(words(
        "vibrant", "foster(?:s|ed|ing)?", "enhanc(?:e|es|ed|ing)", "leverag(?:e|es|ed|ing)",
        "navigat(?:e|es|ing) the", "resonat(?:e|es|ed|ing)", "illuminat(?:e|es|ing)", "robust",
        "holistic", "comprehensive", "seamless(?:ly)?", "cutting[- ]edge", "innovative", "dynamic",
        "harness(?:es|ed|ing)?", "empower(?:s|ed|ing)?", "streamlin(?:e|es|ed|ing)", "paradigm",
        "ecosystem", "landscape", "journey", "synergy", "synergies", "align(?:s|ed)? with",
        "move the needle", "double down on", "when it comes to", "the reality is",
        "utili[sz](?:e|es|ed|ing)", "facilitat(?:e|es|ed|ing)", "ever[- ]evolving", "world[- ]class",
        "actionable insights", "key takeaways?", "best practices", "needless to say",
        "far[- ]reaching implications", "drive meaningful impact", "value creation"), I)),
    ("vocab:intensifier", "watch", 0.5, re.compile(words(
        "truly", "incredibly", "undeniably", "genuinely", "fundamentally", "inherently", "literally"), I)),
    ("vocab:transition-sludge", "watch", 1, re.compile(
        r"(?:^|[.!?]\s+)(?:Furthermore|Moreover|Additionally|Consequently|Nevertheless|Subsequently|Notably|Indeed|Nonetheless|Hence|Thus|In conclusion|In summary)\b|\bit'?s (?:worth noting|important to (?:note|understand|remember)) that\b", re.M | I)),
    # 6. tone
    ("tone:hedging", "watch", 1, re.compile(
        r"\bgenerally speaking\b|\bto some extent\b|\bit could be argued\b|\bfrom a broader perspective\b|\bon (?:the )?one hand\b|\bcomplex and multifaceted\b", I)),
    # 7. punctuation / formatting
    ("punct:em-dash", "watch", 1, re.compile(r"—|&mdash;|&#8212;|\s--\s")),
    ("format:emoji-bullet", "watch", 2, re.compile(r"^\s*(?:[-*]\s*)?[✅✔✨\U0001F539\U0001F538\U0001F449\U0001F680\U0001F4A1\U0001F525➡]", re.M)),
    # 8. structure / formula
    ("formula:opener", "cut", 3, re.compile(
        r"\bin today'?s (?:fast[- ]paced|rapidly (?:evolving|changing)|digital|ever[- ]changing)\b|\bwhether you'?re a (?:beginner|seasoned|novice)\b|\bin an (?:era|age|world) (?:of|where)\b", I)),
    ("formula:closer", "watch", 2, re.compile(
        r"\bat the end of the day\b|\bultimately, (?:what matters|it'?s about|the key)\b|\bthe future (?:is|looks) bright\b|\bfinding the right balance\b|\bdespite (?:these|its|the) challenges\b|\bonly time will tell\b", I)),
    ("formula:false-range", "watch", 1, re.compile(r"\branging from\b[^.\n]{1,60}\bto\b", I)),
    # 9. content
    ("content:weasel", "watch", 2, re.compile(r"\b(?:experts (?:agree|say|note)|studies (?:show|suggest)|research (?:shows|suggests)|observers (?:note|say)|many (?:believe|argue))\b", I)),
    ("content:brochure", "watch", 1, re.compile(words("nestled", "breathtaking", "bustling", "vibrant community", "rich history", "hidden gem"), I)),
    # 10. assistant fossils
    ("fossil:assistant", "cut", 5, re.compile(
        r"\bi hope this helps\b|\bas an ai(?: language model)?\b|\boaicite\b|\bturn\d+search\d+\b|utm_source=chatgpt\.com|\bi hope this (?:helps|email finds you well)\b|\bfeel free to (?:reach out|let me know)\b", I)),
    ("fossil:offer-tail", "watch", 2, re.compile(r"\b(?:would you like me to|want me to (?:also)?|let me know if you(?:'d| would) like)\b", I)),
]

STOP = {"the", "a", "an", "and", "or", "of", "in", "on", "to", "for", "with", "at", "by", "from",
        "is", "are", "was", "be", "it", "as", "that", "this", "if", "not", "no", "never", "same"}
COUNT = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"}
POSS = {"your", "our", "my", "their"}
W = r"[\w$'-]+"
REPEAT2 = re.compile(r"\b([A-Za-z]+)\s+" + W + r"(?:\s+" + W + r"){0,3}\s*,\s*\1\s+" + W, I)
REPEAT3 = re.compile(r"\b([A-Za-z]+)\s+" + W + r"(?:\s+" + W + r"){0,3}\s*,\s*\1\s+" + W + r"(?:\s+" + W + r"){0,3}\s*(?:,|,?\s+and|,?\s+or)\s+\1\s+" + W, I)
def one_x_one_y(line):
    # "One brief, one plan, one point of contact": always cut at three items (Duy, 5 Oct 2026)
    return sum(1 for m in REPEAT3.finditer(line) if m.group(1).lower() in COUNT)
def repeated_list(line):
    # "your process, your data and your tools", or any word opening three items
    if one_x_one_y(line): return 0
    n = sum(1 for m in REPEAT2.finditer(line) if m.group(1).lower() in POSS | COUNT)
    return n or sum(1 for m in REPEAT3.finditer(line) if m.group(1).lower() not in STOP | COUNT | POSS)

RULES += [
    # 13/15/16. rhythm (anti-ai-rhythm, folded into writing-standard 2026-10-16)
    ("rhythm:one-x-one-y", "cut", 3, one_x_one_y),
    ("rhythm:repeated-word-list", "watch", 2, repeated_list),   # "Four briefs, four invoices", "your X, your Y"
    ("rhythm:method-narration", "watch", 2, re.compile(
        r"\b(?:every|each) (?:row|name|figure|number|card|link|claim|chart|table|line)s?\b(?: (?:above|below|here|on this page))?\s+(?:opens?|links?|is read|are read|draws?|carr(?:y|ies)|comes? from|traces? (?:back )?to|is sourced)\b|\bfigures carry their (?:source|caveat)", I)),
    ("rhythm:internal-note", "watch", 3, re.compile(
        r"\bTODO\b|\bTBC\b|\bTBD\b|\blorem ipsum\b|\b(?:to be )?(?:agreed|confirmed|checked|finali[sz]ed) before (?:publication|publishing|we publish|sending)\b|\bnot for (?:publication|external use)\b|\binternal note\b|\bproposed objectives, not committed\b")),
    ("rhythm:template", "watch", 1, re.compile(
        r"\bthis is where \w+(?: \w+)? comes? in\b|\bthe (?:key )?takeaway(?: here)? is\b|\bthe truth is\b|\bmore than just an?\b|\bwhat makes (?:this|it|\w+) (?:unique|different|special) is\b|\bby (?:embracing|leveraging|adopting|harnessing) [^,.]{1,30},? you can\b|\bas \w+(?: \w+)? continues? to evolve\b|\bin simple terms\b|\bhere'?s (?:why|the truth|the catch|how)\b|\bbut here'?s the\b|\beverything you need to know\b|\bwe'?ll (?:explore|examine|discuss|cover) [^.]{1,40}, and (?:explore|examine|discuss|cover)\b", I)),
    ("rhythm:staccato", "watch", 2, re.compile(
        r"\b(?:Less|More|Better|No|Zero) \w+\. (?:Less|More|Better|No|Zero) \w+\. (?:Less|More|Better|No|Zero) \w+\.|(?:^|[.!?]\s+)((?:It|You|We|They) \w+)\b[^.!?\n]{0,30}[.!?]\s+\1\b[^.!?\n]{0,30}[.!?]\s+\1\b", re.M)),
    ("rhythm:punchline", "watch", 2, re.compile(
        r"(?:^|[.!?]\s+)(?:And )?(?:that|this) (?:changes everything|is the (?:difference|point|whole point)|makes all the difference)[.!]|(?:^|[.!?]\s+)(?:And )?that'?s (?:the (?:difference|point|whole point)|everything)[.!]", I | re.M)),
]

def heading_list(raw, ext):
    heads = (HTML_HEAD.findall(raw) if ext in {".html", ".htm", ".vue", ".svelte", ".astro", ".jsx", ".tsx", ".php"} else
             [m.group(1) for m in map(MD_HEAD.match, raw.splitlines()) if m])
    return [TAG.sub("", h).strip() for h in heads if h.strip()]

LIST_COMMA = re.compile(r",[^,]*,|,\s*(?:and|or)\b|\b(?:and|or)\b")
def comma_headings(raw, ext):
    bad = []
    for h in heading_list(raw, ext):
        h2 = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", INLINE_CODE.sub(" ", h))
        if "," in h2 and not LIST_COMMA.search(h2) and not re.search(r"\d,\d", h2):
            bad.append(h)
    return bad

# whole-document checks (SKILL.md section 12). Each returns None or (count, examples).
MD_HEAD = re.compile(r"^\s*#{1,6}\s+(.+?)\s*#*\s*$")
HTML_HEAD = re.compile(r"<h[1-6][^>]*>(.*?)</h[1-6]>", re.S | re.I)
NOT_PARA = re.compile(r"^\s*(?:#|[-*+]\s|\d+[.)]\s|\|)")
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])")
NEG_OPEN = re.compile(r"^(?:No|Nothing|None|Neither|Not yet|There (?:is|are|was|were) no|We (?:do|did|have) not|We don'?t|We haven'?t)\b")
SLOGAN = re.compile(r"(?:^|[.:]\s+|#\s*)(?:One|Two|Three|Four|Five) [a-z]+(?:,|\s+(?:per|for|across|on)\b)|,\s+one [a-z]+[.!]?\s*$|\bone [a-z]+, (?:many|every|all) ", re.M)
START_WORD = re.compile(r"[A-Za-z][A-Za-z'-]*")

def doc_checks(raw, ext, plines):
    out = []
    heads = [h.strip() for h in (HTML_HEAD.findall(raw) if ext in {".html", ".htm"} else
             [m.group(1) for m in map(MD_HEAD.match, raw.splitlines()) if m])]
    heads = [TAG.sub("", h).strip() for h in heads if h.strip()]
    first = {}
    for h in heads:
        m = START_WORD.search(h)
        if m and m.group(0).lower() not in {"the", "a", "an", "our", "your", "this"}:
            first.setdefault(m.group(0).lower(), []).append(h)
    for w, hs in first.items():
        if len(hs) >= 4 and len(hs) >= 0.4 * len(heads):
            out.append(("doc:mirrored-headings", 3, len(hs), [f"{len(hs)}/{len(heads)} headings start with '{w}': " + " | ".join(hs[:4])]))
    slog = [l for _, l in plines if SLOGAN.search(l)]
    if len(slog) >= 4:
        out.append(("doc:slogan-repeat", 3, len(slog), [l.strip()[:150] for l in slog]))
    tw = sum(len(WORD.findall(l)) for _, l in plines if l.lstrip().startswith("|"))
    aw = sum(len(WORD.findall(l)) for _, l in plines)
    if aw and tw > 0.5 * aw:
        out.append(("doc:table-first", 2, 1, [f"{tw}/{aw} words are inside tables; narrate first, table the data"]))
    paras = " ".join(l.strip() for _, l in plines if not NOT_PARA.match(l))
    sents = [x for x in SENT_SPLIT.split(paras) if len(WORD.findall(x)) >= 1]
    if len(sents) >= 20:
        lens = [len(WORD.findall(x)) for x in sents]
        neg = [x for x in sents if NEG_OPEN.match(x.strip())]
        if len(neg) >= 4 and len(neg) > 0.10 * len(sents):
            out.append(("doc:negation-share", 3, len(neg), [f"{len(neg)}/{len(sents)} sentences open on a negation"] + [x.strip()[:150] for x in neg]))
        short = sum(1 for n in lens if n < 8)
        if short > 0.5 * len(lens):
            out.append(("doc:fragment-cadence", 3, short, [f"{short}/{len(lens)} sentences under 8 words"]))
        mean = sum(lens) / len(lens)
        cv = (sum((n - mean) ** 2 for n in lens) / len(lens)) ** 0.5 / mean if mean else 0
        if cv < 0.35:
            out.append(("doc:uniform-length", 3, 1, [f"sentence length {mean:.0f} words on average, variation {cv:.2f} (human prose is usually above 0.45)"]))
    return out

CODE_FENCE = re.compile(r"^\s*(```|~~~)")
INLINE_CODE = re.compile(r"`[^`\n]*`")
HTML_BLOCK = re.compile(r"<(script|style|pre|code)\b.*?</\1>", re.S | re.I)
TAG = re.compile(r"<[^>]+>")
WORD = re.compile(r"[A-Za-z][A-Za-z'-]*")

def iter_files(paths, exts):
    for p in paths:
        if p == "-":
            yield "-"; continue
        if os.path.isfile(p):
            yield p; continue
        for root, dirs, fs in os.walk(p):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
            for f in sorted(fs):
                fp = os.path.join(root, f)
                if os.path.splitext(f)[1].lower() in exts and not SKIP_FILE.search(f):
                    yield fp

def prose_lines(txt, ext):
    """Yield (lineno, text) for prose only."""
    if ext in {".html", ".htm", ".vue", ".svelte", ".astro", ".php", ".jsx", ".tsx"}:
        txt = HTML_BLOCK.sub(lambda m: "\n" * m.group(0).count("\n"), txt)
    in_fence = False
    for n, line in enumerate(txt.splitlines(), 1):
        if CODE_FENCE.match(line):
            in_fence = not in_fence; continue
        if in_fence or line.startswith("    ") or line.lstrip().startswith(">") or "prose-lint: ignore" in line:
            continue
        line = TAG.sub(" ", INLINE_CODE.sub(" ", line)).replace("\u2019", "'").replace("\u2018", "'")
        if line.strip():
            yield n, line

def main(argv):
    summary, maxn, threshold, exts, paths = False, 5, 8.0, EXTS, []
    it = iter(argv)
    for a in it:
        if a == "--summary": summary = True
        elif a == "--max": maxn = int(next(it))
        elif a == "--threshold": threshold = float(next(it))
        elif a == "--all": exts = ALL_EXTS
        elif a in ("-h", "--help"): print(__doc__); return 0
        else: paths.append(a)
    if not paths: print(__doc__); return 2

    hits, nwords, weighted, cut = {}, 0, 0.0, False
    for fp in iter_files(paths, exts):
        try:
            txt = sys.stdin.read() if fp == "-" else open(fp, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        ext = ".md" if fp == "-" else os.path.splitext(fp)[1].lower()
        plines = list(prose_lines(txt, ext))
        fwords = sum(len(WORD.findall(l)) for _, l in plines)
        ch = comma_headings(txt, ext)
        if ch:
            hits.setdefault("rhythm:comma-heading", ["watch", 0, []])
            hits["rhythm:comma-heading"][1] += len(ch)
            hits["rhythm:comma-heading"][2].extend((fp, 0, h[:150]) for h in ch)
            weighted += 2 * len(ch)
        if fwords >= 200:
            for rid, w, k, ex in doc_checks(txt, ext, plines):
                hits.setdefault(rid, ["watch", 0, []])
                hits[rid][1] += k
                hits[rid][2].extend((fp, 0, e) for e in ex)
                weighted += w
        for n, line in plines:
            nwords += len(WORD.findall(line))
            for rid, level, w, rx in RULES:
                k = rx(line) if callable(rx) else len(rx.findall(line))
                if k:
                    hits.setdefault(rid, [level, 0, []])
                    hits[rid][1] += k
                    hits[rid][2].append((fp, n, line.strip()[:150]))
                    weighted += w * k
                    if level == "cut": cut = True

    density = weighted * 1000 / nwords if nwords else 0.0
    for rid in sorted(hits, key=lambda r: (hits[r][0] != "cut", -hits[r][1])):
        level, count, ex = hits[rid]
        print(f"{'CUT ' if level == 'cut' else '    '}{rid:30s} {count}")
        if not summary:
            for fp, n, s in ex[:maxn]:
                print(f"        {fp}:{n}: {s}")
            if len(ex) > maxn: print(f"        ... {len(ex) - maxn} more lines")
    verdict = "FAIL" if (cut or density > threshold) else "ok"
    why = []
    if cut: why.append("'CUT' rule hit")
    if density > threshold: why.append(f"density {density:.1f} > {threshold:g}")
    print(f"prose-lint: {verdict}  {nwords} words, weighted {weighted:g}, "
          f"density {density:.1f}/1k words" + (f"  ({'; '.join(why)})" if why else ""))
    return 1 if verdict == "FAIL" else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
