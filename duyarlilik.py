# -*- coding: utf-8 -*-
"""
duyarlilik.py — CSEP duyarlılık analizi (Bölüm 5.7)
====================================================
ALNS (kesin yapılandırma) ile 16 problem (L16 alt kümesi) x 5 tohum üzerinde, temel senaryo etrafında
her seferinde tek bir parametre değiştirilerek:
  Amaç ağırlıkları (w1, w2, w3): (0.6,0.2,0.2) (0.2,0.6,0.2) (0.2,0.2,0.6) (0.5,0.5,0)
  Bütçe çarpanı ρ: 0.3, 0.5, 0.7, 0.9   (B = ρ·|I|·c̄·|T|/14, üreteçteki formül)
  Geçmiş puan ölçeği s: 0, 0.5, 2        (h' = round(s·h); s = 1 temel senaryo)
  Asgari katılım oranı α: 0.1, 0.3, 0.4  (α = 0.2 temel senaryo)
Toplam 15 senaryo x 16 problem x 5 tohum = 1200 koşu.
Bütçe ve geçmiş puan değişince normalizasyon sınırları Bölüm 3.4'teki formüllerle yeniden hesaplanır.

ÇALIŞTIRMA: ablasyon.py / taguchi.py / deney_384.py ile aynı klasörde (csep_cekirdek_duyarlilik.py, set dosyaları).
  HIZLI_TEST = True ile dene, sonra False ile çalıştır. Yarıda kalırsa tekrar çalıştır: biten koşular atlanır.
"""
import os, csv, math, time, random, platform, datetime
import multiprocessing as mp
import pandas as pd
from pathlib import Path
import csep_cekirdek_duyarlilik as K

ALNS_PARAM = dict(yikim=("Random", "Worst"), onarim=("BenefitCost", "Random"), n_iter=800, k_destroy=3, t_init=0.05)
SETLER = [1, 35, 65, 93, 104, 126, 166, 182, 210, 236, 242, 274, 311, 325, 345, 365]
TOHUMLAR = [42, 123, 456, 789, 1000]
ISCI_SAYISI = 5
HIZLI_TEST = False              # True: Set 1 ve 35, tek tohum
VERI_KLASORLERI = [".", "data/raw", "data raw 384 sets", "data_raw_384_sets"]
SONUC_KLASORU = "duyarlilik_sonuclari"

# (grup, seviye etiketi, değişiklik)
SENARYOLAR = [("Temel", "Temel", {})]
SENARYOLAR += [("Ağırlık", ad, {"weights": w}) for ad, w in [("Katılım ağırlıklı (0,6/0,2/0,2)", (0.6, 0.2, 0.2)),
               ("Memnuniyet ağırlıklı (0,2/0,6/0,2)", (0.2, 0.6, 0.2)), ("Adalet ağırlıklı (0,2/0,2/0,6)", (0.2, 0.2, 0.6)),
               ("Adalet amacı olmayan (0,5/0,5/0)", (0.5, 0.5, 0.0))]]
SENARYOLAR += [("Bütçe", f"ρ = {r}", {"rho": r}) for r in (0.3, 0.5, 0.7, 0.9)]
SENARYOLAR += [("Geçmiş puan", f"s = {s}", {"h_olcek": s}) for s in (0, 0.5, 2)]
SENARYOLAR += [("Asgari katılım", f"α = {a}", {"alpha": a}) for a in (0.1, 0.3, 0.4)]

ALANLAR = ["Grup", "Senaryo", "Set No", "Seed", "Fitness", "f1", "f2", "f3", "Etkinlik", "Bütçe", "L3", "U3", "Süre (sn)"]


