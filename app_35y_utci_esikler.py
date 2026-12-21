import streamlit as st
import pandas as pd
import plotly.express as px
import math
from statistics import median

st.set_page_config(page_title="İzmir Isı Stresi Dijital Atlası", page_icon="🌡️", layout="wide")

st.title("🌡️ İzmir Isı Stresi Dijital Atlası")
st.subheader("Okul Döneminde Sıcaklık ve Isı Stresi | 1991–2025")
st.caption("ERA5-HEAT · UTCI > 32 °C (P32) · 20 analiz noktası · 35 yıllık saatlik veri")

@st.cache_data
def load_data():
    d = pd.read_csv("izmir_isi_atlasi_35y_veri.csv")
    d["year"] = d["year"].astype(int)
    return d

try:
    data = load_data()
except Exception as e:
    st.error("Veri dosyası okunamadı. izmir_isi_atlasi_35y_veri.csv dosyasının app.py ile aynı klasörde olduğundan emin olun.")
    st.exception(e)
    st.stop()

# Yıllık bölgesel seri: her yıl için dosyada aynı bölgesel değer nokta satırlarında tekrar eder.
annual = (data.groupby("year", as_index=False)
          .agg(regional_P32_percent=("regional_P32_percent", "first")))

# Her koordinatın 35 yıllık ortalama P32 değeri
spatial = (data.groupby(["latitude", "longitude", "district"], as_index=False)
           .agg(P32_35y_mean=("P32_percent", "mean")))

period1 = annual.loc[annual.year.between(1991, 2010), "regional_P32_percent"].mean()
period2 = annual.loc[annual.year.between(2011, 2025), "regional_P32_percent"].mean()
change = period2 - period1
relative = (change / period1 * 100) if period1 else 0

st.info("Bu atlas, sabit referans okul takviminde 09.00–16.00 saatleri arasında UTCI değerinin 32 °C'yi aştığı saatlerin oranını inceler. Gerçek okul takvimleri ve tatiller yıllara göre modellenmemiştir.")

st.header("35 yıllık temel bulgular")
c1, c2, c3 = st.columns(3)
c1.metric("1991–2010 ortalama P32", f"%{period1:.2f}")
c2.metric("2011–2025 ortalama P32", f"%{period2:.2f}", f"{change:+.2f} yüzde puan")
c3.metric("Göreli değişim", f"%{relative:.1f}")

st.header("1. Yıllık değişim: 1991–2025")
fig_year = px.line(annual, x="year", y="regional_P32_percent", markers=True,
                   labels={"year":"Yıl", "regional_P32_percent":"P32 (%)"},
                   title="İzmir 20 analiz noktasının eşit ağırlıklı yıllık ortalama P32 değeri")
fig_year.update_layout(hovermode="x unified", yaxis_title="UTCI > 32 °C olan okul saatleri (%)", xaxis_title="Yıl")
st.plotly_chart(fig_year, use_container_width=True)

# Sen eğimi ve Mann-Kendall testi: yıllık bölgesel P32 serisi üzerinden hesaplanır.
def sen_mk_test(frame):
    vals = frame.sort_values("year")["regional_P32_percent"].astype(float).tolist()
    years = frame.sort_values("year")["year"].astype(int).tolist()
    n = len(vals)
    slopes = [(vals[j] - vals[i]) / (years[j] - years[i])
              for i in range(n) for j in range(i + 1, n) if years[j] != years[i]]
    sen_per_year = median(slopes) if slopes else float("nan")

    # Mann-Kendall S istatistiği
    S = sum((vals[j] > vals[i]) - (vals[j] < vals[i])
            for i in range(n) for j in range(i + 1, n))
    # Bağlı (eşit) değerler için varyans düzeltmesi
    from collections import Counter
    ties = Counter(vals)
    tie_term = sum(t * (t - 1) * (2 * t + 5) for t in ties.values() if t > 1)
    var_s = (n * (n - 1) * (2 * n + 5) - tie_term) / 18
    if var_s <= 0:
        z = 0.0
    elif S > 0:
        z = (S - 1) / math.sqrt(var_s)
    elif S < 0:
        z = (S + 1) / math.sqrt(var_s)
    else:
        z = 0.0
    p_value = math.erfc(abs(z) / math.sqrt(2))
    return sen_per_year * 10, z, p_value

sen_decade, mk_z, mk_p = sen_mk_test(annual)
st.header("2. İstatistiksel eğilim: Sen eğimi ve Mann–Kendall")
st.caption("Testler 1991–2025 arasındaki yıllık bölgesel P32 serisine uygulanmıştır; saatlik kayıtlar bağımsız gözlem gibi kullanılmamıştır.")
t1, t2, t3 = st.columns(3)
t1.metric("Sen eğimi", f"{sen_decade:+.2f} yüzde puan / 10 yıl")
t2.metric("Mann–Kendall p değeri", f"{mk_p:.3f}")
t3.metric("Eğilim yönü", "Artış" if sen_decade > 0 else ("Azalış" if sen_decade < 0 else "Belirgin yön yok"))
if mk_p < 0.05:
    st.success("Mann–Kendall testi, %5 anlamlılık düzeyinde istatistiksel olarak anlamlı bir monoton eğilim göstermektedir.")
