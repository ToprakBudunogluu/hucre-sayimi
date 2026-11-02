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
- **Dil / araçlar:** Python, NumPy, SciPy, scikit-image, OpenCV, Matplotlib, pandas, tifffile, Streamlit (arayüz için, [ÖNERİ])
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
- **[KARAR] Arayüz gerekli** (hoca istedi).

## 6. Öneriler (henüz onaylanmadı)

- **Hat tasarımı:** Tek bir saf fonksiyon: `pipeline(image, params) -> (label_matrix, count)`. Parametreler bir sözlük. Arayüz ve deney scriptleri sadece bunu çağırır. İki veri seti sadece parametre sözlüğü bakımından ayrışacaksa sınıf hiyerarşisine (OOP kalıtım) gerek olmayabilir.
- **Ayar / test ayrımı:** Parametreleri ~40 görüntüde ayarla, sonucu geri kalan ~160'ta raporla. Ön rapora yazmadık ama aynı görüntülerde hem ayar hem raporlama yapmak savunulamaz.
- **IoU eşikleri:** 0.5, 0.7 ve 0.9'da raporla (0.5 yaygın ama tek "standart" değil). Sadece BBBC039 için.
- **Sonuç kaydı:** Görüntü başına sonuçları pandas tablosuna ekleyip **CSV**'ye yaz. Veri küçük (BBBC039 toplamı ~78 MB), bellek taşması gerçek bir risk değil; batch/JSON mekanizması gereksiz karmaşıklık.
- **Arayüz:** Streamlit (hızlı, tarayıcıda yerel çalışır). **Önce hocaya sorulacak:** tarayıcıda açılan yerel arayüz kabul mü, yoksa masaüstü penceresi / .exe mi bekleniyor? Cevap ikincisiyse Tkinter/PySide6. Girdiler `st.form` ile "Çalıştır" butonuna bağlanabilir. Çıktı: orijinal, filtreli, ikili, etiketli sonuç yan yana; bulunan sayı; referans varsa hata.
- **Watershed marker'ları:** Uzaklık haritasını Gauss ile yumuşat; `peak_local_max` (`min_distance` ile) ve `h_maxima` yöntemlerini ayar kümesinde karşılaştır. Aşırı bölme (bir çekirdeğe birden fazla marker) en bilinen tuzak.
- **Alan filtresi:** Sabit piksel eşiği yerine, çok küçük gürültüleri attıktan sonra kalan nesnelerin **medyan alanına göre** göreli eşik. Tuzakları: birleşmiş büyük blob'lar medyanı şişirir, az hücreli görüntülerde medyan kararsız, gerçek küçük çekirdekler "gürültü" sanılıp atılabilir. Ayar kümesinde denenmeli.
- **Parametre ızgarası:** Önceden küçük bir ızgara tanımla (ör. medyan çekirdeği 3/5/7, Gauss sigma 1/2, Otsu vs adaptif blok boyutları) ve hepsini koştur; "karar" yerine deney konusu olsun.

## 7. Açık sorular / dikkat edilecek tuzaklar

1. **~~Küçük iç nesneler (1005 adet < 30 piksel)~~ — ÇÖZÜLDÜ.** Bunlar `decode` hatası değil, referansta bilerek etiketlenmiş gerçek küçük nesneler. Kaynak: `explore/check_small_objects.py`.
   - [ÖLÇÜLDÜ] `connectivity=1` / `2` farkı yalnızca 2 nesne (23.617 / 23.615); `decode` çekirdekleri bölmüyor.
   - [ÖLÇÜLDÜ] Rastgele 20 yakın çekimin (seed=0) hepsinde floresan görüntüde karşılık gelen küçük parlak bir leke var.
   - [ÖLÇÜLDÜ] 1005 küçük iç nesnenin 526'sı başka bir etikete temas ediyor (8-komşuluk), 479'u yalnız.
   - [ÖLÇÜLDÜ] Alan çoğunlukla 10-30 piksel; sadece 56 tanesi < 10 piksel.
   - Ekip kararı henüz yok. **[ÖNERİ]** Ana sonuç tam referansla (küçük nesneler dahil) raporlansın; ikincil olarak `min_ref_area` süpürmesi (referanstan belirli alanın altındaki nesneleri çıkararak) sonucun bu eşiğe duyarlılığı gösterilsin.
2. **Boş görüntüler:** Otsu her histogramı ikiye böler. Boş bir görüntüde gürültüyü "hücre" diye keser ve onlarca sahte nesne üretir. Eşiklemeden önce **"bu görüntüde sinyal var mı"** kontrolü şart (ör. p99 ile arka plan seviyesi karşılaştırması). Ayrıca referans sayısı 0 olan görüntüde yüzdesel hata sıfıra bölünür; metriği buna göre yaz.
3. **Normalizasyon yöntemi:** Görüntü başına yapılmalı (hücre parlaklığı 12 kat değişiyor) ama yöntem (min-max, yüzdelik kırpma vb.) henüz seçilmedi.
4. **Maske çözme doğrulaması:** Toplam sayının "yaklaşık 23.000" ile uyuşması yeterli kanıt değil. Birkaç görüntüde etiketli sonucu gözle kontrol etmek faydalı.
5. **Arayüz formatı:** Hocaya sorulmadı.
6. **Git:** Bkz. 9.

## 8. Mevcut repo yapısı

```
hucre-sayimi/
├── src/
│   └── data_utils.py      # find(folder, *patterns), decode(mask) -> etiket matrisi
├── explore/               # tek seferlik keşif scriptleri (pipeline'a girmez)
│   ├── inspect_data.py    # veri okuma, maske çözme, genel istatistik, önizleme
│   ├── inspect2.py        # kenar / küçük nesne / boş görüntü / parlaklık analizi
│   └── check_small_objects.py  # küçük iç nesneler: connectivity 1/2, temas, yakın çekimler (results/small_objects/)
├── data/                  # Git'te yok
├── results/               # Git'te yok (preview.png burada üretilir)
├── requirements.txt
├── .gitignore
└── CONTEXT.md
```

- Scriptleri **proje kökünden** çalıştırın (`python explore/inspect2.py`); veri yolları köke göre.
- `explore/inspect2.py`, `data_utils`'i içe aktarabilmek için dosyanın başında `import sys; sys.path.insert(0, "src")` satırlarına ihtiyaç duyar. Yoksa ekleyin.
- Henüz **yazılmamış** olanlar: `pipeline.py`, `evaluate.py`, arayüz, deney scriptleri.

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