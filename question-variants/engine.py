"""Paraphrase generator for the CPC GPT test questions.

Each test question gets a list of hand-written patterns. A pattern has a kind
that says which sentence wrappers fit it, and may hold alternations:
"{annual|yearly} leave" expands to "annual leave" and "yearly leave".
Alternations can nest and can have an empty option: "{|please }".

Kinds
  a  action the user takes (apply, book, order...)      -> "I want to ...", "Can you ...?", "Please ..."
  c  command for the assistant (show, find, list...)      -> "Please ...", "Can you ...?" (no "I want to")
  n  something the user needs (noun phrase)               -> "I need ...", "Can I get ...?"
  i  information to see (noun phrase)                      -> "Show me ...", "I want to see ..."
  q  a question (no question mark)                         -> "...?", "Hi, ...?"
  s  a statement / problem report                          -> "...", "..., please help"
  r  raw: used as written (short, informal, chat style)
"""
import random
import re

WRAP = {
    "a": [
        "{x}", "please {x}", "kindly {x}", "can you {x}?", "could you {x}?", "could you please {x}?",
        "can you please {x}?", "would you {x}?", "i want to {x}", "i'd like to {x}", "i need to {x}",
        "i would like to {x}", "i want you to {x}", "i'd like you to {x}", "help me {x}",
        "can you help me {x}?", "please help me {x}", "is it possible to {x}?", "can i {x}?",
        "hi, can you {x}?", "hello, i'd like to {x}", "hey, {x}", "{x}, please", "{x} please",
        "i wish to {x}", "go ahead and {x}", "please go ahead and {x}", "i'm trying to {x}",
        "i have to {x}", "may i {x}?", "could i {x}?", "{x} for me", "please {x} for me",
        "can you {x} for me?", "i'm looking to {x}",
    ],
    "c": [
        "{x}", "please {x}", "kindly {x}", "can you {x}?", "could you {x}?", "could you please {x}?",
        "can you please {x}?", "would you {x}?", "i want you to {x}", "i'd like you to {x}",
        "i need you to {x}", "hi, can you {x}?", "hey, {x}", "{x}, please", "{x} please",
        "please {x} for me", "can you {x} for me?", "hello, please {x}", "quickly {x}",
        "could you {x} for me?", "would you please {x}?", "i'd appreciate it if you could {x}",
    ],
    "u": [
        "i want to {x}", "i'd like to {x}", "i need to {x}", "i would like to {x}", "i wish to {x}",
        "i'm planning to {x}", "can i {x}?", "may i {x}?", "could i {x}?", "is it possible to {x}?",
        "i have to {x}", "i'm going to {x}", "i plan to {x}", "hi, i want to {x}", "hello, i'd like to {x}",
        "i'd love to {x}", "i intend to {x}", "please let me {x}", "can you let me {x}?",
    ],
    "n": [
        "i want {x}", "i need {x}", "i'd like {x}", "i would like {x}", "i want to request {x}",
        "i'd like to request {x}", "i would like to request {x}", "requesting {x}",
        "i'm requesting {x}", "i require {x}", "can i get {x}?", "can i have {x}?", "could i get {x}?",
        "could i have {x}?", "please arrange {x}", "please get me {x}", "can you get me {x}?",
        "can you arrange {x}?", "i'm looking for {x}", "need {x}", "{x} please", "{x}, please",
        "i want to raise a request for {x}", "please raise a request for {x}", "hi, i need {x}",
        "hello, i would like {x}", "i have to get {x}", "is it possible to get {x}?",
        "i'd like to put in a request for {x}", "i need to request {x}", "kindly arrange {x}",
        "may i have {x}?", "may i request {x}?", "submit a request for {x}",
        "can you submit a request for {x}?",
    ],
    "i": [
        "show {x}", "show me {x}", "please show {x}", "please show me {x}", "can you show me {x}?",
        "could you show me {x}?", "display {x}", "give me {x}", "i want to see {x}",
        "i'd like to see {x}", "let me see {x}", "can i see {x}?", "pull up {x}", "open {x}",
        "get me {x}", "check {x}", "can you check {x}?", "view {x}", "i need to see {x}",
        "bring up {x}", "share {x}", "send me {x}", "i want to check {x}", "i need {x}",
        "can you pull up {x}?", "could you get me {x}?", "hi, show me {x}", "{x} please",
        "{x}?", "look up {x}", "can you look up {x}?", "i want to view {x}", "where can i see {x}?",
        "find {x}", "fetch {x}",
    ],
    "q": [
        "{x}?", "hi, {x}?", "hello, {x}?", "hey, {x}?", "quick question, {x}?", "{x}? thanks",
        "please check, {x}?", "can you help, {x}?", "just wondering, {x}?", "{x}? please let me know",
        "i want to know, {x}?", "could you tell me, {x}?", "{x}? can you check?",
        "need to know: {x}?", "one question: {x}?",
    ],
    "s": [
        "{x}", "{x}, please help", "{x}. can you help?", "hi, {x}", "hello, {x}. please help",
        "{x}, what should i do?", "{x}, can you sort it out?", "help, {x}", "{x}. please assist",
        "hey, {x}", "{x}, need help", "{x}. can you help me with this?", "{x}, please look into it",
        "good morning, {x}", "{x}, can someone help?",
    ],
    "r": ["{x}"],
}