else:
    st.warning("Artış/azalış yönünde bir eğim hesaplanmıştır; ancak Mann–Kendall testi %5 anlamlılık düzeyinde istatistiksel olarak anlamlı değildir. Bu nedenle kesinleşmiş bir trend olarak yorumlanmamalıdır.")

# Sen eğimine dayalı doğrusal gösterim (görsel yardımcıdır; Mann–Kendall testinin yerine geçmez).
sen_per_year = sen_decade / 10
sen_intercept = median([float(v) - sen_per_year * int(y)
                        for y, v in zip(annual["year"], annual["regional_P32_percent"])])
annual_plot = annual.copy()
annual_plot["Sen eğilim çizgisi"] = sen_intercept + sen_per_year * annual_plot["year"]
fig_trend = px.line(annual_plot, x="year", y="regional_P32_percent", markers=True,
                    labels={"year": "Yıl", "regional_P32_percent": "P32 (%)"},
                    title="Yıllık P32 serisi ve Sen eğim çizgisi")
fig_trend.add_scatter(x=annual_plot["year"], y=annual_plot["Sen eğilim çizgisi"],
                      mode="lines", name="Sen eğim çizgisi", line={"dash": "dash"})
fig_trend.update_layout(xaxis_title="Yıl", yaxis_title="UTCI > 32 °C olan okul saatleri (%)")
st.plotly_chart(fig_trend, use_container_width=True)

st.header("3. Mekânsal dağılım: 35 yıllık ortalama")
st.caption("Her noktanın 1991–2025 yılları arasındaki yıllık P32 değerlerinin ortalaması gösterilir. Noktalar istasyon değil, ERA5-HEAT ızgara koordinatlarıdır.")
selected = st.selectbox("İlçe filtresi", ["Tüm ilçeler"] + sorted(spatial["district"].dropna().unique().tolist()))
map_data = spatial if selected == "Tüm ilçeler" else spatial[spatial["district"] == selected]
fig_map = px.scatter_map(
    map_data, lat="latitude", lon="longitude", color="P32_35y_mean",
    size="P32_35y_mean", size_max=24, hover_name="district",
    hover_data={"latitude":":.3f", "longitude":":.3f", "P32_35y_mean":":.2f"},
    color_continuous_scale="YlOrRd", zoom=7.2, height=600,
    map_style="open-street-map",
    labels={"P32_35y_mean":"35 yıllık ortalama P32 (%)", "latitude":"Enlem", "longitude":"Boylam"}
)
fig_map.update_layout(margin={"r":0,"t":30,"l":0,"b":0})
st.plotly_chart(fig_map, use_container_width=True)

# Etkileşimli yıl ve nokta inceleme araçları
st.header("4. Yıla göre mekânsal inceleme")
selected_year = st.slider("İncelemek istediğiniz yılı seçin", int(annual["year"].min()), int(annual["year"].max()), 2025)
year_data = data[data["year"] == selected_year].copy()
if not year_data.empty:
    y1, y2 = st.columns(2)
    regional_value = float(year_data["regional_P32_percent"].iloc[0])
    y1.metric(f"{selected_year} İzmir bölgesel P32", f"%{regional_value:.2f}")
    y2.metric("Analiz noktası sayısı", f"{year_data[["latitude", "longitude"]].drop_duplicates().shape[0]}")
    fig_year_map = px.scatter_map(
        year_data, lat="latitude", lon="longitude", color="P32_percent",
        size="P32_percent", size_max=25, hover_name="district",
        hover_data={"latitude": ":.3f", "longitude": ":.3f", "P32_percent": ":.2f", "exceed_hours": True, "school_hours": True},
        color_continuous_scale="YlOrRd", zoom=7.2, height=520, map_style="open-street-map",
        labels={"P32_percent": "Yıllık P32 (%)", "latitude": "Enlem", "longitude": "Boylam"},
        title=f"{selected_year} yılı nokta bazlı P32 dağılımı"
    )
    fig_year_map.update_layout(margin={"r": 0, "t": 40, "l": 0, "b": 0})
    st.plotly_chart(fig_year_map, use_container_width=True)

st.header("5. İlçe ve analiz noktası karşılaştırması")
st.caption("İlçe değerleri, ilgili ilçeyle eşleştirilen ERA5-HEAT ızgara noktalarının eşit ağırlıklı ortalamasıdır; ilçe sınırı içinde alan ağırlıklı veya okul bazlı ölçüm değildir.")
district_year = (data.groupby(["year", "district"], as_index=False)
                 .agg(district_P32_percent=("P32_percent", "mean")))
district_options = sorted(data["district"].dropna().unique().tolist())
chosen_district = st.selectbox("İlçe seçin", district_options, key="district_detail")
district_series = district_year[district_year["district"] == chosen_district]
if not district_series.empty:
    fig_district = px.line(district_series, x="year", y="district_P32_percent", markers=True,
                           labels={"year": "Yıl", "district_P32_percent": "P32 (%)"},
                           title=f"{chosen_district}: 1991–2025 nokta ortalaması")
    fig_district.update_layout(xaxis_title="Yıl", yaxis_title="UTCI > 32 °C olan okul saatleri (%)")
    st.plotly_chart(fig_district, use_container_width=True)
    district_periods = district_series.assign(
        period=district_series["year"].map(lambda y: "1991–2010" if y <= 2010 else "2011–2025")
    ).groupby("period", as_index=False)["district_P32_percent"].mean()
    st.dataframe(district_periods.rename(columns={"period": "Dönem", "district_P32_percent": "Ortalama P32 (%)"}),
                 use_container_width=True, hide_index=True)

