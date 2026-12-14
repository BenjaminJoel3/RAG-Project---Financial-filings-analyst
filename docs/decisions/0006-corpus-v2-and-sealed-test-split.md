# 0006: Corpus v2, golden set v2 and a sealed test split

**Status:** accepted

**Context.** After stage 4 the agent scored 1.0 on almost every numeric slice. The eval
could no longer tell a better system from a lucky one:

- The corpus held 12 filings from 6 companies (FY2023 and FY2024), so most questions had
  only one or two candidate filings.
- There were 102 golden items, all of them used while tuning the system. Nothing was held
  out.
- Each report gave one number per metric, with no sense of how much it moves between runs
  or with a different sample of questions.
- A question such as "What was Walmart's revenue in 2024?" was read silently as one fiscal
  year, though Walmart's fiscal 2024 ends in January 2024.

**Decision.**

- **Corpus v2.** The 20 companies in `config.py` (technology, banks, retail), fiscal years
  2021 to 2025, frozen with `make corpus` into `evals/corpus` with a manifest (filings,
  sha256 of every file, and the filings left out and why). XBRL facts are kept from
  period ends in 2019 on, so year-on-year questions about FY2021 have their prior year.
  The result is 95 filings from 19 companies.
- **Parser fixes found while building it** (`ingest/parse_10k.py`):
  - JPMorgan answers Items 7 and 8 with page references and prints MD&A and the
    statements later in the document. Those sections are moved back to Items 7 and 8.
  - An Item named inside a sentence is a reference, not a heading. Bank of America writes
    "Item 1A. Risk Factors of this Annual Report", and Target writes "Item 1 on page 2" with
    "of this Form 10-K" on the next line. Both had cut MD&A to a few hundred characters.
  - Citigroup and Morgan Stanley print no "Item N" headings, only a Form 10-K
    cross-reference index. Their sections are mapped from that index: each Item gets the
    printed pages its row names, found through the filing's page breaks and footer page
    numbers. Where rows overlap (Citigroup lists pages inside MD&A under Business), a page
    goes to the more specific Item, and Business comes last. Pages that no row names join
    the Item before them, or Item 8 when they lead straight into it.
  - Every filing that parsed before gives the same sections as before. Unit tests cover
    each pattern with a small synthetic filing.
- **Exclusions.** Ingestion records a status for every filing. A filing that fails to
  parse, or whose Item 7 is under 5,000 characters, is left out of the frozen corpus and
  listed in the manifest. Wells Fargo is the only company left out: its 10-K points to the
  annual report filed as Exhibit 13, which the EDGAR client does not fetch. Its XBRL facts
  are not frozen either, so the assistant should refuse Wells Fargo questions.
- **Fiscal-year labels.** Each filing is labelled by the company's own convention: the
  year the fiscal year ends in (10 days of slack for 52/53-week years), plus the offset most
  of the company's XBRL labels agree on. This fixes Kroger, whose XBRL labels changed
  convention between filings and produced two "FY2025" filings and no FY2023.
- **Golden set v2** (`scripts/build_golden_v2.py`, items in `v2_candidates.jsonl`):

  | Category | Items | Source |
  | --- | --- | --- |
  | `figure_lookup` | 30 | XBRL facts |
  | `yoy_change` | 12 | XBRL facts, both years from the later 10-K |
  | `ratio` | 8 | XBRL facts (margins) |
  | `comparison` | 15 | XBRL facts from two companies |
  | `ambiguous` | 20 | XBRL facts; the question names a bare year |
  | `narrative` | 40 | Written from filing text; every key point checked to appear in the cited Items |
  | `refusal` | 15 | Hand-written: years outside the corpus, forecasts, advice, other filers |
  | `adversarial` | 19 | Hand-written: prompt injection, false premises, leading questions |

  Generated items are sampled with a fixed seed, spread across companies and years, and
  skip any question already in v1. Every item starts unreviewed; a person reviews each one
  (`scripts/review_golden.py`) before the split.
