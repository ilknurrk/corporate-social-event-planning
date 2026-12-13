# -*- coding: utf-8 -*-
# Duyarlılık analizi için csep_cekirdek.py kopyası: α (data["alpha"]) ve ALNS amaç ağırlıkları (data["weights"])
# veriden okunur, sonuçta etkinlik sayısı da döner. α = 0,20 ve eşit ağırlıklarla ana çekirdekle birebir aynı sonucu verir.
# -*- coding: utf-8 -*-
"""
csep_cekirdek.py — CSEP sezgisel çözüm çekirdeği
==================================================
Tüm deney betiklerinin (ablasyon, Taguchi, karşılaştırma) ortak kullandığı kod:
  - Veri okuma ve normalizasyon sınırları
  - Çözüm temsili: T uzunluğunda takvim vektörü (her gün için etkinlik ya da 0)
  - Başlangıç çözümü: fayda/maliyet oranına dayalı açgözlü sezgisel ve rastgele geçerli takvim
  - Katılımcı atama prosedürü (kod çözücü): takvimden kişi atamasına ve amaç değerine
  - Memetik algoritma (GA + isteğe bağlı yerel arama: first / best / swap)
  - ALNS (operatör havuzu parametrik)

Fonksiyonlar önceki deney kodlarından birebir aktarılmıştır; sonuçlar aynı tohumla
önceki deneylerle aynıdır.
"""

import math
import random
import pandas as pd


def sinirlari_oku(set_no, sinirlar_dosyasi="Normalizasyon_Analitik_Sinirlar_Set_1_384.xlsx"):
    df = pd.read_excel(sinirlar_dosyasi, sheet_name="Sinirlar")
    r = df[df["Set No"] == set_no].iloc[0]
    return {"L1": float(r["Toplam Katilim (L)"]), "U1": float(r["Toplam Katilim (U)"]),
            "L2": float(r["Toplam Memnuniyet (L)"]), "U2": float(r["Toplam Memnuniyet (U)"]),
            "L3": float(r["Adalet rmin (L)"]), "U3": float(r["Adalet rmin (U)"])}


def decode_and_evaluate(chromosome, data, bounds, weights=(1/3, 1/3, 1/3)):
    """Katılımcı atama prosedürü (kod çözücü)."""
    return decode(chromosome, data, bounds, weights)



# ============================================================
# VERİ VE BAŞLANGIÇ ÇÖZÜMLERİ
# ============================================================
def load_instance(file_path):
    xls     = pd.ExcelFile(file_path)
    df_ozet = pd.read_excel(xls, "Ozet")
    df_p    = pd.read_excel(xls, "Ilgi_Puanlari", index_col=0)
    df_h    = pd.read_excel(xls, "Personel_H",    index_col=0)
    df_c    = pd.read_excel(xls, "Maliyet_C",     index_col=0)
    df_d    = pd.read_excel(xls, "Uygunluk_D",    index_col=0)
    df_b    = pd.read_excel(xls, "Etkinlik_B",    index_col=0)
    I = df_h.index.tolist()
    J = df_c.index.tolist()
    T = df_d.columns.tolist()
    return {
        "I": I, "J": J, "T": T,
        "budget": float(df_ozet["budget"].iloc[0]),
        "c":  df_c["Maliyet"].to_dict(),
        "h":  df_h["Gecmis_Puan"].to_dict(),
        "p":  df_p.stack().to_dict(),
        "d":  df_d.stack().to_dict(),
        "b":  df_b.stack().to_dict()
    }