point_options = data[["latitude", "longitude", "district"]].drop_duplicates().sort_values(["district", "latitude", "longitude"])
point_labels = {f"{r.district} | {r.latitude:.2f}, {r.longitude:.2f}": (r.latitude, r.longitude)
                for r in point_options.itertuples(index=False)}
chosen_point_label = st.selectbox("Tek bir ızgara noktasını inceleyin", list(point_labels.keys()), key="point_detail")
point_lat, point_lon = point_labels[chosen_point_label]
point_series = data[(data["latitude"] == point_lat) & (data["longitude"] == point_lon)].sort_values("year")
fig_point = px.line(point_series, x="year", y="P32_percent", markers=True,
                    labels={"year": "Yıl", "P32_percent": "P32 (%)"},
                    title=f"Seçilen ızgara noktası: {chosen_point_label}")
fig_point.update_layout(xaxis_title="Yıl", yaxis_title="UTCI > 32 °C olan okul saatleri (%)")
st.plotly_chart(fig_point, use_container_width=True)

st.header("6. İki dönem karşılaştırması")
period_df = pd.DataFrame({"Dönem":["1991–2010", "2011–2025"], "Ortalama P32 (%)":[period1, period2]})
fig_period = px.bar(period_df, x="Dönem", y="Ortalama P32 (%)", text_auto=".2f", title="Yardımcı analiz: iki dönemin ortalama P32 değerleri")
fig_period.update_layout(yaxis_title="P32 (%)")
st.plotly_chart(fig_period, use_container_width=True)


# Aylık ve saatlik dağılımlar: 1991–2025 ham saatlik ERA5-HEAT kayıtlarından
# 20 analiz noktası için eşit ağırlıklı olarak önceden hesaplanmıştır.
monthly_data = pd.DataFrame([{'month': 5, 'P32_percent': 5.962069}, {'month': 6, 'P32_percent': 18.821858}, {'month': 9, 'P32_percent': 16.728491}, {'month': 10, 'P32_percent': 3.104282}])
hourly_data = pd.DataFrame([{'hour': 9, 'P32_percent': 0.61927}, {'hour': 10, 'P32_percent': 3.193667}, {'hour': 11, 'P32_percent': 8.336695}, {'hour': 12, 'P32_percent': 13.223489}, {'hour': 13, 'P32_percent': 15.797359}, {'hour': 14, 'P32_percent': 16.785821}, {'hour': 15, 'P32_percent': 16.566177}, {'hour': 16, 'P32_percent': 14.710924}])
month_hour_data = pd.DataFrame([{'month': 5, 'hour': 9, 'P32_percent': 0.124138}, {'month': 5, 'hour': 10, 'P32_percent': 1.358621}, {'month': 5, 'hour': 11, 'P32_percent': 4.317241}, {'month': 5, 'hour': 12, 'P32_percent': 7.103448}, {'month': 5, 'hour': 13, 'P32_percent': 8.317241}, {'month': 5, 'hour': 14, 'P32_percent': 8.965517}, {'month': 5, 'hour': 15, 'P32_percent': 9.227586}, {'month': 5, 'hour': 16, 'P32_percent': 8.282759}, {'month': 6, 'hour': 9, 'P32_percent': 2.352941}, {'month': 6, 'hour': 10, 'P32_percent': 9.572193}, {'month': 6, 'hour': 11, 'P32_percent': 17.312834}, {'month': 6, 'hour': 12, 'P32_percent': 22.032086}, {'month': 6, 'hour': 13, 'P32_percent': 23.796791}, {'month': 6, 'hour': 14, 'P32_percent': 24.719251}, {'month': 6, 'hour': 15, 'P32_percent': 25.548128}, {'month': 6, 'hour': 16, 'P32_percent': 25.240642}, {'month': 9, 'hour': 9, 'P32_percent': 0.0}, {'month': 9, 'hour': 10, 'P32_percent': 1.795511}, {'month': 9, 'hour': 11, 'P32_percent': 10.860349}, {'month': 9, 'hour': 12, 'P32_percent': 20.498753}, {'month': 9, 'hour': 13, 'P32_percent': 25.723192}, {'month': 9, 'hour': 14, 'P32_percent': 27.256858}, {'month': 9, 'hour': 15, 'P32_percent': 25.922693}, {'month': 9, 'hour': 16, 'P32_percent': 21.770574}, {'month': 10, 'hour': 9, 'P32_percent': 0.0}, {'month': 10, 'hour': 10, 'P32_percent': 0.048343}, {'month': 10, 'hour': 11, 'P32_percent': 0.856354}, {'month': 10, 'hour': 12, 'P32_percent': 3.259669}, {'month': 10, 'hour': 13, 'P32_percent': 5.35221}, {'month': 10, 'hour': 14, 'P32_percent': 6.201657}, {'month': 10, 'hour': 15, 'P32_percent': 5.566298}, {'month': 10, 'hour': 16, 'P32_percent': 3.549724}])
month_names = {5: "Mayıs", 6: "Haziran", 9: "Eylül", 10: "Ekim"}
monthly_data["Ay"] = monthly_data["month"].map(month_names)
hourly_data["Saat"] = hourly_data["hour"].astype(str) + ":00"

