"""
=====================================================================
 TUGAS ALGORITMA GENETIKA (GENETIC ALGORITHM)
 Implementasi GA untuk mencari kata dalam Kamus Bahasa Daerah (Bugis)
=====================================================================

Cara kerja singkat:
- Kamus disimpan dalam database SQLite (kamus_bugis.db) berisi >=10 kata
  Bahasa Bugis beserta artinya.
- User memilih salah satu kata dalam kamus sebagai TARGET pencarian.
- Algoritma Genetika akan "mencari" kata target tersebut, dimulai dari
  populasi kromosom (huruf-huruf acak) yang berevolusi melalui proses:
  hitung fitness -> seleksi roulette wheel -> crossover -> mutasi ->
  generasi baru, sampai kromosom mendekati/menyamai kata target.

Catatan:
- random.seed(42) dipasang agar hasil program KONSISTEN setiap kali
  dijalankan (memudahkan penyusunan laporan & screenshot). Hapus atau
  ganti baris tersebut jika ingin hasil acak yang berbeda setiap run.
"""

import sqlite3
import random
import string
import os

random.seed(42)  # hapus baris ini jika ingin hasil acak berbeda setiap run

DB_FILE = "kamus_bugis.db"
JUMLAH_POPULASI = 6     # jumlah individu dalam populasi (genap, agar mudah dipasangkan)
PELUANG_CROSSOVER = 0.8  # probabilitas sepasang induk melakukan crossover
PELUANG_MUTASI = 0.1     # probabilitas tiap gen mengalami mutasi
ALPHABET = string.ascii_uppercase

# Menyimpan seluruh kondisi/hasil proses GA agar bisa ditampilkan lagi
# lewat menu 4-9 tanpa harus mengulang dari awal.
state = {
    "target": None,
    "populasi": [],
    "fitness": [],
    "probabilitas": [],
    "interval": [],
    "terpilih": [],
    "pasangan_crossover": [],
    "hasil_crossover": [],
    "hasil_mutasi": [],
    "generasi_baru": [],
    "generasi_ke": 0,
}


# =====================================================================
# BAGIAN 1: DATABASE KAMUS BAHASA BUGIS
# =====================================================================

