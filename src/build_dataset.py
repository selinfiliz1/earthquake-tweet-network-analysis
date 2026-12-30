import pandas as pd
import sys
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ==============================
# 1) VERİYİ OKU
# ==============================
CSV_PATH = ROOT / "data" / "turkey_earthquake_tweets.csv"

try:
    df = pd.read_csv(CSV_PATH, encoding="utf-8", low_memory=False)
except FileNotFoundError:
    print(f"CSV dosyası bulunamadı: {CSV_PATH}")
    sys.exit(1)

print("Veri okundu.")
print("Sütunlar:", list(df.columns))

# ==============================
# 2) SABİT SÜTUN ADLARI
# ==============================
text_col = "text"
rt_col   = "retweets"
fol_col  = "user_followers"
fav_col  = "user_favourites"

required = [text_col, rt_col, fol_col, fav_col]
missing = [c for c in required if c not in df.columns]
if missing:
    print("Eksik zorunlu sütun(lar):", missing)
    sys.exit(1)

df["text_str"]   = df[text_col].astype(str).fillna("")
df["text_lower"] = df["text_str"].str.lower()

df[rt_col]  = pd.to_numeric(df[rt_col],  errors="coerce").fillna(0)
df[fav_col] = pd.to_numeric(df[fav_col], errors="coerce").fillna(0)
df[fol_col] = pd.to_numeric(df[fol_col], errors="coerce").fillna(0)  # sadece bilgilendirmede kullanılacak

# tüm satırda arama
df["row_text_lower"] = (
    df.fillna("")
      .astype(str)
      .agg(" ".join, axis=1)
      .str.lower()
)

# ==============================
# 3) ANAHTAR KELİMELER
# ==============================
bilgilendirme_kw = [
    "son dakika","acil duyuru","deprem oldu","deprem meydana","deprem hissedildi",
    "sarsıntı","sallandı","artçı","artçı sarsıntı","şiddeti","büyüklüğü","magnitüd",
    "richter","merkez üssü","merkezüssü","derinliği","afad duyurdu","afad açıkladı",
    "afad açıklama yaptı","kandilli açıkladı","kandilli rasathanesi","deprem verileri",
    "deprem bilgisi","earthquake","quake","strong earthquake","felt an earthquake",
    "earthquake just now","we just had an earthquake","aftershock","seismic activity",
    "magnitude","epicenter","epicentre","tsunami warning",
    "#deprem","#sondakika","#breaking","#earthquake"
]

yardim_talep_kw = [
    "yardım edin","yardıma ihtiyacım var","yardım lazım","yardım istiyorum","acil yardım",
    "lütfen yardım","ne olur yardım","imdat","biri yardım etsin","biri yardım et",
    "birisi yardım etsin","kimse yok mu",
    "yardm","yardımm","yardiiimm","yardııım","yardım edn","yardim edin","lutfen yardim","acil yardim",
    "göçük altındayım","göçük altındayız","enkaz altındayım","enkaz altındayız","enkazdayım","enkazdayız",
    "evde mahsur kaldım","evde mahsur kaldık","mahsur kaldım","mahsur kaldık",
    "bina çöktü","apartman çöktü","ev çöktü","çöktü üstümüze","üstümüze çöktü",
    "sıkıştım","sıkıştık","çıkamıyorum","çıkamıyoruz","kıpırdayamıyorum","kıpırdayamıyoruz",
    "hareket edemiyorum","nefes alamıyorum","nefes alamıyoruz",
    "sesimi duyan var mı","sesimizi duyan var mı","sesimi duyun","sesimizi duyun",
    "ses verin","sese gelin","beni kurtarın","bizi kurtarın","yardım çağırın",
    "konum attım","konum atıyorum","konumu paylaştım","adresim","adresimiz",
    "şuradayım","şuradayız","bu adresteyim","bu adresteyiz","kat","blok","daire",
    "çocuklar var","çocuğum var","bebek var",
    "annem enkaz altında","babam enkaz altında","ailem enkaz altında",
    "annem göçük altında","babam göçük altında","ailem göçük altında",
    "ailem içeride","çocuklar içeride","hepimiz içeride kaldık",
    "help me","please help","pls help","i need help","we need help","send help",
    "send rescue","i'm trapped","im trapped","we are trapped","we're trapped",
    "under the rubble","under rubble","stuck under","i'm stuck","im stuck","we are stuck",
    "can't move","cant move","can't get out","cant get out",
    "people under rubble","family under rubble","trapped under","trapped in the building",
    "ölmek üzereyim","ölmek üzereyiz","donacağız","donmak üzereyiz","çok soğuk yardım"
]

