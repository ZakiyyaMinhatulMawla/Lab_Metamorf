from datetime import datetime
import os
import re
import sqlite3
import pandas as pd
import streamlit as st

# ==========================================
# 1. KATALOG MINERAL & PATH GAMBAR BERBASIS CSV
# ==========================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
CSV_MINERAL_PATH = os.path.join(BASE_DIR, "katalog_mineral_metamorf_lengkap.csv")
DIR_MINERAL = os.path.join(BASE_DIR, "assets", "mineral")
DIR_BATUAN = os.path.join(BASE_DIR, "assets", "batuan")
os.makedirs(DIR_MINERAL, exist_ok=True)
os.makedirs(DIR_BATUAN, exist_ok=True)


def slugify_nama(teks: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", str(teks).lower()).strip("_")


def cari_file_gambar(folder: str, nama_item: str) -> str | None:
    slug = slugify_nama(nama_item)
    if not slug:
        return None
    for ext in [".jpg", ".jpeg", ".png", ".webp"]:
        kandidat = os.path.join(folder, f"{slug}{ext}")
        if os.path.exists(kandidat):
            return kandidat
    return None


def muat_katalog_csv() -> pd.DataFrame:
    if not os.path.exists(CSV_MINERAL_PATH):
        st.error(
            f"File `{os.path.basename(CSV_MINERAL_PATH)}` tidak ditemukan di `{BASE_DIR}`. "
            "Letakkan file CSV tersebut di folder yang sama dengan skrip ini."
        )
        st.stop()
    df = pd.read_csv(CSV_MINERAL_PATH, encoding="utf-8-sig")
    df["mineral"] = df["mineral"].astype(str).str.strip()
    return df.dropna(subset=["mineral"]).reset_index(drop=True)


def simpan_katalog_csv(df: pd.DataFrame):
    df_bersih = df.copy()
    df_bersih["mineral"] = df_bersih["mineral"].astype(str).str.strip()
    df_bersih = df_bersih[df_bersih["mineral"] != ""].reset_index(drop=True)
    df_bersih.to_csv(CSV_MINERAL_PATH, index=False, encoding="utf-8-sig")


# ==========================================
# 2. ATURAN KLASIFIKASI METAMORF
# ==========================================
BENTUK_KRISTAL = {
    "Lepidoblastik": "Pipih → mineral mika",
    "Nematoblastik": "Tabular / prismatik → feldspar, amphibole, plagioklas",
    "Granoblastik": "Granula (bulat) → kuarsa, garnet, piroksen",
}

KESEMPURNAAN_KRISTAL = [
    "Idioblastik (Euhedral)",
    "Hipidioblastik (Subhedral)",
    "Xenoblastik (Anhedral)",
]

STRUKTUR_FOLIASI = ["Slaty cleavage", "Phylitic", "Schistose", "Gneissic"]
CONTOH_NON_FOLIASI = ["Marmer", "Hornfelsik", "Kuarsit", "Milonit", "Serpentinite"]


def baris_mineral_dari_csv(df_katalog: pd.DataFrame, nama: str, persen: float) -> dict:
    cocok = df_katalog[df_katalog["mineral"] == nama]
    if not cocok.empty:
        row = cocok.iloc[0]
        warna = row.get("warna", "-")
        mohs = row.get("mohs", "-")
        kilap = row.get("kilap", "-")
    else:
        warna, mohs, kilap = "-", "-", "-"
    return {
        "Mineral": nama,
        "Persentase (%)": float(persen),
        "Warna": warna,
        "Mohs": mohs,
        "Kilap / Transparansi": kilap,
    }


def identifikasi_metamorf(struktur: str, bentuk: str, mineral_utama: str, hcl: str) -> dict:
    m_lower = mineral_utama.lower()
    if struktur == "Non-Foliasi":
        if "kalsit" in m_lower and hcl == "Berbuih":
            return {"utama": "Marmer", "alternatif": "Tactite / Skarn", "protolith": "Batugamping / Dolomit"}
        if "kuarsa" in m_lower:
            return {"utama": "Kuarsit", "alternatif": "Milonit", "protolith": "Batupasir kuarsa"}
        if "piroksen" in m_lower or "diopsid" in m_lower:
            return {"utama": "Hornfelsik", "alternatif": "Marmer / Kuarsit", "protolith": "Batuan berbutir halus"}
        if "amfibol" in m_lower or "serpentin" in m_lower or "aktinolit" in m_lower or "tremolit" in m_lower:
            return {"utama": "Serpentinite", "alternatif": "Amfibolit / Milonit", "protolith": "Batuan ultrabasa / mafik"}
        return {"utama": "Hornfelsik / Non-Foliasi", "alternatif": "Marmer, Kuarsit, Milonit", "protolith": "Batuan beku / sedimen"}

    if bentuk == "Lepidoblastik":
        return {"utama": "Sekis / Batusabak / Filit", "alternatif": "Gneis", "protolith": "Serpih / Tufa / Filit"}
    if bentuk == "Nematoblastik":
        return {"utama": "Sekis / Amfibolit", "alternatif": "Gneis", "protolith": "Basalt / Andesit / Tufa"}
    return {"utama": "Gneis", "alternatif": "Sekis / Migmatit", "protolith": "Granit / Serpih / Batuan beku"}


# ==========================================
# 3. PENYIMPANAN RIWAYAT (SQLite)
# ==========================================
DB_PATH = os.path.join(os.path.expanduser("~"), "praktikum_metamorf_csv.db")


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS riwayat (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                waktu TEXT, no_sampel TEXT, pendeskripsi TEXT, nama_batuan TEXT,
                struktur TEXT, tekstur TEXT, komposisi TEXT, hcl TEXT, protolith TEXT
            )
            """
        )


def simpan_riwayat(data: dict):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO riwayat
            (waktu, no_sampel, pendeskripsi, nama_batuan, struktur, tekstur, komposisi, hcl, protolith)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                datetime.now().strftime("%Y-%m-%d %H:%M"),
                data["no_sampel"], data["pendeskripsi"], data["nama_batuan"],
                data["struktur"], data["tekstur"], data["komposisi"], data["hcl"], data["protolith"],
            ),
        )


def ambil_riwayat() -> pd.DataFrame:
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query(
            """
            SELECT id AS No, no_sampel AS 'No. Sampel', nama_batuan AS 'Nama Batuan',
                   struktur AS Struktur, tekstur AS Tekstur, komposisi AS 'Komposisi Mineral',
                   hcl AS HCl, protolith AS Protolith, pendeskripsi AS Pendeskripsi, waktu AS Waktu
            FROM riwayat ORDER BY id DESC
            """,
            conn,
        )


# ==========================================
# 4. ANTARMUKA STREAMLIT
# ==========================================
st.set_page_config(page_title="Lab Metamorf", page_icon="🪨", layout="wide")

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');
    html, body, [class*="css"] { font-family: 'Plus Jakarta Sans', sans-serif; }
    .block-container { padding-top: 1.4rem; max-width: 1220px; }
    #MainMenu, footer { visibility: hidden; }
    .banner {
        background: linear-gradient(125deg, #16324f 0%, #26547c 55%, #2e7d6b 100%);
        color: #fff; padding: 1.5rem 2rem; border-radius: 18px; margin-bottom: 1.1rem;
        box-shadow: 0 10px 24px rgba(22, 50, 79, .18);
    }
    .banner h2 { margin: 0; font-size: 1.65rem; font-weight: 700; color: #fff; }
    .banner p  { margin: .35rem 0 0; opacity: .92; font-size: .94rem; }
    .card-hasil {
        border-radius: 16px; padding: 1.2rem 1.4rem;
        background: rgba(46, 125, 107, .08); border: 1px solid rgba(46, 125, 107, .32);
    }
    .badge-batuan {
        display: inline-block; background: #16324f; color: #fff;
        padding: 5px 14px; border-radius: 999px; font-weight: 700; font-size: 1.15rem;
        margin: .35rem 0 .65rem;
    }
    .baris { font-size: .92rem; margin: .25rem 0; }
    </style>
    """,
    unsafe_allow_html=True,
)

