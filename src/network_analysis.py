import argparse
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # grafikler dosyaya kaydedilir, pencere açılmaz
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "outputs"

parser = argparse.ArgumentParser(description="Mention ağlarını kur, skorla ve çiz")
parser.add_argument("--show-all-names", action="store_true",
                    help="tüm hesap adlarını yaz (yalnızca yerel kullanım için)")
args = parser.parse_args()
OUT_DIR.mkdir(exist_ok=True)

# Varsayılan olarak yalnızca kurum / medya / kamuya mal olmuş hesaplar etiketlenir,
# bireysel kullanıcı adları grafiklere yazılmaz.
PUBLIC_ACCOUNTS = {
    "ANI", "ANI Digital", "Khalsa_Aid", "Khalsa Aid", "ahbap", "trtworld", "BBCWorld",
    "DepremDairesi", "AFADBaskanlik", "AFADTurkiye", "AFAD_gonullu", "AKUT_Dernegi",
    "IndianEmbassyTR", "MofaNepal", "Kathimerini_gr", "FCNantes", "British_Airways",
    "elonmusk", "haluklevent", "twitter", "facebook", "youtube", "tiktok", "Sony", "hp",
}

def label_for(node):
    return node if args.show_all_names or node in PUBLIC_ACCOUNTS else ""

# ==============================
# AYARLAR
# ==============================
CSV_PATH = ROOT / "data" / "tweet_kategorileri_dengeli.csv"

CATEGORIES = [
    ("bilgilendirme", "Bilgilendirme"),
    ("yardim_talep", "Yardım Talebi"),
    ("yardim_teklif", "Yardım Teklifi"),
]

TOP_EDGES = 140          # güçlü bağlantılardan kaç kenar alınsın (sunum için 80-180 iyi)
TOP_LABELS = 25          # grafikte kaç node label görünsün
EGO_RADIUS = 2           # ego graf yarıçapı (1 daha küçük, 2 daha dolu)
SEED = 42

# ==============================
# 1) VERİYİ OKU
# ==============================
df = pd.read_csv(CSV_PATH)
print("Veri okundu. Sütunlar:", list(df.columns))

def pick_first(cols, candidates):
    for c in candidates:
        if c in cols:
            return c
    return None

# Kolonları otomatik yakala
user_col = pick_first(df.columns, ["user_name", "username", "user", "author"])
text_col = pick_first(df.columns, ["text", "full_text", "tweet_text", "content"])
cat_col  = pick_first(df.columns, ["category", "label", "class"])

verified_col  = pick_first(df.columns, ["user_verified", "verified"])
followers_col = pick_first(df.columns, ["user_followers", "followers", "followers_count"])

rt_col  = pick_first(df.columns, ["retweets", "retweet_count", "rt_count"])
fav_col = pick_first(df.columns, ["favorites", "favourites", "user_favourites", "user_favorites"])

if user_col is None or text_col is None or cat_col is None:
    raise Exception("user/text/category sütunları bulunamadı. Mevcut sütunlar: " + str(list(df.columns)))

if rt_col is None:
    raise Exception("RT sütunu bulunamadı (retweets/retweet_count/rt_count).")
if fav_col is None:
    raise Exception("Beğeni sütunu bulunamadı (favorites/user_favourites vb.).")

# Temizlik
df["text_str"] = df[text_col].astype(str).fillna("")
df[rt_col] = pd.to_numeric(df[rt_col], errors="coerce").fillna(0)
df[fav_col] = pd.to_numeric(df[fav_col], errors="coerce").fillna(0)

if verified_col is not None:
    df[verified_col] = df[verified_col].fillna(0)
if followers_col is not None:
    df[followers_col] = pd.to_numeric(df[followers_col], errors="coerce").fillna(0)

# ==============================
# 2) MENTION / RT AYIKLAMA
# ==============================
mention_pattern = re.compile(r"@([A-Za-z0-9_]+)")

def extract_mentions(text: str):
    return mention_pattern.findall(text or "")

def extract_retweet_target(text: str):
    if not isinstance(text, str):
        text = str(text)
    m = re.match(r"(?i)^rt\s+@([A-Za-z0-9_]+)", text.strip())
    return m.group(1) if m else None

