import os
import sys
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from sqlalchemy import text

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from config.database import engine
from services.ews_engine import build_student_27_vector, get_latest_afektif, hitung_running_average, predict_anomaly_score
from services.report_service import determine_domain_anomali, hitung_deviasi_holistik_9_mapel, hitung_deviasi_relatif, map_rekomendasi

st.set_page_config(
    page_title="Wali Murid Dashboard - EWS Akademik",
    layout="wide",
)

# Guarding Page
if not st.session_state.get("logged_in") or not st.session_state.get("user"):
    st.warning("Akses Ditolak: Anda belum login.")
    if st.button("Kembali ke Halaman Login"):
        st.switch_page("app.py")
    st.stop()

current_user = st.session_state["user"]
user_roles = current_user.get("roles", [current_user.get("role")])
is_wali = any(r in ["Wali Murid", "Admin"] for r in user_roles)
if not is_wali:
    st.warning("Akses Ditolak: Halaman khusus Orang Tua / Wali Murid.")
    if st.button("Kembali ke Halaman Login"):
        st.switch_page("app.py")
    st.stop()

# Sidebar
with st.sidebar:
    st.markdown("### Portal Wali Murid")
    st.write(f"**Nama:** {current_user.get('nama_lengkap')}")
    st.write(f"**Role:** `{current_user.get('role', 'Wali Murid')}`")
    st.divider()
    if st.button("Logout / Keluar", use_container_width=True):
        st.session_state["logged_in"] = False
        st.session_state["user"] = None
        st.switch_page("app.py")

st.markdown("## Portal Monitoring Wali Murid - EWS Akademik")

with st.expander("Pusat Bantuan & Panduan Sistem Wali Murid"):
    col_wb1, col_wb2 = st.columns(2)
    with col_wb1:
        st.markdown(
            """
            **1. Arti Status Early Warning System (EWS):**
            - **Normal:** Proses dan capaian belajar anak berjalan stabil, seimbang, dan selaras dengan kelas.
            - **Underperform:** Terdapat indikasi penurunan capaian belajar di bawah rata-rata rombel kelas. Memerlukan perhatian dan pendampingan di rumah.
            - **Outperform:** Capaian belajar anak sangat unggul melampaui rata-rata kelas. Disarankan penguatan motivasi dan program pengayaan.

            **2. Membaca Deviasi 3 Domain Perkembangan:**
            - **dK (Kognitif):** Selisih nilai pengetahuan terhadap rata-rata kelas. Nilai minus mengindikasikan perlunya pengulangan pemahaman materi.
            - **dP (Psikomotorik):** Selisih nilai praktik terhadap rata-rata kelas. Nilai minus menandakan anak memerlukan latihan keterampilan lanjutan.
            - **dA (Afektif):** Selisih nilai sikap/keaktifan terhadap rata-rata kelas.
            """
        )
    with col_wb2:
        st.markdown(
            """
            **3. Petunjuk Pemantauan Wali Murid:**
            - **Tabel 9 Mata Pelajaran:** Pantau nilai harian di seluruh mata pelajaran beserta nama guru pengampu masing-masing untuk memudahkan komunikasi.
            - **Filter Mapel & Grafik Tren:** Pilih mata pelajaran untuk menelaah grafik garis pertemuan harian (P1-P8) putra/putri Anda dibandingkan rata-rata kelas.
            - **Catatan & Rekomendasi Sekolah:** Perhatikan arahan tindak lanjut akademik dari wali kelas dan guru pembina pada kotak rekomendasi intervensi.
            """
        )

# Strict Privacy Guard: Kunci otomatis hanya pada 1 anak yang terikat dengan relasi id_user_wali
with engine.connect() as conn:
    active_student = conn.execute(
        text(
            """
            SELECT s.id_siswa, s.kode_siswa, s.nama_siswa, k.id_kelas, k.nama_kelas, k.tingkat, k.tahun_ajaran,
                   COALESCE(u.nama_lengkap, 'Belum Ditugaskan') as nama_wali_kelas
            FROM SISWA s
            JOIN SISWA_KELAS sk ON s.id_siswa = sk.id_siswa
            JOIN KELAS k ON sk.id_kelas = k.id_kelas
            LEFT JOIN USERS u ON k.id_wali_kelas = u.id_user
            WHERE s.id_user_wali = :uid
            LIMIT 1
            """
        ),
        {"uid": current_user["id_user"]},
    ).fetchone()

if not active_student:
    st.warning("Akun Wali Murid Anda belum terhubung dengan data siswa manapun. Silakan hubungi Administrator sekolah.")
    st.stop()

student_id = active_student.id_siswa
kelas_id = active_student.id_kelas

