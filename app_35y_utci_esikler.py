# ---------------------------------------------------------------
# İzmir Isı Stresi Dijital Atlası
# Okul saatlerinde açık hava sıcak stresi, 1991–2025
# Çalıştırmak için: streamlit run app_35y_utci_esikler.py
# ---------------------------------------------------------------
import math
from decimal import ROUND_HALF_UP, Decimal
from itertools import combinations
from pathlib import Path
from statistics import median

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="İzmir Isı Stresi Dijital Atlası", page_icon="🌡️", layout="wide")

# ---------- 1. SABİTLER ----------
MAVI, TURUNCU, GRI = "#2a78d6", "#eb6834", "#9a9a96"
SICAKLIK = [[0, "#fff3e0"], [0.25, "#fdc98a"], [0.5, "#f58b4c"], [0.75, "#d2452b"], [1, "#7f1618"]]
ESIK_RENK = {"UTCI > 26 °C": "#f0a03c", "UTCI > 32 °C": "#d2452b", "UTCI > 38 °C": "#7f1618"}
ESIK_AD = {
    "UTCI > 26 °C": "orta veya daha yüksek sıcak stresi",
    "UTCI > 32 °C": "güçlü veya daha yüksek sıcak stresi",
    "UTCI > 38 °C": "çok güçlü veya daha yüksek sıcak stresi",
}
ESIKLER = list(ESIK_AD)
DILIM = {5: "Mayıs", 6: "1–15 Haziran", 9: "15–30 Eylül", 10: "Ekim"}
SAATLER = list(range(9, 17))

# (UTCI > 26, > 32, > 38 °C) aşım oranları, %; 1991–2025, 20 noktanın eşit ağırlıklı ortalaması
YILLIK = {
    1991: (39.111, 8.105, 0.283),
    1992: (43.276, 5.675, 0.0),
    1993: (53.286, 8.7, 0.0),
    1994: (49.072, 15.84, 0.43),
    1995: (38.394, 9.663, 0.317),
    1996: (41.025, 8.447, 0.244),
    1997: (35.655, 4.147, 0.0),
    1998: (37.379, 0.968, 0.0),
    1999: (58.417, 10.615, 0.0),
    2000: (44.712, 11.779, 0.625),
    2001: (46.587, 12.5, 1.25),
    2002: (34.385, 1.523, 0.0),
    2003: (48.621, 8.72, 0.119),
    2004: (47.681, 7.944, 0.262),
    2005: (44.268, 3.398, 0.02),
    2006: (42.712, 7.779, 0.269),
    2007: (49.587, 12.769, 0.077),
    2008: (38.591, 4.415, 0.06),
    2009: (46.361, 9.113, 0.333),
    2010: (48.992, 9.415, 0.353),
    2011: (43.359, 9.189, 0.342),
    2012: (57.154, 17.221, 0.76),
    2013: (52.041, 4.961, 0.0),
    2014: (37.887, 4.048, 0.0),
    2015: (47.933, 7.47, 0.645),
    2016: (38.936, 3.936, 0.0),
    2017: (45.288, 9.192, 0.933),
    2018: (56.404, 14.298, 0.135),
    2019: (60.527, 11.016, 0.0),
    2020: (51.815, 16.623, 2.258),
    2021: (40.786, 8.014, 0.252),
    2022: (49.512, 9.717, 0.01),
    2023: (51.106, 9.644, 0.163),
    2024: (54.59, 20.527, 5.762),
    2025: (41.042, 11.657, 1.448),
}
AYLIK = {
    5: (41.316, 5.962, 0.149),
    6: (69.178, 18.825, 1.818),
    9: (59.504, 16.733, 0.658),
    10: (31.831, 3.104, 0.073),
}
SAATLIK = {
    9: (15.139, 0.436, 0.0),
    10: (34.472, 2.392, 0.038),
    11: (46.902, 6.556, 0.153),
    12: (53.817, 10.778, 0.384),
    13: (56.349, 13.096, 0.692),
    14: (56.601, 14.015, 0.87),
    15: (55.214, 13.793, 0.996),
    16: (51.052, 12.03, 0.841),
}
AY_SAAT = {
    (5, 9): (16.448, 0.124, 0.0),
    (5, 10): (35.579, 1.359, 0.0),
    (5, 11): (44.414, 4.317, 0.041),
    (5, 12): (47.821, 7.103, 0.145),
    (5, 13): (47.945, 8.317, 0.207),
    (5, 14): (47.393, 8.966, 0.241),
    (5, 15): (46.662, 9.228, 0.29),
    (5, 16): (44.269, 8.283, 0.269),
    (6, 9): (45.575, 2.353, 0.0),
    (6, 10): (63.877, 9.572, 0.227),
    (6, 11): (70.829, 17.313, 0.829),
    (6, 12): (74.144, 22.032, 1.631),
    (6, 13): (75.147, 23.797, 2.273),
    (6, 14): (74.84, 24.719, 2.807),
    (6, 15): (75.04, 25.548, 3.409),
    (6, 16): (73.971, 25.267, 3.369),
    (9, 9): (10.524, 0.0, 0.0),
    (9, 10): (46.372, 1.796, 0.0),
    (9, 11): (61.895, 10.86, 0.0),
    (9, 12): (69.613, 20.499, 0.324),
    (9, 13): (72.569, 25.736, 1.147),
    (9, 14): (73.441, 27.269, 1.459),
    (9, 15): (72.868, 25.935, 1.434),
    (9, 16): (68.753, 21.771, 0.898),
    (10, 9): (0.663, 0.0, 0.0),
    (10, 10): (11.581, 0.048, 0.0),
    (10, 11): (28.729, 0.856, 0.0),
    (10, 12): (40.573, 3.26, 0.014),
    (10, 13): (46.07, 5.352, 0.11),
    (10, 14): (47.072, 6.202, 0.173),
    (10, 15): (43.757, 5.566, 0.214),
    (10, 16): (36.202, 3.55, 0.076),
}