yardim_teklif_kw = [
    # klasik
    "yardım edebilirim","yardım ediyoruz","destek veriyoruz","destek oluyoruz","yardım sağlıyoruz",
    "kapımız açık","evim müsait","evim açık","kalacak yer","barınma sağlıyoruz","barınma imkanı",
    "misafir edebiliriz","misafir ediyorum","evimde yer var",
    "sıcak yemek","sıcak çorba","yemek dağıtıyoruz","kumanya","erzak desteği","erzak dağıtıyoruz",
    "su dağıtıyoruz","gıda yardımı","battaniye dağıtıyoruz","giysi yardımı","kıyafet yardımı","yardım kolisi",
    "kurtarma ekibi","gönüllü ekibi","araç desteği","aracım var","taşıma yapabilirim","lojistik destek veriyoruz",
    "mobil aşevi","çadır kuruyoruz","konteyner kuruyoruz","ısıtıcı dağıtıyoruz","jeneratör getiriyoruz",
    "yardım kampanyası başlattık","bağış topluyoruz","yardım topluyoruz","kriz masası oluşturduk","koordinasyon merkezi",
    "kızılay ekibi","ahbap ekibi","akut ekibi","insani yardım derneği",

    # saha/kurumsal/dolaylı (arttırıcı)
    "sahadayız","sahadayım","ekiplerimiz sahada","ekiplerimiz yola çıktı","ekipler bölgeye sevk edildi",
    "yardım için buradayız","destek için buradayız",
    "çalışmalar sürüyor","çalışmalara başladık","çalışmalar devam ediyor",
    "arama kurtarma çalışmaları","arama-kurtarma","kurtarma çalışmaları devam ediyor",
    "yardım faaliyetleri","yardım çalışmaları","destek çalışmaları","operasyon başlatıldı",
    "koordinasyon sağlanıyor","bölgede görev yapıyoruz","bölgeye ulaştık",
    "yardım ulaştırıldı","yardım ulaştırıyoruz","yardım gönderildi","yardım gönderiyoruz",
    "ekip gönderildi","ekip sevk edildi","ekipler sevk edildi",

    # İngilizce
    "we can help","we are helping","we're helping","shelter available","we have shelter","we can host",
    "free food","hot meals","we are distributing food","volunteer team","donations accepted","collecting donations",
    "providing aid","offering help"
]

# ==============================
# 3.1) ÖNCELİKLİ MENTION (yardım tarafında boost)
# ==============================
priority_mentions = [
    "@ahbap", "@afadbaskanlik", "@trtworld", "@amazon", "@elonmusk",
    "@haluklevent", "@deprem_dairesi", "@afad_gonullu",
    "@mfaturkiye", "@googleturkiye", "@apple", "@twitter"
]
priority_mentions = [m.lower().replace(" ", "") for m in priority_mentions]
mention_re = re.compile(r"@([a-z0-9_]+)", re.IGNORECASE)

def has_priority_mention(text_lower: str) -> int:
    ms = mention_re.findall(text_lower or "")
    ms = set(["@" + m.lower() for m in ms])
    return int(any(m in ms for m in priority_mentions))

df["has_priority_mention"] = df["text_lower"].apply(has_priority_mention)

# ==============================
# 3.2) MUHTEMEL TEKLİF (offer boost)
# ==============================
offer_hint_terms = [
    "belediye", "belediyesi", "valilik", "kaymakamlık", "afet", "kriz masası",
    "ekip", "ekipler", "sevk", "saha", "arama kurtarma", "kurtarma", "gönüllü",
    "dağıtım", "dağıtıyoruz", "gönderildi", "gönderiyoruz", "ulaştırıldı", "ulaştırıyoruz",
    "çadır", "konteyner", "aşevi", "koordinasyon"
]

def is_probable_offer(row_text_lower: str, priority_flag: int) -> int:
    if priority_flag == 1:
        return 1
    t = row_text_lower or ""
    return int(any(h in t for h in offer_hint_terms))

df["probable_offer"] = df.apply(lambda r: is_probable_offer(r["row_text_lower"], r["has_priority_mention"]), axis=1)

# ==============================
# 4) FİLTRELE (tüm satırda arama, regex güvenli)
# ==============================
def build_safe_regex(kw_list):
    parts = [re.escape(k.lower()) for k in kw_list]
    return r"(?:" + "|".join(parts) + r")"

