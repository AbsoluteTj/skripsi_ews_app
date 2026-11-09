import json
import os
import re
import sys
from sqlalchemy import text

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from config.database import engine
from services.ews_engine import get_latest_afektif, hitung_running_average

_BASELINE_CACHE = None


class DeviasiResult(dict):
    def __init__(self, dK, dP, dA):
        super().__init__(dK=dK, dP=dP, dA=dA)
        self.dK = dK
        self.dP = dP
        self.dA = dA

    def __iter__(self):
        yield self.dK
        yield self.dP
        yield self.dA


class RekomendasiResult(str):
    def __new__(cls, saran, id_rekomendasi=None):
        obj = super().__new__(cls, saran or "")
        obj.id_rekomendasi = id_rekomendasi
        obj.saran_intervensi = saran
        return obj

    def __getitem__(self, key):
        if key == "id_rekomendasi":
            return self.id_rekomendasi
        if key == "saran_intervensi":
            return self.saran_intervensi
        return super().__getitem__(key)

    def get(self, key, default=None):
        if key == "id_rekomendasi":
            return self.id_rekomendasi
        if key == "saran_intervensi":
            return self.saran_intervensi
        return default


def _get_baseline():
    global _BASELINE_CACHE
    if _BASELINE_CACHE is None:
        base_path = os.path.join(ROOT_DIR, "models", "baseline_kelas.json")
        if not os.path.exists(base_path):
            raise FileNotFoundError(f"Artifact baseline tidak ditemukan di {base_path}")
        with open(base_path, "r", encoding="utf-8") as f:
            _BASELINE_CACHE = json.load(f)
    return _BASELINE_CACHE


def hitung_deviasi_relatif(siswa_id: str, mapel_id: str):
    baseline = _get_baseline()
    avg_k, avg_p = hitung_running_average(siswa_id, mapel_id)
    latest_a = get_latest_afektif(siswa_id, mapel_id)

    with engine.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT kode_mapel
                FROM MATA_PELAJARAN
                WHERE id_mapel = :mid OR kode_mapel = :mid OR kode_mapel = CONCAT('MAPEL_', :mid)
                LIMIT 1
                """
            ),
            {"mid": mapel_id},
        ).fetchone()

    code = "PA"
    if row and row.kode_mapel:
        code = re.sub(r"^MAPEL_", "", row.kode_mapel, flags=re.I).strip().upper()

    base_mapel = baseline.get(
        code,
        {"mean_kognitif": 75.0, "mean_psikomotorik": 75.0, "mean_afektif": 80.0},
    )

    dK = round(avg_k - float(base_mapel.get("mean_kognitif", 75.0)), 2)
    dP = round(avg_p - float(base_mapel.get("mean_psikomotorik", 75.0)), 2)
    dA = round(latest_a - float(base_mapel.get("mean_afektif", 80.0)), 2)

    return DeviasiResult(dK, dP, dA)


def determine_domain_anomali(dK: float, dP: float, dA: float) -> str:
    # Cek penurunan negatif
    negatives = []
    if dK < 0:
        negatives.append(("Kognitif", dK))
    if dP < 0:
        negatives.append(("Psikomotorik", dP))
    if dA < 0:
        negatives.append(("Afektif", dA))

    if len(negatives) >= 2:
        return "Multi-Domain"
    if len(negatives) == 1:
        return negatives[0][0]

    # Kondisi outperform / deviasi non-negatif
    positives = []
    if dK > 0:
        positives.append(("Kognitif", dK))
    if dP > 0:
        positives.append(("Psikomotorik", dP))
    if dA > 0:
        positives.append(("Afektif", dA))

    if len(positives) >= 2:
        return "Multi-Domain"
    if len(positives) == 1:
        return positives[0][0]

    return "Kognitif"


def map_rekomendasi(status_anomali: str, domain_anomali: str):
    if status_anomali == "Normal":
        return RekomendasiResult(
            "Performa dalam rentang wajar. Pertahankan ritme pembelajaran dan pengayaan standar.",
            None,
        )

    kategori = "Underperform"
    if status_anomali == "Outperform":
        kategori = "Outperform"

    with engine.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT id_rekomendasi, saran_intervensi
                FROM REKOMENDASI
                WHERE kategori_anomali = :k AND domain_fokus = :d
                LIMIT 1
                """
            ),
            {"k": kategori, "d": domain_anomali},
        ).fetchone()

        if not row:
            # Fallback jika kombinasi domain khusus tidak ditemukan
            row = conn.execute(
                text(
                    """
                    SELECT id_rekomendasi, saran_intervensi
                    FROM REKOMENDASI
                    WHERE kategori_anomali = :k
                    LIMIT 1
                    """
                ),
                {"k": kategori},
            ).fetchone()

        if row:
            return RekomendasiResult(row.saran_intervensi, row.id_rekomendasi)

        return RekomendasiResult(
            "Konsultasikan evaluasi perkembangan belajar siswa secara berkala.",
            None,
        )


