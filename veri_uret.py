# -*- coding: utf-8 -*-
"""
veri_uret.py — 384 test probleminin üretimi
Tam faktöriyel tasarım: |I| x |J| x |T| x bütçe x takvim doluluğu = 4 x 4 x 4 x 2 x 3 = 384
Her problem kendi set numarasıyla tohumlanır; aynı kodla birebir yeniden üretilebilir.
Çıktı: data/raw/Set_<no>_N<|I|>_J<|J|>_T<|T|>_<bütçe>_<doluluk>.xlsx
"""
import os
import random
import pandas as pd


def generate_and_save_dataset(
    n_person,
    n_activity,
    n_days,
    budget_type,
    calendar_type,
    set_no,
    output_dir='data/raw',
):
  random.seed(set_no)

  # --- KÜMELER ---
  I = [f'i{i}' for i in range(1, n_person + 1)]
  J = [f'j{j}' for j in range(1, n_activity + 1)]
  T = [f't{t}' for t in range(1, n_days + 1)]

  # --- ETKİNLİK DAĞILIMI (%30 Sabit, %70 Esnek) ---
  n_fixed = max(1, int(n_activity * 0.3))
  n_flexible = n_activity - n_fixed

  fixed_activities = J[:n_fixed]
  flex_activities = J[n_fixed:]

  b = {}
  # Sabitler: Takvimde rastgele seçilen tek bir günde açılabilir
  for j in fixed_activities:
    secilen_gun = random.choice(T)
    for t in T:
      b[(j, t)] = 1 if t == secilen_gun else 0

  # Esnekler: Planlama dönemindeki tüm günlerde açılabilir
  for j in flex_activities:
    for t in T:
      b[(j, t)] = 1

  # --- MODEL PARAMETRELERİ ---
  p = {(i, j): random.randint(1, 10) for i in I for j in J}  # İlgi puanı (1-10)
  h = {i: random.randint(0, 30) for i in I}  # Geçmiş puan (0-30)
  c = {
      j: random.randint(200, 1000) for j in J
  }  # Kişi başı maliyet (200-1000 TL)

  # --- ÇALIŞAN TAKVİM MÜSAİTLİĞİ (d_it) ---
  # Yoğun: %70 dolu -> %30 müsait
  # Orta: %50 dolu -> %50 müsait
  # Seyrek: %30 dolu -> %70 müsait
  avail_rates = {'yogun': 0.30, 'orta': 0.50, 'seyrek': 0.70}
  avail_oran = avail_rates.get(calendar_type, 0.50)
  d = {(i, t): 1 if random.random() < avail_oran else 0 for i in I for t in T}

  # --- KURUMSAL BÜTÇE HESABI ---
  avg_cost = sum(c.values()) / len(c)
  katilim_carpani = 0.3 if budget_type == 'az' else 0.7
  budget_limit = int(n_person * avg_cost * (n_days / 14.0) * katilim_carpani)

  # --- EXCEL ÇIKTISI ---
  os.makedirs(output_dir, exist_ok=True)
  filename = f'Set_{set_no}_N{n_person}_J{n_activity}_T{n_days}_{budget_type}_{calendar_type}.xlsx'
  file_path = os.path.join(output_dir, filename)

  with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
    # 1. Ozet Sayfası
    df_ozet = pd.DataFrame([{
        'set_no': set_no,
        'n_person': n_person,
        'n_activity': n_activity,
        'n_days': n_days,
        'n_fixed': n_fixed,
        'n_flexible': n_flexible,
        'budget': budget_limit,
        'budget_type': budget_type,
        'avail_level': calendar_type,
        'avail_oran': avail_oran,
    }])
    df_ozet.to_excel(writer, sheet_name='Ozet', index=False)

    # 2. İlgi Puanları
    pd.Series(p).unstack().to_excel(writer, sheet_name='Ilgi_Puanlari')

    # 3. Personel Geçmiş Puanları (h_i)
    pd.DataFrame({'Gecmis_Puan': pd.Series(h)}).to_excel(
        writer, sheet_name='Personel_H'
    )

    # 4. Maliyet (c_j)
    pd.DataFrame({'Maliyet': pd.Series(c)}).to_excel(
        writer, sheet_name='Maliyet_C'
    )

    # 5. Katılımcı Uygunluğu (d_it)
    pd.Series(d).unstack().to_excel(writer, sheet_name='Uygunluk_D')

    # 6. Etkinlik Uygunluğu (b_jt)
    pd.Series(b).unstack().to_excel(writer, sheet_name='Etkinlik_B')

  return file_path


if __name__ == '__main__':
  # Tam Faktöriyel Tasarım: 4 x 4 x 4 x 2 x 3 = 384 Senaryo
  N_list = [250, 500, 1000, 1500]
  J_list = [10, 20, 30, 40]
  T_list = [7, 14, 21, 28]
  budget_types = ['az', 'bol']
  calendar_types = ['yogun', 'orta', 'seyrek']

  total = (
      len(N_list)
      * len(J_list)
      * len(T_list)
      * len(budget_types)
      * len(calendar_types)
  )
  print(f'Toplam {total} adet senaryo üretimi başlatılıyor...')

  set_no = 1
  for n in N_list:
    for j in J_list:
      for t in T_list:
        for b_tip in budget_types:
          for c_tip in calendar_types:
            path = generate_and_save_dataset(n, j, t, b_tip, c_tip, set_no)
            if set_no % 25 == 0 or set_no == total:
              print(f'[{set_no}/{total}] Üretildi: {path}')
            set_no += 1

  print("\nTüm veri setleri 'data/raw/' dizinine başarıyla kaydedildi.")
