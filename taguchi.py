# -*- coding: utf-8 -*-
"""
taguchi.py — CSEP parametre ayarı (Taguchi L9)
==========================================================
L16 ortogonal dizisiyle seçilen 16 problem x 10 tohum üzerinde:
  MA   : 4 faktör (L9)  A popülasyon μ [30, 50, 100] | B nesil G [10, 15, 20]
                         C çaprazlama Pc [0.70, 0.80, 0.90] | D mutasyon Pm [0.02, 0.05, 0.10]
  ALNS : 3 faktör (L9)  A iterasyon n [200, 400, 800] | B yıkım k [3, 5, 8] | C sıcaklık θ0 [0.05, 0.10, 0.20]
  9 deney x 16 problem x 10 tohum x 2 algoritma = 2880 koşu.

Yanıt: y = Z_H / Z_G (Gurobi'ye oran; problemler farklı ölçekte olduğundan).
S/N (büyük olan iyi) = -10 log10( ort(1 / y^2) ), her deney satırının 160 gözleminden.

ÇALIŞTIRMA: ablasyon.py ile aynı klasörde (csep_cekirdek.py, set dosyaları, sınırlar dosyası).
  1. ABLASYONDAN SONRA aşağıdaki ALNS_YIKIM / ALNS_ONARIM / MA_YEREL_ARAMA satırlarını doldur.
  2. HIZLI_TEST = True ile dene, sonra False ile çalıştır.
  3. Yarıda kalırsa tekrar çalıştır: biten koşular atlanır.
"""

import os
import csv
import math
import time
import random
import platform
import datetime
import multiprocessing as mp
import pandas as pd
from pathlib import Path

import csep_cekirdek as K

# ============================================================
# AYARLAR — ablasyon sonucuna göre doldurulacak üç satır
# ============================================================
ALNS_YIKIM = ("Random", "Worst")                 # ablasyonda seçilen yıkım operatörleri (Bölüm 5.4)
ALNS_ONARIM = ("BenefitCost", "Random")              # ablasyonda seçilen onarım operatörleri (Bölüm 5.4)
MA_YEREL_ARAMA = "swap"                          # ablasyonda seçilen yerel arama (Bölüm 5.4)

SETLER = [1, 35, 65, 93, 104, 126, 166, 182, 210, 236, 242, 274, 311, 325, 345, 365]
TOHUMLAR = [42, 123, 456, 789, 1000, 1111, 2222, 3333, 4444, 5555]
ISCI_SAYISI = 5
HIZLI_TEST = False              # True: Set 1 ve 35, tek tohum
SINIRLAR_DOSYASI = "Normalizasyon_Analitik_Sinirlar_Set_1_384.xlsx"
VERI_KLASORLERI = [".", "data/raw", "data raw 384 sets", "data_raw_384_sets"]
SONUC_KLASORU = "taguchi_sonuclari"

L9 = [[0, 0, 0, 0], [0, 1, 1, 1], [0, 2, 2, 2],
      [1, 0, 1, 2], [1, 1, 2, 0], [1, 2, 0, 1],
      [2, 0, 2, 1], [2, 1, 0, 2], [2, 2, 1, 0]]
FAKTORLER = {
    "MA":   [("A: popülasyon (μ)", [30, 50, 100]), ("B: nesil (G)", [10, 15, 20]),
             ("C: çaprazlama (Pc)", [0.70, 0.80, 0.90]), ("D: mutasyon (Pm)", [0.02, 0.05, 0.10])],
    "ALNS": [("A: iterasyon (n)", [200, 400, 800]), ("B: yıkım (k)", [3, 5, 8]),
             ("C: başlangıç sıcaklığı (θ0)", [0.05, 0.10, 0.20])],
}

