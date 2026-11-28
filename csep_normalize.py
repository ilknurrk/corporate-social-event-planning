# -*- coding: utf-8 -*-
"""
NORMALIZASYON SINIRLARI - SOLVER BAGIMSIZ / ANALITIK
- data raw 384 sets veya zip içindeki dosyaları otomatik tespit eder.
- Gurobi gerektirmez, analitik üst ve alt sınırları (L, U) üretir.
"""

from pathlib import Path
import re
import zipfile
import pandas as pd

# ============================================================
# AYARLAR
# ============================================================

KLASOR = Path(".")
SET_BASLANGIC = 1
SET_BITIS = 384

CIKTI = f"Normalizasyon_Analitik_Sinirlar_Set_{SET_BASLANGIC}_{SET_BITIS}.xlsx"


# ============================================================
# YARDIMCI FONKSIYONLAR
# ============================================================

def set_no_bul(dosya_yolu):
    """Dosya adindan Set numarasini ayıklar."""
    eslesme = re.search(r"Set_(\d+)_", dosya_yolu.name)
    if eslesme:
        return int(eslesme.group(1))
    return None


def zip_kontrol_ve_ac():
    """Eğer klasör boşsa veya yoksa zip arşivini otomatik dışarı çıkarır."""
    zip_dosyasi = Path("data_raw_384_sets.zip")
    hedef_klasor = Path("data raw 384 sets")

    if zip_dosyasi.exists():
        # Klasör yoksa veya içi boşsa zip'i aç
        if not hedef_klasor.exists() or not any(hedef_klasor.iterdir()):
            print(">>> Zip dosyası bulundu, 'data raw 384 sets' klasörüne açılıyor...")
            with zipfile.ZipFile(zip_dosyasi, 'r') as zip_ref:
                zip_ref.extractall(hedef_klasor)
            print(">>> Çıkarma işlemi tamamlandı.")


def dosyalari_bul():
    """PyCharm projesindeki tüm olası yollardan Excel dosyalarını bulur."""
    zip_kontrol_ve_ac()

    # Taranacak olası tüm dizin varyasyonları
    arama_yollari = [
        KLASOR,
        KLASOR / "data raw 384 sets",
        KLASOR / "data_raw_384_sets",
        KLASOR / "data" / "raw"
    ]

    dosyalar = []
    bulunan_numaralar = set()

    for yol in arama_yollari:
        if yol.exists():
            # Hem klasörün içini hem de varsa alt klasörlerini tara
            for dosya in yol.glob("**/Set_*.xlsx"):
                # Çıktı dosyasını veya geçici dosyaları hariç tut
                if "Normalizasyon" in dosya.name or dosya.name.startswith("~$"):
                    continue

                no = set_no_bul(dosya)
                if no is not None and SET_BASLANGIC <= no <= SET_BITIS:
                    if no not in bulunan_numaralar:
                        dosyalar.append((no, dosya))
                        bulunan_numaralar.add(no)

    dosyalar.sort(key=lambda x: x[0])

    if len(dosyalar) == 0:
        raise FileNotFoundError(
            f"Proje dizininde Set_{SET_BASLANGIC} ile Set_{SET_BITIS} arasinda Excel dosyasi bulunamadi.\n"
            f"Lutfen 'data raw 384 sets' klasörünün içinde dosyaların olduğunu teyit edin."
        )

    return dosyalar


def yuvarla(v):
    if v is None:
        return None
    return round(float(v), 4)


# ============================================================
# FRACTIONAL KNAPSACK UPPER BOUND
# ============================================================

def fractional_knapsack_upper_bound(items, budget):
    """Solver gerektirmeyen fractional knapsack upper bound."""
    if budget <= 0 or len(items) == 0:
        return 0.0

    sifir_maliyetli = []
    pozitif_maliyetli = []

    for value, cost in items:
        value = float(value)
        cost = float(cost)

        if cost < 0:
            raise ValueError("Maliyetler negatif olamaz.")

        if cost == 0:
            sifir_maliyetli.append((value, cost))
        else:
            pozitif_maliyetli.append((value, cost))

    toplam_deger = sum(value for value, _ in sifir_maliyetli if value > 0)
    pozitif_maliyetli.sort(key=lambda x: x[0] / x[1], reverse=True)

    kalan_butce = float(budget)

    for value, cost in pozitif_maliyetli:
        if kalan_butce <= 0:
            break

        if cost <= kalan_butce:
            toplam_deger += value
            kalan_butce -= cost
        else:
            oran = kalan_butce / cost
            toplam_deger += oran * value
            kalan_butce = 0.0

    return toplam_deger


# ============================================================
# KATILIM UPPER BOUND (FIZIKSEL TAVAN KILITLI)
# ============================================================

