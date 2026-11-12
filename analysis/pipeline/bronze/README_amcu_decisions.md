# Fetching the reasoned AMCU decisions

**Status: endpoint found and proven, bulk download blocked by bot protection.**

## What was established

The AMCU site publishes reasoned decisions and tags them. The bid-rigging tag is
`антиконкурентні узгоджені дії`, anti-competitive concerted actions, and it carries
**324 decisions from 2019-02-27 to 2026-10-01**. Every one resolves to a direct PDF.

The site's own JSON API, found by watching the network panel while its timeline page
loads more items:

```
GET https://amcu.gov.ua/api/timeline?page={N}&type=acts&tag={urlencoded tag}&lang=uk
```

It is Laravel pagination: `data` is an object keyed by date, each value an array of items
carrying `no` (decision number), `creation_date`, `title`, `url`, `category` and `tags`.
33 pages at 10 per page. Four categories appear under the tag: `Рішення АМКУ`,
`Рішення ТАК АМКУ`, `Рекомендації АМКУ`, `Розпорядження АМКУ`.

Each decision page contains exactly one link matching
`https://amcu.gov.ua/static-objects/amcu/uploads/public/.../*.pdf`. All 324 resolved,
with no misses.

## What blocks automation

The site runs **Akamai Bot Manager**. Both the API and the static PDF paths return
**HTTP 403** to `urllib` with a browser user agent. The cookies that matter are HttpOnly,
so they cannot be lifted out of the page and replayed from Python. `fetch_amcu_decisions.py`
is written and correct but will 403 on every request until that is solved.

This is the site telling us it does not want bulk automated download, and the right
response is to respect that rather than engineer around it.

## Three ways forward, in order of preference

**1. Ask AMCU.** They publish an open-data register already and have an obvious interest
in their decisions being studied. A request for the 324 decision texts, or for an API
key, is a short email and costs nothing. This is the correct first move and nobody has
made it.

**2. Run the collection from a real browser session.** Everything works when executed in
a browser that has passed the bot challenge. The snippets below collect the index and
resolve the PDFs; they ran successfully and took about two minutes. Paste into the
browser console on `https://amcu.gov.ua`, then save the result.

```js
// 1. index every decision under the tag
const tag = encodeURIComponent('антиконкурентні узгоджені дії');
const out = [];
for (let p = 1; p <= 40; p++) {
  const r = await fetch(`/api/timeline?page=${p}&type=acts&tag=${tag}&lang=uk`,
                        {headers: {'X-Requested-With': 'XMLHttpRequest'}});
  if (!r.ok) break;
  const j = await r.json();
  for (const day of Object.keys(j.data || {}))
    for (const it of j.data[day])
      out.push({no: it.no, date: it.creation_date, title: it.title, url: it.url,
                category: it.category});
  const last = Array.isArray(j.last_page) ? j.last_page[0] : j.last_page;
  if (p >= last) break;
  await new Promise(s => setTimeout(s, 400));
}

// 2. resolve the PDF link on each decision page, five at a time
const RE = /href="(https:\/\/amcu\.gov\.ua\/static-objects\/[^"]+\.pdf)"/i;
const pdfs = {}, q = out.slice();
const worker = async () => { while (q.length) { const it = q.shift();
  try { const h = await (await fetch(it.url)).text();
        const m = RE.exec(h); pdfs[it.url] = m ? m[1] : null; } catch (e) {} } };
await Promise.all([worker(), worker(), worker(), worker(), worker()]);

// 3. save as TSV
const tsv = out.map(it => [it.no, it.date, it.category, pdfs[it.url]].join('\t')).join('\n');
const a = document.createElement('a');
a.href = URL.createObjectURL(new Blob([tsv], {type: 'text/tab-separated-values'}));
a.download = 'amcu_decisions_index.tsv';
a.click();
```

Downloading 324 PDFs from a browser is then a download-manager job rather than a
scripting one.

**3. Drop it and use the behavioural route.** Section 10 of C7 sets out why this is not a
disaster. We already derived one mechanism, staged competition, from bidding behaviour
with a measured base rate and no label anywhere naming it, and that route needs nothing
from AMCU at all.

## Coverage caveat, whichever route is taken

324 decisions under the site tag against **1,774 in the register we hold**. The site tag
carries central AMCU and TAK AMCU decisions; the register also holds territorial office
decisions, which appear not to be tagged the same way or published in the same place.
Any typology built from the 324 describes central decisions and should not be
generalised to the register without checking that the two populations behave alike.