GUROBI = {   # 384 setin nihai Gurobi sonuçları (Obj Skor, durum); kaynak: gurobi_sonuclari_384.csv
    1: (0.5916, "OPTIMAL"),
    2: (0.6397, "OPTIMAL"),
    3: (0.641, "OPTIMAL"),
    4: (0.6632, "OPTIMAL"),
    5: (0.6974, "OPTIMAL"),
    6: (0.703, "OPTIMAL"),
    7: (0.5892, "OPTIMAL"),
    8: (0.5784, "TIME LIMIT"),
    9: (0.6722, "TIME LIMIT"),
    10: (0.812, "OPTIMAL"),
    11: (0.6451, "OPTIMAL"),
    12: (0.7405, "TIME LIMIT"),
    13: (0.6234, "OPTIMAL"),
    14: (0.6374, "TIME LIMIT"),
    15: (0.6506, "TIME LIMIT"),
    16: (0.54, "TIME LIMIT"),
    17: (0.685, "OPTIMAL"),
    18: (0.7609, "OPTIMAL"),
    19: (0.4983, "OPTIMAL"),
    20: (0.5957, "OPTIMAL"),
    21: (0.7184, "TIME LIMIT"),
    22: (0.5787, "OPTIMAL"),
    23: (0.6918, "TIME LIMIT"),
    24: (0.7324, "OPTIMAL"),
    25: (0.57, "OPTIMAL"),
    26: (0.632, "OPTIMAL"),
    27: (0.6261, "OPTIMAL"),
    28: (0.5014, "OPTIMAL"),
    29: (0.7288, "OPTIMAL"),
    30: (0.6828, "TIME LIMIT"),
    31: (0.5854, "OPTIMAL"),
    32: (0.6265, "OPTIMAL"),
    33: (0.7465, "TIME LIMIT"),
    34: (0.6477, "OPTIMAL"),
    35: (0.6762, "TIME LIMIT"),
    36: (0.7729, "TIME LIMIT"),
    37: (0.542, "OPTIMAL"),
    38: (0.6311, "TIME LIMIT"),
    39: (0.6527, "TIME LIMIT"),
    40: (0.578, "OPTIMAL"),
    41: (0.7069, "OPTIMAL"),
    42: (0.7945, "TIME LIMIT"),
    43: (0.5961, "TIME LIMIT"),
    44: (0.7021, "TIME LIMIT"),
    45: (0.7142, "TIME LIMIT"),
    46: (0.5519, "TIME LIMIT"),
    47: (0.7099, "OPTIMAL"),
    48: (0.7777, "TIME LIMIT"),
    49: (0.5694, "OPTIMAL"),
    50: (0.5943, "OPTIMAL"),
    51: (0.6086, "OPTIMAL"),
    52: (0.5608, "OPTIMAL"),
    53: (0.6096, "OPTIMAL"),
    54: (0.7053, "TIME LIMIT"),
    55: (0.5901, "TIME LIMIT"),
    56: (0.6496, "TIME LIMIT"),
    57: (0.7474, "OPTIMAL"),
    58: (0.6474, "OPTIMAL"),
    59: (0.74, "OPTIMAL"),
    60: (0.7691, "TIME LIMIT"),
    61: (0.5961, "OPTIMAL"),
    62: (0.6588, "TIME LIMIT"),
    63: (0.7705, "TIME LIMIT"),
    64: (0.5966, "TIME LIMIT"),
    65: (0.7472, "TIME LIMIT"),
    66: (0.8074, "TIME LIMIT"),
    67: (0.6132, "TIME LIMIT"),
    68: (0.6754, "TIME LIMIT"),
    69: (0.7373, "TIME LIMIT"),
    70: (0.6534, "TIME LIMIT"),
    71: (0.7665, "TIME LIMIT"),
    72: (0.7956, "TIME LIMIT"),
    73: (0.568, "OPTIMAL"),
    74: (0.6299, "OPTIMAL"),
    75: (0.6493, "OPTIMAL"),
    76: (0.8728, "OPTIMAL"),
    77: (0.7018, "OPTIMAL"),
    78: (0.7108, "TIME LIMIT"),
    79: (0.5942, "TIME LIMIT"),
    80: (0.6205, "TIME LIMIT"),
    81: (0.7134, "TIME LIMIT"),
    82: (0.5653, "TIME LIMIT"),
    83: (0.683, "OPTIMAL"),
    84: (0.841, "TIME LIMIT"),
    85: (0.6034, "TIME LIMIT"),
    86: (0.6601, "OPTIMAL"),
    87: (0.7615, "TIME LIMIT"),
    88: (0.6056, "TIME LIMIT"),
    89: (0.7443, "TIME LIMIT"),
    90: (0.8217, "TIME LIMIT"),
    91: (0.6353, "TIME LIMIT"),
    92: (0.7125, "TIME LIMIT"),
    93: (0.7621, "TIME LIMIT"),
    94: (0.6067, "TIME LIMIT"),
    95: (0.6894, "TIME LIMIT"),
    96: (0.8206, "TIME LIMIT"),
    97: (0.4013, "OPTIMAL"),
    98: (0.6112, "OPTIMAL"),
    99: (0.6236, "OPTIMAL"),
    100: (0.4931, "OPTIMAL"),
    101: (0.9035, "OPTIMAL"),
    102: (0.6606, "OPTIMAL"),
    103: (0.5356, "OPTIMAL"),
    104: (0.6364, "TIME LIMIT"),
    105: (0.6435, "TIME LIMIT"),
    106: (0.5543, "OPTIMAL"),
    107: (0.5935, "TIME LIMIT"),
    108: (0.6572, "OPTIMAL"),
    109: (0.4734, "OPTIMAL"),
    110: (0.6064, "TIME LIMIT"),
    111: (0.6803, "TIME LIMIT"),
    112: (0.5555, "TIME LIMIT"),
    113: (0.6409, "TIME LIMIT"),
    114: (0.7197, "OPTIMAL"),
    115: (0.4749, "OPTIMAL"),
    116: (0.5908, "TIME LIMIT"),
    117: (0.6226, "OPTIMAL"),
    118: (0.5368, "OPTIMAL"),
    119: (0.6704, "OPTIMAL"),
    120: (0.7662, "TIME LIMIT"),
    121: (0.4581, "OPTIMAL"),
    122: (0.6222, "OPTIMAL"),
    123: (0.6212, "OPTIMAL"),
    124: (0.5086, "OPTIMAL"),
    125: (0.7933, "OPTIMAL"),
    126: (0.7045, "TIME LIMIT"),
    127: (0.5023, "TIME LIMIT"),
    128: (0.6361, "OPTIMAL"),
    129: (0.6982, "OPTIMAL"),
    130: (0.5289, "OPTIMAL"),
    131: (0.6652, "OPTIMAL"),
    132: (0.7263, "OPTIMAL"),
    133: (0.4946, "OPTIMAL"),
    134: (0.6531, "OPTIMAL"),
    135: (0.6667, "TIME LIMIT"),
    136: (0.5776, "OPTIMAL"),
    137: (0.68, "TIME LIMIT"),
    138: (0.7169, "TIME LIMIT"),
    139: (0.552, "TIME LIMIT"),
    140: (0.6701, "OPTIMAL"),
    141: (0.7673, "TIME LIMIT"),
    142: (0.5943, "TIME LIMIT"),
    143: (0.6515, "TIME LIMIT"),
    144: (0.7735, "TIME LIMIT"),
    145: (0.4142, "OPTIMAL"),
    146: (0.5879, "OPTIMAL"),
    147: (0.6366, "OPTIMAL"),
    148: (0.5468, "OPTIMAL"),
    149: (0.9476, "OPTIMAL"),
    150: (0.6643, "TIME LIMIT"),
    151: (0.5471, "TIME LIMIT"),
    152: (0.6109, "OPTIMAL"),
    153: (0.6414, "TIME LIMIT"),
    154: (0.7015, "TIME LIMIT"),
    155: (0.6375, "OPTIMAL"),
    156: (0.7254, "OPTIMAL"),
    157: (0.5825, "OPTIMAL"),
    158: (0.6257, "OPTIMAL"),
    159: (0.7263, "OPTIMAL"),
    160: (0.6242, "TIME LIMIT"),
    161: (0.685, "TIME LIMIT"),
    162: (0.7913, "TIME LIMIT"),
    163: (0.5463, "TIME LIMIT"),
    164: (0.6567, "OPTIMAL"),
    165: (0.7357, "TIME LIMIT"),
    166: (0.6016, "TIME LIMIT"),
    167: (0.6756, "TIME LIMIT"),
    168: (0.7903, "TIME LIMIT"),
    169: (0.4939, "OPTIMAL"),
    170: (0.6168, "OPTIMAL"),
    171: (0.6507, "TIME LIMIT"),
    172: (0.5842, "OPTIMAL"),
    173: (0.58, "OPTIMAL"),
    174: (0.6833, "TIME LIMIT"),
    175: (0.5572, "OPTIMAL"),
    176: (0.636, "TIME LIMIT"),
    177: (0.6798, "TIME LIMIT"),
    178: (0.8788, "OPTIMAL"),
    179: (0.6768, "OPTIMAL"),
    180: (0.7042, "OPTIMAL"),
    181: (0.5614, "OPTIMAL"),
    182: (0.6676, "OPTIMAL"),
    183: (0.6771, "TIME LIMIT"),
    184: (0.6237, "TIME LIMIT"),
    185: (0.7049, "TIME LIMIT"),
    186: (0.816, "TIME LIMIT"),
    187: (0.5734, "TIME LIMIT"),
    188: (0.7066, "TIME LIMIT"),
    189: (0.7637, "TIME LIMIT"),
    190: (0.5608, "TIME LIMIT"),
    191: (0.7242, "TIME LIMIT"),
    192: (0.8336, "TIME LIMIT"),
    193: (0.4459, "OPTIMAL"),
    194: (0.5922, "OPTIMAL"),
    195: (0.6376, "OPTIMAL"),
    196: (0.4791, "OPTIMAL"),
    197: (0.5098, "TIME LIMIT"),
    198: (0.6377, "OPTIMAL"),
    199: (0.5738, "OPTIMAL"),
    200: (0.5477, "OPTIMAL"),
    201: (0.644, "TIME LIMIT"),
    202: (0.5824, "OPTIMAL"),
    203: (0.5974, "OPTIMAL"),
    204: (0.6495, "OPTIMAL"),
    205: (0.5025, "OPTIMAL"),
    206: (0.5683, "OPTIMAL"),
    207: (0.6367, "OPTIMAL"),
    208: (0.5542, "TIME LIMIT"),
    209: (0.6401, "TIME LIMIT"),
    210: (0.6671, "TIME LIMIT"),
    211: (0.5444, "OPTIMAL"),
    212: (0.5587, "TIME LIMIT"),
    213: (0.673, "OPTIMAL"),
    214: (0.4927, "TIME LIMIT"),
    215: (0.6425, "TIME LIMIT"),
    216: (0.748, "TIME LIMIT"),
    217: (0.4703, "OPTIMAL"),
    218: (0.5833, "OPTIMAL"),
    219: (0.6148, "OPTIMAL"),
    220: (0.5703, "OPTIMAL"),
    221: (0.5956, "OPTIMAL"),
    222: (0.6742, "OPTIMAL"),
    223: (0.5588, "OPTIMAL"),
    224: (0.5918, "OPTIMAL"),
    225: (0.6718, "OPTIMAL"),
    226: (0.5734, "OPTIMAL"),
    227: (0.6991, "TIME LIMIT"),
    228: (0.7187, "TIME LIMIT"),
    229: (0.5573, "OPTIMAL"),
    230: (0.6396, "TIME LIMIT"),
    231: (0.6797, "OPTIMAL"),
    232: (0.488, "TIME LIMIT"),
    233: (0.594, "TIME LIMIT"),
    234: (0.7099, "TIME LIMIT"),
    235: (0.5457, "TIME LIMIT"),
    236: (0.6471, "TIME LIMIT"),
    237: (0.6604, "TIME LIMIT"),
    238: (0.534, "TIME LIMIT"),
    239: (0.6392, "TIME LIMIT"),
    240: (0.7126, "TIME LIMIT"),
    241: (0.5958, "OPTIMAL"),
    242: (0.582, "OPTIMAL"),
    243: (0.6443, "OPTIMAL"),
    244: (0.5506, "OPTIMAL"),
    245: (0.5908, "TIME LIMIT"),
    246: (0.712, "TIME LIMIT"),
    247: (0.5922, "OPTIMAL"),
    248: (0.6102, "TIME LIMIT"),
    249: (0.675, "TIME LIMIT"),
    250: (0.5914, "TIME LIMIT"),
    251: (0.6213, "TIME LIMIT"),
    252: (0.6772, "TIME LIMIT"),
    253: (0.5416, "OPTIMAL"),
    254: (0.6071, "TIME LIMIT"),
    255: (0.7397, "TIME LIMIT"),
    256: (0.5963, "TIME LIMIT"),
    257: (0.6485, "TIME LIMIT"),
    258: (0.733, "TIME LIMIT"),
    259: (0.5533, "TIME LIMIT"),
    260: (0.6245, "TIME LIMIT"),
    261: (0.7516, "TIME LIMIT"),
    262: (0.5284, "TIME LIMIT"),
    263: (0.6682, "TIME LIMIT"),
    264: (0.744, "TIME LIMIT"),
    265: (0.4276, "OPTIMAL"),
    266: (0.6345, "OPTIMAL"),
    267: (0.6396, "TIME LIMIT"),
    268: (0.5528, "OPTIMAL"),
    269: (0.5758, "OPTIMAL"),
    270: (0.6349, "OPTIMAL"),
    271: (0.573, "TIME LIMIT"),
    272: (0.628, "OPTIMAL"),
    273: (0.6497, "TIME LIMIT"),
    274: (0.5491, "OPTIMAL"),
    275: (0.618, "TIME LIMIT"),
    276: (0.7517, "TIME LIMIT"),
    277: (0.5543, "TIME LIMIT"),
    278: (0.6554, "TIME LIMIT"),
    279: (0.6938, "TIME LIMIT"),
    280: (0.8656, "OPTIMAL"),
    281: (0.6859, "TIME LIMIT"),
    282: (0.7012, "TIME LIMIT"),
    283: (0.5667, "TIME LIMIT"),
    284: (0.6362, "TIME LIMIT"),
    285: (0.7417, "TIME LIMIT"),
    286: (0.6102, "TIME LIMIT"),
    287: (0.6814, "TIME LIMIT"),
    288: (0.7819, "TIME LIMIT"),
    289: (0.5362, "OPTIMAL"),
    290: (0.5872, "OPTIMAL"),
    291: (0.6496, "OPTIMAL"),
    292: (0.4666, "OPTIMAL"),
    293: (0.6281, "OPTIMAL"),
    294: (0.5752, "OPTIMAL"),
    295: (0.5478, "OPTIMAL"),
    296: (0.5966, "OPTIMAL"),
    297: (0.6224, "TIME LIMIT"),
    298: (0.5441, "OPTIMAL"),
    299: (0.6822, "OPTIMAL"),
    300: (0.6657, "OPTIMAL"),
    301: (0.5553, "TIME LIMIT"),
    302: (0.5628, "TIME LIMIT"),
    303: (0.6271, "OPTIMAL"),
    304: (0.7645, "OPTIMAL"),
    305: (0.6232, "TIME LIMIT"),
    306: (0.7387, "TIME LIMIT"),
    307: (0.4959, "TIME LIMIT"),
    308: (0.5921, "OPTIMAL"),
    309: (0.6709, "TIME LIMIT"),
    310: (0.5236, "TIME LIMIT"),
    311: (0.6495, "TIME LIMIT"),
    312: (0.7444, "TIME LIMIT"),
    313: (0.537, "OPTIMAL"),
    314: (0.5829, "OPTIMAL"),
    315: (0.6263, "OPTIMAL"),
    316: (0.538, "OPTIMAL"),
    317: (0.5868, "OPTIMAL"),
    318: (0.6611, "OPTIMAL"),
    319: (0.5584, "OPTIMAL"),
    320: (0.6253, "OPTIMAL"),
    321: (0.6576, "OPTIMAL"),
    322: (0.5094, "OPTIMAL"),
    323: (0.5847, "TIME LIMIT"),
    324: (0.6358, "OPTIMAL"),
    325: (0.5146, "TIME LIMIT"),
    326: (0.6022, "OPTIMAL"),
    327: (0.6663, "OPTIMAL"),
    328: (0.5431, "TIME LIMIT"),
    329: (0.6099, "TIME LIMIT"),
    330: (0.7015, "TIME LIMIT"),
    331: (0.4972, "TIME LIMIT"),
    332: (0.6313, "TIME LIMIT"),
    333: (0.7417, "TIME LIMIT"),
    334: (0.4402, "TIME LIMIT"),
    335: (0.6546, "TIME LIMIT"),
    336: (0.6894, "TIME LIMIT"),
    337: (0.5547, "OPTIMAL"),
    338: (0.5988, "OPTIMAL"),
    339: (0.6317, "OPTIMAL"),
    340: (0.5626, "OPTIMAL"),
    341: (0.6303, "OPTIMAL"),
    342: (0.639, "OPTIMAL"),
    343: (0.5492, "TIME LIMIT"),
    344: (0.6272, "OPTIMAL"),
    345: (0.5775, "TIME LIMIT"),
    346: (0.613, "TIME LIMIT"),
    347: (0.6153, "TIME LIMIT"),
    348: (0.6984, "TIME LIMIT"),
    349: (0.5771, "TIME LIMIT"),
    350: (0.6336, "TIME LIMIT"),
    351: (0.6866, "OPTIMAL"),
    352: (0.6125, "TIME LIMIT"),
    353: (0.669, "TIME LIMIT"),
    354: (0.7322, "TIME LIMIT"),
    355: (0.5687, "TIME LIMIT"),
    356: (0.6037, "TIME LIMIT"),
    357: (0.687, "TIME LIMIT"),
    358: (0.5211, "TIME LIMIT"),
    359: (0.6316, "TIME LIMIT"),
    360: (0.7644, "TIME LIMIT"),
    361: (0.5816, "OPTIMAL"),
    362: (0.5695, "OPTIMAL"),
    363: (0.6542, "OPTIMAL"),
    364: (0.5789, "OPTIMAL"),
    365: (0.5783, "OPTIMAL"),
    366: (0.6787, "TIME LIMIT"),
    367: (0.5719, "TIME LIMIT"),
    368: (0.5973, "OPTIMAL"),
    369: (0.636, "OPTIMAL"),
    370: (0.5502, "TIME LIMIT"),
    371: (0.6338, "TIME LIMIT"),
    372: (0.7153, "TIME LIMIT"),
    373: (0.5389, "TIME LIMIT"),
    374: (0.6467, "OPTIMAL"),
    375: (0.6795, "TIME LIMIT"),
    376: (0.5123, "TIME LIMIT"),
    377: (0.6777, "TIME LIMIT"),
    378: (0.7022, "TIME LIMIT"),
    379: (0.5474, "TIME LIMIT"),
    380: (0.6345, "TIME LIMIT"),
    381: (0.7136, "TIME LIMIT"),
    382: (0.6326, "TIME LIMIT"),
    383: (0.6918, "TIME LIMIT"),
    384: (0.7716, "TIME LIMIT"),
}