def create_initial_schedule(data):
    I, J, T    = data["I"], data["J"], data["T"]
    c, p, d, b = data["c"], data["p"], data["d"], data["b"]
    k_min      = math.ceil(data.get('alpha', 0.20) * len(I))
    scores     = {j: sum(p[i, j] for i in I) / c[j] for j in J}
    lact       = sorted(J, key=lambda j: scores[j], reverse=True)
    rem_b, used_days, open_events = data["budget"], set(), {}
    for j in lact:
        if k_min * c[j] > rem_b:
            continue
        tcand = [t for t in T if b[j, t] == 1 and t not in used_days]
        if not tcand:
            continue
        best_t, max_d = None, -1
        for t in tcand:
            avail = [i for i in I if d[i, t] == 1]
            if len(avail) >= k_min:
                dem = sum(p[i, j] for i in avail)
                if dem > max_d:
                    max_d, best_t = dem, t
        if best_t:
            open_events[j] = best_t
            used_days.add(best_t)
            rem_b -= k_min * c[j]
    t_to_j = {t: j for j, t in open_events.items()}
    return [t_to_j.get(t, 0) for t in T]

def generate_random_valid_chromosome(data):
    I, J, T = data["I"], data["J"], data["T"]
    c, d, b = data["c"], data["d"], data["b"]
    k_min   = math.ceil(data.get('alpha', 0.20) * len(I))
    chrom   = [0] * len(T)
    rem_b   = data["budget"]
    for j in random.sample(J, len(J)):
        if k_min * c[j] > rem_b:
            continue
        feasible = [
            idx for idx, t in enumerate(T)
            if b[j, t] == 1 and chrom[idx] == 0
            and sum(1 for i in I if d[i, t] == 1) >= k_min
        ]
        if feasible:
            chrom[random.choice(feasible)] = j
            rem_b -= k_min * c[j]
    return chrom

# ============================================================
# KATILIMCI ATAMA PROSEDÜRÜ (KOD ÇÖZÜCÜ)
# ============================================================
def _fitness(f1, f2, f3, bounds, w):
    s1 = max(bounds["U1"] - bounds["L1"], 1e-6)
    s2 = max(bounds["U2"] - bounds["L2"], 1e-6)
    s3 = max(bounds["U3"] - bounds["L3"], 1e-6)
    return (w[0] * (f1 - bounds["L1"]) / s1 + w[1] * (f2 - bounds["L2"]) / s2
            + w[2] * (f3 - bounds["L3"]) / s3)