# ==============================
# 3) AĞIRLIKLI GRAF KUR
# weight = aynı bağlantının tekrar sayısı
# ==============================
def build_weighted_graph(df_cat: pd.DataFrame) -> nx.DiGraph:
    G = nx.DiGraph()

    for _, row in df_cat.iterrows():
        author = row[user_col]
        if pd.isna(author):
            continue
        author = str(author)
        text = row["text_str"]

        G.add_node(author)

        # mentions
        for m in extract_mentions(text):
            target = str(m)
            if G.has_edge(author, target):
                G[author][target]["weight"] += 1
                G[author][target]["mention_count"] += 1
            else:
                G.add_edge(author, target, relation="mention", weight=1, mention_count=1, retweet_count=0)

        # retweet
        rt_target = extract_retweet_target(text)
        if rt_target:
            target = str(rt_target)
            if G.has_edge(author, target):
                G[author][target]["weight"] += 1
                G[author][target]["retweet_count"] += 1
            else:
                G.add_edge(author, target, relation="retweet", weight=1, mention_count=0, retweet_count=1)

    return G

# ==============================
# 4) OKUNAKLI ÇİZİM
# ==============================
def draw_graph(
    H: nx.DiGraph,
    title: str,
    out_png: str,
    top_labels: int = TOP_LABELS,
    show_edge_weights: bool = True,
    edge_label_min_weight: int = 2,   # kaçtan büyük ağırlıklar yazılsın
    edge_label_top_k: int = 40         # en fazla kaç edge etiketlensin
):
    if H.number_of_nodes() == 0 or H.number_of_edges() == 0:
        print(f"{title}: çizim atlandı (node/edge yok).")
        return

    pos = nx.spring_layout(H, seed=SEED, k=0.7, iterations=120)

    # weighted degree -> node size
    wdeg = dict(H.degree(weight="weight"))
    node_sizes = [220 + 35 * wdeg.get(n, 0) for n in H.nodes()]

    # edge weight -> edge width (AYNI KALSIN, BOZMADIK)
    weights = [H[u][v].get("weight", 1) for u, v in H.edges()]
    edge_widths = [0.3 + (w ** 0.5) * 0.9 for w in weights]

    # node label: sadece en üst weighted-degree node’lar
    top_nodes = sorted(
        H.nodes(),
        key=lambda n: wdeg.get(n, 0),
        reverse=True
    )[:min(top_labels, H.number_of_nodes())]
    labels = {n: label_for(n) for n in (top_nodes if args.show_all_names else H.nodes())}

    plt.figure(figsize=(14, 11))
    plt.title(f"{title} | nodes={H.number_of_nodes()} edges={H.number_of_edges()}")

    # edges
    nx.draw_networkx_edges(
        H, pos,
        width=edge_widths,
        alpha=0.25,
        arrows=True,
        arrowsize=10
    )

    # nodes
    nx.draw_networkx_nodes(
        H, pos,
        node_size=node_sizes,
        alpha=0.9,
        edgecolors="black"
    )

    # node labels
    nx.draw_networkx_labels(
        H, pos,
        labels=labels,
        font_size=8
    )

    # ==============================
    # ✅ EDGE WEIGHT SAYILARINI YAZ
    # ==============================
    if show_edge_weights:
        # edge'leri ağırlığa göre sırala
        edge_data = [
            (u, v, H[u][v].get("weight", 1))
            for u, v in H.edges()
        ]
        edge_data.sort(key=lambda x: x[2], reverse=True)

        # sadece güçlü olanları seç
        filtered = [
            (u, v, w) for u, v, w in edge_data
            if w >= edge_label_min_weight
        ][:edge_label_top_k]

        edge_labels = {
            (u, v): str(w) for u, v, w in filtered
        }

        nx.draw_networkx_edge_labels(
            H, pos,
            edge_labels=edge_labels,
            font_size=8,
            rotate=False
        )

    plt.axis("off")
    plt.tight_layout()
    plt.savefig(OUT_DIR / out_png, dpi=150, bbox_inches="tight")
    print("Grafik kaydedildi:", out_png)
    plt.close()