# Takvim dilimlerine göre iki dönemin P32 ortalaması (%), proje raporundaki tablodan
DILIM_DONEM = {5: (5.42, 6.64), 6: (15.83, 22.95), 9: (14.86, 19.60), 10: (2.96, 3.27)}


# ---------- 2. YARDIMCI FONKSİYONLAR ----------
def tr(x, basamak=1):
    """Sayıyı Türkçe yazar: 10.5 -> 10,5"""
    yuvarlak = Decimal(str(round(x, 6))).quantize(Decimal(1).scaleb(-basamak), rounding=ROUND_HALF_UP)
    return f"{yuvarlak}".replace(".", ",")


def saat_yaz(s):
    return f"{s:02d}.00"


@st.cache_data
def veri_oku():
    d = pd.read_csv("izmir_isi_atlasi_35y_veri.csv", encoding="utf-8-sig")
    d["year"] = d["year"].astype(int)
    d["nokta"] = [
        f"{i} ({tr(a, 2)}° K, {tr(b, 2)}° D)"
        for i, a, b in zip(d["district"], d["latitude"], d["longitude"])
    ]
    return d


def sen_mann_kendall(yillar, degerler):
    """Sen eğimi (10 yılda yüzde puan), kesişim ve iki yönlü Mann–Kendall p değeri"""
    ciftler = list(combinations(range(len(degerler)), 2))
    egim = median((degerler[j] - degerler[i]) / (yillar[j] - yillar[i]) for i, j in ciftler)
    kesisim = median(v - egim * y for y, v in zip(yillar, degerler))
    s = sum((degerler[j] > degerler[i]) - (degerler[j] < degerler[i]) for i, j in ciftler)
    n = len(degerler)
    tekrar = pd.Series(degerler).value_counts()
    varyans = (n * (n - 1) * (2 * n + 5) - sum(t * (t - 1) * (2 * t + 5) for t in tekrar)) / 18
    z = 0 if s == 0 or varyans <= 0 else (s - (1 if s > 0 else -1)) / math.sqrt(varyans)
    return egim * 10, kesisim, math.erfc(abs(z) / math.sqrt(2))


def bicim(fig, yukseklik=380, y_baslik="Okul saatlerinin yüzdesi (%)", x_baslik=None):
    """Bütün grafiklerin ortak görünümü"""
    fig.update_layout(
        height=yukseklik, separators=",.", margin=dict(l=10, r=10, t=36, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, title=None),
        yaxis_title=y_baslik, xaxis_title=x_baslik,
    )
    fig.update_traces(cliponaxis=False, selector=dict(type="scatter"))
    fig.update_xaxes(fixedrange=True)
    fig.update_yaxes(fixedrange=True, rangemode="tozero")
    return fig


def ciz(fig, anahtar):
    st.plotly_chart(fig, key=anahtar, config={"displayModeBar": False, "locale": "tr"})


try:
    veri = veri_oku()
except FileNotFoundError:
    st.error("izmir_isi_atlasi_35y_veri.csv dosyası bulunamadı. Bu dosya, uygulama dosyasıyla aynı klasörde olmalıdır.")
    st.stop()

yillik = veri.groupby("year")["P32_percent"].mean()
ilk, son = yillik.loc[1991:2010].mean(), yillik.loc[2011:2025].mean()
sen, kesisim, p_degeri = sen_mann_kendall(yillik.index.tolist(), yillik.tolist())

# ---------- 3. BAŞLIK ----------
st.markdown(
    """<style>
    .block-container {padding-top: 2.6rem; max-width: 1180px;}
    h1 {font-size: 2.1rem !important; padding-bottom: .2rem !important;}
    h2 {font-size: 1.4rem !important;}
    h3 {font-size: 1.1rem !important;}
    button[data-baseweb="tab"] p, [data-testid="stTab"] p {font-size: 1.02rem; font-weight: 600;}
    .sonuc {border-left: 6px solid #d2452b; padding: .5rem 0 .5rem 1.1rem; margin: .4rem 0 1rem 0;}
    .sonuc .buyuk {font-size: 2.9rem; font-weight: 700; line-height: 1.1;}
    .sonuc .metin {font-size: 1.08rem; line-height: 1.5;}
    </style>""",
    unsafe_allow_html=True,
)
st.title("İzmir Isı Stresi Dijital Atlası")
st.markdown(
    "Okulların açık olduğu sıcak haftalarda, ders saatlerinde açık havada güçlü sıcak stresi "
    "**nerede, ne zaman ve ne sıklıkla** görüldü? Atlas, 1991–2025 dönemini 20 veri noktasıyla inceler."
)