def katilim_upper_bound(uygun_ciftler, c, budget, n_person, n_activity, n_days):
    """U1 hesaplar."""
    maliyetler = [float(c[j]) for _, j in uygun_ciftler]
    maliyetler.sort()

    toplam_maliyet = 0.0
    greedy_katilim = 0

    for maliyet in maliyetler:
        if toplam_maliyet + maliyet <= budget + 1e-9:
            toplam_maliyet += maliyet
            greedy_katilim += 1
        else:
            break

    fiziksel_tavan = n_person * min(n_days, n_activity)
    U1 = min(greedy_katilim, len(uygun_ciftler), fiziksel_tavan)

    return float(U1)


# ============================================================
# ANA HESAPLAMA
# ============================================================

def sinirlari_hesapla(file_path, set_no):
    xls = pd.ExcelFile(file_path)

    df_ozet = pd.read_excel(xls, "Ozet")
    df_p = pd.read_excel(xls, "Ilgi_Puanlari", index_col=0)
    df_h = pd.read_excel(xls, "Personel_H", index_col=0)
    df_c = pd.read_excel(xls, "Maliyet_C", index_col=0)
    df_d = pd.read_excel(xls, "Uygunluk_D", index_col=0)
    df_b = pd.read_excel(xls, "Etkinlik_B", index_col=0)

    I = df_h.index.tolist()
    J = df_c.index.tolist()
    T = df_d.columns.tolist()

    budget_limit = float(df_ozet["budget"].iloc[0])

    h = df_h["Gecmis_Puan"].to_dict()
    c = df_c["Maliyet"].to_dict()
    p = df_p.stack().to_dict()
    d = df_d.stack().to_dict()
    b = df_b.stack().to_dict()

    q = {}
    for i in I:
        for j in J:
            ortak_uygunluk = any(d[i, t] == 1 and b[j, t] == 1 for t in T)
            q[i, j] = 1 if ortak_uygunluk else 0

    uygun_ciftler = [(i, j) for i in I for j in J if q[i, j] == 1]

    # Alt sınırlar
    L1 = 0.0
    L2 = 0.0
    L3 = float(min(h.values()))

    # U1 Katılım
    U1 = katilim_upper_bound(
        uygun_ciftler=uygun_ciftler,
        c=c,
        budget=budget_limit,
        n_person=len(I),
        n_activity=len(J),
        n_days=len(T),
    )

    # U2 Memnuniyet
    memnuniyet_items = [(float(p[i, j]), float(c[j])) for i, j in uygun_ciftler]
    U2 = fractional_knapsack_upper_bound(items=memnuniyet_items, budget=budget_limit)

    # U3 Adalet
    personel_ust_sinirlar = {}
    for i in I:
        personel_items = [(float(p[i, j]), float(c[j])) for j in J if q[i, j] == 1]
        ek_puan_ub = fractional_knapsack_upper_bound(items=personel_items, budget=budget_limit)
        personel_ust_sinirlar[i] = float(h[i]) + ek_puan_ub

    U3_person = min(personel_ust_sinirlar.values())
    U3_average = (sum(float(h[i]) for i in I) + U2) / len(I)
    U3 = min(U3_person, U3_average)

    return {
        "Set No": set_no,
        "Problem": file_path.name,
        "N": len(I),
        "J": len(J),
        "T": len(T),
        "Budget": budget_limit,
        "Toplam Katilim (L)": yuvarla(L1),
        "Toplam Katilim (U)": yuvarla(U1),
        "Toplam Katilim Status": "ANALYTIC_BOUND",
        "Toplam Memnuniyet (L)": yuvarla(L2),
        "Toplam Memnuniyet (U)": yuvarla(U2),
        "Toplam Memnuniyet Status": "ANALYTIC_BOUND",
        "Adalet rmin (L)": yuvarla(L3),
        "Adalet rmin (U)": yuvarla(U3),
        "Adalet Status": "ANALYTIC_BOUND",
        "Adalet U Person": yuvarla(U3_person),
        "Adalet U Average": yuvarla(U3_average),
        "Fiziksel Tavan (|I|*min(|T|,|J|))": len(I) * min(len(T), len(J)),
        "Uygun (i,j) Cifti": len(uygun_ciftler),
        "Hata": "",
    }


# ============================================================
# ANA AKIS
# ============================================================

if __name__ == "__main__":
    dosyalar = dosyalari_bul()
    print(f"\n[+] Toplam {len(dosyalar)} veri seti bulundu. Analitik sınırlar hesaplanıyor...")

    tum_sonuclar = []

    for no, dosya in dosyalar:
        try:
            satir = sinirlari_hesapla(dosya, no)
            tum_sonuclar.append(satir)
            print(
                f"[{no}] {dosya.name} -> U1={satir['Toplam Katilim (U)']}, U2={satir['Toplam Memnuniyet (U)']}, U3={satir['Adalet rmin (U)']}")
        except Exception as e:
            print(f"[{no}] HATA: {dosya.name} -> {e}")
            tum_sonuclar.append({
                "Set No": no,
                "Problem": dosya.name,
                "Hata": str(e),
            })

    df = pd.DataFrame(tum_sonuclar)
    df.to_excel(CIKTI, sheet_name="Sinirlar", index=False)

    print("\n" + "=" * 50)
    print(f"[+] Normalizasyon dosyası hazır: {CIKTI}")
    print("=" * 50)