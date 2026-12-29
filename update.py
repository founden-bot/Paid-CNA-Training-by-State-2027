#!/usr/bin/env python3
"""Rebuilds the public list of paid CNA training by state from the file NursingJobs.Now publishes for its CNA app: README.md,
one page per state, and the same rows as data. Standard library only.

    LIST=training python3 update.py

Which jobs train you, each state's hours, exam, fee and pay come from that file (https://nursingjobs.now/api/app/cna).
This script only lays them out, and writes nothing when the file looks broken, so the last good list stays.
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.parse
import urllib.request

SITE = "https://nursingjobs.now"
OWNER = "founden-bot"
JOBS = f"https://github.com/{OWNER}/CNA-and-Patient-Care-Tech-Jobs-2027"
ROOT = os.environ.get("ROOT", os.path.dirname(os.path.abspath(__file__)))
README_CHARS = 90_000  # an AI assistant reads the first 100,000 characters of a page and no more
FEWEST = 30         # fewer training jobs than this is a broken file, not a list
FEWEST_STATES = 45
LISTS = {"training": {"repo": "Paid-CNA-Training-by-State-2027", "title": "Paid CNA Training by State, 2027", "tag": "cna-training-list"}}
ME = LISTS["training"]


def text(value):
    """A title or a name as one plain table cell: no table, link, emphasis or template marks of its own."""
    value = re.sub(r"\s+", " ", str(value or "")).strip()
    value = value.replace("|", "/").replace("[", "(").replace("]", ")").replace("{", "(").replace("}", ")")
    value = value.replace("<", "").replace(">", "").replace("`", "'").replace("\u2014", "-").replace("\u2013", "-")
    return re.sub(r"([*_~#\\])", r"\\\1", value)


def day(iso, year=False):
    d = dt.date.fromisoformat(iso[:10])
    return f"{d.strftime('%b')} {d.day}" + (f", {d.year}" if year or abs((dt.date.today() - d).days) > 300 else "")


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def link(url):
    """An address of ours with this list's name in place of the app's."""
    parts = urllib.parse.urlsplit(url if url.startswith("http") else SITE + url)
    asked = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query) if k != "src" and not k.startswith("utm_")]
    return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(asked + [("utm_source", "github"), ("utm_medium", ME["tag"])])))


def short(called):
    """The letters a state's certificate goes by where they are not CNA: STNA in Ohio, SRNA in Kentucky, LNA in Vermont."""
    return next((m for m in re.findall(r"\b[A-Z]{1,3}NA\b", called or "") if m != "CNA"), None)


def many(n, one, more=None):
    return f"{n} {one if n == 1 else more or one + 's'}"