MONTHS = {"January": "Jan", "February": "Feb", "March": "Mar", "April": "Apr", "May": "May", "June": "Jun",
          "July": "Jul", "August": "Aug", "September": "Sep", "October": "Oct", "November": "Nov",
          "December": "Dec"}


def nth(d):
    return f"{d}{'th' if 10 <= d % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(d % 10, 'th')}"


def D(d, m):
    """Ways to write one date."""
    a = MONTHS[m]
    return "{" + "|".join([f"{d} {m}", f"{d} {a}", f"{m} {d}", f"{a} {d}", f"{nth(d)} {m}",
                           f"the {nth(d)} of {m}", f"{m} {nth(d)}", f"{nth(d)} of {m}", f"{nth(d)} {a}"]) + "}"


def RG(d1, m1, d2, m2):
    """Ways to write a date range."""
    a, b = D(d1, m1), D(d2, m2)
    opts = [f"from {a} to {b}", f"from {a} till {b}", f"from {a} until {b}", f"between {a} and {b}",
            f"{a} to {b}", f"{a} - {b}", f"starting {a} until {b}", f"from {a} through {b}",
            f"for {a} to {b}"]
    if m1 == m2:
        opts += [f"from {d1} to {d2} {m1}", f"from {d1} to {d2} {MONTHS[m1]}", f"{d1}-{d2} {m1}",
                 f"from the {nth(d1)} to the {nth(d2)} of {m1}", f"{m1} {d1} to {d2}"]
    return "{" + "|".join(opts) + "}"


def parse(s, i=0, top=True):
    """Parse a pattern into a tree: ('seq', [items]) where an item is a str or ('alt', [seq, ...])."""
    items, buf = [], ""
    while i < len(s):
        ch = s[i]
        if ch == "{":
            if buf:
                items.append(buf); buf = ""
            opts = []
            i += 1
            while True:
                seq, i, end = parse(s, i, top=False)
                opts.append(seq)
                if end == "}":
                    break
            items.append(("alt", opts))
            continue
        if not top and ch in "|}":
            if buf:
                items.append(buf)
            return ("seq", items), i + 1, ch
        buf += ch
        i += 1
    if not top:
        raise ValueError("unclosed { in " + s)
    if buf:
        items.append(buf)
    return ("seq", items), i, None


def pick(tree, rnd):
    out = []
    for it in tree[1]:
        if isinstance(it, str):
            out.append(it)
        else:
            out.append(pick(rnd.choice(it[1]), rnd))
    return "".join(out)


def tidy(s):
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\s+([,?.!])", r"\1", s)
    s = re.sub(r"\?+", "?", s)
    s = re.sub(r",\s*,", ",", s)
    s = re.sub(r"\b([Aa]) (?!one\b|one-|u[nst]|eu|uni)(?=[aeiouAEIOU])", lambda m: m.group(1) + "n ", s)
    s = re.sub(r"\bi\b", "I", s)
    s = re.sub(r"\bi'(m|d|ll|ve)\b", lambda m: "I'" + m.group(1), s)
    s = re.sub(r"([.?!] )([a-z])", lambda m: m.group(1) + m.group(2).upper(), s)
    return s[:1].upper() + s[1:] if s else s


def key(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def generate(original, patterns, target=250, minimum=100, seed=0, attempts=60000):
    rnd = random.Random(seed)
    entries = []
    for kind, pat in patterns:
        tree, _, _ = parse(pat)
        entries.append((WRAP[kind], tree))
    out, seen = [original], {key(original)}
    misses = [0] * len(entries)
    n = 0
    while len(out) < target and n < attempts:
        idx = n % len(entries)
        n += 1
        if misses[idx] > 400:          # this pattern is used up
            continue
        wraps, tree = entries[idx]
        text = tidy(rnd.choice(wraps).replace("{x}", pick(tree, rnd)))
        k = key(text)
        if k in seen:
            misses[idx] += 1
            continue
        seen.add(k)
        out.append(text)
    return out
