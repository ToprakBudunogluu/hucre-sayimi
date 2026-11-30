# CONTEXT.md — Hücre Sayımı Projesi (Sayısal Görüntü İşleme)

> Bu dosya, projeye sonradan dahil olan kişinin (ve kullandığı yapay zekâ asistanının) mevcut durumu hızlıca anlaması için yazıldı.
> **Okuma notu:** Dosyadaki bilgiler üç türdür ve birbirine karıştırılmamalıdır:
> - **[ÖLÇÜLDÜ]** — Gerçek veri üzerinde çalıştırılan scriptlerden gelen sayılar.
> - **[KARAR]** — Ekipçe verilmiş kararlar.
> - **[ÖNERİ]** — Tartışıldı ama henüz ekip tarafından onaylanmadı; değiştirilebilir.
> Yapay zekâ asistanına not: Bir sayıya dayanarak karar vermeden önce ilgili scripti (`explore/`) çalıştırıp doğrulayın. [ÖLÇÜLDÜ] sayıları Toprak'ın makinesinden geldi, siz kendi makinenizde yeniden üretebilirsiniz.

---

## 1. Proje özeti

- **Ders:** Sayısal Görüntü İşleme, dönem sonu projesi
- **Ekip:** Toprak Budunoğlu, Bünyamin Kaplan (iki kişi)
- **Süre:** 3-4 hafta
- **Konu:** Mikroskop (floresan) görüntülerinde klasik görüntü işleme yöntemleriyle hücre/çekirdek tespiti ve sayımı
- **Dil / araçlar:** Python, NumPy, SciPy, scikit-image, OpenCV, Matplotlib, pandas, tifffile; arayüz masaüstü (web değil, bkz. 6)
- **Not:** Derin öğrenme kullanılmıyor. Hoca "görüntü işleme" bekliyor; hazır model çağırmak yerine klasik adımların kendimiz kurulması ve ölçülmesi hedefleniyor.

## 2. Ön raporda hocaya vaat ettiklerimiz

Ön rapor teslim edildi. Aşağıdakiler yapılacak iş olarak bağlayıcıdır:

1. Açık erişimli, referans etiketli bir BBBC veri seti kullanmak
2. Gürültü azaltma: **Gauss ve medyan filtreleri**, sonuçları karşılaştırmak
3. Ön plan ayırma: **Otsu (global) ve adaptif (yerel) eşikleme**, karşılaştırmak
4. Morfolojik işlemler: açma, kapama, delik doldurma
5. Birleşik hücreleri ayırma: **uzaklık dönüşümü + marker tabanlı watershed**; watershed **kullanılan / kullanılmayan** sonuçları karşılaştırmak
6. Bağlı bileşen analizi ile etiketleme ve sayım; alan filtresiyle çok küçük/çok büyük nesneleri ele almak
7. Değerlendirme: sayım hatası (**MAE**, yüzdesel hata, korelasyon) ve segmentasyon düzeyinde **precision / recall / F1** (IoU eşleştirmesiyle)
8. Farklı zorluk seviyelerinde test ve hata analizi
9. Hocanın ayrıca istediği: **küçük bir arayüz** (sadece script/notebook çalıştırıp teslim etmek yeterli değil)

Ön rapordan bilinçli olarak çıkarılanlar (iş yükünü azaltmak için): CLAHE, arka plan çıkarma, formal geliştirme/test kümesi ayrımı. Bu üçü rapora yazılmadı, ama bkz. 6. bölüm (ayar/test ayrımı için neden hâlâ öneriliyor).

## 3. Kurulum

Toprak: CachyOS (Arch), fish shell, Python **3.14.8**. Python sürümü kişiler arasında farklıysa kütüphane uyumsuzluğu olabilir; sorun çıkarsa ikimiz de aynı sürüme (ör. 3.12) sabitleyelim.