# Student Profile Card
with st.container(border=True):
    col_p1, col_p2, col_p3 = st.columns(3)
    with col_p1:
        st.markdown(f"**Nama Putra/Putri Anda:**\n### {active_student.nama_siswa}")
        st.caption(f"Kode Siswa: `{active_student.kode_siswa}`")
    with col_p2:
        st.markdown(f"**Kelas Terdaftar:**\n### {active_student.nama_kelas}")
        st.caption(f"Tingkat: {active_student.tingkat} | TA: {active_student.tahun_ajaran}")
    with col_p3:
        st.markdown(f"**Wali Kelas:**\n### {active_student.nama_wali_kelas}")
        st.caption("Pendidik Pembina Akademik")

# Ringkasan Holistik 9 Mata Pelajaran & Nama Guru Pengampu
st.markdown("### Capaian Holistik 9 Mata Pelajaran & Guru Pengampu")
holistik_data = hitung_deviasi_holistik_9_mapel(student_id, kelas_id)
df_wali_9 = pd.DataFrame(holistik_data)[[
    "Mata Pelajaran", "Guru Pengampu", "Rerata Kognitif", "Rerata Psikomotorik", "Nilai Afektif", "Status Mapel"
]]
column_config_wali = {
    "Mata Pelajaran": st.column_config.TextColumn("Mata Pelajaran", help="Mata pelajaran yang diajarkan pada kurikulum sekolah"),
    "Guru Pengampu": st.column_config.TextColumn("Guru Pengampu", help="Pendidik penanggung jawab mata pelajaran"),
    "Rerata Kognitif": st.column_config.NumberColumn("Rerata Kognitif", format="%.2f", help="Rerata nilai pengetahuan (teori) putra/putri Anda"),
    "Rerata Psikomotorik": st.column_config.NumberColumn("Rerata Psikomotorik", format="%.2f", help="Rerata nilai keterampilan (praktikum) putra/putri Anda"),
    "Nilai Afektif": st.column_config.NumberColumn("Nilai Afektif", format="%.2f", help="Nilai evaluasi sikap/karakter terkini putra/putri Anda"),
    "Status Mapel": st.column_config.TextColumn("Status Mapel", help="Kategori capaian belajar relatif terhadap kelas"),
}
st.dataframe(df_wali_9, column_config=column_config_wali, use_container_width=True, hide_index=True)

# Filter 9 Mata Pelajaran untuk Analisis Grafik Tren
with engine.connect() as conn:
    mapel_rows = conn.execute(
        text(
            """
            SELECT m.id_mapel, m.kode_mapel, m.nama_mapel, p.id_pengajaran,
                   COALESCE(u.nama_lengkap, 'Belum Ditugaskan') AS nama_guru
            FROM PENGAJARAN p
            JOIN MATA_PELAJARAN m ON p.id_mapel = m.id_mapel
            LEFT JOIN USERS u ON p.id_guru = u.id_user
            WHERE p.id_kelas = :kid
            ORDER BY m.nama_mapel
            """
        ),
        {"kid": kelas_id},
    ).fetchall()

if not mapel_rows:
    st.info("Belum ada mata pelajaran yang diajarkan pada kelas ini.")
    st.stop()

mapel_options = {f"{m.kode_mapel} - {m.nama_mapel}": (m.id_mapel, m.id_pengajaran, m.nama_mapel, m.nama_guru) for m in mapel_rows}
col_m, _ = st.columns([2, 1])
with col_m:
    sel_mapel_label = st.selectbox("Filter Mata Pelajaran untuk Grafik Tren:", options=list(mapel_options.keys()))

sel_mapel_id, sel_pengajaran_id, sel_mapel_name, sel_guru_name = mapel_options[sel_mapel_label]
st.info(f"**Guru Pengampu Mata Pelajaran:** {sel_guru_name} &nbsp;|&nbsp; **Kelas:** {active_student.nama_kelas}")

# EWS Engine Calculation
vector_27 = build_student_27_vector(student_id)
score, base_status = predict_anomaly_score(vector_27)
dev = hitung_deviasi_relatif(student_id, sel_mapel_id)
domain = determine_domain_anomali(dev.dK, dev.dP, dev.dA)

if base_status == "Normal":
    ews_status = "Normal"
else:
    ews_status = "Underperform" if (dev.dK < 0 or dev.dA < 0 or dev.dP < 0) else "Outperform"

saran_obj = map_rekomendasi(ews_status, domain)
saran_text = str(saran_obj)

# Hero Banner Status EWS (UC13)
if ews_status == "Underperform":
    st.error(
        f"### PERINGATAN DINI: STATUS UNDERPERFORM (PERLU PENDAMPINGAN)\n\n"
        f"Sistem EWS mendeteksi indikasi penurunan performa akademik siswa (Anomaly Score: `{score:.4f}`) "
        f"pada domain **{domain}**. Perhatian dan pendampingan terarah di rumah sangat disarankan "
        f"guna membantu peningkatan capaian belajar putra/putri Anda."
    )
elif ews_status == "Outperform":
    st.info(
        f"### STATUS AKADEMIK: OUTPERFORM (UNGGUL / BERPRESTASI)\n\n"
        f"Putra/putri Anda menunjukkan capaian akademik yang sangat unggul di atas rerata kelas "
        f"(Anomaly Score: `{score:.4f}`). Dukung terus semangat belajar dan pengayaan potensi diri."
    )