def dosyalari_bul(setler):
    bulunan = {}
    for kl in VERI_KLASORLERI:
        if Path(kl).exists():
            for f in Path(kl).glob("**/Set_*.xlsx"):
                if f.name.startswith("~$") or "Normalizasyon" in f.name:
                    continue
                try:
                    s = int(f.name.split("_")[1])
                except ValueError:
                    continue
                if s in setler and s not in bulunan:
                    bulunan[s] = str(f)
    eksik = [s for s in setler if s not in bulunan]
    if eksik:
        raise FileNotFoundError(f"Set dosyası bulunamadı: {eksik}")
    return bulunan


def _knapsack_ub(items, budget):
    """Kesirli sırt çantası üst sınırı (csep_normalize.py ile aynı)."""
    if budget <= 0 or not items:
        return 0.0
    toplam = sum(v for v, c in items if c == 0 and v > 0)
    kalan = float(budget)
    for v, c in sorted([(v, c) for v, c in items if c > 0], key=lambda x: x[0] / x[1], reverse=True):
        if kalan <= 0:
            break
        if c <= kalan:
            toplam += v; kalan -= c
        else:
            toplam += kalan / c * v; kalan = 0.0
    return toplam


def sinirlar(data):
    """Bölüm 3.4 analitik sınırları (csep_normalize.py ile aynı hesap), veriden."""
    I, J, T, c, h, p, d, b, B = data["I"], data["J"], data["T"], data["c"], data["h"], data["p"], data["d"], data["b"], data["budget"]
    uygun = [(i, j) for i in I for j in J if any(d[i, t] == 1 and b[j, t] == 1 for t in T)]
    maliyet, top, U1 = sorted(float(c[j]) for _, j in uygun), 0.0, 0
    for m in maliyet:
        if top + m <= B + 1e-9:
            top += m; U1 += 1
        else:
            break
    U1 = min(U1, len(uygun), len(I) * min(len(T), len(J)))
    U2 = _knapsack_ub([(float(p[i, j]), float(c[j])) for i, j in uygun], B)
    uj = {}
    for i, j in uygun:
        uj.setdefault(i, []).append(j)
    U3p = min(float(h[i]) + _knapsack_ub([(float(p[i, j]), float(c[j])) for j in uj.get(i, [])], B) for i in I)
    U3 = min(U3p, (sum(float(h[i]) for i in I) + U2) / len(I))
    r4 = lambda v: round(float(v), 4)
    return {"L1": 0.0, "U1": r4(U1), "L2": 0.0, "U2": r4(U2), "L3": r4(min(h.values())), "U3": r4(U3)}


def _is(job):
    grup, ad, deg, set_no, yol, tohumlar = job
    data = K.load_instance(yol)
    if "rho" in deg:
        ort_c = sum(data["c"].values()) / len(data["c"])
        data["budget"] = float(int(len(data["I"]) * ort_c * (len(data["T"]) / 14.0) * deg["rho"]))
    if "h_olcek" in deg:
        data["h"] = {i: round(v * deg["h_olcek"]) for i, v in data["h"].items()}
    if "alpha" in deg:
        data["alpha"] = deg["alpha"]
    if "weights" in deg:
        data["weights"] = deg["weights"]
    bounds = sinirlar(data)
    satirlar = []
    for seed in tohumlar:
        random.seed(seed)
        t0 = time.perf_counter()
        res = K.run_alns(data, bounds, **ALNS_PARAM)
        satirlar.append({"Grup": grup, "Senaryo": ad, "Set No": set_no, "Seed": seed, "Fitness": res["fitness"],
                         "f1": res.get("f1", 0), "f2": res.get("f2", 0), "f3": res.get("f3", 0), "Etkinlik": res.get("etkinlik"),
                         "Bütçe": data["budget"], "L3": bounds["L3"], "U3": bounds["U3"], "Süre (sn)": round(time.perf_counter() - t0, 3)})
    return satirlar