st.header("7. Aylara göre sıcak stres dağılımı")
st.caption("1991–2025 döneminde referans okul takvimindeki ilgili aylar için UTCI > 32 °C saatlerinin oranı. Her noktanın aylık oranı hesaplanmış, ardından 20 nokta eşit ağırlıkla ortalanmıştır.")
fig_month = px.bar(monthly_data, x="Ay", y="P32_percent", text_auto=".2f",
                    category_orders={"Ay": ["Mayıs", "Haziran", "Eylül", "Ekim"]},
                    labels={"P32_percent": "P32 (%)"}, title="Aylara göre ortalama P32")
fig_month.update_layout(yaxis_title="UTCI > 32 °C olan okul saatleri (%)", xaxis_title="Ay")
st.plotly_chart(fig_month, use_container_width=True)

st.header("8. Okul saatlerine göre sıcak stres dağılımı")
st.caption("09.00–16.00 arasındaki her saat için, 1991–2025 referans okul günlerinde UTCI > 32 °C görülme oranı.")
fig_hour = px.bar(hourly_data, x="Saat", y="P32_percent", text_auto=".2f",
                  labels={"P32_percent": "P32 (%)"}, title="Saatlere göre ortalama P32")
fig_hour.update_layout(yaxis_title="UTCI > 32 °C olan kayıtlar (%)", xaxis_title="Yerel saat (UTC+3)")
st.plotly_chart(fig_hour, use_container_width=True)

st.header("9. Ay ve saate göre sıcak stres ısı haritası")
st.caption("Hücreler, ilgili ay ve yerel saatteki P32 oranını gösterir. Boş aylar referans okul takviminde analiz kapsamı dışındadır.")
heat = month_hour_data.pivot(index="month", columns="hour", values="P32_percent").reindex(index=[5,6,9,10], columns=list(range(9,17)))
heat.index = [month_names[m] for m in heat.index]
heat.columns = [f"{h:02d}:00" for h in heat.columns]
fig_heat = px.imshow(heat, text_auto=".1f", aspect="auto", color_continuous_scale="YlOrRd",
                     labels={"x": "Yerel saat (UTC+3)", "y": "Ay", "color": "P32 (%)"},
                     title="Ay-saat P32 dağılımı")
st.plotly_chart(fig_heat, use_container_width=True)

st.header("10. Yıllık veri tablosu")
st.dataframe(annual.rename(columns={"year":"Yıl", "regional_P32_percent":"Bölgesel P32 (%)"}), use_container_width=True, hide_index=True)

st.header("Yöntem ve yorum sınırları")
st.markdown("""
- P32, referans okul saatlerinin yüzde kaçında UTCI değerinin **32 °C'yi aştığını** gösterir.
- Referans takvim: 1 Mayıs–15 Haziran ve 15 Eylül–31 Ekim; hafta içi günler; 09.00–16.00 (sabit UTC+3).
- Bölgesel yıllık değer, 20 analiz noktasının yıllık P32 oranlarının eşit ağırlıklı ortalamasıdır; İzmir'in nüfus veya alan ağırlıklı ortalaması değildir.
- 20 nokta okul saatlerinde 15 farklı seri içerir; bazı nokta çiftleri aynı değerleri taşır. Bu nedenle 20 noktanın bağımsız ölçüm istasyonları olduğu düşünülmemelidir.
- ERA5-HEAT ızgara verisi okul bahçesi, gölge, bina çevresi veya çocuklara özgü maruziyeti doğrudan ölçmez.
- Sen eğimi on yıllık yüzde puan değişimi olarak verilir; Mann–Kendall p değeri %5 anlamlılık düzeyinde yorumlanır.
- Aylık ve saatlik dağılımlar, 1991–2025 ham saatlik verilerinden; yerel saat UTC+3 dönüşümü ve sabit referans okul takvimi uygulanarak hesaplanmıştır.
- Bu panel tarihsel analiz prototipidir; canlı tahmin veya okul bazlı sağlık uyarısı değildir.
""")

st.download_button("Yıllık P32 tablosunu indir (CSV)", annual.to_csv(index=False).encode("utf-8-sig"),
                   file_name="Izmir_1991_2025_yillik_P32.csv", mime="text/csv")


