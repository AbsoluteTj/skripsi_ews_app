import hashlib
import os
import sys
import uuid
from sqlalchemy import text

# ponytail: root dir append manual untuk eksekusi CLI mandiri
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from config.database import engine

DDL_STATEMENTS = [
    """CREATE TABLE IF NOT EXISTS USERS (
        id_user VARCHAR(36) PRIMARY KEY,
        username VARCHAR(50) UNIQUE NOT NULL,
        password VARCHAR(255) NOT NULL,
        nama_lengkap VARCHAR(100) NOT NULL,
        email VARCHAR(100),
        is_active BOOLEAN DEFAULT TRUE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
    """CREATE TABLE IF NOT EXISTS ROLES (
        id_role VARCHAR(36) PRIMARY KEY,
        nama_role VARCHAR(50) UNIQUE NOT NULL,
        keterangan VARCHAR(255)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
    """CREATE TABLE IF NOT EXISTS PERMISSIONS (
        id_permission VARCHAR(36) PRIMARY KEY,
        nama_permission VARCHAR(100) UNIQUE NOT NULL,
        keterangan VARCHAR(255)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
    """CREATE TABLE IF NOT EXISTS ROLE_PERMISSIONS (
        id_role VARCHAR(36),
        id_permission VARCHAR(36),
        PRIMARY KEY (id_role, id_permission),
        FOREIGN KEY (id_role) REFERENCES ROLES(id_role) ON DELETE CASCADE,
        FOREIGN KEY (id_permission) REFERENCES PERMISSIONS(id_permission) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
    """CREATE TABLE IF NOT EXISTS USER_ROLES (
        id_user VARCHAR(36),
        id_role VARCHAR(36),
        PRIMARY KEY (id_user, id_role),
        FOREIGN KEY (id_user) REFERENCES USERS(id_user) ON DELETE CASCADE,
        FOREIGN KEY (id_role) REFERENCES ROLES(id_role) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
    """CREATE TABLE IF NOT EXISTS KELAS (
        id_kelas VARCHAR(36) PRIMARY KEY,
        nama_kelas VARCHAR(50) NOT NULL,
        tingkat VARCHAR(10) DEFAULT 'X',
        tahun_ajaran VARCHAR(20),
        id_wali_kelas VARCHAR(36),
        FOREIGN KEY (id_wali_kelas) REFERENCES USERS(id_user) ON DELETE SET NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
    """CREATE TABLE IF NOT EXISTS SISWA (
        id_siswa VARCHAR(36) PRIMARY KEY,
        kode_siswa VARCHAR(50) UNIQUE NOT NULL,
        nama_siswa VARCHAR(100) NOT NULL,
        id_user_wali VARCHAR(36),
        FOREIGN KEY (id_user_wali) REFERENCES USERS(id_user) ON DELETE SET NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
    """CREATE TABLE IF NOT EXISTS SISWA_KELAS (
        id_siswa_kelas VARCHAR(36) PRIMARY KEY,
        id_siswa VARCHAR(36),
        id_kelas VARCHAR(36),
        tahun_ajaran VARCHAR(20),
        status ENUM('Aktif', 'Lulus', 'Mutasi') DEFAULT 'Aktif',
        FOREIGN KEY (id_siswa) REFERENCES SISWA(id_siswa) ON DELETE CASCADE,
        FOREIGN KEY (id_kelas) REFERENCES KELAS(id_kelas) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
    """CREATE TABLE IF NOT EXISTS MATA_PELAJARAN (
        id_mapel VARCHAR(36) PRIMARY KEY,
        kode_mapel VARCHAR(20) UNIQUE NOT NULL,
        nama_mapel VARCHAR(100) NOT NULL,
        kategori VARCHAR(50)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
    """CREATE TABLE IF NOT EXISTS PENGAJARAN (
        id_pengajaran VARCHAR(36) PRIMARY KEY,
        id_guru VARCHAR(36),
        id_mapel VARCHAR(36),
        id_kelas VARCHAR(36),
        tahun_ajaran VARCHAR(20),
        FOREIGN KEY (id_guru) REFERENCES USERS(id_user) ON DELETE CASCADE,
        FOREIGN KEY (id_mapel) REFERENCES MATA_PELAJARAN(id_mapel) ON DELETE CASCADE,
        FOREIGN KEY (id_kelas) REFERENCES KELAS(id_kelas) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
    """CREATE TABLE IF NOT EXISTS NILAI_HARIAN (
        id_nilai VARCHAR(36) PRIMARY KEY,
        id_siswa VARCHAR(36),
        id_pengajaran VARCHAR(36),
        pertemuan_ke INT NOT NULL,
        nilai_pengetahuan FLOAT,
        nilai_keterampilan FLOAT,
        tanggal_input DATE,
        FOREIGN KEY (id_siswa) REFERENCES SISWA(id_siswa) ON DELETE CASCADE,
        FOREIGN KEY (id_pengajaran) REFERENCES PENGAJARAN(id_pengajaran) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
    """CREATE TABLE IF NOT EXISTS NILAI_AFEKTIF_SUMATIF (
        id_afektif VARCHAR(36) PRIMARY KEY,
        id_siswa VARCHAR(36),
        id_pengajaran VARCHAR(36),
        jenis_evaluasi ENUM('Baseline', 'UTS', 'UAS') NOT NULL,
        nilai_sikap FLOAT NOT NULL,
        tanggal_input DATE,
        FOREIGN KEY (id_siswa) REFERENCES SISWA(id_siswa) ON DELETE CASCADE,
        FOREIGN KEY (id_pengajaran) REFERENCES PENGAJARAN(id_pengajaran) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
    """CREATE TABLE IF NOT EXISTS LOG_EWS (
        id_log VARCHAR(36) PRIMARY KEY,
        id_kelas VARCHAR(36),
        tanggal_eksekusi DATETIME DEFAULT CURRENT_TIMESTAMP,
        jumlah_siswa_terisolasi INT DEFAULT 0,
        score_threshold FLOAT DEFAULT 0.50,
        FOREIGN KEY (id_kelas) REFERENCES KELAS(id_kelas) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
    """CREATE TABLE IF NOT EXISTS REKOMENDASI (
        id_rekomendasi VARCHAR(36) PRIMARY KEY,
        kategori_anomali ENUM('Underperform', 'Outperform') NOT NULL,
        domain_fokus VARCHAR(50) NOT NULL,
        saran_intervensi TEXT NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
    """CREATE TABLE IF NOT EXISTS DETAIL_EWS (
        id_detail VARCHAR(36) PRIMARY KEY,
        id_log VARCHAR(36),
        id_siswa VARCHAR(36),
        id_mapel VARCHAR(36),
        anomaly_score FLOAT NOT NULL,
        status_anomali ENUM('Normal', 'Underperform', 'Outperform') NOT NULL,
        deviasi_kognitif FLOAT DEFAULT 0.0,
        deviasi_psikomotorik FLOAT DEFAULT 0.0,
        deviasi_afektif FLOAT DEFAULT 0.0,
        domain_anomali VARCHAR(50),
        id_rekomendasi VARCHAR(36),
        FOREIGN KEY (id_log) REFERENCES LOG_EWS(id_log) ON DELETE CASCADE,
        FOREIGN KEY (id_siswa) REFERENCES SISWA(id_siswa) ON DELETE CASCADE,
        FOREIGN KEY (id_mapel) REFERENCES MATA_PELAJARAN(id_mapel) ON DELETE SET NULL,
        FOREIGN KEY (id_rekomendasi) REFERENCES REKOMENDASI(id_rekomendasi) ON DELETE SET NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
]


DEFAULT_ROLES = [
    ("Admin", "Administrator Sistem"),
    ("Guru", "Guru Mata Pelajaran"),
    ("Wali Kelas", "Wali Kelas Siswa"),
    ("Wali Murid", "Orang Tua / Wali Siswa"),
]

DEFAULT_PERMISSIONS = [
    ("manage_users", "Kelola Akun Pengguna"),
    ("manage_roles", "Kelola Hak Akses & Role RBAC"),
    ("manage_master", "Kelola Master Data Akademik"),
    ("input_nilai", "Input Nilai Harian dan Afektif"),
    ("view_ews", "Akses Dashboard Analitik EWS"),
    ("view_rekomendasi", "Akses Rekomendasi Intervensi Akademik"),
]

DEFAULT_REKOMENDASI = [
    (
        "Underperform",
        "Kognitif",
        "Siswa membutuhkan pendampingan remedial kognitif dan latihan soal terarah untuk memahami konsep materi yang belum tuntas.",
    ),
    (
        "Underperform",
        "Psikomotorik",
        "Siswa memerlukan asistensi praktikum langsung dan penjadwalan remedial praktik keterampilan di laboratorium kejuruan.",
    ),
    (
        "Underperform",
        "Afektif",
        "Perlu pembinaan sikap dan motivasi belajar melalui konseling personal bersama Wali Kelas dan Guru Bimbingan Konseling.",
    ),
    (
        "Underperform",
        "Multi-Domain",
        "Diperlukan intervensi akademik terpadu lintas domain oleh dewan guru mapel, wali kelas, serta koordinasi intensif bersama wali murid.",
    ),
    (
        "Outperform",
        "Kognitif",
        "Diberikan penugasan materi pengayaan tingkat lanjut dan dipersiapkan mengikuti seleksi olimpiade/kompetisi akademik.",
    ),
    (
        "Outperform",
        "Psikomotorik",
        "Dilibatkan dalam proyek kejuruan tingkat lanjut dan diberdayakan sebagai tutor sebaya praktikum di kelas.",
    ),
    (
        "Outperform",
        "Afektif",
        "Diberikan apresiasi kepemimpinan kelas dan dilibatkan dalam kegiatan mentoring rekan sebaya untuk keteladanan karakter.",
    ),
    (
        "Outperform",
        "Multi-Domain",
        "Direkomendasikan program akselerasi pengayaan terpadu dan pembinaan khusus perwakilan kompetisi kejuruan sekolah.",
    ),
]

DEFAULT_KELAS_X = [
    ("X Animasi", "X", "2023/2024"),
    ("X DKV", "X", "2023/2024"),
    ("X TKJ", "X", "2023/2024"),
    ("X RPL", "X", "2023/2024"),
]

DEFAULT_MAPEL = [
    ("MAPEL_PA", "Pendidikan Agama dan Budi Pekerti", "Muatan Nasional"),
    ("MAPEL_PKN", "Pendidikan Pancasila dan Kewarganegaraan", "Muatan Nasional"),
    ("MAPEL_BIND", "Bahasa Indonesia", "Muatan Nasional"),
    ("MAPEL_BING", "Bahasa Inggris", "Muatan Nasional"),
    ("MAPEL_MAT", "Matematika", "Muatan Nasional"),
    ("MAPEL_PES", "Pendidikan Jasmani Olahraga dan Kesehatan", "Muatan Kewilayahan"),
    ("MAPEL_PM1", "Desain Grafis Percetakan", "Peminatan Kejuruan"),
    ("MAPEL_PM2", "Animasi 2D dan 3D", "Peminatan Kejuruan"),
    ("MAPEL_PM3", "Produk Kreatif dan Kewirausahaan", "Peminatan Kejuruan"),
]

TEACHER_PROFILES = [
    ("guru_pa", "Ahmad Fauzi, M.Pd.I", "guru_pa@smkkh.sch.id", "MAPEL_PA"),
    ("guru_pkn", "Siti Rahmawati, S.Pd.", "guru_pkn@smkkh.sch.id", "MAPEL_PKN"),
    ("guru_bind", "Budi Santoso, M.Pd.", "guru_bind@smkkh.sch.id", "MAPEL_BIND"),
    ("guru_bing", "Dewi Lestari, S.Pd.", "guru_bing@smkkh.sch.id", "MAPEL_BING"),
    ("guru_mat", "Rina Wulandari, M.Si.", "guru_mat@smkkh.sch.id", "MAPEL_MAT"),
    ("guru_pes", "Agus Setiawan, S.Pd.Or.", "guru_pes@smkkh.sch.id", "MAPEL_PES"),
    ("guru_pm1", "Eko Prasetyo, S.Kom.", "guru_pm1@smkkh.sch.id", "MAPEL_PM1"),
    ("guru_pm2", "Fajar Hidayat, S.Sn.", "guru_pm2@smkkh.sch.id", "MAPEL_PM2"),
    ("guru_pm3", "Hendra Wijaya, S.E.", "guru_pm3@smkkh.sch.id", "MAPEL_PM3"),
]


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()



def init_database():
    with engine.connect() as conn:
        try:
            conn.execute(text("SET FOREIGN_KEY_CHECKS = 0;"))
            for tbl in [
                "DETAIL_EWS", "LOG_EWS", "REKOMENDASI", "NILAI_AFEKTIF_SUMATIF",
                "NILAI_HARIAN", "PENGAJARAN", "MATA_PELAJARAN", "SISWA_KELAS",
                "SISWA", "KELAS", "USER_ROLES", "ROLE_PERMISSIONS", "PERMISSIONS",
                "ROLES", "USERS"
            ]:
                conn.execute(text(f"DROP TABLE IF EXISTS {tbl};"))
            conn.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))

            for ddl in DDL_STATEMENTS:
                conn.execute(text(ddl))

            role_map = {}
            for nama_role, keterangan in DEFAULT_ROLES:
                new_id = str(uuid.uuid4())
                conn.execute(
                    text("INSERT INTO ROLES (id_role, nama_role, keterangan) VALUES (:id, :nama, :ket)"),
                    {"id": new_id, "nama": nama_role, "ket": keterangan},
                )
                role_map[nama_role] = new_id

            perm_map = {}
            for nama_perm, ket in DEFAULT_PERMISSIONS:
                new_id = str(uuid.uuid4())
                conn.execute(
                    text("INSERT INTO PERMISSIONS (id_permission, nama_permission, keterangan) VALUES (:id, :nama, :ket)"),
                    {"id": new_id, "nama": nama_perm, "ket": ket},
                )
                perm_map[nama_perm] = new_id

            role_perm_assignments = {
                "Admin": list(perm_map.keys()),
                "Guru": ["input_nilai", "view_ews", "view_rekomendasi"],
                "Wali Kelas": ["input_nilai", "view_ews", "view_rekomendasi"],
                "Wali Murid": ["view_ews", "view_rekomendasi"],
            }
            for role_name, perm_keys in role_perm_assignments.items():
                r_id = role_map[role_name]
                for p_key in perm_keys:
                    p_id = perm_map[p_key]
                    conn.execute(
                        text("INSERT INTO ROLE_PERMISSIONS (id_role, id_permission) VALUES (:r_id, :p_id)"),
                        {"r_id": r_id, "p_id": p_id},
                    )

            admin_id = str(uuid.uuid4())
            conn.execute(
                text(
                    """
                    INSERT INTO USERS (id_user, username, password, nama_lengkap, email, is_active)
                    VALUES (:id, 'admin', :pwd, 'Administrator EWS', 'admin@smkkh.sch.id', TRUE)
                    """
                ),
                {"id": admin_id, "pwd": hash_password("admin123")},
            )
            conn.execute(
                text("INSERT INTO USER_ROLES (id_user, id_role) VALUES (:u_id, :r_id)"),
                {"u_id": admin_id, "r_id": role_map["Admin"]},
            )

            guru_id = str(uuid.uuid4())
            conn.execute(
                text(
                    """
                    INSERT INTO USERS (id_user, username, password, nama_lengkap, email, is_active)
                    VALUES (:id, 'guru', :pwd, 'Aris Setiawan, S.ST.', 'guru@smkkh.sch.id', TRUE)
                    """
                ),
                {"id": guru_id, "pwd": hash_password("guru123")},
            )
            conn.execute(
                text("INSERT INTO USER_ROLES (id_user, id_role) VALUES (:u_id, :r_id)"),
                {"u_id": guru_id, "r_id": role_map["Guru"]},
            )
            conn.execute(
                text("INSERT INTO USER_ROLES (id_user, id_role) VALUES (:u_id, :r_id)"),
                {"u_id": guru_id, "r_id": role_map["Wali Kelas"]},
            )

            for u_name, full_name, mail, _ in TEACHER_PROFILES:
                t_id = str(uuid.uuid4())
                conn.execute(
                    text(
                        """
                        INSERT INTO USERS (id_user, username, password, nama_lengkap, email, is_active)
                        VALUES (:id, :u, :pwd, :name, :mail, TRUE)
                        """
                    ),
                    {"id": t_id, "u": u_name, "pwd": hash_password("guru123"), "name": full_name, "mail": mail},
                )
                conn.execute(
                    text("INSERT INTO USER_ROLES (id_user, id_role) VALUES (:u_id, :r_id)"),
                    {"u_id": t_id, "r_id": role_map["Guru"]},
                )
            wali_id = str(uuid.uuid4())
            conn.execute(
                text(
                    """
                    INSERT INTO USERS (id_user, username, password, nama_lengkap, email, is_active)
                    VALUES (:id, 'wali', :pwd, 'Nur Hidayati, S.Pd.', 'wali@smkkh.sch.id', TRUE)
                    """
                ),
                {"id": wali_id, "pwd": hash_password("wali123")},
            )
            conn.execute(
                text("INSERT INTO USER_ROLES (id_user, id_role) VALUES (:u_id, :r_id)"),
                {"u_id": wali_id, "r_id": role_map["Wali Murid"]},
            )

            for nama_k, tingkat_k, ta_k in DEFAULT_KELAS_X:
                k_id = str(uuid.uuid4())
                wk_id = guru_id if nama_k == "X Animasi" else None
                conn.execute(
                    text(
                        """
                        INSERT INTO KELAS (id_kelas, nama_kelas, tingkat, tahun_ajaran, id_wali_kelas)
                        VALUES (:id, :n, :t, :ta, :wk)
                        """
                    ),
                    {"id": k_id, "n": nama_k, "t": tingkat_k, "ta": ta_k, "wk": wk_id},
                )

            for k_mapel, n_mapel, kat_mapel in DEFAULT_MAPEL:
                conn.execute(
                    text(
                        """
                        INSERT INTO MATA_PELAJARAN (id_mapel, kode_mapel, nama_mapel, kategori)
                        VALUES (:id, :k, :n, :kat)
                        """
                    ),
                    {"id": str(uuid.uuid4()), "k": k_mapel, "n": n_mapel, "kat": kat_mapel},
                )

            for kategori, domain, saran in DEFAULT_REKOMENDASI:
                conn.execute(
                    text(
                        """
                        INSERT INTO REKOMENDASI (id_rekomendasi, kategori_anomali, domain_fokus, saran_intervensi)
                        VALUES (:id, :kategori, :domain, :saran)
                        """
                    ),
                    {"id": str(uuid.uuid4()), "kategori": kategori, "domain": domain, "saran": saran},
                )

            conn.commit()
            print("Database db_ews_akademik v2 berhasil diinisialisasi (Explicit Commit sukses).")
        except Exception as e:
            conn.rollback()
            print(f"Gagal inisialisasi database: {e}")
            raise e


if __name__ == "__main__":
    init_database()

