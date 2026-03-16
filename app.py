# app.py - Interface Streamlit — Design moderne glassmorphism
# ============================================================
# Projet 13 : Extracteur de Données de Formulaires
# Master IA — Pipeline ETL : Extract → Transform → Load

import streamlit as st
import os
from dotenv import load_dotenv

load_dotenv()
MISTRAL_API_KEY = os.getenv("OPENROUTER_API_KEY", "")

import json
import logging
from datetime import datetime

import pandas as pd

from config import AVAILABLE_LLM_MODELS, CONFIDENCE_THRESHOLD, EXTRACTION_SCHEMA, MISTRAL_MODEL
from database import (
    delete_extraction,
    get_all_extractions,
    get_stats,
    init_db,
    save_extraction,
)
from extract import extract_data, read_uploaded_file
from validate import validate_extraction

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# CONFIG PAGE
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="FormAI — Extracteur Intelligent",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

init_db()

# ─────────────────────────────────────────────
# SESSION STATE
# ─────────────────────────────────────────────
for _k, _v in {
    "extraction_result": None, "validation_result": None,
    "extraction_id": None, "saved": False, "source_file": None,
    "upload_key": 0,
    "selected_model": MISTRAL_MODEL,
    "cmp_results": None,
    "cmp_filename": None,
}.items():
    if _k not in st.session_state:
        st.session_state[_k] = _v

# ─────────────────────────────────────────────
# INJECTION CSS GLOBALE
# ─────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&family=Space+Grotesk:wght@400;500;600;700&display=swap');