MAPEL_9_DEFS = [
    ("PA", "Pendidikan Agama dan Budi Pekerti"),
    ("PKN", "Pendidikan Pancasila & Kewarganegaraan"),
    ("BIND", "Bahasa Indonesia"),
    ("BING", "Bahasa Inggris"),
    ("MAT", "Matematika"),
    ("PES", "Pendidikan Jasmani Olahraga & Kesehatan"),
    ("PM1", "Desain Grafis Percetakan"),
    ("PM2", "Animasi 2D dan 3D"),
    ("PM3", "Produk Kreatif dan Kewirausahaan"),
]


def hitung_deviasi_holistik_9_mapel(siswa_id: str, kelas_id: str = None):
    """
    Menghitung deviasi holistik untuk seluruh 9 mata pelajaran bagi seorang siswa.
    Mengembalikan list of dict dan DataFrame dengan kolom:
    Mata Pelajaran, Guru Pengampu, Rerata Kognitif, Rerata Psikomotorik, Nilai Afektif,
    Deviasi ΔK, Deviasi ΔP, Deviasi ΔA, Status Mapel
    """
    baseline = _get_baseline()
    results = []

    teacher_map = {}
    if kelas_id:
        with engine.connect() as conn:
            t_rows = conn.execute(
                text(
                    """
                    SELECT m.kode_mapel, u.nama_lengkap
                    FROM PENGAJARAN p
                    JOIN MATA_PELAJARAN m ON p.id_mapel = m.id_mapel
                    JOIN USERS u ON p.id_guru = u.id_user
                    WHERE p.id_kelas = :kid
                    """
                ),
                {"kid": kelas_id},
            ).fetchall()
            for tr in t_rows:
                code_clean = re.sub(r"^MAPEL_", "", tr.kode_mapel, flags=re.I).strip().upper()
                teacher_map[code_clean] = tr.nama_lengkap

    for code, full_name in MAPEL_9_DEFS:
        avg_k, avg_p = hitung_running_average(siswa_id, code)
        latest_a = get_latest_afektif(siswa_id, code)

        base = baseline.get(
            code,
            {"mean_kognitif": 75.0, "mean_psikomotorik": 75.0, "mean_afektif": 80.0},
        )
        base_k = float(base.get("mean_kognitif", 75.0))
        base_p = float(base.get("mean_psikomotorik", 75.0))
        base_a = float(base.get("mean_afektif", 80.0))

        dK = round(avg_k - base_k, 2)
        dP = round(avg_p - base_p, 2)
        dA = round(latest_a - base_a, 2)

        # Status mapel individu
        if dK < -5.0 or dP < -5.0 or dA < -5.0:
            status_mapel = "Underperform (Anjlok)"
        elif dK > 5.0 and dP > 5.0:
            status_mapel = "Outperform (Unggul)"
        else:
            status_mapel = "Stabil / Normal"

        guru_nama = teacher_map.get(code, "Guru Pengampu")

        results.append({
            "kode_mapel": code,
            "Mata Pelajaran": f"{full_name} ({code})",
            "Guru Pengampu": guru_nama,
            "Rerata Kognitif": f"{avg_k:.1f} (Kelas: {base_k:.1f})",
            "Rerata Psikomotorik": f"{avg_p:.1f} (Kelas: {base_p:.1f})",
            "Nilai Afektif": f"{latest_a:.1f} (Kelas: {base_a:.1f})",
            "Deviasi ΔK": f"{dK:+.2f}",
            "Deviasi ΔP": f"{dP:+.2f}",
            "Deviasi ΔA": f"{dA:+.2f}",
            "Status Mapel": status_mapel,
            "dK": dK,
            "dP": dP,
            "dA": dA,
            "cur_k": avg_k,
            "cur_p": avg_p,
            "cur_a": latest_a,
            "base_k": base_k,
            "base_p": base_p,
            "base_a": base_a,
        })

    return results