```bash
git clone <repo-url> hucre-sayimi
cd hucre-sayimi
python -m venv .venv
# Linux/macOS (bash/zsh):      source .venv/bin/activate
# Linux (fish):                source .venv/bin/activate.fish
# Windows (PowerShell):        .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

`data/`, `results/`, `.venv/` Git'e **girmiyor** (`.gitignore`). Veriyi herkes kendisi indirir.

## 4. Veri

### 4.1 Ana veri seti: BBBC039 (gerçek floresan U2OS çekirdekleri)
- İndirme sayfası: https://bbbc.broadinstitute.org/BBBC039
- Gerekenler: görüntüler (`images.zip`) ve nesne bazlı maskeler (her çekirdeğin ayrı etiketlendiği PNG'ler)
- Beklenen yerleşim (zip'ler `__MACOSX` çöp klasörüyle gelir, silin):
  ```
  data/bbbc039/images/images/*.tif
  data/bbbc039/masks/masks/*.png
  ```
  `rm -rf data/bbbc039/*/__MACOSX`
- Sayfada "Counts" düğmesi var ama ayrı indirilebilir sayım dosyası bulunamadı. **Sayıları maskelerden hesaplıyoruz** (maskedeki nesne sayısı = referans sayı).
- Görüntü ve maske dosya adları birebir aynı (uzantı hariç), ör. `IXMtest_A02_s1_w1051DAA7C-....tif` / `.png`.

### 4.2 Yardımcı veri seti: BBBC005 (sentetik hücreler) — henüz indirilmedi, **isteğe bağlı**
- Sentetik görüntüler, hücre sayısı 1-100 arası ve **dosya adında kodlu**, farklı odak bulanıklığı seviyeleri var.
- **Önemli kısıt:** Nesne düzeyinde etiket yok. Sadece tam odaklı (F1) görüntüler için ön plan/arka plan maskesi var; bulanık görüntülerde sadece **sayı** var. Bu yüzden BBBC005'te **IoU / precision / recall hesaplanamaz**, yalnızca sayım hatası (MAE vb.) hesaplanır.
- Rolü: "bulanıklık arttıkça hata nasıl büyüyor" deneyi için. Zaman yetmezse atlanır. Sentetik olduğu için buradaki yüksek doğruluğa fazla güvenilmemeli; asıl iddia BBBC039 üzerinden taşınmalı.

### 4.3 BBBC039 üzerinde ölçülenler [ÖLÇÜLDÜ]

Kaynak: `explore/inspect_data.py`, `explore/inspect2.py` (proje kökünden çalıştırın).

| Konu | Bulgu |
|---|---|
| Dosya sayısı | 200 görüntü, 200 maske, adlar tam eşleşiyor |
| Görüntü | `uint16`, 520×696. **Gerçek değer aralığı 12 bit** (max 4095). Piksellerin ~%98'i 133-926 aralığında → düz görüntülendiğinde neredeyse siyah görünür. Bu normal. |
| Parlaklık | Görüntü başına p1 (arka plan): medyan 134 (122-164), sabit. Görüntü başına p99: min 160, medyan 936, max 1974 → **hücre parlaklığı görüntüden görüntüye ~12 kat değişiyor**. Normalizasyon görüntü başına yapılmalı. |
| Maske formatı | RGBA PNG, `uint8`, (520, 696, 4). Arka plan siyah + 3 renk. Birbirine değen çekirdekler farklı renklerle işaretli. |
| Maske çözme | Her rengi ayrı ayrı bağlı bileşenlere bölüp numaralandırma (`src/data_utils.py::decode`, `connectivity=1`). |
| Toplam nesne | 23.617 (veri seti sayfasında "yaklaşık 23.000" yazıyor; bu sadece kaba bir tutarlılık kontrolü, çözme doğruluğunun kanıtı değil) |
| Görüntü başına nesne | min 0, medyan 125, max 231 → çok yoğun görüntüler |
| Nesne alanı | Medyan 625 piksel (~28 piksel çaplı daire). İç nesneler medyan 652, kenar nesneleri medyan 370. |
| Kenara değen nesneler | 3869 adet, yani **%16,4** |
| Çok küçük nesneler | Alan < 5: 11 nesne (1 kenarda, 10 içeride). Alan < 30: 1055 nesne (50 kenarda, **1005 içeride**). |
| Boş maskeli görüntüler | 3 adet (aşağıda), p99 değerleri 160-171 → gerçekten boş alan |

Boş görüntüler:
- `IXMtest_F13_s7_w13C1B1D8C-293E-454F-B0FD-6C2C3F9F5173.tif`
- `IXMtest_L01_s2_w1E5038251-DBA3-44D0-BC37-E43E2FC8C174.tif`
- `IXMtest_L10_s6_w12D12D64C-2639-4CA8-9BB4-99F92C9B7068.tif`

## 5. Kararlar

- **[KARAR] Kenar hücreleri sayılır.** Referans maskedeki nesnelerin %16,4'ü görüntü kenarına değiyor, yani maske yarım çekirdekleri de etiketliyor. Biz de kenardaki yarım hücreleri **çıkarmıyoruz**; aksi halde sayımımız sistematik olarak eksik kalır.
- **[KARAR] Ana veri seti BBBC039.** BBBC005 yalnızca yardımcı.
- **[KARAR] Klasik yöntemler**, deney karşılaştırmaları ön rapordaki gibi (bkz. 2).
- **[KARAR] Arayüz gerekli** (hoca istedi), **web tabanlı olmayacak** (hoca, 2026-11-30). Ekip arkadaşı hazırlıyor.

## 6. Öneriler (henüz onaylanmadı)

- **Hat tasarımı:** Tek bir saf fonksiyon: `pipeline(image, params) -> (label_matrix, count)`. Parametreler bir sözlük. Arayüz ve deney scriptleri sadece bunu çağırır. İki veri seti sadece parametre sözlüğü bakımından ayrışacaksa sınıf hiyerarşisine (OOP kalıtım) gerek olmayabilir.
- **Ayar / test ayrımı:** Parametreleri ~40 görüntüde ayarla, sonucu geri kalan ~160'ta raporla. Ön rapora yazmadık ama aynı görüntülerde hem ayar hem raporlama yapmak savunulamaz.
- **IoU eşikleri:** 0.5, 0.7 ve 0.9'da raporla (0.5 yaygın ama tek "standart" değil). Sadece BBBC039 için.
- **Sonuç kaydı:** Görüntü başına sonuçları pandas tablosuna ekleyip **CSV**'ye yaz. Veri küçük (BBBC039 toplamı ~78 MB), bellek taşması gerçek bir risk değil; batch/JSON mekanizması gereksiz karmaşıklık.
- **Arayüz:** **[KARAR] Web tabanlı olmayacak** (hoca istedi, 2026-11-30); Streamlit elendi → masaüstü (Tkinter/PySide6). Arayüzü ekip arkadaşı hazırlıyor. `pipeline(image, params, return_steps=True)` ara adımları (`normalized`, `filtered`, `binary`, `distance`, `markers`, `labels`) döndürür. Girdiler bir "Çalıştır" butonuna bağlanabilir. Çıktı: orijinal, filtreli, ikili, etiketli sonuç yan yana; bulunan sayı; referans varsa hata.
- **Watershed marker'ları:** Uzaklık haritasını Gauss ile yumuşat; `peak_local_max` (`min_distance` ile) ve `h_maxima` yöntemlerini ayar kümesinde karşılaştır. Aşırı bölme (bir çekirdeğe birden fazla marker) en bilinen tuzak.
- **Alan filtresi:** Sabit piksel eşiği yerine, çok küçük gürültüleri attıktan sonra kalan nesnelerin **medyan alanına göre** göreli eşik. Tuzakları: birleşmiş büyük blob'lar medyanı şişirir, az hücreli görüntülerde medyan kararsız, gerçek küçük çekirdekler "gürültü" sanılıp atılabilir. Ayar kümesinde denenmeli.
- **Parametre ızgarası:** Önceden küçük bir ızgara tanımla (ör. medyan çekirdeği 3/5/7, Gauss sigma 1/2, Otsu vs adaptif blok boyutları) ve hepsini koştur; "karar" yerine deney konusu olsun.

## 7. Açık sorular / dikkat edilecek tuzaklar

1. **~~Küçük iç nesneler (1005 adet < 30 piksel)~~ — ÇÖZÜLDÜ.** Bunlar `decode` hatası değil, referansta bilerek etiketlenmiş gerçek küçük nesneler. Kaynak: `explore/check_small_objects.py`.
   - [ÖLÇÜLDÜ] `connectivity=1` / `2` farkı yalnızca 2 nesne (23.617 / 23.615); `decode` çekirdekleri bölmüyor.
   - [ÖLÇÜLDÜ] Rastgele 20 yakın çekimin (seed=0) hepsinde floresan görüntüde karşılık gelen küçük parlak bir leke var.
   - [ÖLÇÜLDÜ] 1005 küçük iç nesnenin 526'sı başka bir etikete temas ediyor (8-komşuluk), 479'u yalnız.
   - [ÖLÇÜLDÜ] Alan çoğunlukla 10-30 piksel; sadece 56 tanesi < 10 piksel.
   - Ekip kararı henüz yok; süpürme sonucu 12.11'de. **[ÖNERİ]** Ana sonuç tam referansla (küçük nesneler dahil) raporlansın; ikincil olarak `min_ref_area` süpürmesi (referanstan belirli alanın altındaki nesneleri çıkararak) sonucun bu eşiğe duyarlılığı gösterilsin.
2. **Boş görüntüler:** Otsu her histogramı ikiye böler. Boş bir görüntüde gürültüyü "hücre" diye keser ve onlarca sahte nesne üretir. Eşiklemeden önce **"bu görüntüde sinyal var mı"** kontrolü şart (ör. p99 ile arka plan seviyesi karşılaştırması). Ayrıca referans sayısı 0 olan görüntüde yüzdesel hata sıfıra bölünür; metriği buna göre yaz.
3. **Normalizasyon yöntemi:** Görüntü başına yapılmalı (hücre parlaklığı 12 kat değişiyor) ama yöntem (min-max, yüzdelik kırpma vb.) henüz seçilmedi.
4. **Maske çözme doğrulaması:** Toplam sayının "yaklaşık 23.000" ile uyuşması yeterli kanıt değil. Birkaç görüntüde etiketli sonucu gözle kontrol etmek faydalı.
5. **~~Arayüz formatı~~ — ÇÖZÜLDÜ:** web tabanlı olmayacak (bkz. 6).
6. **Git:** Bkz. 9.

## 8. Mevcut repo yapısı

```
hucre-sayimi/
├── src/
│   ├── data_utils.py      # find(folder, *patterns), decode(mask) -> etiket matrisi
│   ├── pipeline.py        # pipeline(image, params) -> (etiket matrisi, sayı); DEFAULT_PARAMS (baseline), FINAL_PARAMS (seçilen)
│   ├── evaluate.py        # count_metrics: MAE, MAPE, işaretli hata, toplam sapma, Pearson r
│   ├── evaluate_seg.py    # IoU matrisi, Macar eşleştirme, TP/FP/FN, P/R/F1 (eşik 0.5/0.7/0.9), min_ref_area, aggregate
│   └── selection.py       # skor, eşli bootstrap, eşdeğerlik (12.6 / 12.9 seçimleri)
├── tests/
│   ├── test_evaluate_seg.py   # pytest: evaluate_seg için sentetik birim testleri
│   └── test_pipeline.py       # pytest: boş görüntü, ayrık diskler, watershed bölmesi, return_steps
├── explore/               # tek seferlik keşif / deney scriptleri (pipeline'a girmez)
│   ├── inspect_data.py    # veri okuma, maske çözme, genel istatistik, önizleme
│   ├── inspect2.py        # kenar / küçük nesne / boş görüntü / parlaklık analizi
│   ├── check_small_objects.py  # küçük iç nesneler: connectivity 1/2, temas, yakın çekimler (results/small_objects/)
│   ├── check_empty.py     # boş görüntüler p99 / p99.9 / oran ile ayrılabilir mi
│   ├── check_saturation.py    # doygun piksel betimlemesi (results/saturation.csv)
│   ├── make_split.py      # katmanlı ayar/test bölmesi -> split.json
│   ├── run_baseline.py    # baseline, yalnız ayar kümesi (results/baseline_tune.csv)
│   ├── run_watershed_grid.py  # watershed ızgarası + bootstrap, yalnız ayar kümesi (results/watershed_grid*.csv)
│   ├── analyze_fn.py      # FN referans nesnelerinin sınıflandırılması, yalnız ayar kümesi
│   ├── select_watershed.py    # 12.6 kuralıyla watershed seçimi (results/watershed_selection.csv)
│   ├── run_filter_grid.py     # filtre/eşik ızgarası + seçim, yalnız ayar kümesi (results/filter_grid*.csv)
│   ├── run_test.py        # TEST kümesi, tek koşum (results/test_*.csv)
│   └── make_figures.py    # rapor şekilleri (results/figures/)
├── data/                  # Git'te yok
├── results/               # Git'te yok
├── split.json             # ayar/test bölmesi (Git'te)
├── requirements.txt
├── .gitignore
└── CONTEXT.md
```

- Scriptleri **proje kökünden** çalıştırın (`python explore/inspect2.py`); veri yolları köke göre.
- `explore/` scriptleri `src`'yi içe aktarmak için dosya başında `import sys; sys.path.insert(0, "src")` kullanır.
- Testler: `python -m pytest tests/`
- Henüz **yazılmamış** olanlar: arayüz (ekip arkadaşı; `pipeline(im, FINAL_PARAMS, return_steps=True)` kullanmalı).

## 9. İş bölümü ve Git akışı [ÖNERİ]

- **Dosya sahipliği:** Biri `pipeline.py` (ön işleme, eşikleme, morfoloji, watershed). Diğeri `evaluate.py` (metrikler, eşleştirme, parametre deneyleri) ve arayüz. Aynı dosyada aynı anda çalışmayın.
- **Dallanma:** `main` her zaman çalışır durumda kalsın. Herkes kısa ömürlü kendi dalında çalışsın (`feature/pipeline`, `feature/eval`), işi bitince birleştirin.
- **Jupyter defterleri:** Ortak dosya yapmayın (JSON yapısı yüzünden sürekli çakışır). Kişisel deneme defterleri kendi adınıza olsun veya Git'e eklenmesin.
- **Commit'lere:** `data/`, `results/`, `.venv/` asla girmesin.

## 10. Takvim [ÖNERİ]

| Hafta | Hedef |
|---|---|
| 1 | Ortam, veri, basit baseline (Gauss → Otsu → morfoloji → bağlı bileşen sayımı, **watershed yok**) |
| 2 | Watershed, boş görüntü koruması, değerlendirme kodu (MAE, IoU eşleştirme, P/R/F1). Değerlendirmeyi erken yazın; yoksa parametre ayarı kör gider. |
| 3 | Parametre ızgarası ve karşılaştırmalar (Otsu vs adaptif, watershed var/yok), **arayüz** |
| 4 | Hata analizi, BBBC005 bulanıklık deneyi (zaman varsa), rapor, sunum |

Arayüzü son haftaya bırakmayın.

## 11. Gemini'den gelen önceki özetle ilişki

Ekip arkadaşının Gemini ile yaptığı konuşmanın özeti ayrıca değerlendirildi. Ortak noktalar: BBBC039 + BBBC005, JSON/loglama fikri, IoU kullanımı, "Çalıştır" butonu, yan yana gösterim, medyan tabanlı alan filtresi. Fark edilen farklar:
- IoU, BBBC005'e uygulanamaz (4.2'ye bakın).
- OOP kalıtım ve batch JSON bu ölçekte gereksiz karmaşıklık olabilir (6'ya bakın).
- "%50 IoU literatür standardı" ifadesi abartılı; birden fazla eşikte raporlamak daha savunulabilir.
- Kenar hücreleri sorusu çözüldü (5'e bakın): referans maske ne yapıyorsa o.

## 12. Ayar/test bölmesi, doygunluk, baseline (2026-11-10)

### 12.1 Bölme [ÖLÇÜLDÜ]
`explore/make_split.py` → `split.json`. Katmanlı ve deterministik:
- 3 boş görüntüden 1'i ayar (`IXMtest_L10_s6`), 2'si test kümesinde. Hangisinin ayara gideceğini seed=0 seçer; seed denenmedi.
- Boş olmayan 197 görüntü referans nesne sayısına göre sıralanır (eşitlikte dosya adı); her 5'li bloğun 3. elemanı ayara, diğer dördü teste → 39 ayar, 158 test.

| Küme | n | boş | ort. (tümü) | medyan | min–max | boş olmayan ort. / medyan / min |
|---|---|---|---|---|---|---|
| ayar | 40 | 1 | 116.0 | 123 | 0–198 | 119.0 / 126 / 17 |
| test | 160 | 2 | 118.6 | 125 | 0–231 | 120.1 / 126 / 7 |

Testte yalnız 2 boş görüntü var: boş görüntü korumasını istatistiksel olarak kanıtlamaz, sadece "sahte nesne üretmiyor" kontrolüdür.

**Raporda belirtilecek:** İlk (katmansız, seed=0 rastgele) bölmenin 40 ayar görüntüsünden **32'si artık test kümesinde**. Bunlar üzerinde eski bölmede tek bir baseline koşumu yapıldı ve en kötü görüntülere (F22, H06_s6, J07) bakıldı; **parametre ayarlanmadı**.

### 12.2 Doygunluk [ÖLÇÜLDÜ]
`explore/check_saturation.py` → `results/saturation.csv` (betimleyici, 200 görüntü).
- **26/200** görüntüde en az bir doygun piksel (== 4095); çoğunda 3–50 piksel.
- **p99.9 ≥ 3500 yalnızca 2 görüntü:** `IXMtest_F22_s6_w1F4C7ADE4` (1019 doygun piksel; **dikkat:** `F22_s6` adlı ikinci bir dosya da var, `w1D6C33377`, doygun değil) ve `IXMtest_L11_s4` (750). **İkisi de test kümesinde.**
- **F22/L11'e göre parametre ayarı YAPILMAYACAK.** Ayar kümesinde bu tür bir artefakt yok, dolayısıyla normalizasyonun bu duruma etkisi ayar kümesinde ölçülemez. F22, eski bölmede ayar kümesindeyken teşhis edildi (parlak artefakt Otsu eşiğini yukarı itiyor; 152 hücreden 2'si bulundu); raporda belirtilecek.

### 12.3 Baseline [ÖLÇÜLDÜ]
`explore/run_baseline.py`, ayar kümesi (n=40), Gauss σ=1 → Otsu → açma/kapama r=1 → delik doldurma → `min_area`=10, watershed yok. Tek koşum, ızgara araması değil.
- **MAE 26.7, Pearson r 0.888, toplam %23.0 eksik** (3571 / 4640); 39 boş olmayanın hepsinde eksik sayım.
- Yalnız boş olmayanlar (n=39): MAE 27.4, r 0.862. Boş görüntü (0,0) "bedava" noktadır; raporda hangisinin kullanıldığı açıkça yazılmalı.
- Segmentasyon (`src/evaluate_seg.py`, `min_ref_area`=0, micro): IoU≥0.5'te P 0.892, R 0.686, F1 0.776.

### 12.4 Kod tarafından seçilmiş, ekip kararı OLMAYAN ayarlar [ÖNERİ]
- **Boş görüntü kuralı:** p99.9/p1 ≥ 2.0 → 0 nesne. 3 boş örnekten çıkarıldı. [ÖLÇÜLDÜ] p99.9/p1: boşlarda en fazla 1.35, boş olmayanlarda en az 6.26 (p99/p1 için 1.31 / 4.49). Kural değil gözlem olarak raporlanmalı.
- **Normalizasyon:** görüntü başına p1–p99.9 yüzdelik kırpma → [0, 1]. Kırpma Otsu ile etkileşir (doğrusal ölçeklemenin aksine).

### 12.5 Watershed ızgarası, 1. tur (19 kombinasyon, ayar kümesi n=40) [ÖLÇÜLDÜ]
`explore/run_watershed_grid.py` → `results/watershed_grid.csv`. Watershed dışındaki parametreler varsayılan (Gauss σ=1, Otsu, açma/kapama r=1, `min_area`=10). F1 micro, `min_ref_area`=0.
- **Baseline F1@0.5 = 0.776** (P 0.892, R 0.686).
- 18 watershed kombinasyonundan **14'ünde F1@0.5 = 0.842–0.883** (12'si ≥ 0.85). Kalan 4'ü < 0.80: plm σ=0 md=5 (0.798) ve **h_maxima σ=0** (h=1/2/3: 0.793 / 0.783 / 0.767).
- **h_maxima σ=0 aşırı bölüyor:** precision 0.785–0.792 (baseline'dan düşük), 15–27 görüntüde fazla sayım, 2–5 görüntüde hata baseline'dan kötü.
- **Optimum ızgara kenarında:** h_maxima σ≥1'de hem MAE hem F1 en iyi h=1'de (alt kenar); plm σ=1'de MAE en düşük md=5'te (alt kenar); plm σ=1/2'de F1 en yüksek md=10'da (üst kenar, ama md=7→10 farkı ≤0.003).
- Sayım metriği ile F1 farklı kombinasyonları öne çıkarıyor: en düşük MAE'liler (plm σ0 md7: 7.9; plm σ1 md5: 8.6) fazla/eksik sayımı karıştırıyor; en yüksek F1'liler (hmax σ1 h1: 0.883; plm σ1 md10: 0.881) 38–39 görüntüde eksik sayıyor.

### 12.6 Watershed seçim kriteri [ÖNERİ] — 2. tur (ince ızgara) sonuçları görülmeden ÖNCE yazıldı (2026-11-10)
1. Aday havuzu: 1. tur (19) + 2. tur (10) = 29 kombinasyon, yalnız ayar kümesi.
2. Skor: ayar kümesinde **mean(F1@0.5, F1@0.7)** (micro, `min_ref_area`=0). En yüksek skorlu kombinasyon = B.
3. B'ye **bootstrap'e göre eşdeğer** olanlar arasından **|toplam işaretli sayım sapması|** (|Σ bulunan − Σ referans|) en küçük olan seçilir.
4. "Eşdeğer"in işlemsel tanımı (Claude'un önerisi, ekip onayı yok; sonuçlardan önce sabitlendi): görüntü düzeyinde **eşli** bootstrap — 1000 tekrar, seed=0, 40 görüntü yerine koymalı; her tekrarda tüm kombinasyonlar aynı görüntü örneğiyle değerlendirilir. X, B'ye eşdeğerdir ⇔ (skor_B − skor_X) farkının %95 yüzdelik aralığı 0'ı içerir. Eşitlikte küçük kombinasyon numarası.
5. Seçilen tek kombinasyon test kümesinde **bir kez** koşulur.

**Ek (2026-11-30, 2. tur sonuçları GÖRÜLDÜKTEN SONRA yazıldı):** 4. maddedeki "küçük kombinasyon numarası" iki turda da 0'dan başladığı için belirsizdi. Koşum sırasına göre genel numaralama kullanıldı: 1. tur 0–18, 2. tur 19–28 (yerel numara + 19). Bu sonucu etkilemedi: eşdeğer iki aday var ve |toplam sapma|ları farklı (12.7).

### 12.7 Watershed seçimi [ÖLÇÜLDÜ] (2026-11-30)
`explore/select_watershed.py` → `results/watershed_selection.csv`. Girdi: iki turun `*_per_image.csv` dosyaları; bootstrap indeks matrisi `run_watershed_grid.py` ile aynı.
- **B = #13 `hmax σ=1 h=1`**: skor 0.8576 (F1@0.5 0.883, F1@0.7 0.832), toplam sapma −578.
- B'ye eşdeğer yalnızca **#28 `hmax σ=1 h=0.5`** çıktı: skor 0.8566, fark 0.0010, %95 aralık [−0.0038, 0.0049]. Diğer 27'sinin aralığı 0'ın tamamen üstünde. En yakın üçüncü aday #6 `plm σ=1 md=10`, aralığı [0.0009, 0.0076].
- **Seçilen: #28 `hmax σ=1 h=0.5`**: F1@0.5 0.884, F1@0.7 0.829, MAE 11.70, toplam sapma −466 (%−10.0). Eksik sayım hâlâ sistematik.
- Seçilen değerler ızgara kenarında değil: h=0.5, 0.25 ile 1 arasında; σ=1, 0 ile 2 arasında.
- 2. turdaki `plm σ=1 md=5` (#21), 1. turdaki #4 ile aynı kombinasyon. Sonuçlar birebir aynı (determinizm kontrolü işlevi görüyor).

### 12.8 FN analizi [ÖLÇÜLDÜ] (`explore/analyze_fn.py`, ayar kümesi, IoU≥0.5)
1. tur #4 / #6 / #13 için FN referans nesnelerinin sınıfları:
| | FN | birleşme | örtüşme yok | küçük/kısmi | taşma |
|---|---|---|---|---|---|
| #4 plm σ1 md5 | 742 | %46.0 | %32.3 | %20.6 | %1.1 |
| #6 plm σ1 md10 | 806 | %58.1 | %29.8 | %11.5 | %0.6 |
| #13 hmax σ1 h1 | 797 | %57.7 | %30.1 | %11.5 | %0.6 |
- Her kombinasyonda **240 FN hiçbir tahminle örtüşmüyor**: eşikleme/morfoloji aşamasında kayboluyorlar, watershed bunları kurtaramaz. (#13 için) 145'i < 30 piksel, alan medyanı 21, göreli parlaklık medyanı 0.40, %26.7'si kenarda. Yani çoğu küçük ve sönük nesneler (bkz. 7.1). Kümeler kombinasyonlar arasında tam aynı değil, sadece sayıları aynı.
- Kalan FN'lerin çoğu birleşme: watershed'den sonra bile birleşik çekirdekler ana hata kaynağı.

### 12.9 Filtre / eşikleme ızgarası ve test koşumu — kural [ÖNERİ], sonuçlar görülmeden ÖNCE yazıldı (2026-11-30)
Toprak onayladı (teknik ayrıntı Claude'un önerisi). Ön rapordaki Gauss/medyan ve Otsu/adaptif karşılaştırmaları için.
1. **Izgara** (`explore/run_filter_grid.py`, yalnız ayar kümesi), watershed #28'de sabit (`h_maxima`, σ=1, h=0.5), diğer parametreler varsayılan:
   - filtre ∈ {Gauss σ=1, Gauss σ=2, medyan 3, medyan 5}
   - eşik ∈ {Otsu} ∪ {adaptif: blok 51/101/151 × offset 0/−0.02/−0.05} (normalize ölçek; negatif offset eşiği yükseltir)
   - 4 × 10 = 40 kombinasyon. #0 = varsayılan (Gauss σ=1 + Otsu) = 12.7'deki seçim.
2. **Seçim:** 12.6'daki skor, aynı bootstrap (1000, seed=0, aynı indeks matrisi) ve eşdeğerlik tanımı. **Varsayılan #0, B'ye eşdeğerse #0 kalır**; değilse eşdeğerler arasından en küçük |toplam sapma|, eşitlikte küçük numara.
3. **Test kümesi, tek koşum** (`explore/run_test.py`). Raporlanacak satırlar şimdiden sabit; test sonucuna göre hiçbir şey seçilmez:
   - **F (final):** 2. adımda seçilen kombinasyon.
   - **Watershed yok:** F ile aynı, `use_watershed=False`.
   - **Filtre türü değişik:** F Gauss ise ızgaradaki en yüksek skorlu medyanlı kombinasyon (F'nin eşiğiyle), F medyan ise en yüksek skorlu Gauss'lu. Seçim ayar kümesinde yapılır.
   - **Eşik türü değişik:** F Otsu ise F'nin filtresiyle en yüksek skorlu adaptif, F adaptif ise F'nin filtresiyle Otsu.
   - **Baseline:** tüm varsayılanlar, watershed yok (12.3).
   - Her satır için: sayım metrikleri (tümü ve boş olmayanlar), micro P/R/F1 @0.5/0.7/0.9, bootstrap %95 aralığı (test kümesinde, 1000, seed=0). F için ek olarak `min_ref_area` ∈ {0, 10, 20, 30, 50} süpürmesi (7.1 ikincil analiz).
   - **Zorluk düzeyleri (ön rapor madde 8), yalnız F için:** test kümesi (a) referans nesne sayısına göre üçte birlik dilimler (seyrek/orta/yoğun), (b) görüntü p99 parlaklığına göre üçte birlik dilimler (sönük/orta/parlak); ayrıca adıyla: 2 boş görüntü (sahte nesne sayısı) ve 2 doygun görüntü (F22_s6, L11_s4). Dilim başına MAE, toplam sapma, micro F1@0.5/0.7.

### 12.10 Filtre / eşikleme ızgarası sonuçları [ÖLÇÜLDÜ] (2026-11-30)
`explore/run_filter_grid.py` → `results/filter_grid.csv`, `results/filter_grid_per_image.csv`. Yaklaşık 1 dakika sürdü (paralel).
- **B = #26 `medyan 3 | adaptif b=101 o=−0.05`**: skor 0.8879. Eşdeğerler: #9, 25, 26, 28, 29, 36, 39. **Varsayılan #0 eşdeğer değil** (skor 0.8566, fark aralığı [0.024, 0.039]).
- **Seçilen F = #25 `medyan 3 | adaptif b=101 o=−0.02`** (+ watershed #28): F1@0.5 0.908 (P 0.931, R 0.887), F1@0.7 0.861, F1@0.9 0.631, MAE 7.0, toplam sapma −218 (%−4.7), 12 fazla / 26 eksik sayım.
- Adaptif eşik, Otsu'ya göre recall'u artırıyor (0.840 → 0.887). 12.8'deki sönük nesneler bu yüzden kısmen kurtuluyor olabilir; FN analizi F için tekrarlanmadı.
- **offset=0 felaket:** arka planın yarısı eşiği geçiyor; 40 kombinasyonun 12'sinde fazla sayım binlerce. Adaptif eşik negatif offset olmadan kullanılamaz (rapora yazılacak).
- **Kenar uyarıları:** B, offset ızgarasının kenarında (−0.05 en negatif değer). Medyan 3 de en küçük medyan. Ama seçilen F (o=−0.02) iç değerde ve kural sabitlendiği için genişletilmedi.
- **Sıralı ayar sınırlılığı:** watershed (#28) Gauss+Otsu ile seçildi, sonra sabit tutularak filtre/eşik seçildi. Ortak optimum olmayabilir; rapora sınırlılık olarak yazılacak.
- Gauss/medyan farkı küçük: aynı eşikte medyan 3 hafif önde (ör. b101 o−0.02: 0.8845 vs Gauss σ1 0.8793).

### 12.11 TEST KÜMESİ sonuçları [ÖLÇÜLDÜ] (2026-11-30, tek koşum)
`explore/run_test.py` → `results/test_summary.csv`, `test_per_image.csv`, `test_min_ref_area.csv`, `test_strata.csv`. n=160 (158 boş olmayan). Satırlar 12.9'daki gibi; parantezler test kümesinde bootstrap %95 aralığı (1000, seed=0). Not: özel dilimdeki F22 dosya adı eşleşmesi düzeltilip script yeniden koşuldu. Hat deterministik olduğu için özet tablo birebir aynı çıktı, değişen yalnız o dilim satırı.

| Satır | MAE | toplam sapma | r | F1@0.5 | F1@0.7 | F1@0.9 |
|---|---|---|---|---|---|---|
| **F** (medyan 3, adaptif b101 o−0.02, hmax σ1 h0.5) | **4.30** (3.51–5.18) | −394 (%−2.1) | 0.989 | **0.925** (0.918–0.932) | **0.885** (0.875–0.893) | 0.651 |
| Watershed yok | 19.93 (17.69–22.16) | −3153 (%−16.6) | 0.966 | 0.825 (0.813–0.837) | 0.757 | 0.597 |
| Filtre değişik (Gauss σ1) | 4.46 (3.64–5.36) | −472 | 0.989 | 0.923 (0.917–0.929) | 0.879 | 0.564 |
| Eşik değişik (Otsu) | 8.80 (6.83–11.53) | −1376 (%−7.3) | 0.935 | 0.892 (0.875–0.905) | 0.844 | 0.617 |
| Baseline (12.3) | 26.63 (23.56–30.21) | −4261 (%−22.5) | 0.882 | 0.777 (0.757–0.794) | 0.701 | 0.500 |

- Ayar → test tutarlı: F ayar kümesinde F1@0.5 0.908, MAE 7.0; testte 0.925, 4.3. Testte daha iyi çıkması aşırı uyum olmadığını gösteriyor (ayar kümesinde 40 görüntü, gürültülü).
- **Etki sırası:** watershed (F1@0.5 +0.100, MAE −15.6) > eşik türü (+0.033, MAE −4.5) > filtre türü (+0.002 @0.5, aralıklar örtüşüyor; ama @0.9'da 0.651 vs 0.564: medyan sınırları daha iyi koruyor).
- F hâlâ hafif eksik sayıyor: 99 eksik, 42 fazla, 19 tam. En kötü görüntüler: `A12_s7` (69 ref → 24), `I04_s9` (163 → 135), `D20_s9` (154 → 127), `O13_s3` (24 → 44, tek büyük fazla sayım). Gözle bakıldı (`results/figures/fig3_en_kotu.png`, Claude'un yorumu):
  - **A12_s7, I04_s9:** referans, kümelenmiş parlak/parçalı çekirdekleri (muhtemelen bölünen ya da apoptotik hücreler) çok sayıda küçük nesne olarak etiketliyor; hat bunları tek nesne olarak birleştiriyor. I04_s9'daki eksiğin büyük kısmı tek bir kümeden geliyor. Klasik watershed'in sınırı; 7.1'deki küçük nesnelerle aynı konu.
  - **O13_s3:** seyrek ve çok sönük bir görüntü. Adaptif eşik, geniş boş arka planda küçük gürültü lekelerini nesne sayıyor (min_area=10 bunları elemeye yetmiyor). Adaptif eşiğin bilinen zayıflığı; raporda Otsu ile ödünleşim olarak yazılmalı.
- **IoU 0.9'da F1 0.65:** nesneler bulunuyor ama sınırlar referansla piksel düzeyinde örtüşmüyor. Raporda eşik seçiminin önemini gösteren örnek.

**min_ref_area süpürmesi (F, 7.1 ikincil analiz):** 0 / 10 / 20 / 30 / 50 → F1@0.5 0.925 / 0.926 / 0.939 / 0.948 / 0.954; referans nesne sayısı 18977 → 17945. Küçük nesneleri dışlamak sonucu yaklaşık 3 puan iyileştiriyor; ana sonuç tam referansla (0) raporlanır.

**Zorluk dilimleri (F):**
- Yoğunluk: seyrek (0–104) F1@0.5 0.923, MAE 3.7; orta (104–140) 0.939, 4.2; yoğun (140–231) 0.916, 5.0. Yoğun görüntülerde eksik sayım en fazla (−190).
- Parlaklık (p99): sönük 0.919 / orta 0.924 / parlak 0.931, MAE 4.1–4.6. Görüntü başına normalizasyon parlaklık farkını büyük ölçüde gideriyor.
- 2 boş görüntü: 0 sahte nesne.
- **Doygun görüntüler:** F22_s6_w1F4C7ADE4 152 → 149 (F1@0.5 0.910; eski bölmede baseline 152'den 2'sini bulmuştu, adaptif eşik bu artefaktı çözüyor). L11_s4 169 → 166 (0.860).

### 12.12 Kalan işler
- Arayüz (ekip arkadaşı, masaüstü, `FINAL_PARAMS`).
- ~~Rapor için şekiller~~: `explore/make_figures.py` → `results/figures/` (fig1 hat adımları, fig2 watershed var/yok, fig3 en kötü görüntüler, fig4 test özeti, fig5 min_ref_area).
- Rapor ve sunum metni.
- BBBC005 bulanıklık deneyi (isteğe bağlı, 4.2).