:root {
    --accent: #7c3aed; --accent2: #06b6d4; --success: #10b981;
    --danger: #ef4444; --warning: #f59e0b;
    --bg: #080b14; --glass: rgba(255,255,255,0.04);
    --border: rgba(255,255,255,0.08); --text: #e2e8f0; --muted: #64748b;
}
html, body, [data-testid="stAppViewContainer"] {
    background: var(--bg) !important;
    font-family: 'Inter', sans-serif !important;
    color: var(--text) !important;
}
[data-testid="stAppViewContainer"]::before {
    content:''; position:fixed; top:-50%; left:-20%;
    width:600px; height:600px;
    background:radial-gradient(circle, rgba(124,58,237,0.12) 0%, transparent 70%);
    animation:pulse-bg 8s ease-in-out infinite alternate;
    pointer-events:none; z-index:0;
}
[data-testid="stAppViewContainer"]::after {
    content:''; position:fixed; bottom:-30%; right:-10%;
    width:500px; height:500px;
    background:radial-gradient(circle, rgba(6,182,212,0.10) 0%, transparent 70%);
    animation:pulse-bg 10s ease-in-out infinite alternate-reverse;
    pointer-events:none; z-index:0;
}
@keyframes pulse-bg {
    0%   { transform:scale(1) translateY(0); opacity:0.6; }
    100% { transform:scale(1.3) translateY(-40px); opacity:1; }
}
[data-testid="stSidebar"] {
    background: linear-gradient(160deg,#0f1723 0%,#0a0e1a 100%) !important;
    border-right: 1px solid var(--border) !important;
}
#MainMenu, footer, header { visibility:hidden; }
[data-testid="stDecoration"] { display:none; }
[data-testid="stVerticalBlock"] > div { z-index:1; position:relative; }
h1,h2,h3 { font-family:'Space Grotesk',sans-serif !important; }

[data-testid="stTabs"] [role="tablist"] {
    background:var(--glass); border:1px solid var(--border);
    border-radius:16px; padding:4px; gap:4px; backdrop-filter:blur(20px);
}
[data-testid="stTabs"] [role="tab"] {
    border-radius:12px !important; color:var(--muted) !important;
    font-weight:500 !important; font-size:14px !important;
    padding:10px 20px !important; transition:all 0.3s ease !important; border:none !important;
}
[data-testid="stTabs"] [role="tab"][aria-selected="true"] {
    background:linear-gradient(135deg,var(--accent),#9333ea) !important;
    color:white !important; box-shadow:0 4px 20px rgba(124,58,237,0.4) !important;
}
[data-testid="stTabs"] [role="tab"]:hover:not([aria-selected="true"]) {
    background:rgba(255,255,255,0.06) !important; color:var(--text) !important;
}
[data-testid="stButton"] > button {
    background:linear-gradient(135deg,var(--accent) 0%,#9333ea 100%) !important;
    color:white !important; border:none !important; border-radius:12px !important;
    font-weight:600 !important; font-size:15px !important; padding:12px 28px !important;
    transition:all 0.3s ease !important; box-shadow:0 4px 20px rgba(124,58,237,0.35) !important;
}
[data-testid="stButton"] > button:hover {
    transform:translateY(-2px) !important;
    box-shadow:0 8px 30px rgba(124,58,237,0.55) !important; filter:brightness(1.1) !important;
}
[data-testid="stFileUploader"] {
    background:var(--glass) !important; border:2px dashed rgba(124,58,237,0.4) !important;
    border-radius:20px !important; padding:20px !important;
    transition:all 0.3s ease !important; backdrop-filter:blur(10px) !important;
}
[data-testid="stFileUploader"]:hover {
    border-color:var(--accent) !important; background:rgba(124,58,237,0.06) !important;
}
[data-testid="stMetric"] {
    background:var(--glass) !important; border:1px solid var(--border) !important;
    border-radius:16px !important; padding:20px 24px !important;
    backdrop-filter:blur(20px) !important;
    transition:transform 0.2s ease, box-shadow 0.2s ease !important;
}
[data-testid="stMetric"]:hover { transform:translateY(-3px) !important; box-shadow:0 12px 30px rgba(0,0,0,0.3) !important; }
[data-testid="stMetricLabel"] { color:var(--muted) !important; font-size:12px !important; text-transform:uppercase !important; letter-spacing:1px !important; }
[data-testid="stMetricValue"] { color:white !important; font-family:'Space Grotesk',sans-serif !important; font-size:22px !important; font-weight:700 !important; }
[data-testid="stExpander"] {
    background:var(--glass) !important; border:1px solid var(--border) !important;
    border-radius:16px !important; overflow:hidden !important;
    backdrop-filter:blur(20px) !important; margin-bottom:12px !important;
    transition:border-color 0.3s ease !important;
}
[data-testid="stExpander"]:hover { border-color:rgba(124,58,237,0.4) !important; }
[data-testid="stCode"] {
    background:rgba(0,0,0,0.4) !important; border:1px solid var(--border) !important; border-radius:14px !important;
}
[data-testid="stDownloadButton"] > button {
    background:linear-gradient(135deg,#0f2027,#203a43,#2c5364) !important;
    border:1px solid var(--accent2) !important; color:var(--accent2) !important;
    box-shadow:0 4px 15px rgba(6,182,212,0.2) !important;
}
[data-testid="stDownloadButton"] > button:hover {
    background:linear-gradient(135deg,var(--accent2),#0891b2) !important;
    color:white !important; box-shadow:0 6px 25px rgba(6,182,212,0.4) !important;
}
hr { border-color:var(--border) !important; }
[data-testid="stAlert"] { border-radius:12px !important; border-left-width:4px !important; backdrop-filter:blur(10px) !important; }
::-webkit-scrollbar { width:6px; height:6px; }
::-webkit-scrollbar-track { background:transparent; }
::-webkit-scrollbar-thumb { background:rgba(124,58,237,0.4); border-radius:10px; }
::-webkit-scrollbar-thumb:hover { background:var(--accent); }

@keyframes fadeInUp { from{opacity:0;transform:translateY(20px)} to{opacity:1;transform:translateY(0)} }
@keyframes glow { 0%,100%{box-shadow:0 0 20px rgba(124,58,237,0.3)} 50%{box-shadow:0 0 40px rgba(124,58,237,0.6),0 0 60px rgba(6,182,212,0.2)} }
@keyframes shimmer { 0%{background-position:-200% center} 100%{background-position:200% center} }
@keyframes float { 0%,100%{transform:translateY(0px)} 50%{transform:translateY(-8px)} }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# UTILITAIRES
# ─────────────────────────────────────────────
def generate_extraction_id() -> str:
    return f"form_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

def confidence_color(score: float) -> str:
    if score >= 0.90: return "#10b981"
    if score >= 0.70: return "#f59e0b"
    if score >= 0.50: return "#f97316"
    return "#ef4444"

def confidence_label(score: float) -> str:
    if score >= 0.90: return "Excellent"
    if score >= 0.70: return "Bon"
    if score >= 0.50: return "Moyen"
    return "Faible"

def status_config(status: str) -> dict:
    return {
        "valid":      {"icon": "✓", "label": "Valide",    "color": "#10b981", "bg": "rgba(16,185,129,0.1)"},
        "incomplete": {"icon": "!", "label": "Incomplet", "color": "#f59e0b", "bg": "rgba(245,158,11,0.1)"},
        "invalid":    {"icon": "✕", "label": "Invalide",  "color": "#ef4444", "bg": "rgba(239,68,68,0.1)"},
    }.get(status, {"icon": "?", "label": status, "color": "#64748b", "bg": "rgba(100,116,139,0.1)"})


# ─────────────────────────────────────────────
# HERO HEADER
# ─────────────────────────────────────────────
st.markdown("""
<div style="text-align:center;padding:60px 20px 40px;position:relative;animation:fadeInUp 0.8s ease;">
    <div style="display:inline-flex;align-items:center;gap:8px;background:rgba(124,58,237,0.12);
        border:1px solid rgba(124,58,237,0.3);border-radius:100px;padding:6px 16px;
        margin-bottom:24px;font-size:13px;color:#a78bfa;font-weight:500;letter-spacing:0.5px;">
        <span style="width:6px;height:6px;background:#7c3aed;border-radius:50%;display:inline-block;
            box-shadow:0 0 8px #7c3aed;animation:glow 2s ease infinite;"></span>
        Propulsé par Mistral AI via OpenRouter
    </div>
    <h1 style="font-family:'Space Grotesk',sans-serif;font-size:clamp(36px,5vw,64px);font-weight:800;
        line-height:1.1;margin:0 0 16px;
        background:linear-gradient(135deg,#ffffff 0%,#a78bfa 40%,#06b6d4 80%);
        -webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;
        background-size:200% auto;animation:shimmer 4s linear infinite;">
        FormAI Extractor
    </h1>
    <p style="font-size:18px;color:#94a3b8;max-width:560px;margin:0 auto 40px;font-weight:400;line-height:1.6;">
        Pipeline <strong style="color:#a78bfa">ETL intelligent</strong> —
        Uploadez un formulaire, l'IA extrait, valide et stocke automatiquement vos données.
    </p>
    <div style="display:flex;justify-content:center;gap:12px;flex-wrap:wrap;">
        <span style="background:rgba(124,58,237,0.15);border:1px solid rgba(124,58,237,0.3);border-radius:100px;padding:6px 14px;font-size:13px;color:#a78bfa;"> Extract</span>
        <span style="background:rgba(6,182,212,0.12);border:1px solid rgba(6,182,212,0.3);border-radius:100px;padding:6px 14px;font-size:13px;color:#67e8f9;"> Transform</span>
        <span style="background:rgba(16,185,129,0.12);border:1px solid rgba(16,185,129,0.3);border-radius:100px;padding:6px 14px;font-size:13px;color:#6ee7b7;"> Load</span>
        <span style="background:rgba(245,158,11,0.12);border:1px solid rgba(245,158,11,0.3);border-radius:100px;padding:6px 14px;font-size:13px;color:#fcd34d;"> Visualize</span>
    </div>
</div>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# BARRE DE STATS GLOBALES
# ─────────────────────────────────────────────
stats = get_stats()
if stats["total"] > 0:
    taux = stats["valid"] / stats["total"] * 100
    st.markdown(f"""
    <div style="display:grid;grid-template-columns:repeat(5,1fr);gap:12px;padding:0 0 32px;animation:fadeInUp 0.8s ease 0.2s both;">
        <div style="background:linear-gradient(135deg,rgba(124,58,237,0.08),rgba(124,58,237,0.02));border:1px solid rgba(124,58,237,0.2);border-radius:16px;padding:20px;text-align:center;backdrop-filter:blur(20px);">
            <div style="font-size:28px;font-weight:800;font-family:'Space Grotesk';color:white;line-height:1;">{stats["total"]}</div>
            <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-top:6px;">TOTAL</div>
        </div>
        <div style="background:linear-gradient(135deg,rgba(16,185,129,0.08),rgba(16,185,129,0.02));border:1px solid rgba(16,185,129,0.2);border-radius:16px;padding:20px;text-align:center;backdrop-filter:blur(20px);">
            <div style="font-size:28px;font-weight:800;font-family:'Space Grotesk';color:#10b981;line-height:1;">{stats["valid"]}</div>
            <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-top:6px;">VALIDES</div>
        </div>
        <div style="background:linear-gradient(135deg,rgba(245,158,11,0.08),rgba(245,158,11,0.02));border:1px solid rgba(245,158,11,0.2);border-radius:16px;padding:20px;text-align:center;backdrop-filter:blur(20px);">
            <div style="font-size:28px;font-weight:800;font-family:'Space Grotesk';color:#f59e0b;line-height:1;">{stats["incomplete"]}</div>
            <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-top:6px;">INCOMPLETS</div>
        </div>
        <div style="background:linear-gradient(135deg,rgba(239,68,68,0.08),rgba(239,68,68,0.02));border:1px solid rgba(239,68,68,0.2);border-radius:16px;padding:20px;text-align:center;backdrop-filter:blur(20px);">
            <div style="font-size:28px;font-weight:800;font-family:'Space Grotesk';color:#ef4444;line-height:1;">{stats["invalid"]}</div>
            <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-top:6px;">INVALIDES</div>
        </div>
        <div style="background:linear-gradient(135deg,rgba(124,58,237,0.08),rgba(6,182,212,0.04));border:1px solid rgba(124,58,237,0.2);border-radius:16px;padding:20px;text-align:center;backdrop-filter:blur(20px);">
            <div style="font-size:28px;font-weight:800;font-family:'Space Grotesk';background:linear-gradient(135deg,#a78bfa,#67e8f9);-webkit-background-clip:text;-webkit-text-fill-color:transparent;line-height:1;">{taux:.0f}%</div>
            <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-top:6px;">SUCCÈS</div>
        </div>
    </div>
    """, unsafe_allow_html=True)


# ─────────────────────────────────────────────
# NAVIGATION TABS
# ─────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs([
    " Nouvelle Extraction",
    "   Historique",
    "  Analytiques",
    "  Comparateur",
])


# ══════════════════════════════════════════════
# ONGLET 1 — EXTRACTION
# ══════════════════════════════════════════════
with tab1:
    st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)

    col_upload, col_schema = st.columns([3, 1], gap="large")

    with col_upload:
        st.markdown("""
        <div style="background:linear-gradient(135deg,rgba(124,58,237,0.06) 0%,rgba(6,182,212,0.04) 100%);
            border:1px solid rgba(124,58,237,0.2);border-radius:24px;padding:32px;
            backdrop-filter:blur(20px);margin-bottom:24px;">
            <div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;">
                <span style="width:36px;height:36px;background:linear-gradient(135deg,#7c3aed,#9333ea);
                    border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:16px;">📂</span>
                <h3 style="margin:0;font-family:'Space Grotesk';color:white;font-size:18px;">Upload de formulaire</h3>
            </div>
            <p style="color:#64748b;font-size:13px;margin:0 0 20px;">
                Formats supportés : <strong style="color:#a78bfa">.txt</strong> · <strong style="color:#a78bfa">.pdf</strong>
                — Taille max recommandée : 3000 caractères
            </p>
        </div>
        """, unsafe_allow_html=True)
        uploaded_file = st.file_uploader(
            "Glissez-déposez votre formulaire ici",
            type=["txt", "pdf"],
            label_visibility="collapsed",
            key=f"uploader_{st.session_state.upload_key}",
        )

    with col_schema:
        st.markdown("""<div style="background:rgba(255,255,255,0.02);border:1px solid rgba(255,255,255,0.06);
            border-radius:20px;padding:24px;backdrop-filter:blur(20px);">
            <p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin:0 0 16px;">SCHÉMA ACTIF</p>
        """, unsafe_allow_html=True)
        st.selectbox(
            "Modele LLM",
            options=AVAILABLE_LLM_MODELS,
            key="selected_model",
            help="Choisissez le modele OpenRouter utilise pour l'extraction.",
        )
        for field, props in EXTRACTION_SCHEMA.items():
            required = props.get("required", False)
            dot = "#7c3aed" if required else "#334155"
            st.markdown(f"""
            <div style="display:flex;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid rgba(255,255,255,0.04);">
                <span style="width:8px;height:8px;background:{dot};border-radius:50%;flex-shrink:0;{'box-shadow:0 0 6px '+dot+';' if required else ''}"></span>
                <span style="font-size:13px;color:{'#c4b5fd' if required else '#64748b'};font-weight:{'600' if required else '400'};">{field}</span>
                {'<span style="margin-left:auto;font-size:10px;color:#7c3aed;background:rgba(124,58,237,0.1);padding:2px 7px;border-radius:100px;">requis</span>' if required else ''}
            </div>""", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

    if uploaded_file is not None:
        with st.expander("👁️  Prévisualisation du contenu", expanded=False):
            try:
                preview_content = read_uploaded_file(uploaded_file)
                char_count = len(preview_content)
                ca, cb = st.columns([3, 1])
                with ca:
                    st.text_area("", preview_content, height=180, disabled=True, label_visibility="collapsed")
                with cb:
                    color = "#ef4444" if char_count > 3000 else "#10b981"
                    st.markdown(f"""<div style="text-align:center;padding:20px 10px;">
                        <div style="font-size:32px;font-weight:800;font-family:'Space Grotesk';color:{color};">{char_count}</div>
                        <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;">CARACTÈRES</div>
                        {'<div style="color:#ef4444;font-size:12px;margin-top:8px;">⚠ Texte long</div>' if char_count > 3000 else '<div style="color:#10b981;font-size:12px;margin-top:8px;">✓ Taille OK</div>'}
                    </div>""", unsafe_allow_html=True)
                uploaded_file.seek(0)
            except Exception as e:
                st.error(f"Impossible de lire le fichier : {e}")

        st.markdown("""
        <div style="background:linear-gradient(135deg,rgba(124,58,237,0.08),rgba(6,182,212,0.05));
            border:1px solid rgba(124,58,237,0.2);border-radius:20px;padding:24px;margin:16px 0 8px;
            display:flex;align-items:center;gap:16px;backdrop-filter:blur(20px);">
            <div style="width:48px;height:48px;background:linear-gradient(135deg,#7c3aed,#06b6d4);
                border-radius:14px;display:flex;align-items:center;justify-content:center;
                font-size:20px;flex-shrink:0;animation:float 4s ease-in-out infinite;">🧠</div>
            <div>
                <div style="font-weight:600;color:white;font-size:15px;">Prêt à extraire</div>
                <div style="font-size:13px;color:#64748b;">Mistral AI va analyser votre formulaire et structurer les données</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        if st.button("⚡  Lancer le Pipeline ETL", type="primary", use_container_width=True):
            if not MISTRAL_API_KEY or MISTRAL_API_KEY.startswith("votre_"):
                st.error("Clé API OpenRouter manquante — ajoutez OPENROUTER_API_KEY dans votre fichier `.env`")
                st.stop()

            with st.status("🔄  Pipeline en cours...", expanded=True) as pipeline_status:
                st.write("📂 **EXTRACT — Lecture du fichier...**")
                try:
                    uploaded_file.seek(0)
                    file_content = read_uploaded_file(uploaded_file)
                except Exception as e:
                    st.error(f"Erreur lecture : {e}"); st.stop()

                st.write("🧠 **EXTRACT — Envoi à Mistral AI...**")
                try:
                    extraction_result = extract_data(
                        file_content,
                        MISTRAL_API_KEY,
                        model_name=st.session_state.selected_model,
                    )
                except Exception as e:
                    st.error(f"Erreur API : {e}")
                    logger.error("Erreur Mistral", exc_info=True); st.stop()

                st.write("🔍 **TRANSFORM — Validation des données...**")
                validation_result = validate_extraction(
                    extracted_data=extraction_result["extracted_data"],
                    confidence=extraction_result["confidence"],
                    schema=EXTRACTION_SCHEMA,
                    confidence_threshold=CONFIDENCE_THRESHOLD,
                )
                extraction_id = generate_extraction_id()
                st.write("💾 **LOAD — Sauvegarde SQLite...**")
                saved = save_extraction(
                    extraction_id=extraction_id,
                    source_file=uploaded_file.name,
                    extraction_result=extraction_result,
                    validation_result=validation_result,
                )
                pipeline_status.update(label="✅ Pipeline terminé !", state="complete", expanded=False)

            st.session_state.extraction_result = extraction_result
            st.session_state.validation_result = validation_result
            st.session_state.extraction_id = extraction_id
            st.session_state.saved = saved
            st.session_state.source_file = uploaded_file.name
            st.rerun()

    # ── RESULTS ──
    if st.session_state.extraction_result is not None:
        extraction_result = st.session_state.extraction_result
        validation_result = st.session_state.validation_result
        extraction_id    = st.session_state.extraction_id
        saved            = st.session_state.saved

        st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)
        sc = status_config(validation_result["status"])
        found = sum(1 for v in extraction_result["extracted_data"].values() if v is not None)
        total_fields = len(EXTRACTION_SCHEMA)
        avg_conf = sum(extraction_result["confidence"].values()) / total_fields

        st.markdown(f"""
        <div style="background:linear-gradient(135deg,{sc['bg']},rgba(0,0,0,0.2));
            border:1px solid {sc['color']}40;border-left:4px solid {sc['color']};
            border-radius:16px;padding:20px 24px;display:flex;align-items:center;gap:16px;
            margin-bottom:24px;backdrop-filter:blur(20px);animation:fadeInUp 0.5s ease;">
            <div style="width:44px;height:44px;background:{sc['color']}22;border:2px solid {sc['color']}60;
                border-radius:12px;display:flex;align-items:center;justify-content:center;
                font-size:20px;font-weight:800;color:{sc['color']};font-family:'Space Grotesk';">{sc['icon']}</div>
            <div>
                <div style="font-size:18px;font-weight:700;color:{sc['color']};font-family:'Space Grotesk';">Statut : {sc['label']}</div>
                <div style="color:#64748b;font-size:13px;margin-top:2px;">
                    ID · <code style="color:#a78bfa;">{extraction_id}</code> —
                    {found}/{total_fields} champs — Confiance : {avg_conf:.0%}
                </div>
            </div>
            {'<div style="margin-left:auto;background:rgba(245,158,11,0.15);border:1px solid rgba(245,158,11,0.4);border-radius:8px;padding:6px 12px;font-size:12px;color:#f59e0b;">⚠ Révision requise</div>' if validation_result["needs_review"] else '<div style="margin-left:auto;background:rgba(16,185,129,0.12);border:1px solid rgba(16,185,129,0.3);border-radius:8px;padding:6px 12px;font-size:12px;color:#10b981;">✓ Auto-approuvé</div>'}
        </div>
        """, unsafe_allow_html=True)

        st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin-bottom:16px;">DONNÉES EXTRAITES</p>', unsafe_allow_html=True)

        data   = extraction_result["extracted_data"]
        conf   = extraction_result["confidence"]
        fields = list(EXTRACTION_SCHEMA.keys())

        for i in range(0, len(fields), 2):
            cols = st.columns(2, gap="medium")
            for j, col in enumerate(cols):
                if i + j < len(fields):
                    field    = fields[i + j]
                    value    = data.get(field)
                    score    = float(conf.get(field, 0.0))
                    required = EXTRACTION_SCHEMA[field].get("required", False)
                    c_color  = confidence_color(score)
                    c_label  = confidence_label(score)
                    has_value = value is not None and str(value).strip() != ""
                    bar_width = int(score * 100)
                    with col:
                        st.markdown(f"""
                        <div style="background:{'rgba(16,185,129,0.04)' if has_value else 'rgba(239,68,68,0.04)'};
                            border:1px solid {'rgba(16,185,129,0.15)' if has_value else 'rgba(239,68,68,0.15)'};
                            border-radius:16px;padding:20px;margin-bottom:12px;backdrop-filter:blur(10px);">
                            <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:10px;">
                                <span style="font-size:11px;text-transform:uppercase;letter-spacing:1px;color:#64748b;">
                                    {field}{'<span style="margin-left:8px;font-size:10px;background:rgba(124,58,237,0.15);color:#a78bfa;padding:2px 6px;border-radius:100px;">requis</span>' if required else ''}
                                </span>
                                <span style="font-size:11px;color:{c_color};background:{c_color}18;padding:3px 10px;border-radius:100px;font-weight:500;">{c_label} · {score:.0%}</span>
                            </div>
                            <div style="font-size:15px;font-weight:600;color:{'white' if has_value else '#475569'};font-family:'Space Grotesk';margin-bottom:12px;min-height:24px;">
                                {'<span style="color:#ef4444;font-size:13px;font-weight:400;">— non trouvé —</span>' if not has_value else str(value)}
                            </div>
                            <div style="background:rgba(255,255,255,0.05);border-radius:100px;height:3px;overflow:hidden;">
                                <div style="width:{bar_width}%;height:100%;background:linear-gradient(90deg,{c_color},{c_color}aa);border-radius:100px;"></div>
                            </div>
                        </div>
                        """, unsafe_allow_html=True)

        if validation_result["errors"]:
            for err in validation_result["errors"]: st.error(f"⛔ {err}")
        if validation_result["warnings"]:
            for warn in validation_result["warnings"]: st.warning(f"⚠️ {warn}")

        export_data = {
            "extraction_id": extraction_id, "data": data,
            "validation": {"status": validation_result["status"], "errors": validation_result["errors"], "warnings": validation_result["warnings"]},
            "confidence": conf,
        }
        json_str = json.dumps(export_data, ensure_ascii=False, indent=2)

        st.markdown('<div style="height:16px;"></div>', unsafe_allow_html=True)
        cj, cd = st.columns([4, 1], gap="medium")
        with cj: st.code(json_str, language="json")
        with cd:
            st.markdown('<div style="height:8px;"></div>', unsafe_allow_html=True)
            st.download_button("⬇️ JSON", data=json_str, file_name=f"{extraction_id}.json", mime="application/json", use_container_width=True)

        if saved:
            st.markdown(f"""
            <div style="background:rgba(16,185,129,0.08);border:1px solid rgba(16,185,129,0.25);
                border-radius:12px;padding:12px 18px;color:#34d399;font-size:14px;margin-top:8px;">
                ✓ Enregistré — ID : <code style="color:#6ee7b7;">{extraction_id}</code>
            </div>""", unsafe_allow_html=True)

        st.markdown('<div style="height:12px;"></div>', unsafe_allow_html=True)
        if st.button("🔄  Nouvelle extraction", key="btn_reset"):
            st.session_state.extraction_result = None
            st.session_state.upload_key += 1
            st.rerun()

    elif uploaded_file is None:
        st.markdown("""
        <div style="text-align:center;padding:80px 40px;border:2px dashed rgba(124,58,237,0.2);
            border-radius:24px;margin:24px 0;backdrop-filter:blur(10px);">
            <div style="font-size:56px;margin-bottom:16px;animation:float 4s ease-in-out infinite;">📋</div>
            <h3 style="font-family:'Space Grotesk';color:white;margin:0 0 8px;font-size:20px;">Aucun fichier sélectionné</h3>
            <p style="color:#475569;font-size:14px;margin:0;">
                Uploadez un fichier <strong style="color:#a78bfa">.txt</strong> ou
                <strong style="color:#a78bfa">.pdf</strong> pour démarrer
            </p>
        </div>
        """, unsafe_allow_html=True)


# ══════════════════════════════════════════════
# ONGLET 2 — HISTORIQUE
# ══════════════════════════════════════════════
with tab2:
    st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)

    f1, f2, f3 = st.columns([2, 2, 1], gap="small")
    with f1:
        filter_status = st.selectbox("Statut", ["Tous", "valid", "incomplete", "invalid"])
    with f2:
        filter_review = st.selectbox("Révision", ["Tous", "À réviser", "OK"])
    with f3:
        st.markdown('<div style="height:28px;"></div>', unsafe_allow_html=True)
        if st.button("↺  Actualiser", use_container_width=True): st.rerun()

    all_extractions = get_all_extractions()
    filtered = all_extractions
    if filter_status != "Tous": filtered = [e for e in filtered if e["status"] == filter_status]
    if filter_review == "À réviser": filtered = [e for e in filtered if e["needs_review"]]
    elif filter_review == "OK": filtered = [e for e in filtered if not e["needs_review"]]

    st.markdown(f'<p style="color:#64748b;font-size:13px;margin:16px 0;">{len(filtered)} résultat(s) · {len(all_extractions)} au total</p>', unsafe_allow_html=True)

    if not filtered:
        st.markdown("""<div style="text-align:center;padding:60px;color:#475569;
            border:1px dashed rgba(255,255,255,0.06);border-radius:20px;">
            <div style="font-size:48px;margin-bottom:12px;">🗂️</div>
            Aucune extraction trouvée pour ces critères
        </div>""", unsafe_allow_html=True)
    else:
        for entry in filtered:
            data_json = entry.get("data_json", {})
            if not isinstance(data_json, dict): data_json = {}
            extracted = data_json.get("data", {})
            conf_scores = data_json.get("confidence", {})
            nom = extracted.get("nom_complet") or "Nom inconnu"
            sc = status_config(entry["status"])

            with st.expander(f"{'⚠️' if entry['needs_review'] else '✓'}  {entry['extraction_id']}  ·  {nom}  ·  {sc['label']}", expanded=False):
                left, right = st.columns(2, gap="large")
                with left:
                    st.markdown(f"""
                    <div style="padding:4px 0;">
                        <p style="font-size:11px;text-transform:uppercase;letter-spacing:1px;color:#64748b;margin-bottom:12px;">MÉTADONNÉES</p>
                        <div style="display:flex;flex-direction:column;gap:8px;">
                            <div style="display:flex;justify-content:space-between;"><span style="color:#64748b;font-size:13px;">Fichier</span><span style="color:#e2e8f0;font-size:13px;">{entry.get('source_file','—')}</span></div>
                            <div style="display:flex;justify-content:space-between;"><span style="color:#64748b;font-size:13px;">Date</span><span style="color:#e2e8f0;font-size:13px;">{entry.get('timestamp','—')[:19]}</span></div>
                            <div style="display:flex;justify-content:space-between;"><span style="color:#64748b;font-size:13px;">Statut</span><span style="color:{sc['color']};font-size:13px;font-weight:600;">{sc['label']}</span></div>
                            <div style="display:flex;justify-content:space-between;"><span style="color:#64748b;font-size:13px;">Révision</span><span style="color:{'#f59e0b' if entry['needs_review'] else '#10b981'};font-size:13px;">{'⚠ Requise' if entry['needs_review'] else '✓ OK'}</span></div>
                        </div>
                    </div>""", unsafe_allow_html=True)
                    val_stored = data_json.get("validation", {})
                    for err in val_stored.get("errors", []): st.error(err)
                    for warn in val_stored.get("warnings", []): st.warning(warn)

                with right:
                    st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1px;color:#64748b;margin-bottom:12px;">DONNÉES</p>', unsafe_allow_html=True)
                    for field in EXTRACTION_SCHEMA.keys():
                        value = extracted.get(field)
                        score = float(conf_scores.get(field, 0.0))
                        c = confidence_color(score)
                        st.markdown(f"""
                        <div style="display:flex;justify-content:space-between;align-items:center;padding:6px 0;border-bottom:1px solid rgba(255,255,255,0.04);">
                            <span style="color:#64748b;font-size:13px;">{field}</span>
                            <div style="text-align:right;">
                                <span style="color:{'white' if value else '#ef4444'};font-size:13px;margin-right:8px;">{str(value) if value else '—'}</span>
                                <span style="color:{c};font-size:11px;">{score:.0%}</span>
                            </div>
                        </div>""", unsafe_allow_html=True)

                b1, b2 = st.columns(2)
                with b1:
                    st.download_button("⬇️  Exporter JSON",
                        data=json.dumps(data_json, ensure_ascii=False, indent=2),
                        file_name=f"{entry['extraction_id']}.json", mime="application/json",
                        key=f"dl_{entry['extraction_id']}", use_container_width=True)
                with b2:
                    if st.button("🗑️  Supprimer", key=f"del_{entry['extraction_id']}", use_container_width=True):
                        delete_extraction(entry["extraction_id"])
                        st.success("Supprimé."); st.rerun()


# ══════════════════════════════════════════════
# ONGLET 3 — ANALYTIQUES
# ══════════════════════════════════════════════
with tab3:
    st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)
    stats = get_stats()

    if stats["total"] == 0:
        st.markdown("""<div style="text-align:center;padding:80px;color:#475569;
            border:1px dashed rgba(255,255,255,0.06);border-radius:20px;">
            <div style="font-size:56px;margin-bottom:16px;">📊</div>
            <h3 style="font-family:'Space Grotesk';color:white;margin:0 0 8px;">Aucune donnée</h3>
            <p style="margin:0;">Lancez votre première extraction pour voir les statistiques</p>
        </div>""", unsafe_allow_html=True)
    else:
        taux_valid = stats["valid"] / stats["total"] * 100
        taux_review = stats["needs_review"] / stats["total"] * 100

        c1, c2, c3, c4 = st.columns(4, gap="medium")
        c1.metric("Taux de succès", f"{taux_valid:.1f}%")
        c2.metric("Révision requise", f"{taux_review:.1f}%")
        c3.metric("Valides / Total", f"{stats['valid']} / {stats['total']}")
        c4.metric("À réviser", stats["needs_review"])

        st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)
        st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin-bottom:12px;">RÉPARTITION PAR STATUT</p>', unsafe_allow_html=True)
        chart_df = pd.DataFrame({
            "Statut": ["Valide ✅", "Incomplet ⚠️", "Invalide ❌"],
            "Nombre": [stats["valid"], stats["incomplete"], stats["invalid"]],
        }).set_index("Statut")
        st.bar_chart(chart_df, use_container_width=True, height=300)

        st.markdown(f"""
        <div style="background:rgba(255,255,255,0.02);border:1px solid rgba(255,255,255,0.06);
            border-radius:20px;padding:28px;margin-top:16px;backdrop-filter:blur(20px);">
            <div style="display:flex;justify-content:space-between;margin-bottom:16px;">
                <span style="font-family:'Space Grotesk';font-weight:600;color:white;">Taux de réussite global</span>
                <span style="font-family:'Space Grotesk';font-size:24px;font-weight:800;
                    background:linear-gradient(135deg,#a78bfa,#67e8f9);-webkit-background-clip:text;-webkit-text-fill-color:transparent;">
                    {taux_valid:.1f}%
                </span>
            </div>
            <div style="background:rgba(255,255,255,0.05);border-radius:100px;height:8px;overflow:hidden;">
                <div style="width:{taux_valid:.0f}%;height:100%;background:linear-gradient(90deg,#7c3aed,#06b6d4);
                    border-radius:100px;box-shadow:0 0 12px rgba(124,58,237,0.5);"></div>
            </div>
        </div>
        """, unsafe_allow_html=True)


# ══════════════════════════════════════════════
# ONGLET 4 — COMPARATEUR DE MODÈLES
# ══════════════════════════════════════════════
with tab4:
    st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)

    st.markdown("""
    <div style="background:linear-gradient(135deg,rgba(124,58,237,0.06),rgba(6,182,212,0.04));
        border:1px solid rgba(124,58,237,0.2);border-radius:24px;padding:28px;
        backdrop-filter:blur(20px);margin-bottom:28px;">
        <div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;">
            <span style="width:36px;height:36px;background:linear-gradient(135deg,#7c3aed,#06b6d4);
                border-radius:10px;font-size:16px;display:flex;align-items:center;justify-content:center;">⚖️</span>
            <h3 style="margin:0;font-family:'Space Grotesk';color:white;font-size:18px;">Comparateur de modèles</h3>
        </div>
        <p style="color:#64748b;font-size:13px;margin:0;">
            Uploadez un formulaire, sélectionnez plusieurs modèles — les résultats et scores de confiance seront comparés côte à côte.
        </p>
    </div>
    """, unsafe_allow_html=True)

    # ── Upload
    cmp_file = st.file_uploader(
        "Formulaire à comparer",
        type=["txt", "pdf"],
        key="cmp_uploader",
        label_visibility="collapsed",
    )

    # ── Model selector
    st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin:16px 0 10px;">MODÈLES À COMPARER</p>', unsafe_allow_html=True)
    model_cols = st.columns(len(AVAILABLE_LLM_MODELS))
    selected_cmp_models = []
    for i, model in enumerate(AVAILABLE_LLM_MODELS):
        short = model.split("/")[-1]
        with model_cols[i]:
            if st.checkbox(short, value=(i < 2), key=f"cmp_model_{i}"):
                selected_cmp_models.append(model)

    if len(selected_cmp_models) < 2:
        st.warning("⚠️ Sélectionnez au moins 2 modèles pour comparer.")

    # ── Run comparison
    if cmp_file is not None and len(selected_cmp_models) >= 2:
        if st.button("⚡ Lancer la comparaison", type="primary", use_container_width=True, key="btn_compare"):
            if not MISTRAL_API_KEY:
                st.error("Clé API OpenRouter manquante dans le fichier .env")
                st.stop()

            cmp_results = {}
            with st.status(f"🔄 Extraction avec {len(selected_cmp_models)} modèles...", expanded=True) as cmp_status:
                for model in selected_cmp_models:
                    short = model.split("/")[-1]
                    st.write(f"🧠 **{short}** — extraction en cours...")
                    try:
                        cmp_file.seek(0)
                        file_text = read_uploaded_file(cmp_file)
                        result = extract_data(file_text, MISTRAL_API_KEY, model_name=model)
                        validation = validate_extraction(
                            extracted_data=result["extracted_data"],
                            confidence=result["confidence"],
                            schema=EXTRACTION_SCHEMA,
                            confidence_threshold=CONFIDENCE_THRESHOLD,
                        )
                        cmp_results[model] = {"extraction": result, "validation": validation, "error": None}
                        st.write(f"  ✅ {short} — OK")
                    except Exception as e:
                        cmp_results[model] = {"extraction": None, "validation": None, "error": str(e)}
                        st.write(f"  ❌ {short} — Erreur : {e}")
                cmp_status.update(label="✅ Comparaison terminée !", state="complete", expanded=False)

            st.session_state["cmp_results"] = cmp_results
            st.session_state["cmp_filename"] = cmp_file.name
            st.rerun()

    # ── Display results (always from session_state, safe after rerun)
    if st.session_state.get("cmp_results"):
        cmp_results = st.session_state["cmp_results"]
        models_ok = [m for m, v in cmp_results.items() if v["error"] is None]

        st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)
        st.markdown(
            f'<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin-bottom:20px;">'
            f'RÉSULTATS — {st.session_state.get("cmp_filename","")}</p>',
            unsafe_allow_html=True,
        )

        if not models_ok:
            st.error("Tous les modèles ont échoué.")
        else:
            # ── STATUS CARDS ROW
            status_cols = st.columns(len(models_ok))
            for i, model in enumerate(models_ok):
                short = model.split("/")[-1]
                val = cmp_results[model]["validation"]
                sc = status_config(val["status"])
                conf_vals = list(cmp_results[model]["extraction"]["confidence"].values())
                avg = sum(conf_vals) / len(conf_vals) if conf_vals else 0.0
                with status_cols[i]:
                    st.markdown(
                        f'<div style="background:linear-gradient(135deg,{sc["bg"]},rgba(0,0,0,0.2));'
                        f'border:1px solid {sc["color"]}40;border-top:3px solid {sc["color"]};'
                        f'border-radius:16px;padding:20px;text-align:center;backdrop-filter:blur(20px);margin-bottom:16px;">'
                        f'<div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-bottom:8px;">{short}</div>'
                        f'<div style="font-size:22px;font-weight:800;font-family:Space Grotesk,sans-serif;color:{sc["color"]};">{sc["icon"]} {sc["label"]}</div>'
                        f'<div style="font-size:13px;color:#94a3b8;margin-top:6px;">Confiance moy. : <strong style="color:white;">{avg:.0%}</strong></div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

            # ── FIELD-BY-FIELD COMPARISON
            st.markdown(
                '<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;'
                'color:#64748b;margin:8px 0 16px;">COMPARAISON CHAMP PAR CHAMP</p>',
                unsafe_allow_html=True,
            )

            for field in EXTRACTION_SCHEMA.keys():
                required = EXTRACTION_SCHEMA[field].get("required", False)
                label_color = "#a78bfa" if required else "#64748b"
                label_weight = "600" if required else "400"
                req_badge = (
                    '<span style="font-size:10px;background:rgba(124,58,237,0.15);'
                    'color:#a78bfa;padding:2px 7px;border-radius:100px;margin-left:8px;">requis</span>'
                    if required else ""
                )
                st.markdown(
                    f'<div style="font-size:12px;color:{label_color};text-transform:uppercase;'
                    f'letter-spacing:1px;margin:20px 0 10px;font-weight:{label_weight};">'
                    f'{field}{req_badge}</div>',
                    unsafe_allow_html=True,
                )

                # Collect data for this field across all models
                field_data = []
                for model in models_ok:
                    ext = cmp_results[model]["extraction"]
                    value = ext["extracted_data"].get(field)
                    score = float(ext["confidence"].get(field, 0.0))
                    field_data.append((model, value, score))

                best_score = max(s for _, _, s in field_data) if field_data else 0.0

                field_cols = st.columns(len(models_ok))
                for i, (model, value, score) in enumerate(field_data):
                    c_color = confidence_color(score)
                    # Badge only when score > 0 to avoid all-zero ties
                    is_best = (score == best_score) and (best_score > 0.0)
                    bar_w = int(score * 100)
                    border_color = "rgba(124,58,237,0.4)" if is_best else "rgba(255,255,255,0.06)"
                    bg_color = "rgba(124,58,237,0.08)" if is_best else "rgba(255,255,255,0.02)"

                    with field_cols[i]:
                        # Badge rendered in its own separate call to avoid f-string HTML corruption
                        if is_best:
                            st.markdown(
                                '<div style="text-align:right;margin-bottom:4px;">'
                                '<span style="font-size:10px;background:linear-gradient(135deg,#7c3aed,#9333ea);'
                                'color:white;padding:2px 10px;border-radius:100px;">⭐ Meilleur</span></div>',
                                unsafe_allow_html=True,
                            )

                        if value:
                            st.markdown(
                                f'<div style="background:{bg_color};border:1px solid {border_color};border-radius:14px;padding:14px;">'
                                f'<div style="font-size:14px;font-weight:600;color:white;font-family:Space Grotesk,sans-serif;'
                                f'margin-bottom:10px;word-break:break-all;">{str(value)}</div>'
                                f'<div style="display:flex;justify-content:space-between;margin-bottom:6px;">'
                                f'<span style="font-size:11px;color:#64748b;">Confiance</span>'
                                f'<span style="font-size:12px;font-weight:600;color:{c_color};">{score:.0%}</span></div>'
                                f'<div style="background:rgba(255,255,255,0.05);border-radius:100px;height:4px;">'
                                f'<div style="width:{bar_w}%;height:4px;background:{c_color};border-radius:100px;"></div></div>'
                                f'</div>',
                                unsafe_allow_html=True,
                            )
                        else:
                            st.markdown(
                                f'<div style="background:{bg_color};border:1px solid {border_color};border-radius:14px;padding:14px;">'
                                f'<div style="font-size:13px;color:#ef4444;margin-bottom:10px;">— non trouvé —</div>'
                                f'<div style="display:flex;justify-content:space-between;margin-bottom:6px;">'
                                f'<span style="font-size:11px;color:#64748b;">Confiance</span>'
                                f'<span style="font-size:12px;font-weight:600;color:{c_color};">{score:.0%}</span></div>'
                                f'<div style="background:rgba(255,255,255,0.05);border-radius:100px;height:4px;">'
                                f'<div style="width:{bar_w}%;height:4px;background:{c_color};border-radius:100px;"></div></div>'
                                f'</div>',
                                unsafe_allow_html=True,
                            )

            # ── GLOBAL CONFIDENCE CHART
            st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)
            st.markdown(
                '<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;'
                'color:#64748b;margin-bottom:12px;">SCORE DE CONFIANCE GLOBAL PAR MODÈLE</p>',
                unsafe_allow_html=True,
            )
            chart_data = {}
            for model in models_ok:
                short = model.split("/")[-1]
                conf = cmp_results[model]["extraction"]["confidence"]
                chart_data[short] = {f: round(float(v) * 100, 1) for f, v in conf.items()}
            chart_df = pd.DataFrame(chart_data)
            st.bar_chart(chart_df, use_container_width=True, height=280)

            # ── RESET
            st.markdown('<div style="height:8px;"></div>', unsafe_allow_html=True)
            if st.button("🔄 Nouvelle comparaison", key="btn_cmp_reset"):
                st.session_state["cmp_results"] = None
                st.rerun()


# ── FOOTER ──
st.markdown("""
<div style="text-align:center;padding:40px 20px 20px;font-size:12px;
    margin-top:40px;border-top:1px solid rgba(255,255,255,0.04);">
    <span style="color:#334155;">
        FormAI Extractor · Master IA · Propulsé par
        <strong style="color:#7c3aed;">Mistral AI</strong> via
        <strong style="color:#06b6d4;">OpenRouter</strong>
    </span>
</div>
""", unsafe_allow_html=True)