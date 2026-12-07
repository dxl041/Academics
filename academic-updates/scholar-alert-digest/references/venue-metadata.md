# Filling in provenance (venue / date / volume)

Google Scholar truncates venue strings ("Proceedings of the 2026 …"), so the raw alert text is never enough. Resolve each paper from its link. None of these endpoints need a key and all work without a proxy.

## Source per link shape

| link contains | first try | field to read |
|---|---|---|
| `arxiv.org/abs|pdf/<id>` | `export.arxiv.org/api/query?id_list=id1,id2,...&max_results=100` (batch ~40 ids per call) | `<published>` (v1 date), `<title>` |
| `10.xxxx/...` (DOI in the URL: dl.acm.org, springer chapter, tandfonline, wiley) | `api.openalex.org/works/https://doi.org/<doi>` | `primary_location.raw_source_name` (full proceedings title), `publication_date`, `type` |
| DOI, need volume/issue/pages | `api.crossref.org/works/<doi>` | `container-title`, `volume`, `issue`, `page`, `event.name` |
| no DOI (ieeexplore, sciencedirect pii, mdpi, nature) | `api.openalex.org/works?search=<title>&per-page=5` | match title by difflib ratio ≥ 0.85 |
| still nothing | `api.crossref.org/works?rows=4&select=DOI,title,container-title,type,published&query.bibliographic=<title>` | accept only ratio ≥ 0.95 |

OpenAlex abstracts come as `abstract_inverted_index`; reconstruct by sorting positions:

```python
pos = {i: w for w, idxs in inv.items() for i in idxs}
abstract = " ".join(pos[i] for i in sorted(pos))
```

## What resolves and what does not

- OpenAlex title search covers most indexed conferences/journals but misses papers from the current cycle; expect roughly half of a fresh alert batch to miss.
- Crossref has no abstracts; it is the reliable source for journal names and volume/issue.
- Springer's "Lecture notes in computer science" / "Communications in computer and information science" are book series, not conferences, and carry no event name in either API. Rebuild the venue as `<Scholar's truncated conference name>（Springer LNCS）` rather than shipping the series name alone.
- Brand-new workshop papers (computer.org csdl, conference PDFs, OpenReview) usually have no DOI anywhere. Read the venue off the link instead: `csdl/proceedings-article/sc-w/` → SC26 Workshops, `/sc/` → SC26, PDF filenames (`MICRO26-`, `HPCA27-`, `CCS26`, `eurosys`, `socc26`), `conferences.sigcomm.org/hotnets/<year>` → HotNets, `openreview.net` → the conference named in the alert subject.

## Output shape the user wants

- Conference: full conference/proceedings name + year, plus a `- DOI：` line when one exists.
- arXiv: `arXiv:<id>，提交 <YYYY-MM-DD>`, sorted by submission date descending.
- Journal: journal name + `volume(issue):pages` + year + DOI.
- Group conference papers by acronym (SC26, SC26 Workshops, SIGOPS ATC, ASPLOS, CCS, SoCC, NeurIPS, CoNEXT, ICNP, ACM MM, HotNets), not by the raw proceedings string — otherwise everything lands in one "其他会议" bucket.
- Keep a per-title override file for the handful the APIs cannot place; it survives re-runs and keeps the generator simple.