def setup_database():
    """Membuat database kamus (jika belum ada) dan mengisi data awal minimal 10 kata."""
    file_baru = not os.path.exists(DB_FILE)
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS kamus (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kata TEXT NOT NULL,
            arti TEXT NOT NULL
        )
    """)
    if file_baru:
        data_awal = [
            ("BALE", "ikan"),
            ("BOSI", "hujan"),
            ("ARUA", "delapan"),
            ("ALAI", "ambil"),
            ("ACCA", "pintar"),
            ("CAWA", "tertawa"),
            ("GAHU", "biru"),
            ("BERE", "beri"),
            ("GORA", "teriak"),
            ("ASSE", "sedikit"),
        ]
        cur.executemany("INSERT INTO kamus (kata, arti) VALUES (?, ?)", data_awal)
        conn.commit()
    conn.close()


def ambil_semua_kamus():
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    cur.execute("SELECT id, kata, arti FROM kamus ORDER BY id")
    hasil = cur.fetchall()
    conn.close()
    return hasil


def cari_kata_di_kamus(kata_dicari):
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    like_pattern = f"%{kata_dicari.upper()}%"
    cur.execute("SELECT id, kata, arti FROM kamus WHERE kata LIKE ?", (like_pattern,))
    hasil = cur.fetchall()
    conn.close()
    return hasil


def menu_tampilkan_kamus():
    print("\n=== DAFTAR KAMUS BAHASA BUGIS ===")
    data = ambil_semua_kamus()
    print(f"{'ID':<4}{'Kata Bugis':<15}{'Arti (Indonesia)':<20}")
    print("-" * 40)
    for id_, kata, arti in data:
        print(f"{id_:<4}{kata:<15}{arti:<20}")


def menu_cari_kata():
    kata = input("Masukkan kata yang ingin dicari: ").strip()
    if not kata:
        print("Kata tidak boleh kosong.")
        return
    hasil = cari_kata_di_kamus(kata)
    if hasil:
        print("\nDitemukan:")
        for id_, k, a in hasil:
            print(f" - {k} = {a}")
    else:
        print(f"Kata '{kata}' tidak ditemukan dalam kamus.")


# =====================================================================
# BAGIAN 2: FUNGSI-FUNGSI ALGORITMA GENETIKA
# =====================================================================

def buat_individu_acak(panjang):
    return "".join(random.choice(ALPHABET) for _ in range(panjang))


def buat_populasi_awal(target):
    panjang = len(target)
    return [buat_individu_acak(panjang) for _ in range(JUMLAH_POPULASI)]


def hitung_fitness(individu, target):
    """Fitness = (jumlah huruf yang cocok pada posisi yang sama) / panjang kata."""
    cocok = sum(1 for a, b in zip(individu, target) if a == b)
    return cocok / len(target)


def proses_hitung_fitness():
    target = state["target"]
    state["fitness"] = [hitung_fitness(ind, target) for ind in state["populasi"]]


def proses_seleksi_roulette():
    """Menghitung probabilitas & interval kumulatif, lalu memilih individu
    baru sebanyak JUMLAH_POPULASI menggunakan mekanisme roulette wheel."""
    fitness = state["fitness"]
    total_fitness = sum(fitness)

    if total_fitness == 0:
        # Jika seluruh individu bernilai fitness 0, gunakan probabilitas seragam
        # agar roulette wheel tetap dapat berjalan (mencegah pembagian dengan nol).
        probabilitas = [1 / len(fitness) for _ in fitness]
    else:
        probabilitas = [f / total_fitness for f in fitness]

    interval = []
    batas_bawah = 0.0
    for p in probabilitas:
        batas_atas = batas_bawah + p
        interval.append((batas_bawah, batas_atas))
        batas_bawah = batas_atas

    state["probabilitas"] = probabilitas
    state["interval"] = interval

    terpilih = []
    for _ in range(JUMLAH_POPULASI):
        r = random.random()
        for i, (bawah, atas) in enumerate(interval):
            if bawah <= r < atas or (i == len(interval) - 1 and r == 1.0):
                terpilih.append(state["populasi"][i])
                break
    state["terpilih"] = terpilih


def crossover_satu_titik(induk1, induk2):
    panjang = len(induk1)
    if panjang < 2:
        return induk1, induk2
    titik = random.randint(1, panjang - 1)
    anak1 = induk1[:titik] + induk2[titik:]
    anak2 = induk2[:titik] + induk1[titik:]
    return anak1, anak2, titik


def proses_crossover():
    terpilih = state["terpilih"]
    pasangan_info = []
    hasil_anak = []
    for i in range(0, len(terpilih) - 1, 2):
        induk1, induk2 = terpilih[i], terpilih[i + 1]
        if random.random() < PELUANG_CROSSOVER:
            anak1, anak2, titik = crossover_satu_titik(induk1, induk2)
            pasangan_info.append((induk1, induk2, titik, anak1, anak2))
        else:
            anak1, anak2 = induk1, induk2
            pasangan_info.append((induk1, induk2, None, anak1, anak2))
        hasil_anak.extend([anak1, anak2])

    state["pasangan_crossover"] = pasangan_info
    state["hasil_crossover"] = hasil_anak


def mutasi_individu(individu):
    hasil = list(individu)
    posisi_mutasi = []
    for i in range(len(hasil)):
        if random.random() < PELUANG_MUTASI:
            huruf_baru = random.choice([c for c in ALPHABET if c != hasil[i]])
            posisi_mutasi.append((i + 1, hasil[i], huruf_baru))
            hasil[i] = huruf_baru
    return "".join(hasil), posisi_mutasi


def proses_mutasi():
    hasil_mutasi = []
    detail_mutasi = []
    for individu in state["hasil_crossover"]:
        baru, posisi = mutasi_individu(individu)
        hasil_mutasi.append(baru)
        detail_mutasi.append((individu, baru, posisi))
    state["hasil_mutasi"] = hasil_mutasi
    state["detail_mutasi"] = detail_mutasi


def proses_generasi_baru():
    state["generasi_baru"] = state["hasil_mutasi"]
    state["generasi_ke"] += 1
    state["populasi"] = state["generasi_baru"]


# =====================================================================
# BAGIAN 3: TAMPILAN / MENU UNTUK SETIAP TAHAP GA
# =====================================================================

def perlu_populasi():
    if not state["populasi"] or state["target"] is None:
        print("\nBelum ada proses GA yang berjalan. Jalankan menu 3 terlebih dahulu.")
        return False
    return True


def menu_tampilkan_populasi():
    if not perlu_populasi():
        return
    print(f"\n=== POPULASI GENERASI KE-{state['generasi_ke']} (Target: {state['target']}) ===")
    for i, ind in enumerate(state["populasi"], start=1):
        print(f"Individu {i}: {ind}")


def menu_hasil_fitness():
    if not state["fitness"]:
        print("\nBelum ada data fitness. Jalankan menu 3 terlebih dahulu.")
        return
    print(f"\n=== HASIL FITNESS (Target: {state['target']}) ===")
    print(f"{'Individu':<12}{'Kromosom':<12}{'Cocok':<8}{'Fitness':<10}")
    for i, (ind, f) in enumerate(zip(state["populasi"], state["fitness"]), start=1):
        cocok = round(f * len(state["target"]))
        print(f"{i:<12}{ind:<12}{cocok:<8}{f:<10.3f}")


def menu_seleksi_roulette():
    if not state["interval"]:
        print("\nBelum ada data seleksi. Jalankan menu 3 terlebih dahulu.")
        return
    print("\n=== TABEL PROBABILITAS & INTERVAL ROULETTE WHEEL ===")
    print(f"{'Individu':<12}{'Fitness':<10}{'Probabilitas':<14}{'Interval':<20}")
    for i, (ind, f, p, (bawah, atas)) in enumerate(
        zip(state["populasi"], state["fitness"], state["probabilitas"], state["interval"]), start=1
    ):
        interval_str = f"{bawah:.3f} - {atas:.3f}"
        print(f"{i:<12}{f:<10.3f}{p:<14.3f}{interval_str:<20}")

    print("\nHasil individu terpilih (setelah diputar roulette wheel):")
    for i, ind in enumerate(state["terpilih"], start=1):
        print(f"Terpilih {i}: {ind}")


def menu_crossover():
    if not state["pasangan_crossover"]:
        print("\nBelum ada data crossover. Jalankan menu 3 terlebih dahulu.")
        return
    print(f"\n=== PROSES CROSSOVER (peluang crossover = {PELUANG_CROSSOVER}) ===")
    for i, (i1, i2, titik, a1, a2) in enumerate(state["pasangan_crossover"], start=1):
        print(f"\nPasangan {i}:")
        print(f"  Induk 1        : {i1}")
        print(f"  Induk 2        : {i2}")
        if titik is not None:
            print(f"  Titik potong   : posisi {titik}")
            print(f"  Anak 1         : {i1[:titik]} + {i2[titik:]} = {a1}")
            print(f"  Anak 2         : {i2[:titik]} + {i1[titik:]} = {a2}")
        else:
            print("  (Tidak terjadi crossover, anak = salinan induk)")
            print(f"  Anak 1         : {a1}")
            print(f"  Anak 2         : {a2}")


def menu_mutasi():
    if not state.get("detail_mutasi"):
        print("\nBelum ada data mutasi. Jalankan menu 3 terlebih dahulu.")
        return
    print(f"\n=== PROSES MUTASI (peluang mutasi per gen = {PELUANG_MUTASI}) ===")
    for i, (sebelum, sesudah, posisi) in enumerate(state["detail_mutasi"], start=1):
        print(f"\nIndividu {i}:")
        print(f"  Sebelum mutasi : {sebelum}")
        if posisi:
            for (p, lama, baru) in posisi:
                print(f"  Mutasi posisi {p}: '{lama}' -> '{baru}'")
        else:
            print("  (Tidak terjadi mutasi)")
        print(f"  Sesudah mutasi : {sesudah}")


def menu_generasi_baru():
    if not state["generasi_baru"]:
        print("\nBelum ada generasi baru. Jalankan menu 3 terlebih dahulu.")
        return
    target = state["target"]
    print(f"\n=== GENERASI KE-{state['generasi_ke']} (HASIL AKHIR) ===")
    fitness_baru = [hitung_fitness(ind, target) for ind in state["generasi_baru"]]
    print(f"{'Individu':<12}{'Kromosom':<12}{'Fitness':<10}")
    for i, (ind, f) in enumerate(zip(state["generasi_baru"], fitness_baru), start=1):
        print(f"{i:<12}{ind:<12}{f:<10.3f}")
    terbaik_idx = fitness_baru.index(max(fitness_baru))
    print(f"\nIndividu terbaik: {state['generasi_baru'][terbaik_idx]} "
          f"(fitness = {fitness_baru[terbaik_idx]:.3f}) menuju target '{target}'")
    if state["generasi_baru"][terbaik_idx] == target:
        print(">> Target berhasil ditemukan!")


# =====================================================================
# BAGIAN 4: MENJALANKAN SATU SIKLUS PENUH ALGORITMA GENETIKA (MENU 3)
# =====================================================================

def menu_jalankan_ga():
    data_kamus = ambil_semua_kamus()
    print("\nPilih kata target (kata yang akan 'dicari' oleh algoritma genetika):")
    for id_, kata, arti in data_kamus:
        print(f" {id_}. {kata} ({arti})")
    pilihan = input("Masukkan ID kata target: ").strip()

    target = None
    for id_, kata, arti in data_kamus:
        if str(id_) == pilihan:
            target = kata
            break
    if target is None:
        print("Pilihan tidak valid.")
        return

    try:
        jumlah_generasi = int(input("Jumlah generasi yang ingin dijalankan (minimal 1): ").strip() or "1")
        if jumlah_generasi < 1:
            jumlah_generasi = 1
    except ValueError:
        jumlah_generasi = 1

    state["target"] = target
    state["populasi"] = buat_populasi_awal(target)
    state["generasi_ke"] = 0

    print(f"\n>>> Menjalankan Algoritma Genetika untuk target kata: {target} <<<")

    for gen in range(jumlah_generasi):
        print(f"\n----------------------------------------------------")
        print(f"                 PROSES GENERASI KE-{gen + 1}")
        print(f"----------------------------------------------------")

        menu_tampilkan_populasi()

        proses_hitung_fitness()
        menu_hasil_fitness()

        proses_seleksi_roulette()
        menu_seleksi_roulette()

        proses_crossover()
        menu_crossover()

        proses_mutasi()
        menu_mutasi()

        proses_generasi_baru()
        menu_generasi_baru()


# =====================================================================
# BAGIAN 5: MENU UTAMA PROGRAM
# =====================================================================

def tampilkan_menu():
    print("\n=== Kamus Bahasa Daerah (Bugis) & Algoritma Genetika ===")
    print("1. Tampilkan Kamus")
    print("2. Cari Kata")
    print("3. Jalankan Algoritma Genetika")
    print("4. Tampilkan Populasi")
    print("5. Hasil Fitness")
    print("6. Seleksi Roulette")
    print("7. Cross Over")
    print("8. Mutasi")
    print("9. Generasi Baru")
    print("10. Keluar")


def main():
    setup_database()
    while True:
        tampilkan_menu()
        pilihan = input("Pilih menu (1-10): ").strip()

        if pilihan == "1":
            menu_tampilkan_kamus()
        elif pilihan == "2":
            menu_cari_kata()
        elif pilihan == "3":
            menu_jalankan_ga()
        elif pilihan == "4":
            menu_tampilkan_populasi()
        elif pilihan == "5":
            menu_hasil_fitness()
        elif pilihan == "6":
            menu_seleksi_roulette()
        elif pilihan == "7":
            menu_crossover()
        elif pilihan == "8":
            menu_mutasi()
        elif pilihan == "9":
            menu_generasi_baru()
        elif pilihan == "10":
            print("Terima kasih. Program selesai.")
            break
        else:
            print("Pilihan tidak valid, silakan coba lagi.")


if __name__ == "__main__":
    main()
