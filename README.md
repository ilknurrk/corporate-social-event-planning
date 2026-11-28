# Kurumsal Sosyal Etkinlik Planlaması: Katılımı ve Adaleti Maksimize Etmeye Yönelik Bir Optimizasyon Çerçevesi

*Corporate Social Event Planning: An Optimization Framework for Maximizing Participation and Fairness*

Bu depo, Eskişehir Teknik Üniversitesi Lisansüstü Eğitim Enstitüsü, Endüstri Mühendisliği Anabilim Dalı’nda hazırlanan yüksek lisans tezinin kodlarını, test problemlerinin üretim programını ve deney sonuçlarını içermektedir.

- **Yazar:** İlknur Rabia Kuru (ORCID: 0009-0008-4127-7918)
- **Danışman:** Dr. Öğr. Üyesi Zeliha Ergül Aydın

## Problem

Kurumsal sosyal etkinlik planlama probleminde bir kurum, sınırlı bir bütçeyle hangi etkinlikleri hangi günlerde düzenleyeceğine ve hangi çalışanın hangi etkinliğe katılacağına karar verir. Üç amaç birlikte ele alınır: toplam katılım, toplam memnuniyet ve adalet (çalışanların geçmiş dönemlerle birlikte kümülatif memnuniyet puanlarının en küçüğünün en büyüklenmesi). Amaçlar analitik sınırlarla normalize edilerek eşit ağırlıklı tek bir amaç fonksiyonunda birleştirilir.

## Yöntemler

- **Karma tamsayılı doğrusal programlama modeli** (Gurobi ile çözülür)
- **Genetik algoritma tabanlı memetik algoritma (MA)**
- **Uyarlamalı geniş komşuluk araması (ALNS)**

İki meta-sezgisel yöntem aynı çözüm temsilini (takvim vektörü) ve aynı katılımcı atama prosedürünü (kod çözücü) paylaşır.

## Depo yapısı

```
veri_uretimi/veri_uret.py         384 test probleminin üretimi (set numarası = tohum)
normalizasyon/csep_normalize.py   Amaçların analitik normalizasyon sınırları
model/gurobi_milp.py              MILP modeli (Gurobi; 3600 sn, %1 optimallik aralığı)
sezgisel/csep_cekirdek.py         Ortak çekirdek: veri okuma, atama prosedürü, MA, ALNS
sezgisel/ablasyon.py              Ablasyon çalışması (16 problem x 10 tohum)
sezgisel/taguchi.py               Taguchi L9 parametre ayarı (16 problem x 10 tohum)
sezgisel/deney_384.py             Ana karşılaştırma (384 problem x 30 tohum x 2 yöntem)
sonuclar/                         Gurobi sonuçları, normalizasyon sınırları ve deneylerin ham sonuçları
```

## Kurulum

Python 3.10 ile test edilmiştir.

```
pip install -r requirements.txt
```

`model/gurobi_milp.py` için ayrıca `gurobipy` ve geçerli bir Gurobi lisansı gerekir. Meta-sezgisel yöntemler Gurobi gerektirmez.

## Sonuçları yeniden üretme

Tüm komutlar deponun kök klasöründen çalıştırılır.

1. **Test problemleri:** `python veri_uretimi/veri_uret.py` komutu 384 problemi `data/raw/` klasörüne üretir. Her problem kendi set numarasıyla tohumlandığından tezde kullanılan problemler birebir yeniden elde edilir.
2. **Normalizasyon sınırları:** `python normalizasyon/csep_normalize.py` komutu `Normalizasyon_Analitik_Sinirlar_Set_1_384.xlsx` dosyasını üretir. Aynı dosya `sonuclar/` klasöründe de hazır olarak bulunmaktadır; kök klasöre kopyalanarak da kullanılabilir.
3. **Matematiksel model:** `python model/gurobi_milp.py`
4. **Ablasyon çalışması:** `python sezgisel/ablasyon.py`
5. **Parametre ayarı:** `python sezgisel/taguchi.py`
6. **Ana karşılaştırma:** `python sezgisel/deney_384.py`

Meta-sezgisel betikler önce `HIZLI_TEST = True` ile kısa bir denemeyle çalıştırılabilir. Koşular paralel yürütülür (`ISCI_SAYISI`), sonuçlar her koşudan sonra kaydedilir ve yarıda kalan bir deney yeniden başlatıldığında tamamlanmış koşular atlanır. Her koşu sabit bir tohumla başlatıldığından sonuçlar birebir yeniden üretilebilir.

## Kesin parametreler

| Yöntem | Yapılandırma ve parametreler |
| --- | --- |
| MA | Takas yerel araması; μ = 100, G = 15, Pc = 0,80, Pm = 0,10 |
| ALNS | Yıkım: rastgele ve en kötü; onarım: Dantzig ve rastgele; n = 800, k = 3, θ₀ = 0,05; γ = 0,995; σ = (3, 2, 1); λ = 0,8; güncelleme dönemi 20 iterasyon |

Operatör seçimi ablasyon çalışmasıyla, parametre değerleri Taguchi deney tasarımıyla belirlenmiştir.

## Sonuç dosyaları

| Dosya | İçerik |
| --- | --- |
| `sonuclar/gurobi_sonuclari_384.csv` | 384 problemin Gurobi sonuçları (amaç değeri, üst sınır, optimallik aralığı, süre, takvim) |
| `sonuclar/normalizasyon_sinirlari_384.csv` | Amaçların analitik alt ve üst sınırları |
| `sonuclar/ablasyon_ham.csv` | Ablasyon çalışmasının ham sonuçları |
| `sonuclar/taguchi_ham.csv` | Taguchi deneylerinin ham sonuçları |

## Deney ortamı

Intel Xeon E5-1650 v2 (3,50 GHz, 6 çekirdek/12 iş parçacığı), 32 GB DDR3, 64 bit Windows 10, Python 3.10.11, Gurobi 13.0.2.

## Atıf

Kuru, İ. R. (2026). *Kurumsal sosyal etkinlik planlaması: Katılımı ve adaleti maksimize etmeye yönelik bir optimizasyon çerçevesi* [Yüksek lisans tezi]. Eskişehir Teknik Üniversitesi.

## Lisans

Bu depo [MIT Lisansı](LICENSE) ile paylaşılmaktadır.

---

### English summary

This repository contains the code, the instance generator and the experimental results of the master’s thesis *Corporate Social Event Planning: An Optimization Framework for Maximizing Participation and Fairness* (Eskişehir Technical University). A company decides which social events to schedule on which days and which employees attend each event under a limited budget, maximizing a normalized weighted sum of total participation, total satisfaction and fairness (the minimum cumulative satisfaction score). The problem is solved with a mixed-integer linear programming model (Gurobi), a genetic-algorithm-based memetic algorithm and an adaptive large neighborhood search. All 384 test instances can be regenerated exactly with `veri_uretimi/veri_uret.py`.