else:
    st.success(
        f"### STATUS AKADEMIK: NORMAL & STABIL\n\n"
        f"Perkembangan belajar putra/putri Anda terpantau konsisten, stabil, dan berada dalam rentang "
        f"pembelajaran yang optimal (Anomaly Score: `{score:.4f}`). Lanjutkan kebiasaan belajar positif ini."
    )

# Ringkasan 3 Domain Akademik
cur_k, cur_p = hitung_running_average(student_id, sel_mapel_id)
cur_a = get_latest_afektif(student_id, sel_mapel_id)

st.markdown(f"#### Ringkasan 3 Domain Akademik: *{sel_mapel_name}*")
col_d1, col_d2, col_d3 = st.columns(3)
with col_d1:
    col_d1.metric("Rerata Kognitif", f"{cur_k:.1f}", delta=f"{dev.dK:+.2f} vs Rerata Kelas", help="Rerata capaian nilai pengetahuan siswa dibandingkan dengan baseline kelas")
with col_d2:
    col_d2.metric("Rerata Psikomotorik", f"{cur_p:.1f}", delta=f"{dev.dP:+.2f} vs Rerata Kelas", help="Rerata capaian nilai keterampilan praktikum siswa dibandingkan dengan baseline kelas")
with col_d3:
    col_d3.metric("Nilai Afektif Terakhir", f"{cur_a:.1f}", delta=f"{dev.dA:+.2f} vs Rerata Kelas", help="Nilai evaluasi sikap siswa terkini dibandingkan dengan baseline kelas")


st.write("")

# Catatan & Rekomendasi Intervensi Sekolah (UC14)
with st.container(border=True):
    st.markdown("### Catatan & Rekomendasi Intervensi dari Wali Kelas (UC14)")
    if ews_status == "Underperform":
        st.warning(f"**Domain Perhatian:** `{domain}`\n\n**Saran Tindak Lanjut Akademik:**\n\n{saran_text}")
    elif ews_status == "Outperform":
        st.info(f"**Domain Pengayaan:** `{domain}`\n\n**Saran Akselerasi & Pengembangan:**\n\n{saran_text}")
    else:
        st.success(f"**Domain Fokus:** Pembiasaan Belajar Mandiri\n\n**Saran Pemeliharaan Performa:**\n\n{saran_text}")

st.write("")

# Visualisasi Grafik Tren Perkembangan (Plotly Line Chart)
st.markdown(f"#### Tren Perkembangan Nilai Harian vs Rata-Rata Kelas")

with engine.connect() as conn:
    student_scores = conn.execute(
        text(
            """
            SELECT pertemuan_ke, nilai_pengetahuan, nilai_keterampilan
            FROM NILAI_HARIAN
            WHERE id_siswa = :sid AND id_pengajaran = :pid
            ORDER BY pertemuan_ke
            """
        ),
        {"sid": student_id, "pid": sel_pengajaran_id},
    ).fetchall()

    class_avg_scores = conn.execute(
        text(
            """
            SELECT pertemuan_ke, AVG((nilai_pengetahuan + nilai_keterampilan) / 2.0) as avg_gabungan
            FROM NILAI_HARIAN
            WHERE id_pengajaran = :pid
            GROUP BY pertemuan_ke
            ORDER BY pertemuan_ke
            """
        ),
        {"pid": sel_pengajaran_id},
    ).fetchall()

if student_scores:
    df_stu = pd.DataFrame(student_scores, columns=["pertemuan_ke", "nilai_pengetahuan", "nilai_keterampilan"])
    df_cls = pd.DataFrame(class_avg_scores, columns=["pertemuan_ke", "avg_gabungan"])

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df_stu["pertemuan_ke"],
            y=df_stu["nilai_pengetahuan"],
            mode="lines+markers",
            name="Kognitif (Pengetahuan) Siswa",
            line=dict(color="#1E88E5", width=3),
            marker=dict(size=7),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df_stu["pertemuan_ke"],
            y=df_stu["nilai_keterampilan"],
            mode="lines+markers",
            name="Psikomotorik (Keterampilan) Siswa",
            line=dict(color="#43A047", width=3),
            marker=dict(size=7),
        )
    )
    if not df_cls.empty:
        fig.add_trace(
            go.Scatter(
                x=df_cls["pertemuan_ke"],
                y=df_cls["avg_gabungan"],
                mode="lines",
                name="Rata-Rata Kelas",
                line=dict(color="#757575", dash="dash", width=2),
            )
        )

    fig.update_layout(
        title=f"Grafik Tren Nilai Harian P1 s.d. P{df_stu['pertemuan_ke'].max()} ({sel_mapel_name})",
        xaxis=dict(title="Pertemuan Ke-", tickmode="linear", dtick=1),
        yaxis=dict(title="Nilai (0 - 100)", range=[0, 105]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        hovermode="x unified",
        template="plotly_white",
        height=450,
    )
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("Belum ada riwayat nilai harian untuk mata pelajaran ini.")