# ==============================
# 5) NETWORK METRİKLER + CSV
# ==============================
def compute_scores(G: nx.DiGraph, df_cat: pd.DataFrame) -> pd.DataFrame:
    # ağırlıklı pagerank
    pr = nx.pagerank(G, alpha=0.85, weight="weight") if G.number_of_edges() > 0 else {}
    hubs, auth = nx.hits(G, max_iter=500, normalized=True) if G.number_of_edges() > 0 else ({}, {})

    degree = dict(G.degree())
    in_deg = dict(G.in_degree())
    out_deg = dict(G.out_degree())
    wdeg = dict(G.degree(weight="weight"))

    # kullanıcı bazlı RT/FAV toplamları
    user_stats = (
        df_cat.groupby(user_col)
        .agg({
            rt_col: "sum",
            fav_col: "sum",
            **({verified_col: "max"} if verified_col else {}),
            **({followers_col: "max"} if followers_col else {}),
        })
        .reset_index()
        .rename(columns={
            user_col: "user",
            rt_col: "retweet_sum",
            fav_col: "favorite_sum",
            verified_col: "user_verified" if verified_col else verified_col,
            followers_col: "user_followers" if followers_col else followers_col,
        })
    )

    rows = []
    for u in user_stats["user"].astype(str):
        rows.append({
            "user": u,
            "pagerank": float(pr.get(u, 0.0)),
            "authority": float(auth.get(u, 0.0)),
            "hub": float(hubs.get(u, 0.0)),
            "degree": int(degree.get(u, 0)),
            "in_degree": int(in_deg.get(u, 0)),
            "out_degree": int(out_deg.get(u, 0)),
            "weighted_degree": float(wdeg.get(u, 0.0)),
        })

    df_scores = pd.DataFrame(rows).merge(user_stats, on="user", how="left").fillna(0)
    return df_scores

# ==============================
# 6) 3 KATEGORİ İÇİN 3 GRAFİK ÜRET
# ==============================
for cat_name, label in CATEGORIES:
    df_cat = df[df[cat_col] == cat_name].copy()
    print(f"\n=== {label} ({cat_name}) ===")
    print("Tweet sayısı:", len(df_cat))

    if len(df_cat) == 0:
        print("Bu kategoride veri yok, atlandı.")
        continue

    G = build_weighted_graph(df_cat)
    print("Graf > node:", G.number_of_nodes(), "edge:", G.number_of_edges())

    if G.number_of_edges() == 0:
        print("Bu kategoride mention/RT bağlantısı çıkmamış. (Metinlerde @mention veya RT yok olabilir.)")
        continue

    # en çok bahsedilen hesaplar (ağırlıklı in-degree)
    in_w = sorted(G.in_degree(weight="weight"), key=lambda x: x[1], reverse=True)
    shown = [(label_for(n), int(w)) for n, w in in_w[:40] if label_for(n)][:8]
    print("En çok bahsedilen hesaplar:", shown)

    # skor tablosu
    df_scores = compute_scores(G, df_cat)
    out_csv = f"en_etkili_{cat_name}.csv"
    df_scores.to_csv(OUT_DIR / out_csv, index=False, encoding="utf-8")
    print("Skor tablosu kaydedildi:", out_csv)

    # 1) Strong edges (sunumluk)
    edges_sorted = sorted(G.edges(data=True), key=lambda x: x[2].get("weight", 1), reverse=True)
    top_edges = edges_sorted[:min(TOP_EDGES, len(edges_sorted))]
    H1 = G.edge_subgraph([(u, v) for u, v, _ in top_edges]).copy()

    draw_graph(
        H1,
        f"{label} – En Güçlü Bağlantılar (Top {len(top_edges)} edge)",
        f"graph_{cat_name}_strong_edges.png",
        top_labels=TOP_LABELS
    )

    # 2) Giant component (H1 üzerinden)
    UG = H1.to_undirected()
    if UG.number_of_edges() > 0:
        comp = max(nx.connected_components(UG), key=len)
        H2 = H1.subgraph(comp).copy()
    else:
        H2 = H1.copy()

    draw_graph(
        H2,
        f"{label} – En Büyük Bağlı Bileşen",
        f"graph_{cat_name}_giant_component.png",
        top_labels=TOP_LABELS
    )

    # 3) Ego graph (merkez: en yüksek weighted-degree)
    wdeg_all = dict(G.degree(weight="weight"))
    center = max(wdeg_all, key=wdeg_all.get)

    H3u = nx.ego_graph(G.to_undirected(), center, radius=EGO_RADIUS)
    H3 = H3u.to_directed()

    draw_graph(
        H3,
        f"{label} – Ego Graf (Merkez: {label_for(center) or 'bireysel hesap'}, radius={EGO_RADIUS})",
        f"graph_{cat_name}_ego.png",
        top_labels=max(TOP_LABELS, 30)
    )

print("\nBitti ✅ 3 kategori için 9 grafik + 3 CSV üretildi.")