s_harita, s_plan, s_degisim, s_yer, s_yontem, s_video, s_oneri = st.tabs(
    ["Harita", "Okul planlayıcı", "Değişim", "İlçe ve nokta", "Yöntem ve veri", "Video", "Öneriler"]
)

# ---------- 4. HARİTA ----------
with s_harita:
    secim = st.radio(
        "Haritada ne gösterilsin?",
        ["2011–2025", "1991–2010", "İki dönem arasındaki fark", "Tek bir yıl"],
        horizontal=True,
    )
    noktalar = veri.groupby(["latitude", "longitude", "district", "nokta"])["P32_percent"]
    if secim == "Tek bir yıl":
        yil = st.slider("Yıl", 1991, 2025, 2024)
        harita = veri[veri["year"] == yil].copy()
        harita["deger"] = harita["P32_percent"]
        ust, birim, baslik = float(veri["P32_percent"].max()), "%", f"{yil} yılı"
    else:
        o1 = noktalar.apply(lambda s: s[veri.loc[s.index, "year"] <= 2010].mean())
        o2 = noktalar.apply(lambda s: s[veri.loc[s.index, "year"] > 2010].mean())
        if secim == "1991–2010":
            harita, ust, birim, baslik = o1, 25, "%", "1991–2010 ortalaması"
        elif secim == "2011–2025":
            harita, ust, birim, baslik = o2, 25, "%", "2011–2025 ortalaması"
        else:
            harita, ust, birim, baslik = o2 - o1, 5, " puan", "1991–2010'dan 2011–2025'e değişim"
        harita = harita.rename("deger").reset_index()
    fark = birim == " puan"

    kareler = {"type": "FeatureCollection", "features": []}
    for r in harita.itertuples():
        a, b, h = r.latitude, r.longitude, 0.125
        kose = [[b - h, a - h], [b + h, a - h], [b + h, a + h], [b - h, a + h], [b - h, a - h]]
        kareler["features"].append(
            {"type": "Feature", "id": r.nokta, "properties": {},
             "geometry": {"type": "Polygon", "coordinates": [kose]}}
        )
    yazi = [f"+{tr(v)} puan" if fark else f"%{tr(v)}" for v in harita["deger"]]

    sol, sag = st.columns([2.2, 1], gap="large")
    with sol:
        fig = go.Figure(
            go.Choroplethmap(
                geojson=kareler, locations=harita["nokta"], z=harita["deger"], zmin=0, zmax=ust,
                colorscale=SICAKLIK, marker=dict(opacity=0.72, line=dict(width=1.5, color="white")),
                text=yazi, hovertemplate="<b>%{location}</b><br>%{text}<extra></extra>",
                colorbar=dict(title="Puan" if fark else "%", thickness=12, len=0.75),
            )
        )
        fig.update_layout(
            height=560, separators=",.", margin=dict(l=0, r=0, t=0, b=0),
            map=dict(style="open-street-map", center=dict(lat=38.62, lon=27.35), zoom=7.35),
        )
        st.plotly_chart(fig, key="harita", config={"displayModeBar": False, "scrollZoom": False})
    with sag:
        st.subheader(baslik)
        st.markdown(
            "Renk, güçlü sıcak stresli okul saatlerinin oranının iki dönem arasında **kaç yüzde puan arttığını** gösterir."
            if fark else
            "Renk, okul saatlerinin **yüzde kaçında** güçlü sıcak stresi (UTCI > 32 °C) görüldüğünü gösterir."
        )
        st.metric(
            "20 noktanın ortalaması",
            f"+{tr(harita['deger'].mean(), 2)} puan" if fark else f"%{tr(harita['deger'].mean())}",
        )
        sirali = harita.assign(yazi=yazi).sort_values("deger", ascending=False)
        st.markdown("**En yüksek**")
        for r in sirali.head(4).itertuples():
            st.markdown(f"{r.nokta}: **{r.yazi}**")
        st.markdown("**En düşük**")
        for r in sirali.tail(2).itertuples():
            st.markdown(f"{r.nokta}: **{r.yazi}**")
    st.caption(
        "Her kare, yaklaşık 25 km'lik bir ERA5-HEAT veri hücresidir; ilçe sınırı, istasyon veya okul ölçümü değildir. "
        "İlçe adı yalnızca hücrenin yerini tarif eder. Bazı komşu hücreler aynı değerleri taşır (20 hücrede 15 farklı seri)."
    )

