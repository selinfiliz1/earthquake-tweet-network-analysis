# Social Network Analysis of 2023 Türkiye Earthquake Tweets

**Python · pandas · NetworkX · Matplotlib**

After the 6 February 2023 earthquakes, Twitter was used to share news, call for help and offer help, all at the same time. This project separates those three kinds of tweets with Turkish and English keyword rules, builds a **weighted mention network** for each one, and looks at which accounts the conversation gathers around.

<p align="center"><img src="docs/images/help_offer_giant_component.png" width="640"></p>
<p align="center"><em>Largest connected component of the help-offer network. Only institutional and public-figure accounts are labelled.</em></p>

---

## Results

Data: [Turkey Earthquake Tweets](https://www.kaggle.com/datasets/gpreda/turkey-earthquake-tweets) by Gabriel Preda on Kaggle. The version used here has 28,597 rows, dated 7–18 February 2023.

| Category | Rows matched | Rows used | Nodes | Edges | Most-mentioned public accounts (mentions) |
|---|---:|---:|---:|---:|---|
| Information (`bilgilendirme`) | 17,592 | 1,500 | 824 | 110 | ANI (15), Khalsa_Aid (9), ahbap (8) |
| Help request (`yardim_talep`) | 1,315 | 1,315 | 1,003 | 223 | IndianEmbassyTR (6), Kathimerini_gr (5), MofaNepal (4), FCNantes (4) |
| Help offer (`yardim_teklif`) | 106 | 106 | 87 | 49 | ahbap (10), elonmusk (10), Khalsa_Aid (7), AFADBaskanlik (6), haluklevent (5) |

- **Help offers gather around a few hubs.** Relief organisations (Ahbap, AFAD, Khalsa Aid) and well-known people are mentioned repeatedly, and 27 of the 87 nodes sit in one component.
- **Help requests are scattered.** This is the network with the most nodes, but its largest component among the 140 strongest edges has only 14 nodes, all around a single account.
- **Information tweets rarely mention anyone.** Only 128 of 1,500 contain a mention. The strongest link is a news agency's digital desk mentioning its main account.

| Information | Help request | Help offer |
|---|---|---|
| ![](docs/images/information_strong_edges.png) | ![](docs/images/help_request_strong_edges.png) | ![](docs/images/help_offer_strong_edges.png) |

---

## How it works

```mermaid
flowchart LR
    A[Raw tweets<br/>28,597 rows] --> B[Keyword matching<br/>TR + EN]
    B --> C[Request / offer<br/>conflict rule]
    C --> D[Ranking and caps<br/>2,921 rows]
    D --> E[Weighted directed<br/>graph per category]
    E --> F[PageRank, HITS,<br/>degree scores]
    E --> G[Strong edges, largest<br/>component, ego graph]
```

### 1. Labelling: [`src/build_dataset.py`](src/build_dataset.py)

- Three keyword lists, including common misspellings such as `yardm` and `lutfen yardim`, are searched across the whole row.
- A request match moves to *offer* if the tweet mentions a priority account (such as `@ahbap` or `@haluklevent`) or the row contains terms such as `belediye`, `gönüllü` or `koordinasyon`.
- Each side is capped at 1,500 rows. Information rows are ranked by retweets, then the author's like count, then followers. Help rows are ranked by priority signals first and never by followers, so small accounts are not pushed out.

### 2. Network: [`src/network_analysis.py`](src/network_analysis.py)

- **Node:** an account. **Edge:** author → mentioned account. **Weight:** how many times that link repeats.
- **Scores per author:** weighted PageRank, HITS hub/authority, in-, out- and weighted degree, plus total retweets and favourites.
- **Three views per category:** the 140 strongest edges, their largest connected component, and an ego graph (radius 2) around the node with the highest weighted degree.

---

## Run it

```bash
pip install -r requirements.txt
# put turkey_earthquake_tweets.csv into data/  (see data/README.md)
python src/build_dataset.py
python src/network_analysis.py
```

This writes 9 graphs and 3 score tables to `outputs/`. Add `--show-all-names` to label every top account when working locally.

```
├── src/
│   ├── build_dataset.py       # keyword labelling and sampling
│   └── network_analysis.py    # graphs, scores, figures
├── data/README.md             # expected input (data itself is not included)
├── docs/images/               # figures used above
└── requirements.txt
```

---

## Limitations

- **Labels are keyword matches, not verified.** Matching is by substring, so the short keyword `kat` (floor) also matches inside unrelated words: it occurs in 289 help-request rows, but as a separate word in only 15. The help-request class is therefore noisy.
- **Authors and mentions use different names.** The data gives authors by display name, while mentions use the @handle, so one account can appear as two nodes. Because of this, PageRank is almost identical for every author and does not rank influence. The table above uses mention counts instead.
- **Duplicates are kept.** 5,580 raw rows repeat an earlier tweet ID, which inflates some edge weights. After removing them, ANI drops from 15 mentions to 12.
- **Tweet text is truncated** in the source, so some mentions are lost.

**Next steps:** remove duplicate IDs, match on word boundaries, map display names to handles, and evaluate the labels on a hand-annotated sample.

---

## Privacy

People posted these tweets during a disaster, and some may contain names or addresses. Raw tweets and per-user score tables are not published here, and private accounts are left unlabelled in the figures.