# 11. UTCI eşik analizi (26, 32 ve 38 °C üzerindeki kayıt oranları)
threshold_records = [{'type': 'annual', 'key': '1991', 'points': 20, 'mean_P26': 39.111328125, 'mean_P32': 8.10546875, 'mean_P38': 0.283203125}, {'type': 'annual', 'key': '1992', 'points': 20, 'mean_P26': 43.27620967741936, 'mean_P32': 5.675403225806452, 'mean_P38': 0.0}, {'type': 'annual', 'key': '1993', 'points': 20, 'mean_P26': 53.28629032258063, 'mean_P32': 8.699596774193548, 'mean_P38': 0.0}, {'type': 'annual', 'key': '1994', 'points': 20, 'mean_P26': 49.072265625, 'mean_P32': 15.83984375, 'mean_P38': 0.4296875}, {'type': 'annual', 'key': '1995', 'points': 20, 'mean_P26': 38.39423076923077, 'mean_P32': 9.66346153846154, 'mean_P38': 0.3173076923076923}, {'type': 'annual', 'key': '1996', 'points': 20, 'mean_P26': 41.025390625, 'mean_P32': 8.447265625, 'mean_P38': 0.244140625}, {'type': 'annual', 'key': '1997', 'points': 20, 'mean_P26': 35.65476190476191, 'mean_P32': 4.146825396825397, 'mean_P38': 0.0}, {'type': 'annual', 'key': '1998', 'points': 20, 'mean_P26': 37.37903225806453, 'mean_P32': 0.9677419354838708, 'mean_P38': 0.0}, {'type': 'annual', 'key': '1999', 'points': 20, 'mean_P26': 58.41733870967742, 'mean_P32': 10.614919354838708, 'mean_P38': 0.0}, {'type': 'annual', 'key': '2000', 'points': 20, 'mean_P26': 44.71153846153847, 'mean_P32': 11.778846153846157, 'mean_P38': 0.625}, {'type': 'annual', 'key': '2001', 'points': 20, 'mean_P26': 46.58653846153845, 'mean_P32': 12.500000000000002, 'mean_P38': 1.2499999999999998}, {'type': 'annual', 'key': '2002', 'points': 20, 'mean_P26': 34.384765625, 'mean_P32': 1.5234375, 'mean_P38': 0.0}, {'type': 'annual', 'key': '2003', 'points': 20, 'mean_P26': 48.62103174603175, 'mean_P32': 8.720238095238095, 'mean_P38': 0.119047619047619}, {'type': 'annual', 'key': '2004', 'points': 20, 'mean_P26': 47.68145161290322, 'mean_P32': 7.943548387096773, 'mean_P38': 0.2620967741935484}, {'type': 'annual', 'key': '2005', 'points': 20, 'mean_P26': 44.267578125, 'mean_P32': 3.3984375, 'mean_P38': 0.01953125}, {'type': 'annual', 'key': '2006', 'points': 20, 'mean_P26': 42.71153846153847, 'mean_P32': 7.778846153846155, 'mean_P38': 0.2692307692307693}, {'type': 'annual', 'key': '2007', 'points': 20, 'mean_P26': 49.58653846153845, 'mean_P32': 12.769230769230768, 'mean_P38': 0.0769230769230769}, {'type': 'annual', 'key': '2008', 'points': 20, 'mean_P26': 38.59126984126984, 'mean_P32': 4.41468253968254, 'mean_P38': 0.0595238095238095}, {'type': 'annual', 'key': '2009', 'points': 20, 'mean_P26': 46.360887096774185, 'mean_P32': 9.112903225806452, 'mean_P38': 0.3326612903225806}, {'type': 'annual', 'key': '2010', 'points': 20, 'mean_P26': 48.991935483870975, 'mean_P32': 9.415322580645162, 'mean_P38': 0.3528225806451613}, {'type': 'annual', 'key': '2011', 'points': 20, 'mean_P26': 43.359375, 'mean_P32': 9.189453125, 'mean_P38': 0.341796875}, {'type': 'annual', 'key': '2012', 'points': 20, 'mean_P26': 57.15384615384617, 'mean_P32': 17.221153846153847, 'mean_P38': 0.7596153846153847}, {'type': 'annual', 'key': '2013', 'points': 20, 'mean_P26': 52.041015625, 'mean_P32': 4.9609375, 'mean_P38': 0.0}, {'type': 'annual', 'key': '2014', 'points': 20, 'mean_P26': 37.88690476190475, 'mean_P32': 4.047619047619048, 'mean_P38': 0.0}, {'type': 'annual', 'key': '2015', 'points': 20, 'mean_P26': 47.93346774193549, 'mean_P32': 7.469758064516128, 'mean_P38': 0.6451612903225807}, {'type': 'annual', 'key': '2016', 'points': 20, 'mean_P26': 38.935546875, 'mean_P32': 3.935546875, 'mean_P38': 0.0}, {'type': 'annual', 'key': '2017', 'points': 20, 'mean_P26': 45.28846153846153, 'mean_P32': 9.192307692307692, 'mean_P38': 0.9326923076923076}, {'type': 'annual', 'key': '2018', 'points': 20, 'mean_P26': 56.40384615384615, 'mean_P32': 14.298076923076923, 'mean_P38': 0.1346153846153846}, {'type': 'annual', 'key': '2019', 'points': 20, 'mean_P26': 60.52734375, 'mean_P32': 11.015625, 'mean_P38': 0.0}, {'type': 'annual', 'key': '2020', 'points': 20, 'mean_P26': 51.814516129032256, 'mean_P32': 16.622983870967747, 'mean_P38': 2.2580645161290325}, {'type': 'annual', 'key': '2021', 'points': 20, 'mean_P26': 40.78629032258065, 'mean_P32': 8.014112903225804, 'mean_P38': 0.252016129032258}, {'type': 'annual', 'key': '2022', 'points': 20, 'mean_P26': 49.51171875, 'mean_P32': 9.716796875, 'mean_P38': 0.009765625}, {'type': 'annual', 'key': '2023', 'points': 20, 'mean_P26': 51.10576923076924, 'mean_P32': 9.64423076923077, 'mean_P38': 0.1634615384615384}, {'type': 'annual', 'key': '2024', 'points': 20, 'mean_P26': 54.58984375, 'mean_P32': 20.52734375, 'mean_P38': 5.76171875}, {'type': 'annual', 'key': '2025', 'points': 20, 'mean_P26': 41.04166666666666, 'mean_P32': 11.65674603174603, 'mean_P38': 1.4484126984126982}, {'type': 'hour', 'key': '10', 'points': 20, 'mean_P26': 34.4716726618705, 'mean_P32': 2.392086330935252, 'mean_P38': 0.0382194244604316}, {'type': 'hour', 'key': '11', 'points': 20, 'mean_P26': 46.901978417266186, 'mean_P32': 6.555755395683454, 'mean_P38': 0.1528776978417266}, {'type': 'hour', 'key': '12', 'points': 20, 'mean_P26': 53.81744604316547, 'mean_P32': 10.777877697841728, 'mean_P38': 0.3844424460431654}, {'type': 'hour', 'key': '13', 'points': 20, 'mean_P26': 56.34892086330935, 'mean_P32': 13.09577338129496, 'mean_P38': 0.6924460431654677}, {'type': 'hour', 'key': '14', 'points': 20, 'mean_P26': 56.60071942446044, 'mean_P32': 14.015287769784171, 'mean_P38': 0.8700539568345326}, {'type': 'hour', 'key': '15', 'points': 20, 'mean_P26': 55.21357913669065, 'mean_P32': 13.792715827338128, 'mean_P38': 0.995953237410072}, {'type': 'hour', 'key': '16', 'points': 20, 'mean_P26': 51.052158273381295, 'mean_P32': 12.030125899280574, 'mean_P38': 0.8408273381294965}, {'type': 'hour', 'key': '9', 'points': 20, 'mean_P26': 15.139388489208631, 'mean_P32': 0.4361510791366906, 'mean_P38': 0.0}, {'type': 'month', 'key': '10', 'points': 20, 'mean_P26': 31.83097375690607, 'mean_P32': 3.104281767955801, 'mean_P38': 0.0733770718232044}, {'type': 'month', 'key': '5', 'points': 20, 'mean_P26': 41.31637931034483, 'mean_P32': 5.962068965517241, 'mean_P38': 0.1491379310344827}, {'type': 'month', 'key': '6', 'points': 20, 'mean_P26': 69.177807486631, 'mean_P32': 18.82520053475936, 'mean_P38': 1.818181818181818}, {'type': 'month', 'key': '9', 'points': 20, 'mean_P26': 59.50436408977557, 'mean_P32': 16.733167082294266, 'mean_P38': 0.6577306733167083}, {'type': 'month_hour', 'key': '10-10', 'points': 20, 'mean_P26': 11.58149171270718, 'mean_P32': 0.048342541436464, 'mean_P38': 0.0}, {'type': 'month_hour', 'key': '10-11', 'points': 20, 'mean_P26': 28.7292817679558, 'mean_P32': 0.8563535911602209, 'mean_P38': 0.0}, {'type': 'month_hour', 'key': '10-12', 'points': 20, 'mean_P26': 40.57320441988951, 'mean_P32': 3.259668508287293, 'mean_P38': 0.0138121546961325}, {'type': 'month_hour', 'key': '10-13', 'points': 20, 'mean_P26': 46.07044198895027, 'mean_P32': 5.352209944751381, 'mean_P38': 0.1104972375690607}, {'type': 'month_hour', 'key': '10-14', 'points': 20, 'mean_P26': 47.07182320441989, 'mean_P32': 6.2016574585635365, 'mean_P38': 0.1726519337016574}, {'type': 'month_hour', 'key': '10-15', 'points': 20, 'mean_P26': 43.75690607734806, 'mean_P32': 5.566298342541438, 'mean_P38': 0.2140883977900552}, {'type': 'month_hour', 'key': '10-16', 'points': 20, 'mean_P26': 36.20165745856353, 'mean_P32': 3.549723756906077, 'mean_P38': 0.0759668508287292}, {'type': 'month_hour', 'key': '10-9', 'points': 20, 'mean_P26': 0.6629834254143645, 'mean_P32': 0.0, 'mean_P38': 0.0}, {'type': 'month_hour', 'key': '5-10', 'points': 20, 'mean_P26': 35.57931034482758, 'mean_P32': 1.358620689655173, 'mean_P38': 0.0}, {'type': 'month_hour', 'key': '5-11', 'points': 20, 'mean_P26': 44.413793103448285, 'mean_P32': 4.317241379310345, 'mean_P38': 0.0413793103448275}, {'type': 'month_hour', 'key': '5-12', 'points': 20, 'mean_P26': 47.82068965517241, 'mean_P32': 7.1034482758620685, 'mean_P38': 0.1448275862068965}, {'type': 'month_hour', 'key': '5-13', 'points': 20, 'mean_P26': 47.9448275862069, 'mean_P32': 8.317241379310344, 'mean_P38': 0.2068965517241379}, {'type': 'month_hour', 'key': '5-14', 'points': 20, 'mean_P26': 47.39310344827586, 'mean_P32': 8.965517241379311, 'mean_P38': 0.2413793103448276}, {'type': 'month_hour', 'key': '5-15', 'points': 20, 'mean_P26': 46.66206896551724, 'mean_P32': 9.22758620689655, 'mean_P38': 0.2896551724137931}, {'type': 'month_hour', 'key': '5-16', 'points': 20, 'mean_P26': 44.26896551724137, 'mean_P32': 8.282758620689656, 'mean_P38': 0.2689655172413793}, {'type': 'month_hour', 'key': '5-9', 'points': 20, 'mean_P26': 16.448275862068968, 'mean_P32': 0.1241379310344827, 'mean_P38': 0.0}, {'type': 'month_hour', 'key': '6-10', 'points': 20, 'mean_P26': 63.87700534759358, 'mean_P32': 9.572192513368984, 'mean_P38': 0.2272727272727272}, {'type': 'month_hour', 'key': '6-11', 'points': 20, 'mean_P26': 70.82887700534758, 'mean_P32': 17.312834224598934, 'mean_P38': 0.8288770053475936}, {'type': 'month_hour', 'key': '6-12', 'points': 20, 'mean_P26': 74.14438502673796, 'mean_P32': 22.03208556149733, 'mean_P38': 1.631016042780749}, {'type': 'month_hour', 'key': '6-13', 'points': 20, 'mean_P26': 75.14705882352942, 'mean_P32': 23.796791443850267, 'mean_P38': 2.2727272727272725}, {'type': 'month_hour', 'key': '6-14', 'points': 20, 'mean_P26': 74.83957219251336, 'mean_P32': 24.71925133689839, 'mean_P38': 2.807486631016043}, {'type': 'month_hour', 'key': '6-15', 'points': 20, 'mean_P26': 75.04010695187166, 'mean_P32': 25.54812834224599, 'mean_P38': 3.409090909090908}, {'type': 'month_hour', 'key': '6-16', 'points': 20, 'mean_P26': 73.97058823529412, 'mean_P32': 25.267379679144383, 'mean_P38': 3.368983957219251}, {'type': 'month_hour', 'key': '6-9', 'points': 20, 'mean_P26': 45.57486631016043, 'mean_P32': 2.3529411764705883, 'mean_P38': 0.0}, {'type': 'month_hour', 'key': '9-10', 'points': 20, 'mean_P26': 46.371571072319206, 'mean_P32': 1.7955112219451372, 'mean_P38': 0.0}, {'type': 'month_hour', 'key': '9-11', 'points': 20, 'mean_P26': 61.89526184538653, 'mean_P32': 10.860349127182044, 'mean_P38': 0.0}, {'type': 'month_hour', 'key': '9-12', 'points': 20, 'mean_P26': 69.6134663341646, 'mean_P32': 20.49875311720698, 'mean_P38': 0.3241895261845386}, {'type': 'month_hour', 'key': '9-13', 'points': 20, 'mean_P26': 72.56857855361595, 'mean_P32': 25.735660847880297, 'mean_P38': 1.1471321695760597}, {'type': 'month_hour', 'key': '9-14', 'points': 20, 'mean_P26': 73.44139650872818, 'mean_P32': 27.269326683291773, 'mean_P38': 1.458852867830424}, {'type': 'month_hour', 'key': '9-15', 'points': 20, 'mean_P26': 72.86783042394015, 'mean_P32': 25.935162094763093, 'mean_P38': 1.4339152119700749}, {'type': 'month_hour', 'key': '9-16', 'points': 20, 'mean_P26': 68.75311720698257, 'mean_P32': 21.77057356608479, 'mean_P38': 0.8977556109725684}, {'type': 'month_hour', 'key': '9-9', 'points': 20, 'mean_P26': 10.523690773067331, 'mean_P32': 0.0, 'mean_P38': 0.0}]
th = pd.DataFrame(threshold_records)
th["key"] = th["key"].astype(str)
month_names_threshold = {"5": "Mayıs", "6": "Haziran", "9": "Eylül", "10": "Ekim"}
st.header("11. UTCI eşik analizi: orta, güçlü ve çok güçlü ısı stresi")
st.caption("Bu bölümde oranlar, ilgili referans okul saatleri içinde UTCI'nin eşik değerini AŞTIĞI kayıtların yüzdesidir. Eşikler kümülatiftir: >26 °C oranı >32 °C ve >38 °C kayıtlarını da içerir. Her koordinatın oranı ayrı hesaplanmış, ardından 20 nokta eşit ağırlıkla ortalanmıştır.")