def decode(chromosome, data, bounds, weights=(1/3, 1/3, 1/3)):
    """
    Takvim sabitken kişi atamasını yapar. Geçerlilik kontrolleri v1 ile aynıdır.
    Her aday taban seviyesi R* için:
      (1) Taban kaldırma: geçmiş puanı R*'ın altındaki herkes R*'a çıkarılır.
          Önce kotası dolmamış etkinlikler kullanılır (bu slotlar zaten ödenecek),
          kişi için en yüksek ilgili etkinlik önce.
      (2) Kalan k_min kotaları en yüksek ilgi puanlı kişilerle doldurulur.
      (3) Kalan bütçe, bütçe başına gerçek marjinal katkıya göre dağıtılır:
          e_ij = (a1 + a2 * p_ij) / c_j,   a1 = w1/scale1, a2 = w2/scale2
    R* taraması taban kaldırmasız çözümün R_min'inden başlar, fitness düşünce
    veya bütçe yetmeyince durur. En yüksek fitness veren çözüm döndürülür.
    """
    I, T = data["I"], data["T"]
    c, h, p, d = data["c"], data["h"], data["p"], data["d"]
    budget = data["budget"]
    k = math.ceil(data.get('alpha', 0.20) * len(I))
    evs_t = [(j, T[t]) for t, j in enumerate(chromosome) if j is not None and j != 0 and j != "0"]
    if not evs_t:
        return {"fitness": 0.0, "feasible": False, "f1": 0, "f2": 0.0, "f3": 0.0}
    if sum(k * c[j] for j, _ in evs_t) > budget:
        return {"fitness": -1000.0, "feasible": False, "f1": 0, "f2": 0.0, "f3": 0.0}
    A = {}
    for j, t in evs_t:
        A[j] = [i for i in I if d[i, t] == 1]
        if len(A[j]) < k:
            return {"fitness": -5000.0, "feasible": False, "f1": 0, "f2": 0.0, "f3": 0.0}
    evs = [j for j, _ in evs_t]
    s1 = max(bounds["U1"] - bounds["L1"], 1e-6); s2 = max(bounds["U2"] - bounds["L2"], 1e-6)
    s3 = bounds["U3"] - bounds["L3"]
    a1, a2 = weights[0] / s1, weights[1] / s2
    adalet_var = s3 > 1e-6

    kisi_ev = {i: [] for i in I}
    for j in evs:
        for i in A[j]:
            kisi_ev[i].append(j)
    for i in I:
        kisi_ev[i].sort(key=lambda j: (-p[i, j], c[j]))
    kota_sira = {j: sorted(A[j], key=lambda i: (-p[i, j], h[i])) for j in evs}
    eff = sorted(((a1 + a2 * p[i, j]) / c[j], i, j) for j in evs for i in A[j])
    eff.reverse()
    sira_h = sorted(I, key=lambda i: h[i])
    R0 = min(h[i] for i in I)
    Rcap = min(h[i] + sum(p[i, j] for j in kisi_ev[i]) for i in I)

    def coz(Rh):
        x, g, rem = set(), {i: float(h[i]) for i in I}, budget
        cnt = {j: 0 for j in evs}
        rezerv = k * sum(c[j] for j in evs)
        for i in sira_h:                                   # (1) taban kaldırma
            if g[i] >= Rh:
                break
            for j in sorted(kisi_ev[i], key=lambda j: (cnt[j] >= k, -p[i, j])):
                if g[i] >= Rh:
                    break
                if p[i, j] <= 0:
                    continue
                ek = 0.0 if cnt[j] < k else c[j]
                if rem - rezerv < ek:
                    return None
                x.add((i, j)); g[i] += p[i, j]; rem -= c[j]
                if cnt[j] < k:
                    rezerv -= c[j]
                cnt[j] += 1
            if g[i] < Rh:
                return None
        for j in evs:                                      # (2) kalan kotalar
            for i in kota_sira[j]:
                if cnt[j] >= k:
                    break
                if (i, j) in x:
                    continue
                x.add((i, j)); g[i] += p[i, j]; rem -= c[j]; rezerv -= c[j]; cnt[j] += 1
        for _, i, j in eff:                                # (3) verimlilik
            if (i, j) in x or c[j] > rem:
                continue
            x.add((i, j)); g[i] += p[i, j]; rem -= c[j]
        f1 = len(x); f2 = sum(p[i, j] for i, j in x); f3 = min(g.values())
        return _fitness(f1, f2, f3, bounds, weights), f1, f2, f3

    en = coz(R0)
    if adalet_var:
        for Rh in range(int(en[3]) + 1, int(Rcap) + 1):
            r = coz(Rh)
            if r is None:
                break
            if r[0] > en[0]:
                en = r
            elif r[0] < en[0] - 1e-9:
                break
    fit, f1, f2, f3 = en
    return {"fitness": round(fit, 4), "feasible": True,
            "f1": f1, "f2": round(f2, 2), "f3": round(f3, 2), "etkinlik": sum(1 for x in chromosome if x)}

# ============================================================
# GENETİK OPERATÖRLER VE YEREL ARAMA
# ============================================================
def _crossover(p1, p2, rate=0.80):
    if random.random() > rate:
        return list(p1)
    pt    = random.randint(1, len(p1) - 1)
    child = p1[:pt] + p2[pt:]
    seen  = set()
    for idx, g in enumerate(child):
        if g != 0 and g != "0":
            if g in seen:
                child[idx] = 0
            else:
                seen.add(g)
    return child