ALANLAR = ["Algoritma", "Deney", "Set No", "Seed", "Seviyeler", "Fitness", "Oran", "f1", "f2", "f3", "Süre (sn)"]
_CACHE = {}


def dosyalari_bul(setler):
    bulunan = {}
    for kl in VERI_KLASORLERI:
        if Path(kl).exists():
            for f in Path(kl).glob("**/Set_*.xlsx"):
                if f.name.startswith("~$"):
                    continue
                for s in setler:
                    if f.name.startswith(f"Set_{s}_") and s not in bulunan:
                        bulunan[s] = str(f)
    eksik = [s for s in setler if s not in bulunan]
    if eksik:
        raise FileNotFoundError(f"Set dosyası bulunamadı: {eksik}")
    return bulunan


def seviye_degerleri(algo, deney):
    satir = L9[deney - 1]
    return [deg[satir[k]] for k, (_, deg) in enumerate(FAKTORLER[algo])]


def _is(job):
    algo, deney, set_no, yol, seed = job
    if set_no not in _CACHE:
        _CACHE.clear()
        _CACHE[set_no] = (K.load_instance(yol), K.sinirlari_oku(set_no, SINIRLAR_DOSYASI))
    data, bounds = _CACHE[set_no]
    v = seviye_degerleri(algo, deney)
    random.seed(seed)
    t0 = time.perf_counter()
    if algo == "MA":
        res = K.run_ma(data, bounds, pop_size=v[0], generations=v[1], crossover_rate=v[2],
                       mutation_rate=v[3], yerel_arama=MA_YEREL_ARAMA)
    else:
        res = K.run_alns(data, bounds, yikim=ALNS_YIKIM, onarim=ALNS_ONARIM,
                         n_iter=v[0], k_destroy=v[1], t_init=v[2])
    sure = time.perf_counter() - t0
    return {"Algoritma": algo, "Deney": deney, "Set No": set_no, "Seed": seed, "Seviyeler": str(v),
            "Fitness": round(res["fitness"], 4), "Oran": round(res["fitness"] / GUROBI[set_no][0], 6),
            "f1": res.get("f1", 0), "f2": round(res.get("f2", 0), 2), "f3": round(res.get("f3", 0), 2),
            "Süre (sn)": round(sure, 3)}