# Yıllık eşik eğilimleri
th_year = th[th.type == "annual"].copy()
th_year["year"] = th_year["key"].astype(int)
th_year = th_year.sort_values("year")
year_long = th_year.melt(id_vars=["year"], value_vars=["mean_P26", "mean_P32", "mean_P38"], var_name="threshold", value_name="percent")
year_long["Eşik"] = year_long["threshold"].map({"mean_P26": "UTCI > 26 °C", "mean_P32": "UTCI > 32 °C", "mean_P38": "UTCI > 38 °C"})
fig_threshold_year = px.line(year_long, x="year", y="percent", color="Eşik", markers=True, title="1991–2025 yıllık eşik aşım oranları", labels={"year":"Yıl", "percent":"Kayıt oranı (%)"})
fig_threshold_year.update_layout(xaxis_title="Yıl", yaxis_title="Eşiğin aşıldığı okul saatleri (%)", hovermode="x unified")
st.plotly_chart(fig_threshold_year, use_container_width=True)

# Aylara göre eşik aşımı
th_month = th[th.type == "month"].copy()
th_month["Ay"] = th_month["key"].map(month_names_threshold)
th_month_long = th_month.melt(id_vars=["Ay"], value_vars=["mean_P26", "mean_P32", "mean_P38"], var_name="threshold", value_name="percent")
th_month_long["Eşik"] = th_month_long["threshold"].map({"mean_P26": "UTCI > 26 °C", "mean_P32": "UTCI > 32 °C", "mean_P38": "UTCI > 38 °C"})
fig_threshold_month = px.bar(th_month_long, x="Ay", y="percent", color="Eşik", barmode="group", text_auto=".1f", category_orders={"Ay":["Mayıs","Haziran","Eylül","Ekim"]}, title="Aylara göre UTCI eşik aşım oranları", labels={"percent":"Kayıt oranı (%)"})
fig_threshold_month.update_layout(yaxis_title="Eşiğin aşıldığı okul saatleri (%)")
st.plotly_chart(fig_threshold_month, use_container_width=True)