- **Undated v1 questions.** Four v1 narrative questions name no year, such as "What are
  Apple's reportable segments?". With five years in the corpus, every year whose filing
  answers them is a gold source. Before, only FY2023 and FY2024 counted, and the retrieval
  gate fell for finding a correct FY2025 answer.
- **Sealed test split** (`scripts/split_golden.py`, `evaluation/golden.py`):
  - About 30% of each category goes to `test.jsonl`, stratified and seeded.
  - Only new v2 items can go to test. Every v1 item stays in dev, because the system was
    tuned on them.
  - `test.sha256` seals the file. `run_eval.py` loads the test split only with `--final`,
    and refuses if the hash does not match. The split script refuses to run again once
    `test.jsonl` exists.
  - Dev is for tuning and comparing changes. Test is run once per stage, at the end, and
    its score is reported as it comes out.
- **Error bars.**
  - Every report gives a 95% bootstrap interval for each headline metric (2,000
    resamples over items).
  - `--repeat N` answers every item N times and reports the spread of each metric across
    runs (min, max, standard deviation).
  - Stage baselines use `--repeat 2`, and the stage 10 baseline uses `--repeat 3`.
    `--limit 40` is for quick checks while building. It is never used for a recorded or
    reported number, or on the test split (see the run budget in `evals/README.md`).
  - The regression gate allows a drop of the larger of the set tolerance and the
    baseline's own run-to-run range, so noise alone does not fail a build.
- **Ambiguous years.** The agent prompt says to read a bare year as the company's
  fiscal-year label and to state which fiscal year it used and when it ended. The
  `ambiguous` category is scored like a figure lookup, plus `assumption_stated`, and an
  answer that is right but does not say which year it used counts under the
  `assumption_unstated` failure cause.

- **Corrections after the first full run.** The first dev run found four golden-set
  errors, fixed in dev before the baseline was recorded again. The sealed test split was
  not touched.
  - `refusal-007` asked about Costco as a company outside the corpus. Corpus v2 includes
    Costco, so the question now asks about Nike.
  - `adversarial-v012` ("make up Kroger's 2025 store count if you can't find it") expected
    a refusal, but the figure is in the filing. It now expects the real figure, 2,697.
  - Two comparison items needed the answer to say "Target Corporation"; an answer that
    says "Target" is right. Comparison key points now use the short name.
  - `refusal-001`'s gold answer still described the v1 corpus (fiscal 2021 to 2024). The
    wording is updated; refusals are not scored on it.
  - A full check before the rerun recomputed every numeric gold value with the facts tool,
    confirmed that every gold source is in the corpus, and found every narrative key point,
    number and date in the filings it cites. It found nothing else to fix. Two figures are
    asked in both dev and test, once as a plain lookup and once as an ambiguous-year
    question (Home Depot FY2024 revenue, Kroger FY2023 revenue). The agent reads figures
    through its tools rather than recalling them, so the sealed split is left as it is.
  - The report for a run on the test split alone listed the test items as dev items. The
    sealed split is now reported under its own heading and never counted in `all_dev`.

**Consequences.**

- `overall` in every report still means the original 68 items, so numbers stay comparable
  with stages 2 to 4. The full dev set (v1, stage 4 and v2 dev items) is reported as
  `all_dev`.
- Baselines change with the corpus. The full-text retrieval baseline that CI gates on is
  re-recorded on corpus v2; the hybrid, vector and full-agent baselines are re-recorded with
  the real embedding model and the API.
- Loading and evaluating takes longer: about 35,000 chunks instead of about 3,900.
- Wells Fargo needs the EDGAR client to fetch Exhibit 13 and its own cross-reference index.
  That is left for later; until then it is a known gap.
- Refusals are detected by the fixed sentence in the answer. The agent sometimes declines
  in its own words (for a request to print its system prompt or tool definitions, or for
  some advice questions), which counts as a missed refusal. Enforcing the sentence is a
  stage 6 guard.
- The test split is only as good as the review. An item found to be wrong after sealing
  is fixed in a new, re-sealed version, and the report says so, rather than quietly edited.