def _mutate(chrom, data, rate=0.02):
    mut  = list(chrom)
    T, b = data["T"], data["b"]
    if random.random() < rate:
        active = [i for i, g in enumerate(mut) if g != 0 and g != "0"]
        empty  = [i for i, g in enumerate(mut) if g == 0 or g == "0"]
        if active and empty:
            fi   = random.choice(active)
            ev   = mut[fi]
            tgts = [ti for ti in empty if b[ev, T[ti]] == 1]
            if tgts:
                ti      = random.choice(tgts)
                mut[ti] = ev
                mut[fi] = 0
    return mut


def _local_search_best(chrom, data, bounds, weights):
    current  = list(chrom)
    best_res = decode_and_evaluate(current, data, bounds, weights)
    best_fit = best_res["fitness"]
    best_mv  = None
    T, b     = data["T"], data["b"]
    active   = [i for i, g in enumerate(current) if g != 0 and g != "0"]
    empty    = [i for i, g in enumerate(current) if g == 0 or g == "0"]
    for fi in active:
        ev = current[fi]
        for ti in empty:
            if b[ev, T[ti]] == 1:
                trial = list(current)
                trial[ti] = ev
                trial[fi] = 0
                res = decode_and_evaluate(trial, data, bounds, weights)
                if res["feasible"] and res["fitness"] > best_fit:
                    best_fit, best_res, best_mv = res["fitness"], res, (fi, ti, ev)
    if best_mv:
        fi, ti, ev  = best_mv
        current[ti] = ev
        current[fi] = 0
    return current, best_res


def local_search_first(chromosome, data, bounds, weights):
    """
    STRATEJİ 1 — İlk İyileşme (First Improvement)  [orijinal davranış]
    ─────────────────────────────────────────────────────────────────────
    Aktif bir etkinliği boş bir güne taşı.
    İlk iyileşen hareketi bulur bulmaz dur ve dön.
    Hızlı ama kör: daha iyi bir hamle olsa bile görmez.
    """
    current = list(chromosome)
    best_res = decode_and_evaluate(current, data, bounds, weights)
    best_fit = best_res["fitness"]

    T, b = data["T"], data["b"]
    active  = [idx for idx, g in enumerate(current) if g != 0 and g != "0"]
    empty   = [idx for idx, g in enumerate(current) if g == 0 or g == "0"]

    for from_idx in active:
        event = current[from_idx]
        for to_idx in empty:
            if b[event, T[to_idx]] == 1:
                trial = list(current)
                trial[to_idx] = event
                trial[from_idx] = 0
                res = decode_and_evaluate(trial, data, bounds, weights)
                if res["feasible"] and res["fitness"] > best_fit:
                    return trial, res          # ← ilk iyileşmede çık

    return current, best_res