def sn(y):
    y = [v for v in y if v > 0]
    return -10 * math.log10(sum(1 / v ** 2 for v in y) / len(y)) if y else float("nan")


def rapor(ham_csv, cikti, sistem):
    ham = pd.read_csv(ham_csv).drop_duplicates(["Algoritma", "Deney", "Set No", "Seed"])
    deneyler, yanit, optimum = [], [], []
    for algo in ("MA", "ALNS"):
        x = ham[ham.Algoritma == algo]
        if x.empty:
            continue
        dz = x.groupby("Deney").agg(Seviyeler=("Seviyeler", "first"), Gozlem=("Oran", "size"),
                                    Ort_oran=("Oran", "mean"), Std_oran=("Oran", "std"),
                                    SN=("Oran", lambda v: sn(list(v))), Ort_sure=("Süre (sn)", "mean")).reset_index()
        dz["Ort. Gurobi'ye fark %"] = (dz["Ort_oran"] - 1) * 100
        dz.insert(0, "Algoritma", algo); deneyler.append(dz)
        secim = []
        for k, (ad, deg) in enumerate(FAKTORLER[algo]):
            sev = dz["Deney"].map(lambda d: L9[d - 1][k])
            sn_ort = [dz.loc[sev == i, "SN"].mean() for i in range(3)]
            sure_ort = [dz.loc[sev == i, "Ort_sure"].mean() for i in range(3)]
            en = max(range(3), key=lambda i: sn_ort[i]); secim.append(deg[en])
            yanit.append({"Algoritma": algo, "Faktör": ad,
                          **{f"S/N {deg[i]}": round(sn_ort[i], 4) for i in range(3)},
                          **{f"Ort. süre (sn) {deg[i]}": round(sure_ort[i], 2) for i in range(3)},
                          "Delta (etki, dB)": round(max(sn_ort) - min(sn_ort), 4), "En iyi seviye": deg[en]})
        optimum.append({"Algoritma": algo, **{ad: v for (ad, _), v in zip(FAKTORLER[algo], secim)}})
    with pd.ExcelWriter(cikti, engine="openpyxl") as w:
        for ad, df in [("Optimum", pd.DataFrame(optimum)), ("Yanit_Tablosu", pd.DataFrame(yanit)),
                       ("Deneyler", pd.concat(deneyler) if deneyler else pd.DataFrame()),
                       ("Sistem", pd.DataFrame(list(sistem.items()), columns=["Bilgi", "Değer"])), ("Ham_Veriler", ham)]:
            df.to_excel(w, sheet_name=ad, index=False)
            ws = w.sheets[ad]
            for ci, col in enumerate(df.columns, 1):
                gen = max([len(str(col))] + [len(str(v)) for v in df[col].head(40)])
                ws.column_dimensions[ws.cell(row=1, column=ci).column_letter].width = min(gen + 2, 40)
    print(f"\n[OK] Rapor: {os.path.abspath(cikti)}")
    for o in optimum:
        print("  ", o)


