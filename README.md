# EWS Akademik

Sistem **Early Warning System (EWS) Akademik** untuk SMK Plus Khoiriyah Hasyim. Aplikasi membantu admin, guru, wali kelas, dan wali murid memantau nilai siswa, mendeteksi anomali, menghitung deviasi performa, serta menampilkan rekomendasi intervensi.

## Tech stack

- Python 3.10+; Streamlit `>=1.30.0`.
- Pandas `>=2.0.0`, NumPy `>=1.24.0`.
- scikit-learn `>=1.3.0`, Joblib `>=1.3.0`.
- SQLAlchemy `>=2.0.0`, PyMySQL `>=1.1.0`, Cryptography `>=41.0.0`.
- Plotly `>=5.18.0`.
- Database teruji: MariaDB `10.11.16` melalui XAMPP.

## Alur sistem dan algoritma

1. `app.py` menangani login dan routing role. Password diverifikasi dengan SHA-256; hak akses memakai RBAC.
2. CSV dibaca dengan dua baris header (`header=[0, 1]`). Tiap mapel menghasilkan rerata pengetahuan, rerata keterampilan, dan nilai sikap terakhir.
3. Sembilan mapel digabung berdasarkan nama siswa menjadi vektor 27 dimensi.
4. `IsolationForest(n_estimators=100, contamination=0.1, random_state=42)` menghasilkan skor anomali.
5. Sistem menghitung `ΔK`, `ΔP`, `ΔA` terhadap `models/baseline_kelas.json`, menentukan domain anomali, lalu mengambil rekomendasi dari `REKOMENDASI`.
6. Hasil analisis disimpan pada `LOG_EWS` dan `DETAIL_EWS`.

### Format CSV

Setiap file memakai dua baris header dan 21 kolom:

| Kolom | Isi |
|---|---|
| 1 | `NO` |
| 2 | `NAMA` |
| 3–10 | 8 nilai `PENGETAHUAN` |
| 11–18 | 8 nilai `KETERAMPILAN` |
| 19–21 | 3 nilai `SIKAP`: `Baseline`, `UTS`, `UAS` |

`training - ...csv` hanya untuk melatih model/baseline. `testing - ...csv` untuk data uji/impor. Jangan mencampur prefix. Dataset testing saat ini memiliki 9 file dan 64 siswa data per file; nama dan urutan harus sama.

## Instalasi XAMPP

1. Install Python 3.10+ dan XAMPP.
2. Nyalakan **Apache** dan **MySQL** pada XAMPP Control Panel.
3. Buat database `db_ews_akademik` di `http://localhost/phpmyadmin`.
4. Import `database/db_ews_akademik.sql`, atau jalankan `python scripts/init_db.py`.
5. Install dependency:

```powershell
.\.venv\Scripts\Activate.ps1

## Struktur folder dan file

- `app.py`: entry point Streamlit, login, routing role.
- `assetss/`: dokumentasi gambar.
- `config/`: koneksi SQLAlchemy dan session.
- `data/`: dataset CSV training/testing.
- `database/db_ews_akademik.sql`: dump skema/data awal MariaDB.
- `models/`: `model_iforest.joblib` dan `baseline_kelas.json`.
- `pages/`: halaman Admin, Guru, Wali.
- `panduan/`: alur, UML, skema CSV, catatan teknis.
- `scripts/init_db.py`: membuat skema dan seed.
- `scripts/ingest_and_train.py`: alur training artifact dan ingest lama.
- `scripts/reset_import_testing.py`: reset transaksi dan impor testing eksplisit.
- `scripts/test_new_features.py`, `scripts/verify_refactor.py`: pemeriksaan fitur/refactor.
- `services/auth_service.py`: autentikasi, hashing, permission.
- `services/ews_engine.py`: vektor 27 fitur dan Isolation Forest.
- `services/report_service.py`: deviasi, domain, rekomendasi.
- `requirements.txt`: dependency Python.
- `.vscode/`: konfigurasi editor; `.continue/`: konfigurasi agen.
- `.git/`: metadata Git; `.venv/`: virtual environment lokal.

## Troubleshooting XAMPP

- Port Apache 80 bentrok: hentikan IIS/Skype atau ubah Apache ke 8080 di `httpd.conf`; akses `http://localhost:8080`.
- Port MySQL 3306 bentrok: ubah port pada `my.ini`, lalu samakan `DB_PORT`.
- Upload CSV gagal: ubah `upload_max_filesize=64M` dan `post_max_size=64M` pada `php.ini`, restart Apache. Streamlit dapat memiliki batas konfigurasi sendiri.
- Koneksi gagal: pastikan MySQL aktif, DB/user/password/port benar, dan `pymysql` terpasang. Uji dengan `python config/database.py`.
- FK gagal: cek master `KELAS`, `MATA_PELAJARAN`, `USERS`, `PENGAJARAN`; jangan `DROP TABLE` manual.