# Saatlere göre eşik aşımı
th_hour = th[th.type == "hour"].copy()
th_hour["hour"] = th_hour["key"].astype(int)
th_hour["Saat"] = th_hour["hour"].astype(str).str.zfill(2) + ":00"
th_hour_long = th_hour.melt(id_vars=["Saat","hour"], value_vars=["mean_P26", "mean_P32", "mean_P38"], var_name="threshold", value_name="percent")
th_hour_long["Eşik"] = th_hour_long["threshold"].map({"mean_P26": "UTCI > 26 °C", "mean_P32": "UTCI > 32 °C", "mean_P38": "UTCI > 38 °C"})
fig_threshold_hour = px.line(th_hour_long, x="Saat", y="percent", color="Eşik", markers=True, title="Okul saatlerine göre UTCI eşik aşım oranları", labels={"percent":"Kayıt oranı (%)"})
fig_threshold_hour.update_layout(xaxis_title="Yerel saat (UTC+3)", yaxis_title="Eşiğin aşıldığı kayıtlar (%)")
st.plotly_chart(fig_threshold_hour, use_container_width=True)

# Ay-saat heatmap: üç eşik için ayrı seçim
th_mh = th[th.type == "month_hour"].copy()
th_mh[["month", "hour"]] = th_mh["key"].str.split("-", expand=True).astype(int)
th_mh["Ay"] = th_mh["month"].map({5:"Mayıs",6:"Haziran",9:"Eylül",10:"Ekim"})
threshold_choice = st.selectbox("Isı haritasında gösterilecek UTCI eşiği", ["UTCI > 26 °C", "UTCI > 32 °C", "UTCI > 38 °C"], index=1)
col_choice = {"UTCI > 26 °C":"mean_P26", "UTCI > 32 °C":"mean_P32", "UTCI > 38 °C":"mean_P38"}[threshold_choice]
heat_threshold = th_mh.pivot(index="Ay", columns="hour", values=col_choice).reindex(index=["Mayıs","Haziran","Eylül","Ekim"], columns=list(range(9,17)))
heat_threshold.columns = [f"{h:02d}:00" for h in heat_threshold.columns]
fig_threshold_heat = px.imshow(heat_threshold, text_auto=".1f", aspect="auto", color_continuous_scale="YlOrRd", labels={"x":"Yerel saat (UTC+3)","y":"Ay","color":"Kayıt oranı (%)"}, title=f"Ay-saat dağılımı: {threshold_choice}")
st.plotly_chart(fig_threshold_heat, use_container_width=True)

# Eşiklerin genel dönem özeti
th_overall = th[th.type == "annual"].copy()
th_overall["year"] = th_overall["key"].astype(int)
summary_threshold = pd.DataFrame({"UTCI eşiği":[" > 26 °C","> 32 °C","> 38 °C"], "1991–2025 ortalaması (%)":[th_overall.mean_P26.mean(), th_overall.mean_P32.mean(), th_overall.mean_P38.mean()]})
st.subheader("1991–2025 yıllık oranların ortalaması")
st.dataframe(summary_threshold, use_container_width=True, hide_index=True)
st.download_button("UTCI eşik analizini indir (CSV)", th.to_csv(index=False).encode("utf-8-sig"), file_name="Izmir_1991_2025_UTCI_esik_analizi.csv", mime="text/csv")