# ---------- 5. OKUL PLANLAYICI ----------
with s_plan:
    st.markdown(
        "**Etkinliğin saatini değiştirmek neyi değiştirir?** Bir takvim dilimi ve iki saat seçin; güçlü sıcak stresinin "
        "geçmişte bu saatlerde ne sıklıkla görüldüğünü karşılaştırın."
    )
    k1, k2, k3 = st.columns(3)
    ay = k1.selectbox("Takvim dilimi", list(DILIM), index=1, format_func=DILIM.get)
    saat = k2.selectbox("Düşünülen saat", SAATLER, index=4, format_func=saat_yaz)
    diger = k3.selectbox("Karşılaştırılacak saat", SAATLER, index=0, format_func=saat_yaz)
    p1, p2 = AY_SAAT[(ay, saat)][1], AY_SAAT[(ay, diger)][1]

    siklik = f"Bu oran, yaklaşık olarak her {round(100 / p1)} okul gününden birine karşılık gelir." if p1 >= 1 else "Bu saatte güçlü sıcak stresi çok seyrek görülmüştür."
    if saat == diger:
        kiyas = "Karşılaştırmak için farklı bir saat seçin."
    else:
        yon = "daha düşük" if p2 < p1 else "daha yüksek"
        kiyas = f"Saat {saat_yaz(diger)} için aynı oran <b>%{tr(p2)}</b>, yani {tr(abs(p1 - p2))} yüzde puan {yon}."
    st.markdown(
        f"""<div class="sonuc"><div class="buyuk">%{tr(p1)}</div>
        <div class="metin"><b>{DILIM[ay]}, saat {saat_yaz(saat)}:</b> güçlü sıcak stresi görülen
        kayıtların oranı. {siklik}<br>{kiyas}</div></div>""",
        unsafe_allow_html=True,
    )

    st.subheader(f"{DILIM[ay]}: saatlere göre güçlü sıcak stresi")
    deger = [AY_SAAT[(ay, s)][1] for s in SAATLER]
    renk = [TURUNCU if s == saat else MAVI if s == diger else "#c9c8c2" for s in SAATLER]
    fig = go.Figure(
        go.Bar(
            x=[saat_yaz(s) for s in SAATLER], y=deger, marker=dict(color=renk, cornerradius=4),
            text=[f"%{tr(v)}" for v in deger], textposition="outside", cliponaxis=False,
            hovertemplate="Saat %{x}: %{text}<extra></extra>",
        )
    )
    fig.update_xaxes(type="category")
    bicim(fig, 340, "Kayıtların yüzdesi (%)", "Yerel saat")
    fig.update_yaxes(range=[0, 31])
    ciz(fig, "plan_saat")
    st.caption("Turuncu: düşünülen saat. Mavi: karşılaştırılan saat.")

    st.subheader("Bütün takvim dilimleri ve saatler")
    esik = st.radio("Eşik", ESIKLER, index=1, horizontal=True, format_func=lambda e: f"{e} ({ESIK_AD[e]})")
    e = ESIKLER.index(esik)
    tablo = [[AY_SAAT[(a, s)][e] for s in SAATLER] for a in DILIM]
    fig = go.Figure(
        go.Heatmap(
            z=tablo, x=[saat_yaz(s) for s in SAATLER], y=list(DILIM.values()), colorscale=SICAKLIK, zmin=0,
            text=[[tr(v) for v in satir] for satir in tablo], texttemplate="%{text}", xgap=2, ygap=2,
            hovertemplate="%{y}, saat %{x}: %%{text}<extra></extra>", colorbar=dict(title="%", thickness=12),
        )
    )
    bicim(fig, 320, None, "Yerel saat")
    fig.update_yaxes(autorange="reversed", type="category")
    fig.update_xaxes(type="category")
    ciz(fig, "plan_isi")
    st.info(
        "Bu sayfa geçmiş 35 yılın bölgesel ortalamasını gösterir; hava tahmini, sağlık uyarısı veya “güvenli saat” "
        "listesi değildir. Günlük kararda güncel hava tahminini, bahçedeki gölgeyi ve öğrencilerin durumunu birlikte değerlendirin. "
        "Alınabilecek önlemler için **Öneriler** sekmesine bakın."
    )

