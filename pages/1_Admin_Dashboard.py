import os
import sys
import uuid
import pandas as pd
import streamlit as st
from sqlalchemy import text

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from config.database import engine
from services.auth_service import clean_nama_akademis, hash_password

st.set_page_config(
    page_title="Admin Dashboard - EWS Akademik",
    layout="wide",
)

# Guarding Page
if not st.session_state.get("logged_in") or not st.session_state.get("user"):
    st.warning("Akses Ditolak: Anda belum login ke sistem.")
    if st.button("Kembali ke Halaman Login"):
        st.switch_page("app.py")
    st.stop()

current_user = st.session_state["user"]
user_roles = current_user.get("roles", [current_user.get("role")])
if "Admin" not in user_roles and current_user.get("role") != "Admin":
    st.warning("Akses Ditolak: Halaman ini khusus untuk Administrator.")
    if st.button("Kembali ke Halaman Login"):
        st.switch_page("app.py")
    st.stop()

# Custom Styling
st.markdown(
    """
    <style>
    .admin-header {
        margin-bottom: 1.25rem;
    }
    .admin-title {
        color: #1E293B;
        font-size: 1.85rem;
        font-weight: 700;
        margin: 0;
    }
    .admin-subtitle {
        color: #64748B;
        font-size: 0.95rem;
        margin-top: 0.2rem;
    }
    div[data-testid="stMetricValue"] {
        color: #1E293B;
        font-weight: 700;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Sidebar
with st.sidebar:
    st.markdown("### Admin System")
    st.write(f"**Nama:** {current_user.get('nama_lengkap')}")
    st.write(f"**Username:** `{current_user.get('username')}`")
    st.write(f"**Role:** `{current_user.get('role', 'Admin')}`")
    st.divider()
    if st.button("Logout / Keluar", use_container_width=True):
        st.session_state["logged_in"] = False
        st.session_state["user"] = None
        st.switch_page("app.py")

# Header & Overview Stat Cards
st.markdown(
    """
    <div class="admin-header">
        <h1 class="admin-title">Overview Panel System Administrator</h1>
        <p class="admin-subtitle">Sistem Early Warning System (EWS) Akademik - SMK Plus Khoiriyah Hasyim</p>
    </div>
    """,
    unsafe_allow_html=True,
)

with engine.connect() as conn:
    total_users = conn.execute(text("SELECT COUNT(*) FROM USERS")).scalar() or 0
    total_siswa = conn.execute(text("SELECT COUNT(*) FROM SISWA")).scalar() or 0
    total_kelas = conn.execute(text("SELECT COUNT(*) FROM KELAS")).scalar() or 0
    total_mapel = conn.execute(text("SELECT COUNT(*) FROM MATA_PELAJARAN")).scalar() or 0

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total User", total_users, help="Jumlah akun pengguna terdaftar")
c2.metric("Siswa Aktif", total_siswa, help="Jumlah total siswa terdata")
c3.metric("Rombongan Belajar", total_kelas, help="Jumlah rombel/kelas aktif")
c4.metric("Mata Pelajaran", total_mapel, help="Jumlah mata pelajaran terdaftar")

with st.expander("Pusat Bantuan & Panduan Sistem Administrator"):
    col_h1, col_h2 = st.columns(2)
    with col_h1:
        st.markdown(
            """
            **1. Status Deteksi Anomali EWS:**
            - **Normal:** Capaian akademik siswa seimbang dan berada dalam rentang wajar rombel kelas.
            - **Underperform:** Terdeteksi deviasi negatif signifikan di bawah rata-rata kelas, memerlukan tindakan remedial atau bimbingan.
            - **Outperform:** Capaian akademik sangat unggul melampaui rata-rata kelas, disarankan pengayaan atau akselerasi.

            **2. Cara Membaca Deviasi 3 Domain:**
            - **ΔK (Kognitif):** Selisih rerata nilai pengetahuan siswa terhadap rerata kelas.
            - **ΔP (Psikomotorik):** Selisih rerata nilai keterampilan praktikum siswa terhadap rerata kelas.
            - **ΔA (Afektif):** Selisih nilai sikap terkini siswa terhadap rerata kelas.
            """
        )
    with col_h2:
        st.markdown(
            """
            **3. Alur Kerja Manajemen Master Data & RBAC:**
            - **User Management (UC01):** Tambah & perbarui akun pendidik, wali murid, dan staf. Nama terstandarisasi tanpa gelar sapaan informal.
            - **Dynamic RBAC (UC02):** Atur hak akses permission matriks per peran secara dinamis.
            - **Master Akademik (UC03 - UC05):** Kelola data siswa (`kode_siswa`), kurikulum mapel, dan rombel tingkat X.
            - **Plotting (UC06 - UC07):** Petakan penugasan guru ke seluruh kelas serta penempatan siswa ke rombel.
            - **Keamanan Data:** Tindakan hapus data siswa & log sistem dilindungi konfirmasi kata kunci `HAPUS`.
            """
        )

st.divider()

# Layout Tab Menu Admin
tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "User Management (UC01)",
        "Dynamic RBAC (UC02)",
        "Master Data Akademik",
        "Plotting & Penugasan",
        "System Log EWS",
    ]
)

# TAB 1: User Management (UC01)
with tab1:
    st.subheader("Pengelolaan Data Pengguna System (UC01)")
    with engine.connect() as conn:
        users_df = pd.read_sql(
            text(
                """
                SELECT u.id_user, u.username, u.nama_lengkap, u.email,
                       COALESCE(GROUP_CONCAT(r.nama_role SEPARATOR ', '), '-') AS roles,
                       u.created_at, u.is_active
                FROM USERS u
                LEFT JOIN USER_ROLES ur ON u.id_user = ur.id_user
                LEFT JOIN ROLES r ON ur.id_role = r.id_role
                GROUP BY u.id_user, u.username, u.nama_lengkap, u.email, u.created_at, u.is_active
                ORDER BY u.created_at DESC
                """
            ),
            conn,
        )
        roles_list = conn.execute(text("SELECT id_role, nama_role FROM ROLES")).fetchall()
        role_map = {r.nama_role: r.id_role for r in roles_list}

    st.dataframe(users_df, use_container_width=True)

    c_add, c_edit = st.columns(2)
    with c_add:
        with st.expander("Tambah Pengguna Baru"):
            with st.form("form_add_user", clear_on_submit=True):
                new_u = st.text_input("Username")
                new_n = st.text_input("Nama Lengkap")
                new_e = st.text_input("Email")
                new_p = st.text_input("Password", type="password")
                selected_role = st.selectbox("Role Akun", options=list(role_map.keys()))
                is_act = st.checkbox("Status Aktif", value=True)
                btn_add = st.form_submit_button("Simpan Pengguna", use_container_width=True)

            if btn_add:
                if not new_u.strip() or not new_p.strip() or not new_n.strip():
                    st.error("Username, Nama, dan Password wajib diisi.")
                else:
                    new_uid = str(uuid.uuid4())
                    clean_n = clean_nama_akademis(new_n)
                    with engine.connect() as conn:
                        try:
                            exists = conn.execute(
                                text("SELECT 1 FROM USERS WHERE username = :u"), {"u": new_u.strip()}
                            ).fetchone()
                            if exists:
                                st.error(f"Username '{new_u}' sudah terdaftar.")
                            else:
                                conn.execute(
                                    text(
                                        """
                                        INSERT INTO USERS (id_user, username, password, nama_lengkap, email, is_active)
                                        VALUES (:id, :u, :p, :n, :e, :act)
                                        """
                                    ),
                                    {
                                        "id": new_uid,
                                        "u": new_u.strip(),
                                        "p": hash_password(new_p),
                                        "n": clean_n,
                                        "e": new_e.strip() or None,
                                        "act": is_act,
                                    },
                                )
                                conn.execute(
                                    text("INSERT INTO USER_ROLES (id_user, id_role) VALUES (:u, :r)"),
                                    {"u": new_uid, "r": role_map[selected_role]},
                                )
                                conn.commit()
                                st.success(f"Pengguna '{new_u}' berhasil ditambahkan.")
                                st.rerun()
                        except Exception as e:
                            conn.rollback()
                            st.error(f"Gagal menambahkan pengguna: {e}")

    # Modal Dialog Konfirmasi Hapus Pengguna (UC01)
    @st.dialog("Konfirmasi Hapus Pengguna")
    def confirm_delete_user_dialog(uid: str, uname: str, nama: str):
        st.warning(
            f"Tindakan ini permanen. Akun pengguna **{nama}** (`{uname}`) beserta relasi hak akses perannya "
            f"(USER_ROLES) akan dihapus secara permanen."
        )
        confirm_input = st.text_input("Ketik 'HAPUS' untuk mengonfirmasi penghapusan:", key="confirm_del_user")
        col_cdu1, col_cdu2 = st.columns(2)
        with col_cdu1:
            btn_exec_del = st.button(
                "Konfirmasi Hapus Pengguna",
                type="primary",
                use_container_width=True,
                disabled=(confirm_input.strip() != "HAPUS"),
            )
            if btn_exec_del:
                with engine.connect() as conn:
                    try:
                        conn.execute(text("DELETE FROM USER_ROLES WHERE id_user = :id"), {"id": uid})
                        conn.execute(text("DELETE FROM USERS WHERE id_user = :id"), {"id": uid})
                        conn.commit()
                        st.success(f"Pengguna '{uname}' berhasil dihapus.")
                        st.rerun()
                    except Exception as e:
                        conn.rollback()
                        st.error(f"Gagal menghapus pengguna: {e}")
        with col_cdu2:
            if st.button("Batal", use_container_width=True, key="cancel_del_user"):
                st.rerun()

    with c_edit:
        with st.expander("Edit Pengguna / Reset Password"):
            if not users_df.empty:
                user_options = {
                    f"{r['username']} ({r['nama_lengkap']})": r["id_user"]
                    for _, r in users_df.iterrows()
                }
                selected_label = st.selectbox("Pilih Pengguna", options=list(user_options.keys()))
                target_uid = user_options[selected_label]
                sel_row = users_df[users_df["id_user"] == target_uid].iloc[0]

                with st.form("form_edit_user"):
                    edit_n = st.text_input("Nama Lengkap", value=sel_row["nama_lengkap"])
                    edit_e = st.text_input("Email", value=sel_row["email"] or "")
                    edit_p = st.text_input("Reset Password (opsional)", type="password")
                    edit_role = st.selectbox("Role", options=list(role_map.keys()))
                    edit_act = st.checkbox("Status Aktif", value=bool(sel_row["is_active"]))
                    btn_edit = st.form_submit_button("Perbarui Data", use_container_width=True)

                if btn_edit:
                    with engine.connect() as conn:
                        try:
                            clean_edit_n = clean_nama_akademis(edit_n)
                            params = {
                                "id": target_uid,
                                "n": clean_edit_n,
                                "e": edit_e.strip() or None,
                                "act": edit_act,
                            }
                            if edit_p.strip():
                                conn.execute(
                                    text(
                                        "UPDATE USERS SET nama_lengkap = :n, email = :e, is_active = :act, password = :p WHERE id_user = :id"
                                    ),
                                    {**params, "p": hash_password(edit_p.strip())},
                                )
                            else:
                                conn.execute(
                                    text(
                                        "UPDATE USERS SET nama_lengkap = :n, email = :e, is_active = :act WHERE id_user = :id"
                                    ),
                                    params,
                                )
                            conn.execute(
                                text("DELETE FROM USER_ROLES WHERE id_user = :u"), {"u": target_uid}
                            )
                            conn.execute(
                                text("INSERT INTO USER_ROLES (id_user, id_role) VALUES (:u, :r)"),
                                {"u": target_uid, "r": role_map[edit_role]},
                            )
                            conn.commit()
                            st.success(f"Data pengguna '{sel_row['username']}' diperbarui.")
                            st.rerun()
                        except Exception as e:
                            conn.rollback()
                            st.error(f"Gagal memperbarui pengguna: {e}")

                st.divider()
                st.caption("Tindakan Berisiko: Hapus akun pengguna ini secara permanen.")
                if st.button("Hapus User", type="secondary", use_container_width=True, key="btn_open_del_user"):
                    confirm_delete_user_dialog(target_uid, sel_row["username"], sel_row["nama_lengkap"])


# TAB 2: Dynamic RBAC Management (UC02)
with tab2:
    st.subheader("Dynamic RBAC Management (UC02)")
    st.write("Konfigurasi Checkbox Matriks Dinamis antara ROLES (vertikal) dan PERMISSIONS (horizontal).")

    with engine.connect() as conn:
        roles_df = pd.read_sql(
            text("SELECT id_role, nama_role FROM ROLES ORDER BY nama_role"), conn
        )
        perms_df = pd.read_sql(
            text("SELECT id_permission, nama_permission, keterangan FROM PERMISSIONS ORDER BY nama_permission"),
            conn,
        )
        rp_df = pd.read_sql(
            text("SELECT id_role, id_permission FROM ROLE_PERMISSIONS"), conn
        )

    assigned_set = set(zip(rp_df["id_role"], rp_df["id_permission"]))
    role_names = roles_df["nama_role"].tolist()
    perm_names = perms_df["nama_permission"].tolist()

    matrix_data = {}
    for p_row in perms_df.itertuples():
        col_vals = []
        for r_row in roles_df.itertuples():
            col_vals.append((r_row.id_role, p_row.id_permission) in assigned_set)
        matrix_data[p_row.nama_permission] = col_vals

    matrix_df = pd.DataFrame(matrix_data, index=role_names)
    st.write("Centang hak akses yang diizinkan untuk setiap peran:")
    edited_matrix = st.data_editor(matrix_df, use_container_width=True)

    if st.button("Simpan Perubahan RBAC", use_container_width=False, type="primary"):
        with engine.connect() as conn:
            try:
                conn.execute(text("DELETE FROM ROLE_PERMISSIONS"))
                insert_pairs = []
                for r_name in role_names:
                    r_id = roles_df.loc[roles_df["nama_role"] == r_name, "id_role"].values[0]
                    for p_name in perm_names:
                        if edited_matrix.at[r_name, p_name]:
                            p_id = perms_df.loc[perms_df["nama_permission"] == p_name, "id_permission"].values[0]
                            insert_pairs.append({"r": r_id, "p": p_id})

                if insert_pairs:
                    conn.execute(
                        text("INSERT INTO ROLE_PERMISSIONS (id_role, id_permission) VALUES (:r, :p)"),
                        insert_pairs,
                    )
                conn.commit()
                st.success("Hak akses peran (Role Permissions) berhasil disimpan dan diperbarui.")
                st.rerun()
            except Exception as e:
                conn.rollback()
                st.error(f"Gagal memperbarui RBAC: {e}")


# TAB 3: Master Data Akademik (UC03, UC04, UC05)
with tab3:
    st.subheader("Master Data Akademik Sekolah")
    t3_siswa, t3_mapel, t3_kelas = st.tabs(
        ["Data Siswa (UC03)", "Mata Pelajaran (UC04)", "Kelas & TA (UC05)"]
    )

    with t3_siswa:
        st.markdown("#### Pengelolaan Data Siswa (UC03)")
        s_search = st.text_input("Cari Siswa (Nama / Kode Siswa)", key="search_siswa")
        with engine.connect() as conn:
            q_siswa = """
                SELECT s.id_siswa, s.kode_siswa, s.nama_siswa, COALESCE(u.nama_lengkap, '-') AS wali_murid
                FROM SISWA s
                LEFT JOIN USERS u ON s.id_user_wali = u.id_user
            """
            if s_search.strip():
                q_siswa += " WHERE s.nama_siswa LIKE :s OR s.kode_siswa LIKE :s ORDER BY s.nama_siswa ASC"
                siswa_df = pd.read_sql(text(q_siswa), conn, params={"s": f"%{s_search.strip()}%"})
            else:
                q_siswa += " ORDER BY s.nama_siswa ASC LIMIT 100"
                siswa_df = pd.read_sql(text(q_siswa), conn)

            wali_users = conn.execute(
                text(
                    """
                    SELECT u.id_user, u.nama_lengkap
                    FROM USERS u
                    JOIN USER_ROLES ur ON u.id_user = ur.id_user
                    JOIN ROLES r ON ur.id_role = r.id_role
                    WHERE r.nama_role = 'Wali Murid'
                    ORDER BY u.nama_lengkap
                    """
                )
            ).fetchall()
            wali_opts = {"(Tanpa Akun Wali)": None}
            for w in wali_users:
                wali_opts[w.nama_lengkap] = w.id_user

        st.dataframe(siswa_df, use_container_width=True)

        @st.dialog("Konfirmasi Hapus Data Siswa")
        def confirm_delete_siswa_dialog(sid: str, nama: str, kode: str):
            st.warning(
                f"Tindakan ini permanen. Seluruh data nilai harian, nilai afektif, riwayat EWS, "
                f"dan penempatan kelas untuk siswa **{nama}** (`{kode}`) akan dihapus (cascading delete)."
            )
            confirm_input = st.text_input("Ketik 'HAPUS' untuk mengonfirmasi penghapusan:", key="confirm_del_stu")
            col_cd1, col_cd2 = st.columns(2)
            with col_cd1:
                btn_exec_del = st.button(
                    "Konfirmasi Hapus Siswa",
                    type="primary",
                    use_container_width=True,
                    disabled=(confirm_input.strip() != "HAPUS"),
                )
                if btn_exec_del:
                    with engine.connect() as conn:
                        try:
                            conn.execute(text("DELETE FROM NILAI_HARIAN WHERE id_siswa = :id"), {"id": sid})
                            conn.execute(text("DELETE FROM NILAI_AFEKTIF_SUMATIF WHERE id_siswa = :id"), {"id": sid})
                            conn.execute(text("DELETE FROM DETAIL_EWS WHERE id_siswa = :id"), {"id": sid})
                            conn.execute(text("DELETE FROM SISWA_KELAS WHERE id_siswa = :id"), {"id": sid})
                            conn.execute(text("DELETE FROM SISWA WHERE id_siswa = :id"), {"id": sid})
                            conn.commit()
                            st.success(f"Data siswa '{nama}' berhasil dihapus.")
                            st.rerun()
                        except Exception as e:
                            conn.rollback()
                            st.error(f"Gagal menghapus siswa: {e}")
            with col_cd2:
                if st.button("Batal", use_container_width=True, key="cancel_del_stu"):
                    st.rerun()

        col_s_add, col_s_edit = st.columns(2)
        with col_s_add:
            with st.expander("Tambah Siswa Baru"):
                with st.form("form_add_siswa", clear_on_submit=True):
                    s_kode = st.text_input("Kode Siswa", placeholder="e.g. SISWA_065")
                    s_nama = st.text_input("Nama Siswa Lengkap")
                    s_wali_lbl = st.selectbox("Akun Wali Murid", options=list(wali_opts.keys()))
                    btn_s_add = st.form_submit_button("Simpan Siswa", use_container_width=True)

                if btn_s_add:
                    if not s_kode.strip() or not s_nama.strip():
                        st.error("Kode Siswa dan Nama Siswa wajib diisi.")
                    else:
                        with engine.connect() as conn:
                            try:
                                exists = conn.execute(
                                    text("SELECT 1 FROM SISWA WHERE kode_siswa = :k"), {"k": s_kode.strip()}
                                ).fetchone()
                                if exists:
                                    st.error(f"Siswa dengan Kode '{s_kode}' sudah ada.")
                                else:
                                    conn.execute(
                                        text(
                                            """
                                            INSERT INTO SISWA (id_siswa, kode_siswa, nama_siswa, id_user_wali)
                                            VALUES (:id, :k, :nama, :w)
                                            """
                                        ),
                                        {
                                            "id": str(uuid.uuid4()),
                                            "k": s_kode.strip(),
                                            "nama": s_nama.strip(),
                                            "w": wali_opts[s_wali_lbl],
                                        },
                                    )
                                    conn.commit()
                                    st.success(f"Siswa '{s_nama}' berhasil ditambahkan.")
                                    st.rerun()
                            except Exception as e:
                                conn.rollback()
                                st.error(f"Gagal menambahkan siswa: {e}")

        with col_s_edit:
            with st.expander("Edit Siswa"):
                if not siswa_df.empty:
                    s_opts = {f"{r['kode_siswa']} - {r['nama_siswa']}": r["id_siswa"] for _, r in siswa_df.iterrows()}
                    sel_s_lbl = st.selectbox("Pilih Siswa", options=list(s_opts.keys()))
                    target_sid = s_opts[sel_s_lbl]
                    cur_s = siswa_df[siswa_df["id_siswa"] == target_sid].iloc[0]

                    with st.form("form_edit_siswa"):
                        edit_skode = st.text_input("Kode Siswa", value=cur_s["kode_siswa"])
                        edit_snama = st.text_input("Nama Siswa", value=cur_s["nama_siswa"])
                        edit_swali_lbl = st.selectbox(
                            "Akun Wali Murid",
                            options=list(wali_opts.keys()),
                            index=list(wali_opts.keys()).index(cur_s["wali_murid"]) if cur_s["wali_murid"] in wali_opts else 0,
                        )
                        btn_s_edit = st.form_submit_button("Perbarui Siswa", use_container_width=True)

                    if btn_s_edit:
                        with engine.connect() as conn:
                            try:
                                conn.execute(
                                    text("UPDATE SISWA SET kode_siswa = :k, nama_siswa = :nama, id_user_wali = :w WHERE id_siswa = :id"),
                                    {"id": target_sid, "k": edit_skode.strip(), "nama": edit_snama.strip(), "w": wali_opts[edit_swali_lbl]},
                                )
                                conn.commit()
                                st.success(f"Data siswa '{edit_snama}' berhasil diperbarui.")
                                st.rerun()
                            except Exception as e:
                                conn.rollback()
                                st.error(f"Gagal memperbarui siswa: {e}")

                    st.divider()
                    st.caption("Tindakan Berisiko: Hapus permanen data siswa dan rekam jejak akademik terkait.")
                    if st.button("Hapus Data Siswa", type="secondary", use_container_width=True, key="btn_open_del_siswa"):
                        confirm_delete_siswa_dialog(target_sid, cur_s["nama_siswa"], cur_s["kode_siswa"])

    with t3_mapel:
        st.markdown("#### Pengelolaan Mata Pelajaran (UC04)")
        with engine.connect() as conn:
            mapel_df = pd.read_sql(text("SELECT id_mapel, kode_mapel, nama_mapel, kategori FROM MATA_PELAJARAN ORDER BY kode_mapel"), conn)
        st.dataframe(mapel_df, use_container_width=True)

        # Modal Dialog Konfirmasi Hapus Mapel (UC04)
        @st.dialog("Konfirmasi Hapus Mapel")
        def confirm_delete_mapel_dialog(mid: str, mkode: str, mnama: str):
            st.warning(
                f"Tindakan ini permanen. Mata pelajaran **{mnama}** (`{mkode}`) beserta penugasan pengajaran "
                f"terkait akan dihapus dari sistem."
            )
            confirm_input = st.text_input("Ketik 'HAPUS' untuk mengonfirmasi penghapusan:", key="confirm_del_mapel")
            col_cdm1, col_cdm2 = st.columns(2)
            with col_cdm1:
                btn_exec_del = st.button(
                    "Konfirmasi Hapus Mapel",
                    type="primary",
                    use_container_width=True,
                    disabled=(confirm_input.strip() != "HAPUS"),
                )
                if btn_exec_del:
                    with engine.connect() as conn:
                        try:
                            conn.execute(text("DELETE FROM MATA_PELAJARAN WHERE id_mapel = :id"), {"id": mid})
                            conn.commit()
                            st.success(f"Mata pelajaran '{mnama}' berhasil dihapus.")
                            st.rerun()
                        except Exception as e:
                            conn.rollback()
                            st.error(f"Gagal menghapus mata pelajaran: {e}")
            with col_cdm2:
                if st.button("Batal", use_container_width=True, key="cancel_del_mapel"):
                    st.rerun()

        col_m_add, col_m_edit = st.columns(2)
        with col_m_add:
            with st.expander("Tambah Mata Pelajaran"):
                with st.form("form_add_mapel", clear_on_submit=True):
                    m_kode = st.text_input("Kode Mapel", placeholder="e.g. MAPEL_ASW")
                    m_nama = st.text_input("Nama Mapel", placeholder="e.g. Ke-Aswajaan")
                    m_kat = st.selectbox("Kategori", options=["Muatan Nasional", "Muatan Kewilayahan", "Peminatan Kejuruan", "Muatan Lokal"])
                    btn_m_add = st.form_submit_button("Simpan Mapel", use_container_width=True)

                if btn_m_add:
                    if not m_kode.strip() or not m_nama.strip():
                        st.error("Kode dan Nama Mapel wajib diisi.")
                    else:
                        with engine.connect() as conn:
                            try:
                                conn.execute(
                                    text("INSERT INTO MATA_PELAJARAN (id_mapel, kode_mapel, nama_mapel, kategori) VALUES (:id, :k, :n, :kat)"),
                                    {"id": str(uuid.uuid4()), "k": m_kode.strip(), "n": m_nama.strip(), "kat": m_kat},
                                )
                                conn.commit()
                                st.success(f"Mata pelajaran '{m_nama}' berhasil ditambahkan.")
                                st.rerun()
                            except Exception as e:
                                conn.rollback()
                                st.error(f"Gagal menambahkan mapel: {e}")

        with col_m_edit:
            with st.expander("Edit Mata Pelajaran"):
                if not mapel_df.empty:
                    m_opts = {f"{r['kode_mapel']} - {r['nama_mapel']}": r["id_mapel"] for _, r in mapel_df.iterrows()}
                    sel_m_lbl = st.selectbox("Pilih Mapel", options=list(m_opts.keys()))
                    target_mid = m_opts[sel_m_lbl]
                    cur_m = mapel_df[mapel_df["id_mapel"] == target_mid].iloc[0]

                    with st.form("form_edit_mapel"):
                        em_kode = st.text_input("Kode Mapel", value=cur_m["kode_mapel"])
                        em_nama = st.text_input("Nama Mapel", value=cur_m["nama_mapel"])
                        em_kat = st.text_input("Kategori", value=cur_m["kategori"] or "")
                        btn_m_edit = st.form_submit_button("Perbarui Mapel", use_container_width=True)

                    if btn_m_edit:
                        with engine.connect() as conn:
                            try:
                                conn.execute(
                                    text("UPDATE MATA_PELAJARAN SET kode_mapel = :k, nama_mapel = :n, kategori = :kat WHERE id_mapel = :id"),
                                    {"id": target_mid, "k": em_kode.strip(), "n": em_nama.strip(), "kat": em_kat.strip()},
                                )
                                conn.commit()
                                st.success(f"Mata pelajaran '{em_nama}' diperbarui.")
                                st.rerun()
                            except Exception as e:
                                conn.rollback()
                                st.error(f"Gagal memperbarui mapel: {e}")

                    st.divider()
                    st.caption("Tindakan Berisiko: Hapus mata pelajaran ini secara permanen.")
                    if st.button("Hapus Mapel", type="secondary", use_container_width=True, key="btn_open_del_mapel"):
                        confirm_delete_mapel_dialog(target_mid, cur_m["kode_mapel"], cur_m["nama_mapel"])

    with t3_kelas:
        st.markdown("#### Pengelolaan Rombongan Belajar / Kelas (UC05)")
        with engine.connect() as conn:
            kelas_df = pd.read_sql(
                text(
                    """
                    SELECT k.id_kelas, k.nama_kelas, k.tingkat, k.tahun_ajaran,
                           COALESCE(u.nama_lengkap, '-') AS wali_kelas
                    FROM KELAS k
                    LEFT JOIN USERS u ON k.id_wali_kelas = u.id_user
                    ORDER BY k.tingkat, k.nama_kelas
                    """
                ),
                conn,
            )
            gurus = conn.execute(
                text(
                    """
                    SELECT u.id_user, u.nama_lengkap FROM USERS u
                    JOIN USER_ROLES ur ON u.id_user = ur.id_user
                    JOIN ROLES r ON ur.id_role = r.id_role
                    WHERE r.nama_role IN ('Guru', 'Wali Kelas')
                    """
                )
            ).fetchall()
            guru_opts = {f"{g.nama_lengkap}": g.id_user for g in gurus}

        st.dataframe(kelas_df, use_container_width=True)

        # Modal Dialog Konfirmasi Hapus Kelas (UC05)
        @st.dialog("Konfirmasi Hapus Kelas")
        def confirm_delete_kelas_dialog(kid: str, knama: str, kta: str):
            st.warning(
                f"Tindakan ini permanen. Rombel kelas **{knama}** ({kta}) beserta relasi plotting siswa "
                f"dan penugasan guru terkait akan dihapus secara cascading."
            )
            confirm_input = st.text_input("Ketik 'HAPUS' untuk mengonfirmasi penghapusan:", key="confirm_del_kelas")
            col_cdk1, col_cdk2 = st.columns(2)
            with col_cdk1:
                btn_exec_del = st.button(
                    "Konfirmasi Hapus Kelas",
                    type="primary",
                    use_container_width=True,
                    disabled=(confirm_input.strip() != "HAPUS"),
                )
                if btn_exec_del:
                    with engine.connect() as conn:
                        try:
                            conn.execute(text("DELETE FROM KELAS WHERE id_kelas = :id"), {"id": kid})
                            conn.commit()
                            st.success(f"Kelas '{knama}' berhasil dihapus.")
                            st.rerun()
                        except Exception as e:
                            conn.rollback()
                            st.error(f"Gagal menghapus kelas: {e}")
            with col_cdk2:
                if st.button("Batal", use_container_width=True, key="cancel_del_kelas"):
                    st.rerun()

        col_k_add, col_k_edit = st.columns(2)
        with col_k_add:
            with st.expander("Buat Kelas Baru"):
                with st.form("form_add_kelas", clear_on_submit=True):
                    k_nama = st.text_input("Nama Kelas", placeholder="e.g. X DKV, X Animasi, X TKJ, X RPL")
                    k_tingkat = st.selectbox("Tingkat", options=["X", "XI", "XII"], index=0)
                    k_ta = st.text_input("Tahun Ajaran", value="2023/2024")
                    k_wali = st.selectbox("Wali Kelas", options=["(Belum Ditentukan)"] + list(guru_opts.keys()))
                    btn_k_add = st.form_submit_button("Simpan Kelas", use_container_width=True)

                if btn_k_add:
                    if not k_nama.strip():
                        st.error("Nama Kelas wajib diisi.")
                    else:
                        wali_id = guru_opts.get(k_wali) if k_wali != "(Belum Ditentukan)" else None
                        with engine.connect() as conn:
                            try:
                                conn.execute(
                                    text("INSERT INTO KELAS (id_kelas, nama_kelas, tingkat, tahun_ajaran, id_wali_kelas) VALUES (:id, :n, :t, :ta, :w)"),
                                    {"id": str(uuid.uuid4()), "n": k_nama.strip(), "t": k_tingkat, "ta": k_ta.strip(), "w": wali_id},
                                )
                                conn.commit()
                                st.success(f"Kelas '{k_nama}' berhasil dibuat.")
                                st.rerun()
                            except Exception as e:
                                conn.rollback()
                                st.error(f"Gagal membuat kelas: {e}")

        with col_k_edit:
            with st.expander("Edit Kelas"):
                if not kelas_df.empty:
                    k_opts = {f"{r['nama_kelas']} ({r['tahun_ajaran']})": r["id_kelas"] for _, r in kelas_df.iterrows()}
                    sel_k_lbl = st.selectbox("Pilih Kelas", options=list(k_opts.keys()))
                    target_kid = k_opts[sel_k_lbl]
                    cur_k = kelas_df[kelas_df["id_kelas"] == target_kid].iloc[0]

                    with st.form("form_edit_kelas"):
                        ek_nama = st.text_input("Nama Kelas", value=cur_k["nama_kelas"])
                        ek_tingkat = st.selectbox("Tingkat", options=["X", "XI", "XII"], index=["X", "XI", "XII"].index(cur_k["tingkat"]) if cur_k["tingkat"] in ["X", "XI", "XII"] else 0)
                        ek_ta = st.text_input("Tahun Ajaran", value=cur_k["tahun_ajaran"])
                        ek_wali = st.selectbox("Wali Kelas", options=["(Belum Ditentukan)"] + list(guru_opts.keys()))
                        btn_k_edit = st.form_submit_button("Perbarui Kelas", use_container_width=True)

                    if btn_k_edit:
                        w_id = guru_opts.get(ek_wali) if ek_wali != "(Belum Ditentukan)" else None
                        with engine.connect() as conn:
                            try:
                                conn.execute(
                                    text("UPDATE KELAS SET nama_kelas = :n, tingkat = :t, tahun_ajaran = :ta, id_wali_kelas = :w WHERE id_kelas = :id"),
                                    {"id": target_kid, "n": ek_nama.strip(), "t": ek_tingkat, "ta": ek_ta.strip(), "w": w_id},
                                )
                                conn.commit()
                                st.success(f"Kelas '{ek_nama}' diperbarui.")
                                st.rerun()
                            except Exception as e:
                                conn.rollback()
                                st.error(f"Gagal memperbarui kelas: {e}")

                    st.divider()
                    st.caption("Tindakan Berisiko: Hapus rombel kelas ini secara permanen.")
                    if st.button("Hapus Kelas", type="secondary", use_container_width=True, key="btn_open_del_kelas"):
                        confirm_delete_kelas_dialog(target_kid, cur_k["nama_kelas"], cur_k["tahun_ajaran"])


# TAB 4: Plotting & Penugasan (UC06 & UC07)
with tab4:
    st.subheader("Plotting & Penugasan Akademik")
    t4_guru, t4_siswa = st.tabs(
        ["Penugasan Guru ke Mapel & Kelas (UC06)", "Plotting Siswa ke Kelas (UC07)"]
    )

    with t4_guru:
        st.markdown("#### Penugasan Guru ke Mata Pelajaran & Kelas (UC06)")
        with engine.connect() as conn:
            pengajaran_df = pd.read_sql(
                text(
                    """
                    SELECT p.id_pengajaran, u.nama_lengkap AS guru, m.nama_mapel, k.nama_kelas, p.tahun_ajaran
                    FROM PENGAJARAN p
                    JOIN USERS u ON p.id_guru = u.id_user
                    JOIN MATA_PELAJARAN m ON p.id_mapel = m.id_mapel
                    JOIN KELAS k ON p.id_kelas = k.id_kelas
                    ORDER BY k.nama_kelas, m.nama_mapel
                    """
                ),
                conn,
            )
            all_gurus = conn.execute(
                text("SELECT u.id_user, u.nama_lengkap FROM USERS u JOIN USER_ROLES ur ON u.id_user = ur.id_user JOIN ROLES r ON ur.id_role = r.id_role WHERE r.nama_role IN ('Guru', 'Wali Kelas') ORDER BY u.nama_lengkap")
            ).fetchall()
            all_mapels = conn.execute(text("SELECT id_mapel, nama_mapel FROM MATA_PELAJARAN ORDER BY nama_mapel")).fetchall()
            all_kelass = conn.execute(text("SELECT id_kelas, nama_kelas, tingkat FROM KELAS ORDER BY tingkat, nama_kelas")).fetchall()

        st.dataframe(pengajaran_df, use_container_width=True)

        with st.expander("Tambah Penugasan Guru"):
            with st.form("form_add_pengajaran", clear_on_submit=True):
                g_dict = {g.nama_lengkap: g.id_user for g in all_gurus}
                m_dict = {m.nama_mapel: m.id_mapel for m in all_mapels}
                k_dict = {f"{k.nama_kelas} (Tingkat {k.tingkat})": k.id_kelas for k in all_kelass}

                sel_g = st.selectbox("Pilih Guru", options=list(g_dict.keys())) if g_dict else None
                sel_m = st.selectbox("Pilih Mata Pelajaran", options=list(m_dict.keys())) if m_dict else None
                sel_k = st.selectbox("Pilih Kelas (Seluruh Kelas Aktif)", options=list(k_dict.keys())) if k_dict else None
                p_ta = st.text_input("Tahun Ajaran", value="2023/2024")
                btn_p_add = st.form_submit_button("Simpan Penugasan", use_container_width=True)

            if btn_p_add and sel_g and sel_m and sel_k:
                with engine.connect() as conn:
                    try:
                        dup = conn.execute(
                            text("SELECT 1 FROM PENGAJARAN WHERE id_mapel = :m AND id_kelas = :k AND tahun_ajaran = :ta"),
                            {"m": m_dict[sel_m], "k": k_dict[sel_k], "ta": p_ta.strip()},
                        ).fetchone()
                        if dup:
                            st.error(f"Penugasan untuk mapel '{sel_m}' di kelas '{sel_k}' tahun {p_ta} sudah ada.")
                        else:
                            conn.execute(
                                text("INSERT INTO PENGAJARAN (id_pengajaran, id_guru, id_mapel, id_kelas, tahun_ajaran) VALUES (:id, :g, :m, :k, :ta)"),
                                {"id": str(uuid.uuid4()), "g": g_dict[sel_g], "m": m_dict[sel_m], "k": k_dict[sel_k], "ta": p_ta.strip()},
                            )
                            conn.commit()
                            st.success("Penugasan berhasil disimpan.")
                            st.rerun()
                    except Exception as e:
                        conn.rollback()
                        st.error(f"Gagal menyimpan penugasan: {e}")

    with t4_siswa:
        st.markdown("#### Plotting Siswa ke Rombel / Kelas (UC07)")
        with engine.connect() as conn:
            c_filter = conn.execute(text("SELECT id_kelas, nama_kelas, tingkat FROM KELAS ORDER BY tingkat, nama_kelas")).fetchall()
            c_dict = {f"{c.nama_kelas} (Tingkat {c.tingkat})": c.id_kelas for c in c_filter}

        # Modal Dialog Konfirmasi Hapus Plotting Siswa (UC07)
        @st.dialog("Konfirmasi Keluarkan Siswa dari Kelas")
        def confirm_delete_plotting_dialog(sk_id: str, student_info: str, class_name: str):
            st.warning(
                f"Tindakan ini akan mengeluarkan siswa **{student_info}** dari rombel kelas **{class_name}**. "
                f"Catatan penempatan rombel (SISWA_KELAS) akan dihapus."
            )
            confirm_input = st.text_input("Ketik 'HAPUS' untuk mengonfirmasi pengeluaran siswa:", key="confirm_del_sk")
            col_cdsk1, col_cdsk2 = st.columns(2)
            with col_cdsk1:
                btn_exec_del = st.button(
                    "Konfirmasi Keluarkan Siswa",
                    type="primary",
                    use_container_width=True,
                    disabled=(confirm_input.strip() != "HAPUS"),
                )
                if btn_exec_del:
                    with engine.connect() as conn:
                        try:
                            conn.execute(text("DELETE FROM SISWA_KELAS WHERE id_siswa_kelas = :id"), {"id": sk_id})
                            conn.commit()
                            st.success(f"Siswa '{student_info}' berhasil dikeluarkan dari kelas.")
                            st.rerun()
                        except Exception as e:
                            conn.rollback()
                            st.error(f"Gagal mengeluarkan siswa dari kelas: {e}")
            with col_cdsk2:
                if st.button("Batal", use_container_width=True, key="cancel_del_sk"):
                    st.rerun()

        if c_dict:
            sel_filter_k = st.selectbox("Filter Kelas", options=list(c_dict.keys()), key="filter_sk_kelas")
            with engine.connect() as conn:
                sk_df = pd.read_sql(
                    text(
                        """
                        SELECT sk.id_siswa_kelas, s.kode_siswa, s.nama_siswa, k.nama_kelas, sk.tahun_ajaran, sk.status
                        FROM SISWA_KELAS sk
                        JOIN SISWA s ON sk.id_siswa = s.id_siswa
                        JOIN KELAS k ON sk.id_kelas = k.id_kelas
                        WHERE sk.id_kelas = :kid
                        ORDER BY s.nama_siswa
                        """
                    ),
                    conn,
                    params={"kid": c_dict[sel_filter_k]},
                )
            st.dataframe(sk_df, use_container_width=True)

            col_sk_add, col_sk_stat = st.columns(2)
            with col_sk_add:
                with st.expander("Tambah Siswa ke Kelas Ini"):
                    with engine.connect() as conn:
                        unassigned = conn.execute(
                            text(
                                """
                                SELECT s.id_siswa, s.kode_siswa, s.nama_siswa FROM SISWA s
                                WHERE s.id_siswa NOT IN (SELECT id_siswa FROM SISWA_KELAS WHERE id_kelas = :kid)
                                ORDER BY s.nama_siswa LIMIT 50
                                """
                            ),
                            {"kid": c_dict[sel_filter_k]},
                        ).fetchall()
                        u_dict = {f"{s.kode_siswa} - {s.nama_siswa}": s.id_siswa for s in unassigned}

                    if u_dict:
                        with st.form("form_assign_siswa", clear_on_submit=True):
                            sel_stu = st.selectbox("Pilih Siswa", options=list(u_dict.keys()))
                            assign_ta = st.text_input("Tahun Ajaran", value="2023/2024", key="assign_ta")
                            assign_st = st.selectbox("Status", options=["Aktif", "Lulus", "Mutasi"])
                            btn_assign = st.form_submit_button("Plotting ke Kelas", use_container_width=True)

                        if btn_assign:
                            with engine.connect() as conn:
                                try:
                                    conn.execute(
                                        text("INSERT INTO SISWA_KELAS (id_siswa_kelas, id_siswa, id_kelas, tahun_ajaran, status) VALUES (:id, :s, :k, :ta, :st)"),
                                        {"id": str(uuid.uuid4()), "s": u_dict[sel_stu], "k": c_dict[sel_filter_k], "ta": assign_ta.strip(), "st": assign_st},
                                    )
                                    conn.commit()
                                    st.success("Siswa berhasil di-plotting ke kelas.")
                                    st.rerun()
                                except Exception as e:
                                    conn.rollback()
                                    st.error(f"Gagal plotting siswa: {e}")
                    else:
                        st.info("Seluruh siswa telah terplotting di kelas ini.")

            with col_sk_stat:
                with st.expander("Ubah Status / Keluarkan Siswa di Kelas"):
                    if not sk_df.empty:
                        sk_options = {f"{r['kode_siswa']} - {r['nama_siswa']} ({r['status']})": r["id_siswa_kelas"] for _, r in sk_df.iterrows()}
                        sel_sk_item = st.selectbox("Pilih Siswa", options=list(sk_options.keys()))
                        target_sk_id = sk_options[sel_sk_item]
                        new_stat = st.selectbox("Status Baru", options=["Aktif", "Lulus", "Mutasi"], key="change_sk_stat")
                        if st.button("Perbarui Status", use_container_width=True):
                            with engine.connect() as conn:
                                try:
                                    conn.execute(
                                        text("UPDATE SISWA_KELAS SET status = :st WHERE id_siswa_kelas = :id"),
                                        {"st": new_stat, "id": target_sk_id},
                                    )
                                    conn.commit()
                                    st.success("Status siswa berhasil diperbarui.")
                                    st.rerun()
                                except Exception as e:
                                    conn.rollback()
                                    st.error(f"Gagal memperbarui status: {e}")

                        st.divider()
                        st.caption("Tindakan Berisiko: Hapus plotting siswa dari rombel kelas ini.")
                        if st.button("Hapus Plotting / Keluarkan Siswa", type="secondary", use_container_width=True, key="btn_open_del_sk"):
                            confirm_delete_plotting_dialog(target_sk_id, sel_sk_item, sel_filter_k)


# ==============================================================================
# TAB 5: System Log EWS
# ==============================================================================
with tab5:
    st.subheader("System Log EWS (Riwayat Eksekusi Model)")

    @st.dialog("Konfirmasi Pembersihan Riwayat Log EWS")
    def confirm_clear_logs_dialog():
        st.warning(
            "Tindakan ini akan menghapus seluruh data histori transaksi log EWS dan detail anomali (DETAIL_EWS & LOG_EWS) secara permanen.\n\n"
            "Data master siswa dan nilai akademik harian tidak akan terhapus."
        )
        confirm_input = st.text_input("Ketik 'HAPUS' untuk menyetujui pembersihan log:", key="confirm_del_logs_key")
        col_cl1, col_cl2 = st.columns(2)
        with col_cl1:
            btn_exec_clear = st.button(
                "Konfirmasi Bersihkan Seluruh Log",
                type="primary",
                use_container_width=True,
                disabled=(confirm_input.strip() != "HAPUS"),
            )
            if btn_exec_clear:
                with engine.connect() as conn:
                    try:
                        conn.execute(text("DELETE FROM DETAIL_EWS"))
                        conn.execute(text("DELETE FROM LOG_EWS"))
                        conn.commit()
                        st.success("Seluruh riwayat log EWS berhasil dibersihkan.")
                        st.rerun()
                    except Exception as e:
                        conn.rollback()
                        st.error(f"Gagal membersihkan riwayat log: {e}")
        with col_cl2:
            if st.button("Batal", use_container_width=True, key="cancel_clear_logs"):
                st.rerun()

    with engine.connect() as conn:
        log_df = pd.read_sql(
            text(
                """
                SELECT l.id_log, COALESCE(k.nama_kelas, '-') AS nama_kelas,
                       l.tanggal_eksekusi, l.jumlah_siswa_terisolasi, l.score_threshold
                FROM LOG_EWS l
                LEFT JOIN KELAS k ON l.id_kelas = k.id_kelas
                ORDER BY l.tanggal_eksekusi DESC
                """
            ),
            conn,
        )

    if log_df.empty:
        st.info("Belum ada riwayat transaksi log EWS. Log akan terisi otomatis saat proses batch evaluasi nilai berjalan.")
    else:
        st.dataframe(log_df, use_container_width=True)
        log_opts = {f"{r['nama_kelas']} ({r['tanggal_eksekusi']}) - ID: {r['id_log'][:8]}...": r["id_log"] for _, r in log_df.iterrows()}
        sel_log = st.selectbox("Pilih Log untuk Melihat Detail Siswa Terisolasi", options=list(log_opts.keys()))
        if sel_log:
            with engine.connect() as conn:
                detail_df = pd.read_sql(
                    text(
                        """
                        SELECT d.id_detail, s.kode_siswa, s.nama_siswa, m.nama_mapel, d.domain_anomali,
                               r.saran_intervensi
                        FROM DETAIL_EWS d
                        JOIN SISWA s ON d.id_siswa = s.id_siswa
                        LEFT JOIN MATA_PELAJARAN m ON d.id_mapel = m.id_mapel
                        LEFT JOIN REKOMENDASI r ON d.id_rekomendasi = r.id_rekomendasi
                        WHERE d.id_log = :lid
                        ORDER BY s.nama_siswa
                        """
                    ),
                    conn,
                    params={"lid": log_opts[sel_log]},
                )
            if not detail_df.empty:
                st.dataframe(detail_df, use_container_width=True)
            else:
                st.write("Tidak ada rincian anomali spesifik pada log ini.")

        st.divider()
        st.caption("Zona Pemeliharaan: Hapus riwayat log transaksi eksekusi model EWS.")
        if st.button("Hapus Riwayat Log EWS", type="secondary"):
            confirm_clear_logs_dialog()

