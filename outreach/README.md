# Outreach

How the project tells people outside it about its questions and results. There are two channels, and only one of
them involves writing to anyone.

## 1. The public feed: anyone can follow, nobody is emailed

`https://frontierknowledge.org/feed.xml` is an Atom feed, rebuilt from the records on every deploy by
`verify/feed.py`. It carries:

- every ledger question that is Provisional or Validated, with its status in the ledger's own words;
- every claim in `answer/results.json` at its current rung of the ladder in [ANNOUNCEMENTS.md](../ANNOUNCEMENTS.md),
  titled with that rung's words ("Lead, not confirmed", "Confirmed inside the project", and so on). A claim that
  moves up, or is withdrawn, appears again with its new status.

Feed readers, aggregators and anyone who wants to watch a field can subscribe. Like the results tracker, the feed
reports status. It is not an announcement, and the words ANNOUNCEMENTS.md keeps back until outside review ("solved",
"new", "first" and the rest) never appear in a claim's entry below rung 3. `verify/selftest.py` checks this.

## 2. The outreach queue: drafts a maintainer sends in person

[QUEUE.md](QUEUE.md) lists, for each admitted question, two or three suggested specialists and a draft note to each.
A claim that reaches rung 2 is listed above every question, with a draft to the people who posed the problem or
printed the value it changes, in the order ANNOUNCEMENTS.md sets ("Who is contacted, and in what order").

**No job or agent sends any of it.** ANNOUNCEMENTS.md: outside contact is made by a maintainer in person, and
contributors are asked not to write to researchers in the project's name.

Where the names come from:

- **Questions.** The first authors of the nearest prior work each question's own ledger record cites (its
  "Novelty — nearest prior formulations" field), in the record's order. They are the people whose work the
  literature search found closest, so they are best placed to say whether the question is already answered, asked
  somewhere the search missed, or worth answering. Names are read out of the record as written. Nothing is looked
  up and no address is guessed. Where no author can be picked out of a citation, the row says "an author of" that
  work and gives the citation.
- **Claims at rung 2.** The people the claim names as having posed the problem or printed the value, and the
  claim's credit sentence (`python3 verify/site_data.py --credits`), which every note to a problem's posers carries.

### Sending one

1. Open the question's draft from QUEUE.md. Read the ledger entry it links before you write: the record may have
   moved on, and the suggested name is a machine reading of a citation, so check it against the paper itself.
2. Find the person's address yourself, from the paper or their institution's page.
3. Edit the draft as you like (fill in `[title]` and `[your name]`), and send it from your own account.
4. Add a row to [SENT.md](SENT.md): the item's id, who you wrote to, the date, and later whether they replied. The
   next rebuild shows it in the queue's "Sent" column.

A reply that points to earlier work is recorded the same way as any other pointer: in the question's ledger entry,
by pull request, the same day. A specialist is never named on the site, in the feed or anywhere else as a reviewer
or supporter without their written agreement.

### Rebuilding

The `outreach` workflow rebuilds QUEUE.md and `drafts/` whenever the ledger, the results or SENT.md change on the
default branch, and commits the result. By hand:

    python3 verify/outreach.py            # rewrite QUEUE.md and drafts/
    python3 verify/outreach.py --check    # exit 1 if they are out of date

The links in each draft point at the ledger as of its last change (a commit, not a branch), so a note you sent
keeps pointing at the record the person was asked about.