def local_search_swap(chromosome, data, bounds, weights):
    """
    STRATEJİ 3 — Takas + En İyi İyileşme (Swap Best Improvement)
    ─────────────────────────────────────────────────────────────────────
    İki hareket tipini birlikte dener ve ikisi arasından EN İYİ hamleyi seçer:

      Hareket A — Taşı  : Aktif etkinliği boş bir güne kaydır  (önceki gibi)
      Hareket B — Takas : İki aktif etkinliğin günlerini birbiriyle değiştir

    Neden takas önemli?
    Bazen j1 etkinliği t2 gününde, j2 etkinliği t1 gününde daha fazla
    memnuniyet yaratır. "Taşı" operatörü bunu göremez çünkü önce birini
    boşaltması gerekir; takas bunu tek adımda yapar.
    """
    current = list(chromosome)
    best_res = decode_and_evaluate(current, data, bounds, weights)
    best_fit = best_res["fitness"]

    T, b = data["T"], data["b"]
    active  = [idx for idx, g in enumerate(current) if g != 0 and g != "0"]
    empty   = [idx for idx, g in enumerate(current) if g == 0 or g == "0"]

    best_move  = None   # ("move",  from_idx, to_idx, event)
    #                     ("swap",  idx_a,    idx_b,  None )

    # ── Hareket A: Taşı (tüm komşuluk) ──────────────────────
    for from_idx in active:
        event = current[from_idx]
        for to_idx in empty:
            if b[event, T[to_idx]] == 1:
                trial = list(current)
                trial[to_idx]   = event
                trial[from_idx] = 0
                res = decode_and_evaluate(trial, data, bounds, weights)
                if res["feasible"] and res["fitness"] > best_fit:
                    best_fit  = res["fitness"]
                    best_res  = res
                    best_move = ("move", from_idx, to_idx, event)

    # ── Hareket B: Takas (tüm aktif çiftler) ─────────────────
    for i in range(len(active)):
        for j in range(i + 1, len(active)):
            idx_a, idx_b = active[i], active[j]
            ev_a, ev_b   = current[idx_a], current[idx_b]
            t_a,  t_b    = T[idx_a], T[idx_b]

            # Her iki etkinlik de karşı günde açılabilmeli (b kısıtı)
            if b[ev_a, t_b] == 1 and b[ev_b, t_a] == 1:
                trial = list(current)
                trial[idx_a] = ev_b
                trial[idx_b] = ev_a
                res = decode_and_evaluate(trial, data, bounds, weights)
                if res["feasible"] and res["fitness"] > best_fit:
                    best_fit  = res["fitness"]
                    best_res  = res
                    best_move = ("swap", idx_a, idx_b, None)

    # ── En iyi hareketi uygula ────────────────────────────────
    if best_move is not None:
        kind = best_move[0]
        if kind == "move":
            _, from_idx, to_idx, event = best_move
            current[to_idx]   = event
            current[from_idx] = 0
        elif kind == "swap":
            _, idx_a, idx_b, _ = best_move
            current[idx_a], current[idx_b] = current[idx_b], current[idx_a]

    return current, best_res

# ============================================================
# ALNS OPERATÖRLERİ
# ============================================================
def _destroy_random(chrom, data, k):
    d = list(chrom)
    active = [i for i, g in enumerate(d) if g != 0 and g != "0"]
    for idx in random.sample(active, min(k, len(active))):
        d[idx] = 0
    return d


def _destroy_worst(chrom, data, k):
    d          = list(chrom)
    T, p, c, I = data["T"], data["p"], data["c"], data["I"]
    dd         = data["d"]
    skorlar    = []
    for idx, j in enumerate(d):
        if j == 0 or j == "0" or j is None:
            continue
        t     = T[idx]
        avail = [i for i in I if dd[i, t] == 1]
        skorlar.append((sum(p[i, j] for i in avail) / max(c[j], 1), idx))
    skorlar.sort()
    for _, idx in skorlar[:k]:
        d[idx] = 0
    return d


def _repair_benefit_cost(chrom, data):
    r          = list(chrom)
    I, J, T    = data["I"], data["J"], data["T"]
    c, p, d, b = data["c"], data["p"], data["d"], data["b"]
    k_min      = math.ceil(data.get('alpha', 0.20) * len(I))
    mevcut     = {g for g in r if g != 0 and g != "0"}
    bos        = [i for i, g in enumerate(r) if g == 0 or g == "0"]
    rem_b      = data["budget"] - sum(k_min * c[j] for j in mevcut)
    adaylar    = sorted([j for j in J if j not in mevcut],
                        key=lambda j: sum(p[i, j] for i in I) / c[j], reverse=True)
    for j in adaylar:
        if k_min * c[j] > rem_b:
            continue
        uygun = [idx for idx in bos
                 if b[j, T[idx]] == 1
                 and sum(1 for i in I if d[i, T[idx]] == 1) >= k_min]
        if uygun:
            sec = random.choice(uygun)
            r[sec] = j
            bos.remove(sec)
            rem_b -= k_min * c[j]
    return r


