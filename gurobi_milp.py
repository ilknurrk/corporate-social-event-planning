# -*- coding: utf-8 -*-
"""
gurobi_milp.py — Kurumsal sosyal etkinlik planlaması MILP modeli (Gurobi)
Ayarlar: süre sınırı 3600 sn; optimallik aralığı (MIPGap = %0,01) dahil diğer parametreler Gurobi varsayılanı.
Gereksinim: gurobipy ve geçerli bir Gurobi lisansı.
"""

import pandas as pd
import gurobipy as gp
from gurobipy import GRB
import math
import re
from pathlib import Path

# =========================
# AYARLAR
# =========================

KLASOR = Path(".")
SET_BASLANGIC, SET_BITIS = 1, 384
HEDEF_SETLER = list(range(SET_BASLANGIC, SET_BITIS + 1))

NORMALIZASYON_DOSYASI = "Normalizasyon_Analitik_Sinirlar_Set_1_384.xlsx"
CIKTI_DOSYASI = f"Gurobi_MILP_Sonuclari_{SET_BASLANGIC}-{SET_BITIS}.xlsx"

# Ağırlıklar
w1, w2, w3 = 1/3, 1/3, 1/3

# Gurobi ayarları
TIME_LIMIT = 3600
MIP_GAP = None          # None: Gurobi'nin varsayılan optimallik aralığı (%0,01)
OUTPUT_FLAG = 1


# =========================
# YARDIMCI FONKSİYONLAR
# =========================

def set_no_bul(dosya_yolu):
    """Dosya adından Set numarasını bulur. Örnek: Set_200_N500_J..._az_orta.xlsx -> 200"""
    eslesme = re.match(r"^Set_(\d+)_", dosya_yolu.name)
    if eslesme:
        return int(eslesme.group(1))
    return None


def dosyalari_bul():
    """Belirtilen hedef set numaralarına ait Excel dosyalarını bulur."""
    dosyalar = []
    arama_yollari = [KLASOR, KLASOR / "data" / "raw", KLASOR / "data raw 384 sets", KLASOR / "data_raw_384_sets"]
    bulunan_nolar = set()
    for yol in arama_yollari:
        if yol.exists():
            for dosya in yol.glob("**/Set_*.xlsx"):
                no = set_no_bul(dosya)
                if no in HEDEF_SETLER and no not in bulunan_nolar:
                    dosyalar.append((no, dosya))
                    bulunan_nolar.add(no)
    dosyalar.sort(key=lambda x: x[0])
    if len(dosyalar) == 0:
        raise FileNotFoundError(f"Set {SET_BASLANGIC}-{SET_BITIS} aralığında Excel dosyası bulunamadı.")
    return dosyalar


def durum_adi(status):
    durumlar = {
        GRB.OPTIMAL: "OPTIMAL",
        GRB.INFEASIBLE: "INFEASIBLE",
        GRB.INF_OR_UNBD: "INF_OR_UNBD",
        GRB.UNBOUNDED: "UNBOUNDED",
        GRB.TIME_LIMIT: "TIME_LIMIT",
        GRB.INTERRUPTED: "INTERRUPTED",
        GRB.SUBOPTIMAL: "SUBOPTIMAL",
        GRB.NUMERIC: "NUMERIC"
    }
    return durumlar.get(status, f"STATUS_{status}")


def normalizasyon_degerlerini_al(file_path, df_norm):
    problem_adi = Path(file_path).name
    satirlar = df_norm[df_norm["Problem_base"] == problem_adi]
    if satirlar.empty:
        raise ValueError(f"{problem_adi} için normalizasyon sınırları Excel'de bulunamadı.")
    satir = satirlar.iloc[0]
    L_kat = float(satir["Toplam Katilim (L)"]); U_kat = float(satir["Toplam Katilim (U)"])
    L_mem = float(satir["Toplam Memnuniyet (L)"]); U_mem = float(satir["Toplam Memnuniyet (U)"])
    L_ada = float(satir["Adalet rmin (L)"]); U_ada = float(satir["Adalet rmin (U)"])
    return L_kat, U_kat, L_mem, U_mem, L_ada, U_ada


def normalize_et(expr, L, U, isim):
    aralik = U - L
    if abs(aralik) < 1e-9:
        print(f"UYARI: {isim} için U-L=0. Bu amaç normalize edilmeden 0 kabul edildi.")
        return 0
    return (expr - L) / aralik


# =========================
# TEK PROBLEM ÇÖZME FONKSİYONU
# =========================