# ---------- 6. ÖNERİLER ----------
COZUM = {
    "Hemen başlayın: ek bütçe gerektirmez": [
        {
            "ad": "Etkinlik saatini öne alın",
            "ne": "1–15 Haziran ve 15–30 Eylül arasında tören, gezi ve spor etkinliklerini ilk iki ders saatine yerleştirin. "
                  "Beden eğitimi derslerinde önceliği bu saatlere verin.",
            "kim": "Okul yönetimi, beden eğitimi öğretmenleri",
            "olcut": "Bu haftalarda saat 11.00'den sonra yapılan açık hava etkinliği sayısı",
        },
        {
            "ad": "Sıcak Gün Protokolü hazırlayın",
            "ne": "Her sabah Meteoroloji Genel Müdürlüğünün tahmin ve uyarılarını kontrol edin. Günün kararını üç seçenekten "
                  "biriyle duyurun: olağan program, hafifletilmiş etkinlik veya iç mekân.",
            "kim": "Müdür yardımcısı, nöbetçi öğretmen",
            "olcut": "Kararın ilk dersten önce duyurulduğu gün sayısı",
        },
    ],
    "Bu dönem tamamlayın: küçük bütçe yeterlidir": [
        {
            "ad": "Su ve gölge molasını kurala bağlayın",
            "ne": "Sıcak günlerde her açık hava dersine gölgede su ve dinlenme molası ekleyin. "
                  "Bahçeye yakın içme suyu noktalarını çalışır durumda tutun.",
            "kim": "Ders öğretmenleri, okul yönetimi",
            "olcut": "Çalışan su noktası sayısı ve mola verilen ders sayısı",
        },
        {
            "ad": "Bahçenin gölge haritasını çıkarın",
            "ne": "Öğrenciler saat 10.00, 12.00 ve 14.00'te gölgeli alanları okul krokisine işlesin. "
                  "Kalabalık ama gölgesiz alanlar, yatırımın ilk adresi olsun.",
            "kim": "Coğrafya öğretmeni, öğrenci kulüpleri",
            "olcut": "Saat 12.00'de gölgede kalan bahçe alanının oranı",
        },
    ],
    "Kalıcı çözüm üretin: yatırım gerektirir": [
        {
            "ad": "Bahçeyi yeniden tasarlayın",
            "ne": "Gölge haritasında öne çıkan alanlara ağaç dikin ve gölgelik kurun. Sert zeminin bir bölümünü yeşil yüzeye dönüştürün. "
                  "Ağaçlar büyüyene kadar gölgelikle geçiş sağlayın.",
            "kim": "Okul yönetimi, okul aile birliği, belediye",
            "olcut": "Yıllık gölgeli alan artışı ve yaşayan ağaç sayısı",
        },
        {
            "ad": "Serin teneffüs alanı oluşturun",
            "ne": "Spor salonu, kütüphane veya kapalı avlu gibi bir alanı havalandırma ve su erişimiyle donatın. "
                  "Protokol “iç mekân” kararı verdiğinde bu alanı açın.",
            "kim": "Okul yönetimi, ilçe millî eğitim müdürlüğü",
            "olcut": "Alanın aynı anda alabildiği öğrenci sayısı",
        },
    ],
}

GOREV = {
    "Öğretmen": [
        ("Tahmini kontrol edin.", "Açık hava dersinden önce güncel hava tahminine ve uyarılara bakın."),
        ("Yoğunluğu ayarlayın.", "Sıcak günlerde koşu ve maç yerine daha hafif etkinlikler seçin; gerekirse dersi içeri alın."),
        ("Öğrencilere sorun.", "Kendilerini nasıl hissettiklerini düzenli olarak sorun. Kronik hastalığı olan öğrencileri yakından izleyin."),
        ("Dönüşte acele etmeyin.", "Sıcaktan rahatsızlanan öğrenciyi aynı gün etkinliğe döndürmeyin."),
    ],
    "Öğrenci": [
        ("Gölgeyi seç.", "Sıcak günlerde teneffüsü güneşte değil, gölgede geçir."),
        ("Susamayı bekleme.", "Yanında su şişesi taşı ve gün boyunca düzenli olarak su iç."),
        ("Kendini koru.", "Geniş kenarlı bir şapka tak; açık renkli, hafif ve bol giysiler giy."),
        ("Hemen söyle.", "Başın dönerse, miden bulanırsa veya kendini hâlsiz hissedersen öğretmenine haber ver. Arkadaşın için de aynısını yap."),
    ],
    "Veli": [
        ("Suyu eksik etmeyin.", "Çocuğunuzu okula her gün dolu bir su şişesiyle gönderin."),
        ("Uygun giydirin.", "Hafif, bol ve açık renkli giysiler ile şapka tercih edin."),
        ("Okulu bilgilendirin.", "Çocuğunuzun kronik hastalığını ve kullandığı ilaçları okula bildirin; sıcak günler için hekiminize danışın."),
        ("Araçta bırakmayın.", "Çocuğunuzu park hâlindeki araçta kısa bir süre için bile yalnız bırakmayın."),
    ],
}