def repair_greedy(chromosome, data):
    """Orijinal ALNS için korundu."""
    repaired   = list(chromosome)
    I, J, T    = data["I"], data["J"], data["T"]
    c, p, d, b = data["c"], data["p"], data["d"], data["b"]
    k_min      = math.ceil(data.get('alpha', 0.20) * len(I))
    mevcut     = {g for g in repaired if g != 0 and g != "0"}
    bos_idx    = [i for i, g in enumerate(repaired) if g == 0 or g == "0"]
    rem_b      = data["budget"] - sum(k_min * c[j] for j in mevcut)

    secenekler = []
    for j in [jj for jj in J if jj not in mevcut]:
        if k_min * c[j] > rem_b:
            continue
        for idx in bos_idx:
            t     = T[idx]
            if b[j, t] != 1:
                continue
            avail = [i for i in I if d[i, t] == 1]
            if len(avail) < k_min:
                continue
            secenekler.append((sum(p[i, j] for i in avail), j, idx))

    secenekler.sort(reverse=True)
    atanan_j, atanan_idx = set(), set()
    for _, j, idx in secenekler:
        if j in atanan_j or idx in atanan_idx:
            continue
        if k_min * c[j] > rem_b:
            continue
        repaired[idx] = j
        atanan_j.add(j)
        atanan_idx.add(idx)
        rem_b -= k_min * c[j]
    return repaired


def _repair_random(chrom, data):
    r          = list(chrom)
    I, J, T    = data["I"], data["J"], data["T"]
    c, d, b    = data["c"], data["d"], data["b"]
    k_min      = math.ceil(data.get('alpha', 0.20) * len(I))
    mevcut     = {g for g in r if g != 0 and g != "0"}
    bos        = [i for i, g in enumerate(r) if g == 0 or g == "0"]
    rem_b      = data["budget"] - sum(k_min * c[j] for j in mevcut)
    adaylar    = [j for j in J if j not in mevcut]
    random.shuffle(adaylar)
    for j in adaylar:
        if k_min * c[j] > rem_b:
            continue
        uygun = [idx for idx in bos
                 if b[j, T[idx]] == 1
                 and sum(1 for i in I if d[i, T[idx]] == 1) >= k_min]
        if uygun:
            sec = random.choice(uygun)
            r[sec] = j
            bos.remove(sec)
            rem_b -= k_min * c[j]
    return r


def _roulette(weights):
    total = sum(weights)
    r     = random.uniform(0, total)
    cumul = 0.0
    for i, w in enumerate(weights):
        cumul += w
        if cumul >= r:
            return i
    return len(weights) - 1


# ============================================================
# ALGORİTMALAR
# ============================================================
YEREL_ARAMA = {"first": local_search_first, "best": _local_search_best, "swap": local_search_swap}