bilgi_re  = build_safe_regex(bilgilendirme_kw)
talep_re  = build_safe_regex(yardim_talep_kw)
teklif_re = build_safe_regex(yardim_teklif_kw)

mask_bilgi  = df["row_text_lower"].str.contains(bilgi_re,  na=False, regex=True)
mask_talep  = df["row_text_lower"].str.contains(talep_re,  na=False, regex=True)
mask_teklif = df["row_text_lower"].str.contains(teklif_re, na=False, regex=True)

# Çakışma: hem talep hem teklif yakalanırsa, probable_offer=1 ise TEKLİF'e kaydır
overlap = mask_talep & mask_teklif
mask_teklif_final = mask_teklif | (mask_talep & df["probable_offer"].eq(1))
mask_talep_final  = mask_talep & (~mask_teklif_final)

df_bilgilendirme = df[mask_bilgi].copy()
df_yardim_talep  = df[mask_talep_final].copy()
df_yardim_teklif = df[mask_teklif_final].copy()

df_bilgilendirme["category"] = "bilgilendirme"
df_yardim_talep["category"]  = "yardim_talep"
df_yardim_teklif["category"] = "yardim_teklif"

print("Ham sayılar (çakışma çözümlü):")
print("Bilgilendirme:", len(df_bilgilendirme))
print("Yardım talep :", len(df_yardim_talep))
print("Yardım teklif:", len(df_yardim_teklif))
print("Talep+Teklif çakışan:", int(overlap.sum()))

# ==============================
# 5) DENGELEME - ÖNCELİKLİ SEÇİM
#  - Bilgilendirme: RT -> FAV -> FOLLOWERS  (aynı kalsın)
#  - Yardım: (mention/probable_offer) -> RT -> FAV  (FOLLOWERS YOK)
# ==============================
MAX_BILGI  = 1500
MAX_YARDIM = 1500

# --- Bilgilendirme: RT -> fav -> followers ---
df_bilgilendirme = df_bilgilendirme.sort_values(
    by=[rt_col, fav_col, fol_col],
    ascending=[False, False, False]
)
df_bilgilendirme = df_bilgilendirme.head(MAX_BILGI) if len(df_bilgilendirme) > MAX_BILGI else df_bilgilendirme

# --- Yardım: tekliflerin kaybolmaması için kota ---
OFFER_RATIO = 0.35
offer_quota = int(MAX_YARDIM * OFFER_RATIO)

# Teklif: mention/probable_offer önce, sonra RT->fav (followers yok)
df_yardim_teklif = df_yardim_teklif.sort_values(
    by=["has_priority_mention", "probable_offer", rt_col, fav_col],
    ascending=[False, False, False, False]
)

# Talep: mention önce, sonra RT->fav (followers yok)
df_yardim_talep = df_yardim_talep.sort_values(
    by=["has_priority_mention", rt_col, fav_col],
    ascending=[False, False, False]
)

df_offer_pick = df_yardim_teklif.head(min(offer_quota, len(df_yardim_teklif)))
remaining = MAX_YARDIM - len(df_offer_pick)
df_request_pick = df_yardim_talep.head(min(remaining, len(df_yardim_talep)))

# kalan boşluk olursa tekliften doldur
if len(df_request_pick) < remaining:
    still_need = remaining - len(df_request_pick)
    extra_offer = df_yardim_teklif.iloc[len(df_offer_pick):].head(still_need)
    df_offer_pick = pd.concat([df_offer_pick, extra_offer], ignore_index=True)

df_yardim_all = pd.concat([df_offer_pick, df_request_pick], ignore_index=True)

print("Denge sonrası sayılar:")
print("Bilgilendirme (kullanılan):", len(df_bilgilendirme))
print("Yardım toplam (kullanılan):", len(df_yardim_all))
print("Yardım içinde teklif sayısı:", int((df_yardim_all["category"] == "yardim_teklif").sum()))

# ==============================
# 6) BİRLEŞTİR VE KAYDET
# ==============================
df_merged = pd.concat([df_bilgilendirme, df_yardim_all], ignore_index=True)

OUTPUT_PATH = ROOT / "data" / "tweet_kategorileri_dengeli.csv"
df_merged.to_csv(OUTPUT_PATH, index=False, encoding="utf-8")

print("Toplam etiketli kayıt:", len(df_merged))
print("Kaydedilen dosya:", OUTPUT_PATH)