def sistem_bilgisi():
    return {"Tarih": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "İşletim sistemi": platform.platform(),
            "İşlemci": platform.processor(), "Python": platform.python_version(), "İşçi süreç sayısı": ISCI_SAYISI,
            "ALNS yıkım": str(ALNS_YIKIM), "ALNS onarım": str(ALNS_ONARIM), "MA yerel arama": str(MA_YEREL_ARAMA)}


if __name__ == "__main__":
    mp.freeze_support()
    os.makedirs(SONUC_KLASORU, exist_ok=True)
    onek = "TEST_" if HIZLI_TEST else ""
    setler, tohumlar = ([1, 35], TOHUMLAR[:1]) if HIZLI_TEST else (SETLER, TOHUMLAR)
    ham_csv = os.path.join(SONUC_KLASORU, f"{onek}Taguchi_Ham.csv")
    cikti = os.path.join(SONUC_KLASORU, f"{onek}Taguchi_Sonuclari.xlsx")
    sistem = sistem_bilgisi()
    print("  Ayarlar:", {k: sistem[k] for k in ("ALNS yıkım", "ALNS onarım", "MA yerel arama")})
    dosyalar = dosyalari_bul(setler)
    yapilan = set()
    if os.path.exists(ham_csv):
        o = pd.read_csv(ham_csv); yapilan = set(zip(o.Algoritma, o.Deney, o["Set No"], o.Seed))
    isler = [(a, d, s, dosyalar[s], sd) for s in setler for a in ("MA", "ALNS") for d in range(1, 10)
             for sd in tohumlar if (a, d, s, sd) not in yapilan]
    toplam = len(setler) * len(tohumlar) * 9 * 2
    print(f"\n  Sonuç dosyası: {os.path.abspath(ham_csv)}")
    print(f"  Toplam {toplam} koşu | tamamlanmış {toplam - len(isler)} | kalan {len(isler)} | işçi {ISCI_SAYISI}\n")
    if not os.path.exists(ham_csv):
        with open(ham_csv, "w", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=ALANLAR).writeheader()
    if isler:
        t0 = time.time()
        with mp.get_context("spawn").Pool(ISCI_SAYISI) as havuz:
            for n, r in enumerate(havuz.imap_unordered(_is, isler, chunksize=1), start=1):
                with open(ham_csv, "a", newline="", encoding="utf-8") as f:
                    csv.DictWriter(f, fieldnames=ALANLAR).writerow(r); f.flush(); os.fsync(f.fileno())
                if n % 20 == 0 or n == len(isler):
                    g = time.time() - t0
                    print(f"  [{n:>4}/{len(isler)}] {r['Algoritma']:<4} deney {r['Deney']} Set {r['Set No']:>3} seed={r['Seed']:<5} "
                          f"oran={r['Oran']:.4f} ({r['Süre (sn)']:.1f} sn) | geçen {g/3600:.2f} sa, tahmini kalan {g/n*(len(isler)-n)/3600:.2f} sa",
                          flush=True)
    rapor(ham_csv, cikti, sistem)