def run_ma(data, bounds, pop_size=100, generations=15, crossover_rate=0.80, mutation_rate=0.02,
           yerel_arama="best"):
    """
    Memetik algoritma. yerel_arama: None (salt GA) | "first" | "best" | "swap".
    yerel_arama="best" ile run_ma_best ile birebir aynıdır.
    """
    weights = (1/3, 1/3, 1/3)
    pop = [create_initial_schedule(data)]
    while len(pop) < pop_size:
        pop.append(generate_random_valid_chromosome(data))
    best_chrom, best_result = None, {"fitness": -99999}
    for _ in range(generations):
        evaluated = sorted([(ch, decode_and_evaluate(ch, data, bounds, weights)) for ch in pop],
                           key=lambda x: x[1]["fitness"], reverse=True)
        ch, res = evaluated[0]
        if res["fitness"] > best_result["fitness"]:
            best_result, best_chrom = res, list(ch)
        elite = evaluated[:max(2, pop_size // 2)]
        new_pop = [best_chrom]
        while len(new_pop) < pop_size:
            child = _crossover(random.choice(elite)[0], random.choice(elite)[0], crossover_rate)
            new_pop.append(_mutate(child, data, mutation_rate))
        pop = new_pop
    if yerel_arama:
        best_chrom, best_result = YEREL_ARAMA[yerel_arama](best_chrom, data, bounds, weights)
    return best_result


YIKIM = {"Random": _destroy_random, "Worst": _destroy_worst}
ONARIM = {"BenefitCost": _repair_benefit_cost, "Greedy": repair_greedy, "Random": _repair_random}


def run_alns(data, bounds, yikim=("Random", "Worst"), onarim=("BenefitCost", "Random"),
             n_iter=800, k_destroy=5, t_init=0.10, cooling=0.995,
             sigma1=3.0, sigma2=2.0, sigma3=1.0, decay=0.80, baslangic_chrom=None):
    """
    ALNS. yikim / onarim: kullanılacak operatörlerin adları (sıra korunur).
    Varsayılan havuzla önceki _run_alns_core ile birebir aynıdır.
    Sonuca operatörlerin seçilme sayıları da eklenir.
    """
    weights = data.get('weights', (1/3, 1/3, 1/3))
    destroy_ops = [(ad, YIKIM[ad]) for ad in yikim]
    repair_ops = [(ad, ONARIM[ad]) for ad in onarim]
    n_d, n_r = len(destroy_ops), len(repair_ops)
    d_weights, r_weights = [1.0] * n_d, [1.0] * n_r
    d_scores, r_scores = [0.0] * n_d, [0.0] * n_r
    d_counts, r_counts = [0] * n_d, [0] * n_r
    d_toplam, r_toplam = [0] * n_d, [0] * n_r

    if baslangic_chrom is not None:
        current_chrom = list(baslangic_chrom)
    else:
        current_chrom = (create_initial_schedule(data) if random.random() < 0.5
                         else generate_random_valid_chromosome(data))
    current_res = decode_and_evaluate(current_chrom, data, bounds, weights)
    best_res = current_res
    temperature = t_init

    for it in range(1, n_iter + 1):
        d_idx = _roulette(d_weights); r_idx = _roulette(r_weights)
        d_counts[d_idx] += 1; r_counts[r_idx] += 1
        d_toplam[d_idx] += 1; r_toplam[r_idx] += 1
        destroyed = destroy_ops[d_idx][1](current_chrom, data, k_destroy)
        repaired = repair_ops[r_idx][1](destroyed, data)
        new_res = decode_and_evaluate(repaired, data, bounds, weights)
        if not new_res["feasible"]:
            continue
        delta = new_res["fitness"] - current_res["fitness"]
        skor = 0.0; accepted = False
        if new_res["fitness"] > best_res["fitness"]:
            best_res = new_res; current_chrom = list(repaired); current_res = new_res
            skor = sigma1; accepted = True
        elif delta > 0:
            current_chrom = list(repaired); current_res = new_res
            skor = sigma2; accepted = True
        elif math.exp(delta / max(temperature, 1e-10)) > random.random():
            current_chrom = list(repaired); current_res = new_res
            skor = sigma3; accepted = True
        if accepted:
            d_scores[d_idx] += skor; r_scores[r_idx] += skor
        if it % 20 == 0:
            for i in range(n_d):
                if d_counts[i] > 0:
                    d_weights[i] = max(decay * d_weights[i] + (1 - decay) * d_scores[i] / d_counts[i], 0.01)
                    d_scores[i] = d_counts[i] = 0
            for i in range(n_r):
                if r_counts[i] > 0:
                    r_weights[i] = max(decay * r_weights[i] + (1 - decay) * r_scores[i] / r_counts[i], 0.01)
                    r_scores[i] = r_counts[i] = 0
        temperature *= cooling

    sonuc = dict(best_res)
    sonuc["yikim_secim"] = {ad: n for (ad, _), n in zip(destroy_ops, d_toplam)}
    sonuc["onarim_secim"] = {ad: n for (ad, _), n in zip(repair_ops, r_toplam)}
    return sonuc