with s_oneri:
    h13, h09 = AY_SAAT[(6, 13)][1], AY_SAAT[(6, 9)][1]
    st.markdown(
        f"""<div class="sonuc"><div class="buyuk">Dört saat, on kat fark.</div>
        <div class="metin">Haziranın ilk yarısında güçlü sıcak stresi, saat 13.00 kayıtlarında <b>%{tr(h13)}</b>, saat 09.00 kayıtlarında
        ise <b>%{tr(h09)}</b> oranında görüldü. Bazen en etkili önlem, yalnızca etkinliğin saatini değiştirmektir.</div></div>""",
        unsafe_allow_html=True,
    )
    o1, o2 = st.columns(2)
    with o1.container(border=True):
        st.markdown(
            f"**Takvimin iki kritik penceresi**\n\nGüçlü sıcak stresinin oranı 1–15 Haziran'da **%{tr(AYLIK[6][1])}**, 15–30 Eylül'de "
            f"**%{tr(AYLIK[9][1])}** oldu. Aynı oran mayısta **%{tr(AYLIK[5][1])}**, ekimde **%{tr(AYLIK[10][1])}** düzeyinde kaldı. "
            "Gezi ve spor şenliği için önce mayıs ve ekimi değerlendirin."
        )
    with o2.container(border=True):
        st.markdown(
            "**Gölge süs değil, altyapıdır**\n\nAkdeniz ikliminde bir okul bahçesi için yapılan bilgisayar benzetiminde ağaç ve yeşil yüzeyler, "
            "bahçenin **%69,9**'unda ısı stresini iki-üç sınıf hafifletti (Antoniadis vd., 2018)."
        )

    st.header("Okullar için altı uygulanabilir çözüm")
    sira = 0
    for asama, cozumler in COZUM.items():
        st.subheader(asama)
        for sutun, c in zip(st.columns(2), cozumler):
            sira += 1
            with sutun.container(border=True):
                st.markdown(
                    f"**{sira}. {c['ad']}**\n\n{c['ne']}\n\n**Sorumlu:** {c['kim']}  \n**Başarı ölçütü:** {c['olcut']}"
                )

    st.header("Herkesin bir görevi var")
    kim = st.radio("Kimin için?", list(GOREV), horizontal=True, label_visibility="collapsed")
    for b, m in GOREV[kim]:
        st.markdown(f"- **{b}** {m}")

    st.header("Belirtiyi tanıyın, zaman kaybetmeyin")
    a1, a2 = st.columns(2)
    a1.warning(
        "**Etkinliği durdurun, serin yere alın**\n\n"
        "Hâlsizlik, baş ağrısı, şiddetli susuzluk veya kas krampı varsa öğrenciyi gölgede dinlendirin ve su verin. "
        "Belirtiler geçmezse sağlık kuruluşuna başvurun. Kramp bir saatten uzun sürerse tıbbi yardım alın."
    )
    a2.error(
        "**Hemen 112'yi arayın**\n\n"
        "Bayılma, bilinç bulanıklığı, nöbet, çok yüksek ateş, terlemenin durması, baş dönmesi veya bulantı, sıcak çarpmasının belirtisi olabilir. "
        "Ambulansı beklerken kişiyi gölgeye alın, fazla giysilerini gevşetin ve ıslak bezle serinletin. "
        "Bilinci bulanık veya kapalıysa ağızdan su **vermeyin**. Bilinci kapalıysa kişiyi yan yatırın."
    )
    st.markdown(
        """<div class="sonuc"><div class="metin"><b>Havanın sıcaklığını değiştiremeyiz; etkinliğin saatini, bahçenin gölgesini
        ve okulun hazırlığını değiştirebiliriz.</b></div></div>""",
        unsafe_allow_html=True,
    )
    st.caption(
        "Oranlar bu atlasın 1991–2025 verilerine dayanır. Sağlık ve davranış önerileri "
        "[Dünya Sağlık Örgütünün](https://www.who.int/news-room/q-a-detail/heatwaves-how-to-stay-cool) ve "
        "[Kaliforniya Halk Sağlığı Dairesinin](https://www.cdph.ca.gov/Programs/OHE/Pages/Climate-Health-Equity/Extreme-Heat/Health-Guidance-for-Schools-on-Sports-and-Strenuous-Activities.aspx) "
        "rehberlerinden, bahçe benzetimi [Antoniadis vd. (2018)](https://doi.org/10.1007/s00484-018-1612-5) çalışmasından alınmıştır. "
        "Sorumlular ve başarı ölçütleri proje ekibinin önerisidir. Önerilerin etkisi bu projede ölçülmemiştir. "
        "Bu sayfa hekim görüşünün yerine geçmez."
    )