init_db()
df_katalog = muat_katalog_csv()
daftar_mineral = df_katalog["mineral"].tolist()

st.markdown(
    """
    <div class="banner">
        <div>LABORATORIUM GEOSAINS • MINERALOGI & PETROLOGI</div>
        <h2>Lembar Deskripsi Batuan Metamorf</h2>
        <p>Warna lapuk & segar pada batuan, warna/Mohs/kilap mineral otomatis dari CSV, visualisasi gambar, dan riwayat di SQLite.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("### 📖 Acuan Cepat")
    st.markdown(
        """
- **Foliasi:** ada kesejajaran mineral (*Slaty cleavage, Phylitic, Schistose, Gneissic*)
- **Non-Foliasi:** tidak ada kesejajaran mineral (*Marmer, Hornfelsik, Kuarsit, Milonit, Serpentinite*)
- **Bentuk Kristal:** *Lepidoblastik* (mika pipih), *Nematoblastik* (tabular/prismatik), *Granoblastik* (granula/bulat)
- **Kesempurnaan:** *Idioblastik*, *Hipidioblastik*, *Xenoblastik*
        """
    )
    st.divider()
    st.caption(f"Katalog: `{os.path.basename(CSV_MINERAL_PATH)}` ({len(daftar_mineral)} mineral)")
    with st.expander("Kelola / Edit Katalog CSV"):
        edited_csv = st.data_editor(df_katalog, num_rows="dynamic", use_container_width=True, hide_index=True)
        if st.button("💾 Simpan Perubahan CSV", use_container_width=True):
            simpan_katalog_csv(edited_csv)
            st.toast("Katalog CSV diperbarui!", icon="✅")
            st.rerun()

# --- Identitas ---
with st.container(border=True):
    st.markdown("#### 📋 Identitas Sampel")
    i1, i2, i3 = st.columns(3)
    no_sampel = i1.text_input("Nomor Sampel", placeholder="Contoh: VN-4")
    pendeskripsi = i2.text_input("Nama Pendeskripsi", placeholder="Nama praktikan")
    tanggal = i3.date_input("Tanggal", value=datetime.today())

st.write("")
kol_kiri, kol_kanan = st.columns([1.2, 1], gap="large")

with kol_kiri:
    with st.container(border=True):
        st.markdown("#### 🪨 Deskripsi Batuan")
        w1, w2 = st.columns(2)
        warna_lapuk = w1.text_input("Warna Lapuk", placeholder="Contoh: Putih kekuningan / coklat kusam")
        warna_segar = w2.text_input("Warna Segar", placeholder="Contoh: Putih susu, bercak abu-abu")

        s1, s2 = st.columns(2)
        struktur = s1.selectbox("Struktur", ["Non-Foliasi", "Foliasi"])
        sub_struktur = s2.selectbox(
            "Jenis Foliasi" if struktur == "Foliasi" else "Acuan Non-Foliasi",
            STRUKTUR_FOLIASI if struktur == "Foliasi" else CONTOH_NON_FOLIASI,
        )

        t1, t2, t3 = st.columns(3)
        bentuk_kristal = t1.selectbox("Bentuk Kristal", list(BENTUK_KRISTAL.keys()))
        kesempurnaan = t2.selectbox("Kesempurnaan Kristal", KESEMPURNAAN_KRISTAL)
        besar_kristal = t3.selectbox("Besar Kristal", ["Halus", "Sedang", "Kasar"])
        st.caption(f"Acuan bentuk kristal: **{BENTUK_KRISTAL[bentuk_kristal]}**")

        m1, m2 = st.columns(2)
        default_min_idx = daftar_mineral.index("Kalsit") if "Kalsit" in daftar_mineral else 0
        mineral_utama = m1.selectbox("Mineral Dominan", daftar_mineral, index=default_min_idx)
        hcl = m2.selectbox("Uji HCl", ["Tidak Berbuih", "Berbuih", "Belum Diuji"])

    st.write("")
    with st.container(border=True):
        st.markdown("#### 🧪 Komposisi Mineral (dari CSV)")

        if "data_mineral" not in st.session_state:
            awal = []
            for nama_m, pct_m in [("Kalsit", 85.0), ("Grafit", 10.0), ("Oksida Besi (Hematit / Limonit)", 5.0)]:
                if nama_m in daftar_mineral:
                    awal.append(baris_mineral_dari_csv(df_katalog, nama_m, pct_m))
            st.session_state.data_mineral = awal

        p1, p2 = st.columns([2.5, 1.3])
        min_baru = p1.selectbox("Pilih Mineral", daftar_mineral, key="min_baru_csv")
        persen_baru = p2.number_input("Persentase (%)", min_value=0.0, max_value=100.0, value=10.0, step=1.0, key="persen_baru_csv")

        b1, b2 = st.columns(2)
        if b1.button("➕ Tambah Mineral", use_container_width=True):
            st.session_state.data_mineral.append(baris_mineral_dari_csv(df_katalog, min_baru, persen_baru))
            st.rerun()
        if b2.button("🗑️ Hapus Terakhir", use_container_width=True) and st.session_state.data_mineral:
            st.session_state.data_mineral.pop()
            st.rerun()

        df_editor = st.data_editor(
            pd.DataFrame(st.session_state.data_mineral),
            column_config={
                "Mineral": st.column_config.SelectboxColumn("Mineral", options=daftar_mineral, required=True),
                "Persentase (%)": st.column_config.NumberColumn("Persentase (%)", min_value=0.0, max_value=100.0, step=0.5, required=True),
                "Warna": st.column_config.TextColumn("Warna", disabled=True),
                "Mohs": st.column_config.TextColumn("Mohs", disabled=True),
                "Kilap / Transparansi": st.column_config.TextColumn("Kilap / Transparansi", disabled=True),
            },
            hide_index=True,
            use_container_width=True,
        )

        st.session_state.data_mineral = [
            baris_mineral_dari_csv(df_katalog, row["Mineral"], row["Persentase (%)"])
            for _, row in df_editor.iterrows()
        ]
        total_persen = sum(r["Persentase (%)"] for r in st.session_state.data_mineral)
        ringkasan_mineral = ", ".join(
            f"{r['Mineral']} ({r['Persentase (%)']:g}%)" for r in st.session_state.data_mineral
        ) or "-"
        st.caption(f"Total persentase mineral: **{total_persen:g}%** (warna, Mohs, dan kilap mineral otomatis dari CSV).")

with kol_kanan:
    with st.container(border=True):
        st.markdown("#### 🔎 Hasil & Ringkasan Lembar")
        hasil = identifikasi_metamorf(struktur, bentuk_kristal, mineral_utama, hcl)
        nama_batuan = st.text_input("Nama Batuan", value=hasil["utama"])
        protolith = st.text_input("Batuan Asal / Protolith", value=hasil["protolith"])

        struktur_teks = f"{struktur} ({sub_struktur})"
        tekstur_teks = f"{bentuk_kristal}, {kesempurnaan.split(' ')[0]}, {besar_kristal}"

        st.markdown(
            f"""
            <div class="card-hasil">
                <div style="font-size:.75rem;font-weight:700;opacity:.75;">NAMA BATUAN</div>
                <div class="badge-batuan">{nama_batuan or hasil['utama']}</div>
                <div class="baris"><b>Alternatif:</b> {hasil['alternatif']}</div>
                <div class="baris"><b>Protolith:</b> {protolith or '-'}</div>
                <hr style="margin:.6rem 0;opacity:.2;">
                <div class="baris"><b>Sampel:</b> {no_sampel or '-'} • <b>Tanggal:</b> {tanggal}</div>
                <div class="baris"><b>Warna Batuan (Lapuk / Segar):</b> {warna_lapuk or '-'} / {warna_segar or '-'}</div>
                <div class="baris"><b>Struktur:</b> {struktur_teks}</div>
                <div class="baris"><b>Tekstur:</b> {tekstur_teks}</div>
                <div class="baris"><b>Komposisi:</b> {ringkasan_mineral}</div>
                <div class="baris"><b>HCl:</b> {hcl}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # --- Gambar Batuan & Mineral yang Dipilih / Dimasukkan ---
        batuan_aktif = (nama_batuan or hasil["utama"]).strip()
        gbr_batuan = cari_file_gambar(DIR_BATUAN, batuan_aktif) or cari_file_gambar(DIR_BATUAN, hasil["utama"])

        st.write("")
        st.markdown("##### 🖼️ Gambar Batuan & Mineral Terkait")
        if gbr_batuan:
            st.image(gbr_batuan, caption=f"Batuan: {batuan_aktif}", use_container_width=True)
        else:
            st.caption(
                f"Gambar batuan belum ada untuk **{batuan_aktif}** "
                f"(taruh file di `assets/batuan/{slugify_nama(batuan_aktif)}.jpg`)."
            )

        mineral_aktif = []
        for m in [mineral_utama] + [r["Mineral"] for r in st.session_state.data_mineral]:
            if m and m not in mineral_aktif:
                mineral_aktif.append(m)

        if mineral_aktif:
            cols_m = st.columns(min(len(mineral_aktif), 3))
            for i, nama_m in enumerate(mineral_aktif[:3]):
                gbr_m = cari_file_gambar(DIR_MINERAL, nama_m)
                with cols_m[i]:
                    if gbr_m:
                        st.image(gbr_m, caption=nama_m, use_container_width=True)
                    else:
                        st.caption(f"**{nama_m}**\n*(Belum ada foto di `assets/mineral/`)*")

        st.write("")
        if st.button("💾 Simpan ke Riwayat", type="primary", use_container_width=True):
            simpan_riwayat(
                {
                    "no_sampel": no_sampel.strip() or "-",
                    "pendeskripsi": pendeskripsi.strip() or "-",
                    "nama_batuan": (nama_batuan or hasil["utama"]).strip(),
                    "struktur": struktur_teks,
                    "tekstur": tekstur_teks,
                    "komposisi": ringkasan_mineral,
                    "hcl": hcl,
                    "protolith": (protolith or hasil["protolith"]).strip(),
                }
            )
            st.toast("Lembar deskripsi tersimpan!", icon="✅")
            st.rerun()

# --- Pasang Gambar dari Katalog CSV ---
st.write("")
with st.expander("🗂️ Lihat Katalog CSV & Pasang Gambar Mineral / Batuan", expanded=False):
    tab_min, tab_bat = st.tabs(["Mineral (dari CSV)", "Batuan Metamorf"])

    with tab_min:
        pilih_m = st.selectbox("Pilih Mineral", daftar_mineral, key="pilih_m_upload")
        row_m = df_katalog[df_katalog["mineral"] == pilih_m].iloc[0]
        c1, c2 = st.columns([1.2, 1])
        with c1:
            st.markdown(f"**Mineral:** {row_m['mineral']}")
            st.markdown(f"**Warna:** {row_m.get('warna', '-')}")
            st.markdown(f"**Mohs:** {row_m.get('mohs', '-')}")
            st.markdown(f"**Kilap / Transparansi:** {row_m.get('kilap', '-')}")
            gbr_ada = cari_file_gambar(DIR_MINERAL, pilih_m)
            if gbr_ada:
                st.image(gbr_ada, caption=pilih_m, use_container_width=True)
            else:
                st.info("Belum ada gambar untuk mineral ini.")
        with c2:
            up_m = st.file_uploader("Upload Foto Mineral", type=["jpg", "jpeg", "png", "webp"], key="up_m_file")
            if up_m is not None:
                ext = os.path.splitext(up_m.name)[1].lower()
                simpan_ke = os.path.join(DIR_MINERAL, f"{slugify_nama(pilih_m)}{ext}")
                with open(simpan_ke, "wb") as f:
                    f.write(up_m.getbuffer())
                st.success(f"Tersimpan di `{os.path.relpath(simpan_ke, BASE_DIR)}`")
                st.rerun()

    with tab_bat:
        daftar_batuan_ui = sorted(set(CONTOH_NON_FOLIASI + ["Sekis", "Filit", "Batusabak", "Gneis", "Amfibolit", "Migmatit"]))
        pilih_b = st.selectbox("Pilih Jenis Batuan", daftar_batuan_ui, key="pilih_b_upload")
        c1, c2 = st.columns([1.2, 1])
        with c1:
            gbr_b_ada = cari_file_gambar(DIR_BATUAN, pilih_b)
            if gbr_b_ada:
                st.image(gbr_b_ada, caption=pilih_b, use_container_width=True)
            else:
                st.info("Belum ada gambar untuk batuan ini.")
        with c2:
            up_b = st.file_uploader("Upload Foto Batuan", type=["jpg", "jpeg", "png", "webp"], key="up_b_file")
            if up_b is not None:
                ext = os.path.splitext(up_b.name)[1].lower()
                simpan_ke = os.path.join(DIR_BATUAN, f"{slugify_nama(pilih_b)}{ext}")
                with open(simpan_ke, "wb") as f:
                    f.write(up_b.getbuffer())
                st.success(f"Tersimpan di `{os.path.relpath(simpan_ke, BASE_DIR)}`")
                st.rerun()

st.write("")
st.markdown("#### 📚 Riwayat Deskripsi")
df_riwayat = ambil_riwayat()
if df_riwayat.empty:
    st.info("Belum ada riwayat tersimpan.")
else:
    st.dataframe(df_riwayat, use_container_width=True, hide_index=True)