def problemi_coz(file_path, set_no, df_norm):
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
    budget_limit = int(df_ozet["budget"].iloc[0])
    h = df_h["Gecmis_Puan"].to_dict()
    c = df_c["Maliyet"].to_dict()
    p = df_p.stack().to_dict()
    d = df_d.stack().to_dict()
    b = df_b.stack().to_dict()

    model = gp.Model("SosyalEtkinlikPlanlama")
    model.Params.OutputFlag = OUTPUT_FLAG
    if TIME_LIMIT is not None:
        model.Params.TimeLimit = TIME_LIMIT
    if MIP_GAP is not None:
        model.Params.MIPGap = MIP_GAP

    # Karar değişkenleri
    x = model.addVars(I, J, vtype=GRB.BINARY, name="x")
    s = model.addVars(J, T, vtype=GRB.BINARY, name="s")
    g = model.addVars(I, vtype=GRB.CONTINUOUS, name="g")
    rmin = model.addVar(lb=0, vtype=GRB.CONTINUOUS, name="rmin")
    y = model.addVars(J, vtype=GRB.BINARY, name="y")

    # Kısıtlar
    model.addConstr(gp.quicksum(x[i, j] * c[j] for i in I for j in J) <= budget_limit, name="butce_kisiti")
    model.addConstrs((s[j, t] <= b[j, t] for j in J for t in T), name="etkinlik_zaman_uygunluk")
    model.addConstrs((gp.quicksum(s[j, t] for t in T) == y[j] for j in J), name="atama_secim_baglantisi")
    model.addConstrs((x[i, j] <= gp.quicksum(s[j, t] * d[i, t] for t in T) for i in I for j in J),
                     name="katilim_aktivasyonu")
    model.addConstrs((gp.quicksum(s[j, t] for j in J) <= 1 for t in T), name="zaman_dilimi_tek_etkinlik")
    model.addConstrs((g[i] == h[i] + gp.quicksum(p[i, j] * x[i, j] for j in J) for i in I), name="kumulatif_puan")
    min_katilim = math.ceil(0.2 * len(I))
    model.addConstrs((gp.quicksum(x[i, j] for i in I) >= min_katilim * y[j] for j in J), name="yuzde_20_kurali")
    model.addConstrs((rmin <= g[i] for i in I), name="adalet_kosulu")
    model.addConstrs((x[i, j] <= y[j] for i in I for j in J), name="etkinlik_katilim_baglantisi")

    # Amaç fonksiyonları ve normalizasyon
    f1_katilim = gp.quicksum(x[i, j] for i in I for j in J)
    f2_memnuniyet = gp.quicksum(p[i, j] * x[i, j] for i in I for j in J)
    f3_adalet = rmin
    L_kat, U_kat, L_mem, U_mem, L_ada, U_ada = normalizasyon_degerlerini_al(file_path, df_norm)
    model.setObjective(w1 * normalize_et(f1_katilim, L_kat, U_kat, "Katilim") +
                       w2 * normalize_et(f2_memnuniyet, L_mem, U_mem, "Memnuniyet") +
                       w3 * normalize_et(f3_adalet, L_ada, U_ada, "Adalet"), GRB.MAXIMIZE)
    model.optimize()

    status = durum_adi(model.Status)
    if model.SolCount > 0:
        toplam_kat = sum(x[i, j].X for i in I for j in J)
        toplam_mem = sum(p[i, j] * x[i, j].X for i in I for j in J)
        toplam_mal = sum(x[i, j].X * c[j] for i in I for j in J)
        planlanan = sum(y[j].X for j in J)
        obj_skor = model.ObjVal; rmin_deger = rmin.X; gap = model.MIPGap if model.IsMIP else None
        secilen = [j for j in J if y[j].X > 0.5]
        takvim = []
        for t in T:
            for j in J:
                if s[j, t].X > 0.5:
                    takvim.append(f"{t}:{j}({sum(1 for i in I if x[i, j].X > 0.5)} kisi)")
        takvim = " ; ".join(takvim)
    else:
        toplam_kat = toplam_mem = toplam_mal = planlanan = obj_skor = rmin_deger = gap = None
        secilen, takvim = [], ""

    return {
        "Set No": set_no, "Veri Seti": file_path.name, "N": len(I), "J": len(J), "T": len(T), "Budget": budget_limit,
        "w1 (Katılım)": w1, "w2 (Memnuniyet)": w2, "w3 (Adalet)": w3,
        "Obj Skor": round(obj_skor, 4) if obj_skor is not None else None,
        "Planlanan Etkinlik": int(round(planlanan)) if planlanan is not None else None,
        "Toplam Katılım": int(round(toplam_kat)) if toplam_kat is not None else None,
        "Toplam Memnuniyet": round(toplam_mem, 2) if toplam_mem is not None else None,
        "Adalet (Rmin)": round(rmin_deger, 2) if rmin_deger is not None else None,
        "Harcanan Bütçe": round(toplam_mal, 2) if toplam_mal is not None else None,
        "Süre (sn)": round(model.Runtime, 4), "Gap": gap,
        "Best Bound": round(model.ObjBound, 4) if model.IsMIP else None,
        "Durum": status, "Seçilen Etkinlikler": ", ".join(secilen), "Takvim Özeti": takvim, "Hata": "",
    }


# =========================
# ANA AKIŞ
# =========================

if __name__ == "__main__":
    df_norm = pd.read_excel(NORMALIZASYON_DOSYASI, sheet_name="Sinirlar")
    df_norm["Problem_base"] = df_norm["Problem"].apply(lambda v: Path(str(v)).name)
    tum_sonuclar = []
    for no, dosya in dosyalari_bul():
        print("\n" + "=" * 70 + f"\n>>> Çözülüyor: {dosya.name}\n" + "=" * 70)
        try:
            sonuc = problemi_coz(dosya, no, df_norm)
            tum_sonuclar.append(sonuc)
            print(f"[+] Tamamlandı: {dosya.name} | Durum: {sonuc['Durum']} | Süre: {sonuc['Süre (sn)']} sn")
        except Exception as e:
            print(f"[!] HATA: {dosya.name} -> {e}")
            tum_sonuclar.append({"Set No": no, "Veri Seti": dosya.name, "Durum": "ERROR", "Hata": str(e)})
        pd.DataFrame(tum_sonuclar).to_excel(CIKTI_DOSYASI, sheet_name="Sonuclar", index=False)
    print(f"\n[+] Tüm sonuçlar yazıldı: {CIKTI_DOSYASI}")