def main():
    source = os.environ.get("SOURCE") or f"{SITE}/api/app/cna"
    if source.startswith("http"):
        req = urllib.request.Request(source, headers={"User-Agent": "nursingjobsnow-public-list/1.0", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            doc = json.load(r)
    else:
        with open(source) as f:
            doc = json.load(f)

    # What the file does not say today, the last list keeps: the rule on charges and each state's own name.
    last = {}
    if os.path.exists(os.path.join(ROOT, "data", "training.json")):
        with open(os.path.join(ROOT, "data", "training.json")) as f:
            last = json.load(f)
    doc["federal"] = {**last.get("federal_minimum", {}), **doc["federal"]}
    named = {s["code"]: s.get("called") for s in last.get("states", [])}
    for s in doc["states"]:
        s["called"] = s.get("called") or named.get(s["code"])

    states = sorted(doc["states"], key=lambda s: s["name"])
    known = {s["code"] for s in states}
    # A posting whose place names no state cannot stand under one.
    jobs = [j for j in {j["url"]: j for j in doc["trainingJobs"]}.values() if set(j["states"]) & known]
    if len(jobs) < FEWEST or len(states) < FEWEST_STATES:
        sys.exit(f"{len(jobs)} training jobs and {len(states)} states read: keeping the last list")
    read = day(doc["builtAt"], year=True)
    floor = doc["federal"]
    here = {s["code"]: [j for j in jobs if s["code"] in j["states"]] for s in states}
    note = f"\"Posted on\" is the day the job went up, never a last day to apply. Every job here was open when we last read it, on {read}."
    if not floor.get("noCharge"):
        sys.exit("the rule on charges is missing: keeping the last list")
    free = f"**{floor['noCharge']}** That is federal law: [{floor['citation']}]({floor['url']}). It does not cover hospitals or home care, so ask those before you sign."

    def rows(some):
        out = ["| Employer | Job | Where | Pay in the posting | Posted on |", "|---|---|---|---|---|"]
        for j in some:
            out.append(f"| {text(j['employer'])} | [{text(j['title'])}]({link(j['url'])}) | {text(j['place'])} | {text(j['pay'])} | {day(j['listed'])} |")
        return out

    def hours(s, long=False):
        if not s["hours"]:
            return f"at least {floor['hours']}, the federal minimum" if long else f"{floor['hours']} (federal minimum)"
        return f"{s['hours']}" + (f", {s['supervised']} of them supervised practice" if long and s["supervised"] else "")

    written = {}

    def page(path, title, description, lines):
        head = ["---", f"title: {json.dumps(title)}", f"description: {json.dumps(description)}", "---", "", f"# {title}", ""]
        written[path] = "\n".join(head + lines + [""])

    for s in states:
        e, its = s["exam"] or {}, here[s["code"]]
        w, k = e.get("written") or {}, e.get("skills") or {}
        test = ", ".join(x for x in (f"{w['questions']} questions" if w.get("questions") else "", f"{w['minutes']} minutes" if w.get("minutes") else "",
                                     "can be taken out loud" if w.get("oral") else "", "also in Spanish" if w.get("spanish") else "") if x)
        shown = ", ".join(x for x in (f"{k['count']} skills shown by hand" if k.get("count") else "", f"{k['minutes']} minutes" if k.get("minutes") else "") if x)
        facts = [*([f"- **What you become:** {text(s['called'])}."] if s.get("called") else []),
                 f"- **Training:** {hours(s, True)} hours." if s["hours"] and not s["supervised"] else f"- **Training hours:** {hours(s, True)}.",
                 *([f"- **Exam given by:** {text(e['vendor'])}."] if e.get("vendor") else []),
                 *([f"- **Written test:** {test}."] if test else []), *([f"- **Skills test:** {shown}."] if shown else []),
                 *([f"- **To pass:** {text(e['pass'])}."] if e.get("pass") else []), *([f"- **Tries:** {text(e['tries'])}."] if e.get("tries") else []),
                 *([f"- **Exam fee:** {text(e['fee'])}."] if e.get("fee") else []), *([f"- {text(e['note'])}"] if e.get("note") else []),
                 *([f"- **CNAs in {s['name']} earn** ${s['pay']:,.2f} an hour in the middle (US Bureau of Labor Statistics, {doc['payPeriod']})."] if s["pay"] else [])]
        page(f"states/{slug(s['name'])}.md", f"Paid CNA {'(' + short(s.get('called')) + ') ' if short(s.get('called')) else ''}Training in {s['name']} (2027)",
             (f"{many(len(its), 'open job')} in {s['name']} that hire you and train you as a nursing assistant, " if its else f"How to become a CNA in {s['name']}: ") + "the state's training hours, exam, fee and pay. Updated every day.",
             [f"## Jobs that train you in {s['name']}", "", *([f"**{many(len(its), 'open job')}, read {read}.** {note} A student apprentice job is for people already in nursing school.", "", *rows(its), ""] if its else
              [f"No open job in {s['name']} says so in its title today (read {read}). Many nursing homes run their own class without putting it in the title: ask the ones near you, and look at the [CNA and aide jobs in {s['name']}]({JOBS}/blob/main/states/{slug(s['name'])}.md).", ""]),
              "## What the class may cost you", "", free, "", f"## CNA rules in {s['name']}", "", *facts, "", *([f"Exam facts from {text(e['source'])}.", ""] if e.get("source") else []),
              f"[Every state's rule, with its source]({link('/cna-certification-by-state')}) · [Free CNA practice test]({link('/cna-practice-test')})", "",
              f"[CNA and patient care tech jobs in {s['name']}]({JOBS}/blob/main/states/{slug(s['name'])}.md) · [New CNA jobs in {s['name']} by email, three times a week]({link('/job-alerts?kind=nursing-assistants&state=' + s['code'])}) · [All states](../README.md#by-state)"])

    with_jobs = [s for s in states if here[s["code"]]]
    employers = {}
    for j in jobs:
        employers.setdefault(j["employer"], []).append(j)
    readme = [
        f"# {ME['title']}", "", "Jobs that hire you first and train you as a certified nursing assistant (CNA) or patient care technician while you are paid, and what each state asks for: training hours, exam, fee and pay.", "",
        f"**{len(jobs)} open jobs at {len(employers)} employers in {len(with_jobs)} states say in their title that they train you. Updated {read}.**", "",
        free, "",
        f"[NursingJobs.Now]({link('/')}) reads the employers' own job sites every night, and this list follows once a day. A job leaves it when the employer takes it down.", "", f"> {note}", "",
        "Jump to: [by state](#by-state), [jobs that train you](#jobs-that-train-you), [how to get a class paid](#how-to-get-a-class-paid), [free practice](#free-practice)", "",
        "## By state", "", f"Pay is what a nursing assistant earns in the middle, an hour (US Bureau of Labor Statistics, {doc['payPeriod']}). A blank fee means no official page we could read gives it.", "",
        "| State | Jobs that train you | Training hours | Exam given by | Exam fee | CNA pay an hour |", "|---|---|---|---|---|---|"]
    for s in states:
        e = s["exam"] or {}
        readme.append(f"| [{s['name']}](states/{slug(s['name'])}.md) | {len(here[s['code']]) or ''} | {hours(s)} | {text(e.get('vendor'))} | {text(e.get('fee'))} | {'$' + format(s['pay'], ',.2f') if s['pay'] else ''} |")
    readme += ["", "Some states use another name: " + ", ".join(f"{short(s.get('called'))} in {s['name']}" for s in states if short(s.get("called"))) + "."]
    readme += ["", "## Jobs that train you", "", "The words that say so are in each job's title: trainee, in training, apprentice, paid class, training provided. A student apprentice job is for people already in nursing school.", ""]
    at = len(readme)
    readme += [
        "## How to get a class paid", "",
        "1. **Ask a nursing home for the job first.** With an offer in hand on the day the class starts, it may not charge you for the class or the books.",
        "2. **Ask what you sign.** Some employers pay for the class and want you to stay for some months. Ask how long, and what you owe if you leave.",
        "3. **Ask whether class hours are paid,** and at what rate, before and after you pass the exam.",
        "4. **Already paid for a class?** Keep the receipts, and ask your state's nurse aide registry how to claim the money back once a nursing home hires you.",
        "5. **No real employer asks you to pay for a job,** or to buy equipment with a check it sends you.", "",
        "## Free practice", "",
        f"- [CNA practice test with answers]({link('/cna-practice-test')})", f"- [CNA rules in every state, with their sources]({link('/cna-certification-by-state')})",
        f"- [Every job with paid CNA training, with filters]({link('/paid-training-healthcare-jobs/nursing-assistants')})", f"- [From CNA to RN: the bridge programs]({link('/cna-to-rn-bridge')})",
        f"- [New CNA jobs by email, three times a week]({link('/job-alerts?kind=nursing-assistants')})", "",
        "## Other lists", "", f"- [CNA and patient care technician jobs by state]({JOBS})", f"- [LPN and LVN jobs by state](https://github.com/{OWNER}/LPN-LVN-Jobs-2027)",
        f"- [Nurse externships and student nurse jobs](https://github.com/{OWNER}/Summer-2027-Nurse-Externships)", f"- [Nurse hiring events and job fairs](https://github.com/{OWNER}/Nurse-Hiring-Events)", "",
        "The same list as data: [data/training.json](data/training.json), free to reuse with credit (CC BY 4.0). Does your employer train nursing assistants and is missing here? Write to hello@nursingjobs.now.", ""]
    # As many of each state as the front page has room for, one of an employer first: the state's page holds all of them.
    turns = {}
    for s in with_jobs:
        seen = {}
        turns[s["code"]] = [j for _, j in sorted(((seen.setdefault(j["employer"], []).append(j) or len(seen[j["employer"]]), j) for j in here[s["code"]]), key=lambda x: x[0])]

    def block(s, n):
        more = len(turns[s["code"]]) - n
        return [f"### {s['name']}", "", *rows(turns[s["code"]][:n]), "", *([f"[{more} more in {s['name']}](states/{slug(s['name'])}.md)", ""] if more > 0 else [])]
    room = README_CHARS - len("\n".join(readme)) - 1_500
    most = max(len(x) for x in turns.values())
    each = max((n for n in range(1, most + 1) if sum(len("\n".join(block(s, n))) + 1 for s in with_jobs) <= room), default=1)
    readme[at:at] = [line for s in with_jobs for line in block(s, each)]
    written["README.md"] = "\n".join(readme)
    if len(written["README.md"]) > README_CHARS:
        sys.exit(f"the front page is {len(written['README.md'])} characters")

    written["data/training.json"] = json.dumps({
        "source": "NursingJobs.Now (https://nursingjobs.now)", "license": "CC BY 4.0", "updated": doc["builtAt"][:10], "note": note, "federal_minimum": floor, "pay_period": doc["payPeriod"],
        "states": [{k: s[k] for k in ("code", "name", "called", "hours", "supervised", "pay", "exam")} for s in states],
        "jobs": [{"title": j["title"], "employer": j["employer"], "where": j["place"], "states": j["states"], "pay": j["pay"], "posted_on": j["listed"], "url": link(j["url"])} for j in jobs],
    }, indent=1, ensure_ascii=False) + "\n"
    pages = f"https://{OWNER}.github.io/{ME['repo']}/"
    written["data/pages.txt"] = "\n".join([pages] + sorted(pages + p[:-3] + ".html" for p in written if p.endswith(".md") and p != "README.md")) + "\n"
    for path, body in written.items():
        full = os.path.join(ROOT, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(body)
    print(f"{len(jobs)} training jobs, {len(employers)} employers, {len(with_jobs)} of {len(states)} states with one, front page {len(written['README.md'])} characters")


if __name__ == "__main__":
    main()