# ---------- 7. DEĞİŞİM ----------
with s_degisim:
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("1991–2010", f"%{tr(ilk, 2)}")
    m2.metric("2011–2025", f"%{tr(son, 2)}")
    m3.metric("Fark", f"+{tr(son - ilk, 2)} puan")
    m4.metric("10 yıllık eğim", f"+{tr(sen, 2)} puan")
    st.markdown(
        f"**Güçlü sıcak stresi, okul saatlerinde yaklaşık %{round((son / ilk - 1) * 100)} daha sık görülüyor.** Bu karşılaştırma 2011–2025 "
        f"ile 1991–2010 arasındadır. Yıllar arasındaki değişkenlik büyüktür; 35 yıllık eğilim, "
        f"%5 düzeyinde istatistiksel olarak **{'anlamlıdır' if p_degeri < 0.05 else 'anlamlı değildir'}** "
        f"(Mann–Kendall p = {tr(p_degeri, 3)})."
    )

    st.subheader("Yıllara göre güçlü sıcak stresli okul saatleri")
    x = yillik.index.tolist()
    fig = go.Figure()
    fig.add_scatter(
        x=x, y=yillik, mode="lines+markers", name="Yıllık değer", line=dict(color=GRI, width=2), marker=dict(size=8),
        text=[f"%{tr(v)}" for v in yillik], hovertemplate="%{x}: %{text}<extra></extra>",
    )
    fig.add_scatter(x=[1991, 2010], y=[ilk, ilk], mode="lines", name="1991–2010 ortalaması",
                    line=dict(color=MAVI, width=4), hoverinfo="skip")
    fig.add_scatter(x=[2011, 2025], y=[son, son], mode="lines", name="2011–2025 ortalaması",
                    line=dict(color=TURUNCU, width=4), hoverinfo="skip")
    fig.add_scatter(x=[1991, 2025], y=[kesisim + sen / 10 * 1991, kesisim + sen / 10 * 2025], mode="lines",
                    name="35 yıllık Sen doğrusu", line=dict(color=GRI, width=2, dash="dash"), hoverinfo="skip")
    ciz(bicim(fig, 420), "yillik")

    st.subheader("Artış hangi takvim diliminde daha büyük?")
    fig = go.Figure()
    for i, (ad, r) in enumerate((("1991–2010", MAVI), ("2011–2025", TURUNCU))):
        y = [DILIM_DONEM[a][i] for a in DILIM]
        fig.add_bar(x=list(DILIM.values()), y=y, name=ad, marker=dict(color=r, cornerradius=4),
                    text=[f"%{tr(v, 2)}" for v in y], textposition="outside", cliponaxis=False,
                    hovertemplate="%{x}, " + ad + ": %{text}<extra></extra>")
    fig.update_layout(barmode="group", bargap=0.35, bargroupgap=0.06)
    bicim(fig, 360)
    fig.update_yaxes(range=[0, 26])
    ciz(fig, "dilim_donem")

    st.subheader("Farklı eşiklerle yıllık değişim")
    st.caption("Eşikler iç içedir: 26 °C'nin üstündeki saatler, 32 ve 38 °C'nin üstündekileri de kapsar.")
    fig = go.Figure()
    for i, ad in enumerate(ESIKLER):
        y = [YILLIK[k][i] for k in YILLIK]
        fig.add_scatter(x=list(YILLIK), y=y, mode="lines+markers", name=ad, line=dict(color=ESIK_RENK[ad], width=2),
                        marker=dict(size=8, symbol=["circle", "square", "diamond"][i]),
                        text=[f"%{tr(v)}" for v in y], hovertemplate="%{x}: %{text}")
    fig.update_layout(hovermode="x unified")
    ciz(bicim(fig, 420), "esik_yillik")

# ---------- 8. İLÇE VE NOKTA ----------
with s_yer:
    st.markdown("**Aynı il, çok farklı koşullar.** İki veri noktası seçin ve değerlerini yıllara göre karşılaştırın.")
    adlar = sorted(veri["nokta"].unique())
    bul = lambda ilce: next(i for i, a in enumerate(adlar) if a.startswith(ilce))
    k1, k2 = st.columns(2)
    n1 = k1.selectbox("Birinci nokta", adlar, index=bul("Tire"))
    n2 = k2.selectbox("İkinci nokta", adlar, index=bul("Çeşme"))
    fig = go.Figure()
    seri = {}
    for sutun, ad, r, sekil in ((k1, n1, MAVI, "circle"), (k2, n2, TURUNCU, "square")):
        s = veri[veri["nokta"] == ad].set_index("year")["P32_percent"].sort_index()
        seri[ad] = s
        a, b = s.loc[1991:2010].mean(), s.loc[2011:2025].mean()
        sutun.markdown(f"1991–2010: **%{tr(a)}** → 2011–2025: **%{tr(b)}** (+{tr(b - a)} puan)")
        fig.add_scatter(x=s.index, y=s, mode="lines+markers", name=ad, line=dict(color=r, width=2),
                        marker=dict(size=8, symbol=sekil), text=[f"%{tr(v)}" for v in s], hovertemplate="%{x}: %{text}")
    fig.update_layout(hovermode="x unified")
    if n1 == n2:
        st.info("İki kutuda da aynı nokta seçili. Karşılaştırmak için farklı bir nokta seçin.")
    elif seri[n1].equals(seri[n2]):
        st.info("Bu iki nokta veri setinde birebir aynı değerleri taşır; çizgiler üst üste biner. Bu durum veri ürününün kendisinden kaynaklanır.")
    ciz(bicim(fig, 420), "nokta_kiyas")

    st.subheader("Bütün noktalar: 2011–2025 ortalaması")
    sira = veri[veri["year"] > 2010].groupby("nokta")["P32_percent"].mean().sort_values()
    fig = go.Figure(
        go.Bar(
            x=sira, y=sira.index, orientation="h",
            marker=dict(color=[MAVI if a == n1 else TURUNCU if a == n2 else "#c9c8c2" for a in sira.index], cornerradius=4),
            text=[f"%{tr(v)}" for v in sira], textposition="outside", cliponaxis=False,
            hovertemplate="%{y}: %{text}<extra></extra>",
        )
    )
    bicim(fig, 600, None, "Okul saatlerinin yüzdesi (%)")
    fig.update_xaxes(range=[0, 27])
    fig.update_yaxes(automargin=True)
    ciz(fig, "nokta_sira")
    st.caption("Noktalar yaklaşık 25 km'lik veri hücreleridir. İlçe ortalaması veya okul bazlı ölçüm değildir.")