## Git ke repository pribadi

```powershell
git status
git remote -v
git remote remove origin
git remote add origin <URL_REPO_SENDIRI>
git add .
git commit -m "Reset data testing dan dokumentasi proyek"
git branch -M main
git push -u origin main
```

`<URL_REPO_SENDIRI>` harus URL GitHub/GitLab milik sendiri. Periksa `git diff`; jangan commit password produksi, `.env`, atau `.venv/`.

## Keamanan

Akun default hanya untuk testing. Gunakan password kuat, batasi akses DB, dan backup sebelum reset.

pip install -r requirements.txt
```

6. Default `config/database.py`: host `localhost`, port `3306`, user `root`, password kosong, DB `db_ews_akademik`. Override bila perlu:

```powershell
$env:DB_HOST='localhost'; $env:DB_PORT='3306'; $env:DB_USER='root'; $env:DB_PASSWORD=''; $env:DB_NAME='db_ews_akademik'
```

7. Jalankan:

```powershell
streamlit run app.py
```

## Skema database

- `USERS`, `ROLES`, `PERMISSIONS`, `USER_ROLES`, `ROLE_PERMISSIONS`: akun/RBAC.
- `KELAS`: master kelas dan wali kelas.
- `MATA_PELAJARAN`: master mapel.
- `PENGAJARAN`: relasi guru-mapel-kelas-tahun ajaran.
- `SISWA`: identitas siswa; `SISWA_KELAS`: relasi siswa-kelas.
- `NILAI_HARIAN`: 8 pertemuan pengetahuan/keterampilan.
- `NILAI_AFEKTIF_SUMATIF`: `Baseline`, `UTS`, `UAS`.
- `LOG_EWS`, `DETAIL_EWS`: eksekusi dan detail analisis.
- `REKOMENDASI`: master saran intervensi.

FK nilai ke siswa/pengajaran memakai `ON DELETE CASCADE`. Reset mempertahankan user, role, kelas, mapel, pengajaran, dan rekomendasi.

## Akun default

| Role | Username | Password |
|---|---|---|
| Admin | `admin` | `admin123` |
| Guru/Wali Kelas | `guru` | `guru123` |
| Wali Murid | `wali` | `wali123` |
| Guru mapel | `guru_pa`, `guru_pkn`, `guru_bind`, `guru_bing`, `guru_mat`, `guru_pes`, `guru_pm1`, `guru_pm2`, `guru_pm3` | `guru123` |

Ganti password default sebelum deployment.

## Reset dan impor data testing

Gunakan `scripts/reset_import_testing.py`. Skrip membaca hanya nama eksplisit: `testing - BIND.csv`, `testing - BING.csv`, `testing - MAT.csv`, `testing - PA.csv`, `testing - PES.csv`, `testing - PKN.csv`, `testing - PM1.csv`, `testing - PM2.csv`, dan `testing - PM3.csv`. File `training` tidak dibaca.

Skrip menghapus `DETAIL_EWS`, `LOG_EWS`, `NILAI_HARIAN`, `NILAI_AFEKTIF_SUMATIF`, `SISWA_KELAS`, `SISWA` dalam satu transaksi, lalu mengimpor siswa dan nilai. Master tetap ada.

```powershell
.\.venv\Scripts\Activate.ps1
python scripts/reset_import_testing.py
```

Validasi aktual: 64 `SISWA`, 64 `SISWA_KELAS`, 4.608 `NILAI_HARIAN`, 1.728 `NILAI_AFEKTIF_SUMATIF`.

## Panduan penggunaan

1. Login.
2. Admin kelola user, kelas, mapel, pengajaran, dan impor.
3. Guru/wali kelas buka dashboard, pilih siswa/kelas, lihat nilai, jalankan analisis, dan periksa rekomendasi.
4. Wali murid melihat ringkasan siswa terhubung.
5. Hasil tersedia di dashboard/laporan.

## Screenshots

Letakkan gambar dalam `assets/`.

![Halaman Login](assets/01-login.png)
![Dashboard Admin](assets/02-dashboard-admin.png)
![Dashboard Guru](assets/03-dashboard-guru.png)
![Dashboard Wali](assets/04-dashboard-wali.png)
![Proses Import](assets/05-monitoring.png)
![Hasil Laporan](assets/06-hasil-laporan.png)
