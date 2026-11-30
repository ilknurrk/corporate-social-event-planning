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

## Depo içeriği

| Dosya | İçerik |
| --- | --- |
| `veri_uret.py` | 384 test probleminin üretimi (set numarası = tohum) |
| `csep_normalize.py` | Amaçların analitik normalizasyon sınırları |
| `gurobi_milp.py` | MILP modeli (Gurobi; 3600 sn, %1 optimallik aralığı) |
| `csep_cekirdek.py` | Ortak çekirdek: veri okuma, katılımcı atama prosedürü, MA ve ALNS |
| `ablasyon.py` | Ablasyon çalışması (16 problem × 10 tohum) |
| `taguchi.py` | Taguchi L9 parametre ayarı (16 problem × 10 tohum) |
| `deney_384.py` | Ana karşılaştırma (384 problem × 30 tohum × 2 yöntem) |
| `duyarlilik.py` | Duyarlılık analizi (amaç ağırlıkları, bütçe, geçmiş puanlar, asgari katılım oranı) |
| `csep_cekirdek_duyarlilik.py` | Duyarlılık analizi için çekirdek kopyası (α ve amaç ağırlıkları ayarlanabilir) |
| `Normalizasyon_Analitik_Sinirlar_Set_1_384.xlsx` | Normalizasyon sınırları (betiklerin kullandığı dosya) |

## Kurulum

Python 3.10 ile test edilmiştir.

```
pip install -r requirements.txt
```

`gurobi_milp.py` için ayrıca `gurobipy` ve geçerli bir Gurobi lisansı gerekir. Meta-sezgisel yöntemler Gurobi gerektirmez.

## Sonuçları yeniden üretme

Tüm dosyalar aynı klasörde bulunmalıdır; komutlar deponun ana klasöründen çalıştırılır.

1. **Test problemleri:** `python veri_uret.py` komutu 384 problemi `data/raw/` klasörüne üretir. Her problem kendi set numarasıyla tohumlandığından tezde kullanılan problemler birebir yeniden elde edilir.
2. **Normalizasyon sınırları:** `python csep_normalize.py` komutu `Normalizasyon_Analitik_Sinirlar_Set_1_384.xlsx` dosyasını üretir. Aynı dosya depoda hazır olarak da bulunmaktadır.
3. **Matematiksel model:** `python gurobi_milp.py`
4. **Ablasyon çalışması:** `python ablasyon.py`
5. **Parametre ayarı:** `python taguchi.py`
6. **Ana karşılaştırma:** `python deney_384.py`
7. **Duyarlılık analizi:** `python duyarlilik.py`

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
| `gurobi_sonuclari_384.csv` | 384 problemin Gurobi sonuçları (amaç değeri, üst sınır, optimallik aralığı, süre, takvim) |
| `normalizasyon_sinirlari_384.csv` | Amaçların analitik alt ve üst sınırları |
| `ablasyon_ham.csv` | Ablasyon çalışmasının ham sonuçları |
| `taguchi_ham.csv` | Taguchi deneylerinin ham sonuçları |
| `deney384_ham.csv` | Ana karşılaştırmanın ham sonuçları (23 040 koşu) |
| `duyarlilik_ham.csv` | Duyarlılık analizinin ham sonuçları (15 senaryo, 1200 koşu) |

## Başlıca sonuçlar

- Gurobi, 384 problemin 274’ünü bir saat içinde %1 optimallik aralığında çözmüş, 110 problemde süre sınırına ulaşmıştır. Zorluğu en çok planlama ufku belirlemektedir.
- ALNS, Gurobi’nin çözümünün ortalama %1,79, MA %2,20 gerisinde kalmıştır. Gurobi’nin %1 aralığa ulaştığı problemlerde ALNS’nin medyan farkı %0,19’dur.
- Ortalama çözüm süresi ALNS’de 27,4, MA’da 24,0 saniye, Gurobi’de 1307 saniyedir.
- ALNS, MA’dan istatistiksel olarak anlamlı ölçüde daha iyi ve daha tutarlıdır (Wilcoxon, p < 0,001).
- Duyarlılık analizine göre adalet amacı tamamen çıkarıldığında toplam katılım ve memnuniyet %1,5’ten az artarken en düşük kümülatif puan yirmi kattan fazla düşmektedir.

## Deney ortamı

Intel Xeon E5-1650 v2 (3,50 GHz, 6 çekirdek/12 iş parçacığı), 32 GB DDR3, 64 bit Windows 10, Python 3.10.11, Gurobi 13.0.2.

## Atıf

Kuru, İ. R. (2026). *Kurumsal sosyal etkinlik planlaması: Katılımı ve adaleti maksimize etmeye yönelik bir optimizasyon çerçevesi* [Yüksek lisans tezi]. Eskişehir Teknik Üniversitesi.

## Lisans

Bu depo [MIT Lisansı](LICENSE) ile paylaşılmaktadır.

---

### English summary

This repository contains the code, the instance generator and the experimental results of the master’s thesis *Corporate Social Event Planning: An Optimization Framework for Maximizing Participation and Fairness* (Eskişehir Technical University). A company decides which social events to schedule on which days and which employees attend each event under a limited budget, maximizing a normalized weighted sum of total participation, total satisfaction and fairness (the minimum cumulative satisfaction score). The problem is solved with a mixed-integer linear programming model (Gurobi), a genetic-algorithm-based memetic algorithm and an adaptive large neighborhood search. All 384 test instances can be regenerated exactly with `veri_uret.py`.