# ---------- 9. YÖNTEM VE VERİ ----------
with s_yontem:
    st.header("Nasıl hesaplandı?")
    st.markdown(
        """
- **UTCI** (Evrensel Termal İklim İndeksi), hava sıcaklığı, nem, rüzgâr ve ışınımı tek bir eşdeğer sıcaklıkta birleştirir. 26 °C'nin üstü orta, 32 °C'nin üstü güçlü, 38 °C'nin üstü çok güçlü sıcak stresidir.
- **Ana gösterge (P32)**, okul saatlerinin yüzde kaçında UTCI'nin 32 °C'yi aştığını gösterir.
- **Okul takvimi** her yıl aynıdır: 1 Mayıs–15 Haziran ve 15 Eylül–31 Ekim, hafta içi, 09.00–16.00 (UTC+3). 1 Mayıs, 19 Mayıs, 28 ve 29 Ekim hariçtir.
- **Bölgesel değer**, 20 noktanın yıllık oranlarının eşit ağırlıklı ortalamasıdır.
- **Eğilim**, yıllık değerlerden Sen eğimi ve Mann–Kendall testiyle hesaplanır.
"""
    )
    st.header("Sonuçlar nasıl okunmalı?")
    st.markdown(
        """
- Veriler istasyon ölçümü değil, yaklaşık 25 km'lik hücrelerin ortalamasıdır. Okul bahçesindeki gölgeyi, beton zemini ve binaları göstermez.
- Ortalama, İzmir'in nüfus veya alan ağırlıklı ortalaması değildir.
- 20 noktanın 10'u çiftler hâlinde aynı değerleri taşır; 15 farklı seri vardır.
- UTCI yetişkin bir insana göre tanımlanmıştır; çocuklar için ayrı bir eşik kullanılmamıştır.
- Gerçek okul açılış tarihleri, bayramlar ve uzaktan eğitim dönemleri hesaba katılmamıştır.
"""
    )
    st.header("Veriyi indir")
    csv = lambda t: t.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")
    t1 = pd.DataFrame([(y, *v) for y, v in YILLIK.items()],
                      columns=["Yıl", "UTCI > 26 °C (%)", "UTCI > 32 °C (%)", "UTCI > 38 °C (%)"])
    t2 = pd.DataFrame([(DILIM[a], saat_yaz(s), *AY_SAAT[(a, s)]) for a in DILIM for s in SAATLER],
                      columns=["Dönem", "Saat", "UTCI > 26 °C (%)", "UTCI > 32 °C (%)", "UTCI > 38 °C (%)"])
    t3 = veri[["year", "district", "latitude", "longitude", "P32_percent", "exceed_hours", "school_hours"]].rename(
        columns={"year": "Yıl", "district": "İlçe", "latitude": "Enlem", "longitude": "Boylam", "P32_percent": "P32 (%)",
                 "exceed_hours": "32 °C üstü saat", "school_hours": "Okul saati"})
    d1, d2, d3 = st.columns(3)
    d1.download_button("Yıllık değerler", csv(t1), "izmir_yillik_esikler.csv", "text/csv")
    d2.download_button("Dönem ve saat değerleri", csv(t2), "izmir_donem_saat.csv", "text/csv")
    d3.download_button("20 noktanın yıllık değerleri", csv(t3), "izmir_nokta_yillik.csv", "text/csv")
    with st.expander("Yıllık tabloyu burada göster"):
        g = t1.copy()
        g["Yıl"] = g["Yıl"].astype(str)
        for c in g.columns[1:]:
            g[c] = g[c].map(lambda v: tr(v, 2))
        st.dataframe(g, hide_index=True)
    st.header("Kaynak")
    st.markdown(
        "Copernicus İklim Değişikliği Servisi, ERA5-HEAT: [doi.org/10.24381/cds.553b7518](https://doi.org/10.24381/cds.553b7518)  \n"
        "Di Napoli vd. (2021), *Geoscience Data Journal*: [doi.org/10.1002/gdj3.102](https://doi.org/10.1002/gdj3.102)  \n"
        "Harita altlığı: © OpenStreetMap katkıcıları"
    )

# ---------- 10. VİDEO ----------
with s_video:
    st.header("Projeyi 2 dakikada izleyin")
    st.markdown("Projenin amacı, verileri, başlıca bulguları ve okullara önerileri bu kısa videoda özetleniyor.")
    video = Path(__file__).parent / "proje_videosu.mp4"
    if video.exists():
        st.video(str(video))
        st.caption(
            "Videodaki okul, kıyı ve öğrenci görüntüleri yapay zekâ (Google Flow) ile üretilmiştir ve temsilîdir. Kurgu, grafikler ve "
            "müzik Anthropic Claude desteğiyle hazırlanmıştır. Sayılar bu atlasın verilerine ve proje raporuna dayanır."
        )
    else:
        st.info("Video henüz yüklenmedi. proje_videosu.mp4 dosyası, uygulama dosyasıyla aynı klasörde olmalıdır.")