def rapor(ham_csv, cikti):
    ham = pd.read_csv(ham_csv).drop_duplicates(["Senaryo", "Set No", "Seed"])
    oz = ham.groupby(["Grup", "Senaryo"], sort=False).agg(Kosu=("f1", "size"), f1=("f1", "mean"), f2=("f2", "mean"), f3=("f3", "mean"),
                                                          Etkinlik=("Etkinlik", "mean"), Sure=("Süre (sn)", "mean")).reset_index()
    temel = ham[ham.Senaryo == "Temel"].groupby("Set No")[["f1", "f2", "f3", "Etkinlik"]].mean()
    deg = []
    for (g, s), x in ham.groupby(["Grup", "Senaryo"], sort=False):
        m = x.groupby("Set No")[["f1", "f2", "f3", "Etkinlik"]].mean()
        mt, mm = temel.loc[m.index].mean(), m.mean()
        r = (mm - mt) / mt.replace(0, float("nan")) * 100
        deg.append({"Grup": g, "Senaryo": s, **{f"{k} değişimi %": round(r[k], 1) for k in ["f1", "f2", "f3", "Etkinlik"]},
                    "f3 − temel (puan)": round(mm.f3 - mt.f3, 2)})
    with pd.ExcelWriter(cikti, engine="openpyxl") as w:
        oz.round(3).to_excel(w, sheet_name="Ozet", index=False)
        pd.DataFrame(deg).to_excel(w, sheet_name="Temele_Gore_Degisim", index=False)
        ham.to_excel(w, sheet_name="Ham_Veriler", index=False)
    print(f"\n[OK] Rapor: {os.path.abspath(cikti)}")
    print(pd.DataFrame(deg).to_string(index=False))


if __name__ == "__main__":
    mp.freeze_support()
    os.makedirs(SONUC_KLASORU, exist_ok=True)
    onek = "TEST_" if HIZLI_TEST else ""
    setler, tohumlar = ([1, 35], TOHUMLAR[:1]) if HIZLI_TEST else (SETLER, TOHUMLAR)
    ham_csv = os.path.join(SONUC_KLASORU, f"{onek}Duyarlilik_Ham.csv")
    cikti = os.path.join(SONUC_KLASORU, f"{onek}Duyarlilik_Sonuclari.xlsx")
    dosyalar = dosyalari_bul(setler)
    yapilan = set()
    if os.path.exists(ham_csv):
        o = pd.read_csv(ham_csv); yapilan = set(zip(o.Senaryo, o["Set No"], o.Seed))
    isler, kalan = [], 0
    for g, ad, deg in SENARYOLAR:
        for s in setler:
            td = [sd for sd in tohumlar if (ad, s, sd) not in yapilan]
            if td:
                isler.append((g, ad, deg, s, dosyalar[s], td)); kalan += len(td)
    toplam = len(SENARYOLAR) * len(setler) * len(tohumlar)
    print(f"  Sonuç dosyası: {os.path.abspath(ham_csv)}")
    print(f"  {len(SENARYOLAR)} senaryo | toplam {toplam} koşu | tamamlanmış {toplam - kalan} | kalan {kalan} | işçi {ISCI_SAYISI}\n")
    if not os.path.exists(ham_csv):
        with open(ham_csv, "w", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=ALANLAR).writeheader()
    if isler:
        t0 = time.time(); biten = 0
        with mp.get_context("spawn").Pool(ISCI_SAYISI) as havuz:
            for n, sat in enumerate(havuz.imap_unordered(_is, isler, chunksize=1), start=1):
                with open(ham_csv, "a", newline="", encoding="utf-8") as f:
                    w = csv.DictWriter(f, fieldnames=ALANLAR)
                    for r in sat:
                        w.writerow(r)
                    f.flush(); os.fsync(f.fileno())
                biten += len(sat)
                if n % 5 == 0 or n == len(isler):
                    g = time.time() - t0
                    print(f"  [{biten:>4}/{kalan}] {sat[-1]['Senaryo']:<34} Set {sat[-1]['Set No']:>3} | geçen {g/3600:.2f} sa, tahmini kalan {g/biten*(kalan-biten)/3600:.2f} sa", flush=True)
    rapor(ham_csv, cikti)
