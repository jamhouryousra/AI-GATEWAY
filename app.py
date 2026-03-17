# app.py - Interface Streamlit — FormAI Extractor
# ============================================================
# Projet 13 : Extracteur de Données de Formulaires
# Master IA — Pipeline ETL : Extract → Transform → Load → Monitor → Evaluate → Track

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
from monitoring import (
    init_monitoring_db,
    log_api_call,
    get_monitoring_stats,
    get_recent_calls,
    clear_monitoring_data,
)
from deepeval_module import run_evaluation, compare_models as deepeval_compare_models, DEEPEVAL_AVAILABLE
from eval_tracker import (
    init_eval_tracker_db,
    save_eval_run,
    check_alerts,
    compare_to_baseline,
    get_time_series,
    get_model_comparison_over_time,
    get_models_with_history,
    get_eval_history,
    compute_trend,
    trend_icon,
    trend_color,
)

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
init_monitoring_db()
init_eval_tracker_db()

# ─────────────────────────────────────────────
# SESSION STATE
# ─────────────────────────────────────────────
for _k, _v in {
    "extraction_result":  None,
    "validation_result":  None,
    "extraction_id":      None,
    "saved":              False,
    "source_file":        None,
    "upload_key":         0,
    "selected_model":     MISTRAL_MODEL,
    "cmp_results":        None,
    "cmp_filename":       None,
    "last_source_text":   None,
    "eval_report":        None,
    "eval_comparison":    None,
    "eval_alerts":        [],
    "cmp_eval_reports":   None,
}.items():
    if _k not in st.session_state:
        st.session_state[_k] = _v


# ─────────────────────────────────────────────
# CSS
# ─────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&family=Space+Grotesk:wght@400;500;600;700&display=swap');
:root {
    --accent:#7c3aed;--accent2:#06b6d4;--success:#10b981;
    --danger:#ef4444;--warning:#f59e0b;
    --bg:#080b14;--glass:rgba(255,255,255,0.04);
    --border:rgba(255,255,255,0.08);--text:#e2e8f0;--muted:#64748b;
}
html,body,[data-testid="stAppViewContainer"]{background:var(--bg)!important;font-family:'Inter',sans-serif!important;color:var(--text)!important;}
[data-testid="stAppViewContainer"]::before{content:'';position:fixed;top:-50%;left:-20%;width:600px;height:600px;background:radial-gradient(circle,rgba(124,58,237,0.12) 0%,transparent 70%);animation:pulse-bg 8s ease-in-out infinite alternate;pointer-events:none;z-index:0;}
[data-testid="stAppViewContainer"]::after{content:'';position:fixed;bottom:-30%;right:-10%;width:500px;height:500px;background:radial-gradient(circle,rgba(6,182,212,0.10) 0%,transparent 70%);animation:pulse-bg 10s ease-in-out infinite alternate-reverse;pointer-events:none;z-index:0;}
@keyframes pulse-bg{0%{transform:scale(1) translateY(0);opacity:0.6;}100%{transform:scale(1.3) translateY(-40px);opacity:1;}}
#MainMenu,footer,header{visibility:hidden;}
[data-testid="stDecoration"]{display:none;}
[data-testid="stVerticalBlock"]>div{z-index:1;position:relative;}
h1,h2,h3{font-family:'Space Grotesk',sans-serif!important;}
[data-testid="stTabs"] [role="tablist"]{background:var(--glass);border:1px solid var(--border);border-radius:16px;padding:4px;gap:4px;backdrop-filter:blur(20px);}
[data-testid="stTabs"] [role="tab"]{border-radius:12px!important;color:var(--muted)!important;font-weight:500!important;font-size:13px!important;padding:10px 14px!important;transition:all 0.3s ease!important;border:none!important;}
[data-testid="stTabs"] [role="tab"][aria-selected="true"]{background:linear-gradient(135deg,var(--accent),#9333ea)!important;color:white!important;box-shadow:0 4px 20px rgba(124,58,237,0.4)!important;}
[data-testid="stTabs"] [role="tab"]:hover:not([aria-selected="true"]){background:rgba(255,255,255,0.06)!important;color:var(--text)!important;}
[data-testid="stButton"]>button{background:linear-gradient(135deg,var(--accent) 0%,#9333ea 100%)!important;color:white!important;border:none!important;border-radius:12px!important;font-weight:600!important;font-size:15px!important;padding:12px 28px!important;transition:all 0.3s ease!important;box-shadow:0 4px 20px rgba(124,58,237,0.35)!important;}
[data-testid="stButton"]>button:hover{transform:translateY(-2px)!important;box-shadow:0 8px 30px rgba(124,58,237,0.55)!important;filter:brightness(1.1)!important;}
[data-testid="stFileUploader"]{background:var(--glass)!important;border:2px dashed rgba(124,58,237,0.4)!important;border-radius:20px!important;padding:20px!important;backdrop-filter:blur(10px)!important;}
[data-testid="stMetric"]{background:var(--glass)!important;border:1px solid var(--border)!important;border-radius:16px!important;padding:20px 24px!important;backdrop-filter:blur(20px)!important;transition:transform 0.2s ease,box-shadow 0.2s ease!important;}
[data-testid="stMetric"]:hover{transform:translateY(-3px)!important;box-shadow:0 12px 30px rgba(0,0,0,0.3)!important;}
[data-testid="stMetricLabel"]{color:var(--muted)!important;font-size:12px!important;text-transform:uppercase!important;letter-spacing:1px!important;}
[data-testid="stMetricValue"]{color:white!important;font-family:'Space Grotesk',sans-serif!important;font-size:22px!important;font-weight:700!important;}
[data-testid="stExpander"]{background:var(--glass)!important;border:1px solid var(--border)!important;border-radius:16px!important;overflow:hidden!important;backdrop-filter:blur(20px)!important;margin-bottom:12px!important;}
[data-testid="stCode"]{background:rgba(0,0,0,0.4)!important;border:1px solid var(--border)!important;border-radius:14px!important;}
[data-testid="stDownloadButton"]>button{background:linear-gradient(135deg,#0f2027,#203a43,#2c5364)!important;border:1px solid var(--accent2)!important;color:var(--accent2)!important;box-shadow:0 4px 15px rgba(6,182,212,0.2)!important;}
[data-testid="stDownloadButton"]>button:hover{background:linear-gradient(135deg,var(--accent2),#0891b2)!important;color:white!important;}
hr{border-color:var(--border)!important;}
[data-testid="stAlert"]{border-radius:12px!important;border-left-width:4px!important;backdrop-filter:blur(10px)!important;}
::-webkit-scrollbar{width:6px;height:6px;}
::-webkit-scrollbar-track{background:transparent;}
::-webkit-scrollbar-thumb{background:rgba(124,58,237,0.4);border-radius:10px;}
@keyframes fadeInUp{from{opacity:0;transform:translateY(20px)}to{opacity:1;transform:translateY(0)}}
@keyframes glow{0%,100%{box-shadow:0 0 20px rgba(124,58,237,0.3)}50%{box-shadow:0 0 40px rgba(124,58,237,0.6),0 0 60px rgba(6,182,212,0.2)}}
@keyframes shimmer{0%{background-position:-200% center}100%{background-position:200% center}}
@keyframes float{0%,100%{transform:translateY(0px)}50%{transform:translateY(-8px)}}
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

def grade_color(grade: str) -> str:
    return {"A": "#10b981", "B": "#06b6d4", "C": "#f59e0b", "D": "#f97316", "F": "#ef4444"}.get(grade, "#64748b")


# ─────────────────────────────────────────────
# HERO HEADER
# ─────────────────────────────────────────────
st.markdown("""
<div style="text-align:center;padding:60px 20px 40px;animation:fadeInUp 0.8s ease;">
    <div style="display:inline-flex;align-items:center;gap:8px;background:rgba(124,58,237,0.12);
        border:1px solid rgba(124,58,237,0.3);border-radius:100px;padding:6px 16px;
        margin-bottom:24px;font-size:13px;color:#a78bfa;font-weight:500;">
        <span style="width:6px;height:6px;background:#7c3aed;border-radius:50%;display:inline-block;box-shadow:0 0 8px #7c3aed;animation:glow 2s ease infinite;"></span>
        Propulsé par Mistral AI via OpenRouter
    </div>
    <h1 style="font-family:'Space Grotesk',sans-serif;font-size:clamp(36px,5vw,64px);font-weight:800;line-height:1.1;margin:0 0 16px;
        background:linear-gradient(135deg,#ffffff 0%,#a78bfa 40%,#06b6d4 80%);
        -webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;
        background-size:200% auto;animation:shimmer 4s linear infinite;">
        FormAI Extractor
    </h1>
    <p style="font-size:18px;color:#94a3b8;max-width:600px;margin:0 auto 40px;line-height:1.6;">
        Pipeline <strong style="color:#a78bfa">ETL intelligent</strong> — Extract · Transform · Load · Monitor · Evaluate · Track
    </p>
    <div style="display:flex;justify-content:center;gap:10px;flex-wrap:wrap;">
        <span style="background:rgba(124,58,237,0.15);border:1px solid rgba(124,58,237,0.3);border-radius:100px;padding:5px 13px;font-size:12px;color:#a78bfa;"> Extract</span>
        <span style="background:rgba(6,182,212,0.12);border:1px solid rgba(6,182,212,0.3);border-radius:100px;padding:5px 13px;font-size:12px;color:#67e8f9;"> Transform</span>
        <span style="background:rgba(16,185,129,0.12);border:1px solid rgba(16,185,129,0.3);border-radius:100px;padding:5px 13px;font-size:12px;color:#6ee7b7;"> Load</span>
        <span style="background:rgba(245,158,11,0.12);border:1px solid rgba(245,158,11,0.3);border-radius:100px;padding:5px 13px;font-size:12px;color:#fcd34d;"> Monitor</span>
        <span style="background:rgba(239,68,68,0.12);border:1px solid rgba(239,68,68,0.3);border-radius:100px;padding:5px 13px;font-size:12px;color:#fca5a5;"> Evaluate</span>
        <span style="background:rgba(16,185,129,0.12);border:1px solid rgba(16,185,129,0.3);border-radius:100px;padding:5px 13px;font-size:12px;color:#6ee7b7;"> Track</span>
    </div>
</div>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# STATS BAR
# ─────────────────────────────────────────────
_stats = get_stats()
if _stats["total"] > 0:
    _taux = _stats["valid"] / _stats["total"] * 100
    st.markdown(f"""
    <div style="display:grid;grid-template-columns:repeat(5,1fr);gap:12px;padding:0 0 32px;">
        <div style="background:linear-gradient(135deg,rgba(124,58,237,0.08),rgba(124,58,237,0.02));border:1px solid rgba(124,58,237,0.2);border-radius:16px;padding:20px;text-align:center;">
            <div style="font-size:28px;font-weight:800;font-family:'Space Grotesk';color:white;">{_stats["total"]}</div>
            <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-top:6px;">TOTAL</div>
        </div>
        <div style="background:linear-gradient(135deg,rgba(16,185,129,0.08),rgba(16,185,129,0.02));border:1px solid rgba(16,185,129,0.2);border-radius:16px;padding:20px;text-align:center;">
            <div style="font-size:28px;font-weight:800;font-family:'Space Grotesk';color:#10b981;">{_stats["valid"]}</div>
            <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-top:6px;">VALIDES</div>
        </div>
        <div style="background:linear-gradient(135deg,rgba(245,158,11,0.08),rgba(245,158,11,0.02));border:1px solid rgba(245,158,11,0.2);border-radius:16px;padding:20px;text-align:center;">
            <div style="font-size:28px;font-weight:800;font-family:'Space Grotesk';color:#f59e0b;">{_stats["incomplete"]}</div>
            <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-top:6px;">INCOMPLETS</div>
        </div>
        <div style="background:linear-gradient(135deg,rgba(239,68,68,0.08),rgba(239,68,68,0.02));border:1px solid rgba(239,68,68,0.2);border-radius:16px;padding:20px;text-align:center;">
            <div style="font-size:28px;font-weight:800;font-family:'Space Grotesk';color:#ef4444;">{_stats["invalid"]}</div>
            <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-top:6px;">INVALIDES</div>
        </div>
        <div style="background:linear-gradient(135deg,rgba(124,58,237,0.08),rgba(6,182,212,0.04));border:1px solid rgba(124,58,237,0.2);border-radius:16px;padding:20px;text-align:center;">
            <div style="font-size:28px;font-weight:800;font-family:'Space Grotesk';background:linear-gradient(135deg,#a78bfa,#67e8f9);-webkit-background-clip:text;-webkit-text-fill-color:transparent;">{_taux:.0f}%</div>
            <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-top:6px;">SUCCÈS</div>
        </div>
    </div>
    """, unsafe_allow_html=True)


# ─────────────────────────────────────────────
# TABS
# ─────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
    " Extraction",
    " Historique",
    " Analytiques",
    " Comparateur",
    " Monitoring",
    " DeepEval",
    " Évolution",
])


# ══════════════════════════════════════════════
# TAB 1 — EXTRACTION
# ══════════════════════════════════════════════
with tab1:
    st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)
    col_upload, col_schema = st.columns([3, 1], gap="large")

    with col_upload:
        st.markdown("""
        <div style="background:linear-gradient(135deg,rgba(124,58,237,0.06),rgba(6,182,212,0.04));
            border:1px solid rgba(124,58,237,0.2);border-radius:24px;padding:32px;backdrop-filter:blur(20px);margin-bottom:24px;">
            <div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;">
                <span style="width:36px;height:36px;background:linear-gradient(135deg,#7c3aed,#9333ea);border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:16px;">📂</span>
                <h3 style="margin:0;font-family:'Space Grotesk';color:white;font-size:18px;">Upload de formulaire</h3>
            </div>
            <p style="color:#64748b;font-size:13px;margin:0;">Formats : <strong style="color:#a78bfa">.txt</strong> · <strong style="color:#a78bfa">.pdf</strong> — Max 3000 caractères recommandé</p>
        </div>""", unsafe_allow_html=True)
        uploaded_file = st.file_uploader(
            "Glissez-déposez votre formulaire",
            type=["txt", "pdf"],
            label_visibility="collapsed",
            key=f"uploader_{st.session_state.upload_key}",
        )

    with col_schema:
        st.markdown('<div style="background:rgba(255,255,255,0.02);border:1px solid rgba(255,255,255,0.06);border-radius:20px;padding:24px;"><p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin:0 0 16px;">SCHÉMA ACTIF</p>', unsafe_allow_html=True)
        st.selectbox("Modele LLM", options=AVAILABLE_LLM_MODELS, key="selected_model")
        for field, props in EXTRACTION_SCHEMA.items():
            req = props.get("required", False)
            dot = "#7c3aed" if req else "#334155"
            req_span = '<span style="margin-left:auto;font-size:10px;color:#7c3aed;background:rgba(124,58,237,0.1);padding:2px 7px;border-radius:100px;">requis</span>' if req else ''
            st.markdown(
                f'<div style="display:flex;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid rgba(255,255,255,0.04);">'
                f'<span style="width:8px;height:8px;background:{dot};border-radius:50%;flex-shrink:0;{"box-shadow:0 0 6px "+dot+";" if req else ""}"></span>'
                f'<span style="font-size:13px;color:{"#c4b5fd" if req else "#64748b"};font-weight:{"600" if req else "400"};">{field}</span>'
                f'{req_span}</div>', unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

    if uploaded_file is not None:
        with st.expander("👁️  Prévisualisation", expanded=False):
            try:
                preview_content = read_uploaded_file(uploaded_file)
                char_count = len(preview_content)
                ca, cb = st.columns([3, 1])
                with ca:
                    st.text_area("", preview_content, height=180, disabled=True, label_visibility="collapsed")
                with cb:
                    color = "#ef4444" if char_count > 3000 else "#10b981"
                    note  = "⚠ Texte long" if char_count > 3000 else "✓ Taille OK"
                    nc    = "#ef4444" if char_count > 3000 else "#10b981"
                    st.markdown(
                        f'<div style="text-align:center;padding:20px 10px;">'
                        f'<div style="font-size:32px;font-weight:800;font-family:Space Grotesk;color:{color};">{char_count}</div>'
                        f'<div style="font-size:11px;color:#64748b;text-transform:uppercase;">CARACTÈRES</div>'
                        f'<div style="color:{nc};font-size:12px;margin-top:8px;">{note}</div>'
                        f'</div>', unsafe_allow_html=True)
                uploaded_file.seek(0)
            except Exception as e:
                st.error(f"Impossible de lire : {e}")

        if st.button("⚡  Lancer le Pipeline ETL", type="primary", use_container_width=True):
            if not MISTRAL_API_KEY:
                st.error("Clé API manquante — ajoutez OPENROUTER_API_KEY dans .env"); st.stop()

            with st.status("🔄  Pipeline en cours...", expanded=True) as pipeline_status:
                st.write("📂 **EXTRACT — Lecture du fichier...**")
                try:
                    uploaded_file.seek(0)
                    file_content = read_uploaded_file(uploaded_file)
                except Exception as e:
                    st.error(f"Erreur lecture : {e}"); st.stop()

                st.write("🧠 **EXTRACT — Envoi à OpenRouter...**")
                try:
                    extraction_result = extract_data(
                        file_content, MISTRAL_API_KEY,
                        model_name=st.session_state.selected_model,
                    )
                except Exception as e:
                    log_api_call(model=st.session_state.selected_model, latency_ms=0, status="error", error_message=str(e))
                    st.error(f"Erreur API : {e}"); st.stop()

                meta = extraction_result.get("meta", {})
                log_api_call(
                    model=meta.get("model", st.session_state.selected_model),
                    latency_ms=meta.get("latency_ms", 0),
                    tokens_input=meta.get("tokens_input", 0),
                    tokens_output=meta.get("tokens_output", 0),
                    status="success",
                )

                st.write("🔍 **TRANSFORM — Validation...**")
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
            st.session_state.extraction_id     = extraction_id
            st.session_state.saved             = saved
            st.session_state.source_file       = uploaded_file.name
            st.session_state.last_source_text  = file_content
            st.session_state.eval_report       = None
            st.session_state.eval_comparison   = None
            st.session_state.eval_alerts       = []
            st.rerun()

    if st.session_state.extraction_result is not None:
        extraction_result = st.session_state.extraction_result
        validation_result = st.session_state.validation_result
        extraction_id     = st.session_state.extraction_id
        saved             = st.session_state.saved
        meta              = extraction_result.get("meta", {})

        sc       = status_config(validation_result["status"])
        found    = sum(1 for v in extraction_result["extracted_data"].values() if v is not None)
        total_f  = len(EXTRACTION_SCHEMA)
        avg_conf = sum(extraction_result["confidence"].values()) / total_f

        st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)

        review_badge = (
            '<div style="margin-left:auto;background:rgba(245,158,11,0.15);border:1px solid rgba(245,158,11,0.4);border-radius:8px;padding:6px 12px;font-size:12px;color:#f59e0b;">⚠ Révision requise</div>'
            if validation_result["needs_review"] else
            '<div style="margin-left:auto;background:rgba(16,185,129,0.12);border:1px solid rgba(16,185,129,0.3);border-radius:8px;padding:6px 12px;font-size:12px;color:#10b981;">✓ Auto-approuvé</div>'
        )
        st.markdown(
            f'<div style="background:linear-gradient(135deg,{sc["bg"]},rgba(0,0,0,0.2));border:1px solid {sc["color"]}40;border-left:4px solid {sc["color"]};border-radius:16px;padding:20px 24px;display:flex;align-items:center;gap:16px;margin-bottom:16px;">'
            f'<div style="width:44px;height:44px;background:{sc["color"]}22;border:2px solid {sc["color"]}60;border-radius:12px;display:flex;align-items:center;justify-content:center;font-size:20px;font-weight:800;color:{sc["color"]};">{sc["icon"]}</div>'
            f'<div><div style="font-size:18px;font-weight:700;color:{sc["color"]};font-family:Space Grotesk;">Statut : {sc["label"]}</div>'
            f'<div style="color:#64748b;font-size:13px;margin-top:2px;">'
            f'ID · <code style="color:#a78bfa;">{extraction_id}</code> · '
            f'{found}/{total_f} champs · Confiance {avg_conf:.0%} · '
            f'Latence {meta.get("latency_ms",0):.0f}ms · '
            f'{meta.get("tokens_input",0)+meta.get("tokens_output",0)} tokens</div></div>'
            f'{review_badge}</div>', unsafe_allow_html=True)

        st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin-bottom:16px;">DONNÉES EXTRAITES</p>', unsafe_allow_html=True)

        data   = extraction_result["extracted_data"]
        conf   = extraction_result["confidence"]
        fields = list(EXTRACTION_SCHEMA.keys())

        for i in range(0, len(fields), 2):
            cols = st.columns(2, gap="medium")
            for j, col in enumerate(cols):
                if i + j < len(fields):
                    field     = fields[i + j]
                    value     = data.get(field)
                    score     = float(conf.get(field, 0.0))
                    req       = EXTRACTION_SCHEMA[field].get("required", False)
                    c_color   = confidence_color(score)
                    c_label   = confidence_label(score)
                    has_value = value is not None and str(value).strip() != ""
                    bar_w     = int(score * 100)
                    with col:
                        req_badge = '<span style="margin-left:8px;font-size:10px;background:rgba(124,58,237,0.15);color:#a78bfa;padding:2px 6px;border-radius:100px;">requis</span>' if req else ''
                        bg     = "rgba(16,185,129,0.04)" if has_value else "rgba(239,68,68,0.04)"
                        border = "rgba(16,185,129,0.15)" if has_value else "rgba(239,68,68,0.15)"
                        val_html  = str(value) if has_value else '<span style="color:#ef4444;font-size:13px;">— non trouvé —</span>'
                        val_color = "white" if has_value else "#475569"
                        st.markdown(
                            f'<div style="background:{bg};border:1px solid {border};border-radius:16px;padding:20px;margin-bottom:12px;">'
                            f'<div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:10px;">'
                            f'<span style="font-size:11px;text-transform:uppercase;letter-spacing:1px;color:#64748b;">{field}{req_badge}</span>'
                            f'<span style="font-size:11px;color:{c_color};background:{c_color}18;padding:3px 10px;border-radius:100px;">{c_label} · {score:.0%}</span></div>'
                            f'<div style="font-size:15px;font-weight:600;color:{val_color};font-family:Space Grotesk;margin-bottom:12px;">{val_html}</div>'
                            f'<div style="background:rgba(255,255,255,0.05);border-radius:100px;height:3px;">'
                            f'<div style="width:{bar_w}%;height:3px;background:linear-gradient(90deg,{c_color},{c_color}aa);border-radius:100px;"></div></div>'
                            f'</div>', unsafe_allow_html=True)

        if validation_result["errors"]:
            for err in validation_result["errors"]: st.error(f"⛔ {err}")
        if validation_result["warnings"]:
            for warn in validation_result["warnings"]: st.warning(f"⚠️ {warn}")

        export_data = {
            "extraction_id": extraction_id, "data": data,
            "validation": {"status": validation_result["status"], "errors": validation_result["errors"], "warnings": validation_result["warnings"]},
            "confidence": conf, "meta": meta,
        }
        json_str = json.dumps(export_data, ensure_ascii=False, indent=2)
        cj, cd = st.columns([4, 1], gap="medium")
        with cj: st.code(json_str, language="json")
        with cd:
            st.markdown('<div style="height:8px;"></div>', unsafe_allow_html=True)
            st.download_button("⬇️ JSON", data=json_str, file_name=f"{extraction_id}.json", mime="application/json", use_container_width=True)

        if saved:
            st.markdown(f'<div style="background:rgba(16,185,129,0.08);border:1px solid rgba(16,185,129,0.25);border-radius:12px;padding:12px 18px;color:#34d399;font-size:14px;margin-top:8px;">✓ Enregistré — ID : <code style="color:#6ee7b7;">{extraction_id}</code></div>', unsafe_allow_html=True)

        if st.button("🔄  Nouvelle extraction", key="btn_reset"):
            st.session_state.extraction_result = None
            st.session_state.upload_key += 1
            st.rerun()

    elif uploaded_file is None:
        st.markdown('<div style="text-align:center;padding:80px 40px;border:2px dashed rgba(124,58,237,0.2);border-radius:24px;margin:24px 0;"><div style="font-size:56px;margin-bottom:16px;animation:float 4s ease-in-out infinite;">📋</div><h3 style="font-family:Space Grotesk;color:white;margin:0 0 8px;">Aucun fichier sélectionné</h3><p style="color:#475569;font-size:14px;margin:0;">Uploadez un <strong style="color:#a78bfa">.txt</strong> ou <strong style="color:#a78bfa">.pdf</strong></p></div>', unsafe_allow_html=True)


# ══════════════════════════════════════════════
# TAB 2 — HISTORIQUE
# ══════════════════════════════════════════════
with tab2:
    st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)
    f1, f2, f3 = st.columns([2, 2, 1], gap="small")
    with f1: filter_status = st.selectbox("Statut", ["Tous", "valid", "incomplete", "invalid"])
    with f2: filter_review = st.selectbox("Révision", ["Tous", "À réviser", "OK"])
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
        st.markdown('<div style="text-align:center;padding:60px;color:#475569;border:1px dashed rgba(255,255,255,0.06);border-radius:20px;"><div style="font-size:48px;margin-bottom:12px;">🗂️</div>Aucune extraction trouvée</div>', unsafe_allow_html=True)
    else:
        for entry in filtered:
            data_json = entry.get("data_json", {})
            if not isinstance(data_json, dict): data_json = {}
            extracted   = data_json.get("data", {})
            conf_scores = data_json.get("confidence", {})
            nom = extracted.get("nom_complet") or "Nom inconnu"
            sc  = status_config(entry["status"])

            with st.expander(f"{'⚠️' if entry['needs_review'] else '✓'}  {entry['extraction_id']}  ·  {nom}  ·  {sc['label']}", expanded=False):
                left, right = st.columns(2, gap="large")
                with left:
                    review_txt   = "⚠ Requise" if entry["needs_review"] else "✓ OK"
                    review_color = "#f59e0b"    if entry["needs_review"] else "#10b981"
                    st.markdown(
                        f'<div><p style="font-size:11px;text-transform:uppercase;letter-spacing:1px;color:#64748b;margin-bottom:12px;">MÉTADONNÉES</p>'
                        f'<div style="display:flex;flex-direction:column;gap:8px;">'
                        f'<div style="display:flex;justify-content:space-between;"><span style="color:#64748b;font-size:13px;">Fichier</span><span style="color:#e2e8f0;font-size:13px;">{entry.get("source_file","—")}</span></div>'
                        f'<div style="display:flex;justify-content:space-between;"><span style="color:#64748b;font-size:13px;">Date</span><span style="color:#e2e8f0;font-size:13px;">{entry.get("timestamp","—")[:19]}</span></div>'
                        f'<div style="display:flex;justify-content:space-between;"><span style="color:#64748b;font-size:13px;">Statut</span><span style="color:{sc["color"]};font-size:13px;font-weight:600;">{sc["label"]}</span></div>'
                        f'<div style="display:flex;justify-content:space-between;"><span style="color:#64748b;font-size:13px;">Révision</span><span style="color:{review_color};font-size:13px;">{review_txt}</span></div>'
                        f'</div></div>', unsafe_allow_html=True)
                    val_stored = data_json.get("validation", {})
                    for err in val_stored.get("errors", []): st.error(err)
                    for warn in val_stored.get("warnings", []): st.warning(warn)
                with right:
                    st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1px;color:#64748b;margin-bottom:12px;">DONNÉES</p>', unsafe_allow_html=True)
                    for field in EXTRACTION_SCHEMA.keys():
                        value = extracted.get(field)
                        score = float(conf_scores.get(field, 0.0))
                        c = confidence_color(score)
                        val_color = "white" if value else "#ef4444"
                        st.markdown(
                            f'<div style="display:flex;justify-content:space-between;align-items:center;padding:6px 0;border-bottom:1px solid rgba(255,255,255,0.04);">'
                            f'<span style="color:#64748b;font-size:13px;">{field}</span>'
                            f'<div><span style="color:{val_color};font-size:13px;margin-right:8px;">{str(value) if value else "—"}</span>'
                            f'<span style="color:{c};font-size:11px;">{score:.0%}</span></div></div>',
                            unsafe_allow_html=True)

                b1, b2 = st.columns(2)
                with b1:
                    st.download_button("⬇️  JSON",
                        data=json.dumps(data_json, ensure_ascii=False, indent=2),
                        file_name=f"{entry['extraction_id']}.json", mime="application/json",
                        key=f"dl_{entry['extraction_id']}", use_container_width=True)
                with b2:
                    if st.button("🗑️  Supprimer", key=f"del_{entry['extraction_id']}", use_container_width=True):
                        delete_extraction(entry["extraction_id"])
                        st.success("Supprimé."); st.rerun()


# ══════════════════════════════════════════════
# TAB 3 — ANALYTIQUES
# ══════════════════════════════════════════════
with tab3:
    st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)
    stats = get_stats()

    if stats["total"] == 0:
        st.markdown('<div style="text-align:center;padding:80px;color:#475569;border:1px dashed rgba(255,255,255,0.06);border-radius:20px;"><div style="font-size:56px;margin-bottom:16px;">📊</div><h3 style="color:white;margin:0 0 8px;">Aucune donnée</h3><p style="margin:0;">Lancez votre première extraction pour voir les stats</p></div>', unsafe_allow_html=True)
    else:
        tv = stats["valid"] / stats["total"] * 100
        tr = stats["needs_review"] / stats["total"] * 100
        c1, c2, c3, c4 = st.columns(4, gap="medium")
        c1.metric("Taux de succès",  f"{tv:.1f}%")
        c2.metric("Révision requise",f"{tr:.1f}%")
        c3.metric("Valides / Total", f"{stats['valid']} / {stats['total']}")
        c4.metric("À réviser",       stats["needs_review"])

        st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)
        st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin-bottom:12px;">RÉPARTITION PAR STATUT</p>', unsafe_allow_html=True)
        chart_df = pd.DataFrame({
            "Statut": ["Valide ✅", "Incomplet ⚠️", "Invalide ❌"],
            "Nombre": [stats["valid"], stats["incomplete"], stats["invalid"]],
        }).set_index("Statut")
        st.bar_chart(chart_df, use_container_width=True, height=300)

        st.markdown(
            f'<div style="background:rgba(255,255,255,0.02);border:1px solid rgba(255,255,255,0.06);border-radius:20px;padding:28px;margin-top:16px;">'
            f'<div style="display:flex;justify-content:space-between;margin-bottom:16px;">'
            f'<span style="font-family:Space Grotesk;font-weight:600;color:white;">Taux de réussite global</span>'
            f'<span style="font-family:Space Grotesk;font-size:24px;font-weight:800;background:linear-gradient(135deg,#a78bfa,#67e8f9);-webkit-background-clip:text;-webkit-text-fill-color:transparent;">{tv:.1f}%</span>'
            f'</div>'
            f'<div style="background:rgba(255,255,255,0.05);border-radius:100px;height:8px;">'
            f'<div style="width:{tv:.0f}%;height:8px;background:linear-gradient(90deg,#7c3aed,#06b6d4);border-radius:100px;"></div></div>'
            f'</div>', unsafe_allow_html=True)


# ══════════════════════════════════════════════
# TAB 4 — COMPARATEUR
# ══════════════════════════════════════════════
with tab4:
    st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)
    st.markdown('<div style="background:linear-gradient(135deg,rgba(124,58,237,0.06),rgba(6,182,212,0.04));border:1px solid rgba(124,58,237,0.2);border-radius:24px;padding:28px;margin-bottom:28px;"><div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;"><span style="width:36px;height:36px;background:linear-gradient(135deg,#7c3aed,#06b6d4);border-radius:10px;font-size:16px;display:flex;align-items:center;justify-content:center;">⚖️</span><h3 style="margin:0;font-family:Space Grotesk;color:white;font-size:18px;">Comparateur de modèles</h3></div><p style="color:#64748b;font-size:13px;margin:0;">Extrayez avec plusieurs modèles simultanément et comparez les résultats côte à côte.</p></div>', unsafe_allow_html=True)

    cmp_file = st.file_uploader("Formulaire à comparer", type=["txt", "pdf"], key="cmp_uploader", label_visibility="collapsed")
    st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin:16px 0 10px;">MODÈLES À COMPARER</p>', unsafe_allow_html=True)

    model_cols_ui = st.columns(len(AVAILABLE_LLM_MODELS))
    selected_cmp_models = []
    for i, model in enumerate(AVAILABLE_LLM_MODELS):
        with model_cols_ui[i]:
            if st.checkbox(model.split("/")[-1], value=(i < 2), key=f"cmp_model_{i}"):
                selected_cmp_models.append(model)

    if len(selected_cmp_models) < 2:
        st.warning("⚠️ Sélectionnez au moins 2 modèles.")

    if cmp_file is not None and len(selected_cmp_models) >= 2:
        if st.button("⚡ Lancer la comparaison", type="primary", use_container_width=True, key="btn_compare"):
            if not MISTRAL_API_KEY:
                st.error("Clé API manquante."); st.stop()

            cmp_results = {}
            with st.status(f"🔄 Extraction avec {len(selected_cmp_models)} modèles...", expanded=True) as cmp_status:
                for model in selected_cmp_models:
                    short = model.split("/")[-1]
                    st.write(f"🧠 **{short}** — en cours...")
                    try:
                        cmp_file.seek(0)
                        file_text  = read_uploaded_file(cmp_file)
                        result     = extract_data(file_text, MISTRAL_API_KEY, model_name=model)
                        validation = validate_extraction(
                            extracted_data=result["extracted_data"],
                            confidence=result["confidence"],
                            schema=EXTRACTION_SCHEMA,
                            confidence_threshold=CONFIDENCE_THRESHOLD,
                        )
                        meta = result.get("meta", {})
                        log_api_call(
                            model=meta.get("model", model),
                            latency_ms=meta.get("latency_ms", 0),
                            tokens_input=meta.get("tokens_input", 0),
                            tokens_output=meta.get("tokens_output", 0),
                            status="success",
                        )
                        cmp_results[model] = {"extraction": result, "validation": validation, "source_text": file_text, "error": None}
                        st.write(f"  ✅ {short} — OK ({meta.get('latency_ms',0):.0f}ms)")
                    except Exception as e:
                        log_api_call(model=model, latency_ms=0, status="error", error_message=str(e))
                        cmp_results[model] = {"extraction": None, "validation": None, "source_text": "", "error": str(e)}
                        st.write(f"  ❌ {short} — {e}")
                cmp_status.update(label="✅ Terminé !", state="complete", expanded=False)

            st.session_state["cmp_results"]      = cmp_results
            st.session_state["cmp_filename"]     = cmp_file.name
            st.session_state["cmp_eval_reports"] = None
            st.rerun()

    if st.session_state.get("cmp_results"):
        cmp_results = st.session_state["cmp_results"]
        models_ok   = [m for m, v in cmp_results.items() if v["error"] is None]

        st.markdown(f'<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin:20px 0;">RÉSULTATS — {st.session_state.get("cmp_filename","")}</p>', unsafe_allow_html=True)

        if not models_ok:
            st.error("Tous les modèles ont échoué.")
        else:
            status_cols = st.columns(len(models_ok))
            for i, model in enumerate(models_ok):
                short     = model.split("/")[-1]
                val       = cmp_results[model]["validation"]
                sc        = status_config(val["status"])
                conf_vals = list(cmp_results[model]["extraction"]["confidence"].values())
                avg       = sum(conf_vals) / len(conf_vals) if conf_vals else 0.0
                meta_m    = cmp_results[model]["extraction"].get("meta", {})
                with status_cols[i]:
                    st.markdown(
                        f'<div style="background:linear-gradient(135deg,{sc["bg"]},rgba(0,0,0,0.2));border:1px solid {sc["color"]}40;border-top:3px solid {sc["color"]};border-radius:16px;padding:20px;text-align:center;margin-bottom:16px;">'
                        f'<div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-bottom:8px;">{short}</div>'
                        f'<div style="font-size:20px;font-weight:800;font-family:Space Grotesk;color:{sc["color"]};">{sc["icon"]} {sc["label"]}</div>'
                        f'<div style="font-size:12px;color:#94a3b8;margin-top:6px;">Confiance : <strong style="color:white;">{avg:.0%}</strong></div>'
                        f'<div style="font-size:12px;color:#94a3b8;">Latence : <strong style="color:white;">{meta_m.get("latency_ms",0):.0f}ms</strong></div>'
                        f'</div>', unsafe_allow_html=True)

            st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin:8px 0 16px;">COMPARAISON CHAMP PAR CHAMP</p>', unsafe_allow_html=True)

            for field in EXTRACTION_SCHEMA.keys():
                req          = EXTRACTION_SCHEMA[field].get("required", False)
                label_color  = "#a78bfa" if req else "#64748b"
                label_weight = "600" if req else "400"
                req_badge    = '<span style="font-size:10px;background:rgba(124,58,237,0.15);color:#a78bfa;padding:2px 7px;border-radius:100px;margin-left:8px;">requis</span>' if req else ""
                st.markdown(f'<div style="font-size:12px;color:{label_color};text-transform:uppercase;letter-spacing:1px;margin:20px 0 10px;font-weight:{label_weight};">{field}{req_badge}</div>', unsafe_allow_html=True)

                field_data = [
                    (model,
                     cmp_results[model]["extraction"]["extracted_data"].get(field),
                     float(cmp_results[model]["extraction"]["confidence"].get(field, 0.0)))
                    for model in models_ok
                ]
                best_score = max(s for _, _, s in field_data) if field_data else 0.0
                field_cols = st.columns(len(models_ok))

                for i, (model, value, score) in enumerate(field_data):
                    c_color      = confidence_color(score)
                    is_best      = (score == best_score) and (best_score > 0.0)
                    bar_w        = int(score * 100)
                    border_color = "rgba(124,58,237,0.4)" if is_best else "rgba(255,255,255,0.06)"
                    bg_color     = "rgba(124,58,237,0.08)" if is_best else "rgba(255,255,255,0.02)"
                    val_color    = "white" if value else "#475569"
                    val_html     = str(value) if value else '<span style="color:#ef4444;">— non trouvé —</span>'
                    with field_cols[i]:
                        if is_best:
                            st.markdown('<div style="text-align:right;margin-bottom:4px;"><span style="font-size:10px;background:linear-gradient(135deg,#7c3aed,#9333ea);color:white;padding:2px 10px;border-radius:100px;">⭐ Meilleur</span></div>', unsafe_allow_html=True)
                        st.markdown(
                            f'<div style="background:{bg_color};border:1px solid {border_color};border-radius:14px;padding:14px;">'
                            f'<div style="font-size:14px;font-weight:600;color:{val_color};font-family:Space Grotesk;margin-bottom:10px;word-break:break-all;">{val_html}</div>'
                            f'<div style="display:flex;justify-content:space-between;margin-bottom:6px;">'
                            f'<span style="font-size:11px;color:#64748b;">Confiance</span>'
                            f'<span style="font-size:12px;font-weight:600;color:{c_color};">{score:.0%}</span></div>'
                            f'<div style="background:rgba(255,255,255,0.05);border-radius:100px;height:4px;">'
                            f'<div style="width:{bar_w}%;height:4px;background:{c_color};border-radius:100px;"></div></div>'
                            f'</div>', unsafe_allow_html=True)

            st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin:20px 0 12px;">SCORE DE CONFIANCE PAR MODÈLE (%)</p>', unsafe_allow_html=True)
            chart_data = {
                model.split("/")[-1]: {f: round(float(v) * 100, 1) for f, v in cmp_results[model]["extraction"]["confidence"].items()}
                for model in models_ok
            }
            st.bar_chart(pd.DataFrame(chart_data), use_container_width=True, height=280)

            if st.button("🔄 Nouvelle comparaison", key="btn_cmp_reset"):
                st.session_state["cmp_results"]      = None
                st.session_state["cmp_eval_reports"] = None
                st.rerun()


# ══════════════════════════════════════════════
# TAB 5 — MONITORING
# ══════════════════════════════════════════════
with tab5:
    st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)
    mon = get_monitoring_stats()

    if mon["total"] == 0:
        st.markdown('<div style="text-align:center;padding:80px;color:#475569;border:1px dashed rgba(255,255,255,0.06);border-radius:20px;"><div style="font-size:56px;margin-bottom:16px;">📡</div><h3 style="color:white;margin:0 0 8px;">Aucune donnée de monitoring</h3><p style="margin:0;">Lancez une extraction pour commencer.</p></div>', unsafe_allow_html=True)
    else:
        error_rate = (mon["error"] / mon["total"] * 100) if mon["total"] else 0.0

        k1, k2, k3, k4, k5 = st.columns(5, gap="small")
        k1.metric("Total Appels",  mon["total"])
        k2.metric("Succès",        mon["success"])
        k3.metric("Erreurs",       mon["error"])
        k4.metric("Latence Moy.",  f"{mon['avg_latency_ms']:.0f} ms")
        k5.metric("Coût Estimé",   f"${mon['total_cost_usd']:.5f}")

        st.markdown('<div style="height:8px;"></div>', unsafe_allow_html=True)
        t1, t2 = st.columns(2, gap="medium")
        with t1: st.metric("Tokens Prompt",  f"{mon['total_tokens_in']:,}")
        with t2: st.metric("Tokens Réponse", f"{mon['total_tokens_out']:,}")

        err_color = "#10b981" if error_rate < 5 else ("#f59e0b" if error_rate < 20 else "#ef4444")
        st.markdown(
            f'<div style="background:rgba(255,255,255,0.02);border:1px solid rgba(255,255,255,0.06);border-radius:16px;padding:20px;margin:16px 0;">'
            f'<div style="display:flex;justify-content:space-between;margin-bottom:10px;">'
            f'<span style="color:#64748b;font-size:13px;">Taux d\'erreur</span>'
            f'<span style="color:{err_color};font-weight:700;">{error_rate:.1f}%</span></div>'
            f'<div style="background:rgba(255,255,255,0.05);border-radius:100px;height:6px;">'
            f'<div style="width:{min(error_rate,100):.0f}%;height:6px;background:{err_color};border-radius:100px;"></div></div>'
            f'</div>', unsafe_allow_html=True)

        if mon["per_model"]:
            st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin:20px 0 12px;">PERFORMANCE PAR MODÈLE</p>', unsafe_allow_html=True)
            for row in mon["per_model"]:
                short     = row["model"].split("/")[-1]
                err_col   = "#10b981" if row["error_rate"] < 5 else ("#f59e0b" if row["error_rate"] < 20 else "#ef4444")
                lat_color = "#10b981" if row["avg_latency"] < 2000 else ("#f59e0b" if row["avg_latency"] < 5000 else "#ef4444")
                st.markdown(
                    f'<div style="background:rgba(255,255,255,0.02);border:1px solid rgba(255,255,255,0.06);border-radius:16px;padding:20px;margin-bottom:12px;">'
                    f'<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:16px;">'
                    f'<span style="font-family:Space Grotesk;font-weight:700;color:white;font-size:15px;">{short}</span>'
                    f'<span style="font-size:12px;color:#64748b;">{row["calls"]} appel{"s" if row["calls"]>1 else ""}</span></div>'
                    f'<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:12px;">'
                    f'<div style="text-align:center;"><div style="font-size:18px;font-weight:700;color:{lat_color};">{row["avg_latency"]:.0f}ms</div><div style="font-size:10px;color:#64748b;margin-top:4px;">LATENCE MOY.</div></div>'
                    f'<div style="text-align:center;"><div style="font-size:18px;font-weight:700;color:white;">{(row["total_tokens_in"]+row["total_tokens_out"]):,}</div><div style="font-size:10px;color:#64748b;margin-top:4px;">TOKENS TOTAL</div></div>'
                    f'<div style="text-align:center;"><div style="font-size:18px;font-weight:700;color:#06b6d4;">${row["total_cost"]:.5f}</div><div style="font-size:10px;color:#64748b;margin-top:4px;">COÛT EST.</div></div>'
                    f'<div style="text-align:center;"><div style="font-size:18px;font-weight:700;color:{err_col};">{row["error_rate"]:.0f}%</div><div style="font-size:10px;color:#64748b;margin-top:4px;">ERREURS</div></div>'
                    f'</div></div>', unsafe_allow_html=True)

            st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin:20px 0 12px;">LATENCE MOYENNE PAR MODÈLE (ms)</p>', unsafe_allow_html=True)
            lat_df = pd.DataFrame([{"Modèle": r["model"].split("/")[-1], "Latence (ms)": round(r["avg_latency"] or 0, 1)} for r in mon["per_model"]]).set_index("Modèle")
            st.bar_chart(lat_df, use_container_width=True, height=220)

            st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin:20px 0 12px;">COÛT ESTIMÉ PAR MODÈLE (USD)</p>', unsafe_allow_html=True)
            cost_df = pd.DataFrame([{"Modèle": r["model"].split("/")[-1], "Coût (USD)": round(r["total_cost"] or 0, 6)} for r in mon["per_model"]]).set_index("Modèle")
            st.bar_chart(cost_df, use_container_width=True, height=220)

        recent = get_recent_calls(limit=20)
        if recent:
            st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin:20px 0 12px;">DERNIERS APPELS API</p>', unsafe_allow_html=True)
            for call in recent:
                s_color = "#10b981" if call["status"] == "success" else "#ef4444"
                s_icon  = "✓" if call["status"] == "success" else "✕"
                short   = call["model"].split("/")[-1]
                ts      = call["timestamp"][:19] if call["timestamp"] else "—"
                st.markdown(
                    f'<div style="display:flex;align-items:center;gap:12px;padding:10px 16px;background:rgba(255,255,255,0.02);border:1px solid rgba(255,255,255,0.04);border-radius:10px;margin-bottom:6px;">'
                    f'<span style="width:22px;height:22px;background:{s_color}22;border:1px solid {s_color}44;border-radius:6px;display:flex;align-items:center;justify-content:center;font-size:11px;color:{s_color};flex-shrink:0;">{s_icon}</span>'
                    f'<span style="font-size:12px;color:#a78bfa;font-weight:600;min-width:140px;">{short}</span>'
                    f'<span style="font-size:12px;color:#64748b;flex:1;">{ts}</span>'
                    f'<span style="font-size:12px;color:#e2e8f0;">{call["latency_ms"]:.0f} ms</span>'
                    f'<span style="font-size:12px;color:#64748b;margin-left:12px;">{(call["tokens_input"]+call["tokens_output"]):,} tok</span>'
                    f'<span style="font-size:12px;color:#06b6d4;margin-left:12px;">${call["estimated_cost_usd"]:.5f}</span>'
                    f'</div>', unsafe_allow_html=True)

        st.markdown('<div style="height:16px;"></div>', unsafe_allow_html=True)
        if st.button("🗑️ Effacer les données de monitoring", key="btn_clear_mon"):
            clear_monitoring_data()
            st.success("Données effacées."); st.rerun()


# ══════════════════════════════════════════════
# TAB 6 — DEEPEVAL
# ══════════════════════════════════════════════
with tab6:
    st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)

    geval_status = "deepeval installé ✅" if DEEPEVAL_AVAILABLE else "pip install deepeval pour activer GEval"
    st.markdown(
        f'<div style="background:linear-gradient(135deg,rgba(239,68,68,0.06),rgba(124,58,237,0.04));'
        f'border:1px solid rgba(239,68,68,0.2);border-radius:24px;padding:28px;margin-bottom:24px;">'
        f'<div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;">'
        f'<span style="width:36px;height:36px;background:linear-gradient(135deg,#ef4444,#7c3aed);border-radius:10px;font-size:16px;display:flex;align-items:center;justify-content:center;">🧪</span>'
        f'<h3 style="margin:0;font-family:Space Grotesk;color:white;font-size:18px;">Évaluation DeepEval</h3></div>'
        f'<p style="color:#64748b;font-size:13px;margin:0;">'
        f'Faithfulness · Schema Compliance · Format Validity · Confidence Calibration · {geval_status}<br>'
        f'<strong style="color:#a78bfa;">Les scores sont tracés automatiquement dans l\'onglet 📈 Évolution.</strong></p>'
        f'</div>', unsafe_allow_html=True)

    has_extraction = st.session_state.extraction_result is not None
    has_source     = st.session_state.last_source_text is not None

    if not has_extraction or not has_source:
        st.markdown('<div style="text-align:center;padding:60px;color:#475569;border:1px dashed rgba(255,255,255,0.06);border-radius:20px;"><div style="font-size:48px;margin-bottom:12px;">🔬</div><h3 style="color:white;margin:0 0 8px;">Aucune extraction à évaluer</h3><p style="margin:0;">Effectuez d\'abord une extraction dans ⚡ Extraction.</p></div>', unsafe_allow_html=True)
    else:
        run_geval = st.checkbox(
            "Activer GEval (LLM-as-judge) — consomme des tokens API",
            value=False, key="chk_geval", disabled=not DEEPEVAL_AVAILABLE,
        )

        col_btn, col_cmp = st.columns([2, 1], gap="medium")
        with col_btn:
            run_eval_btn = st.button("🔬 Lancer l'évaluation", type="primary", use_container_width=True, key="btn_eval")
        with col_cmp:
            run_cmp_btn = st.button("⚖️ Évaluer la comparaison", use_container_width=True, key="btn_eval_cmp",
                                    disabled=not st.session_state.get("cmp_results"))

        if run_eval_btn:
            with st.spinner("🔬 Évaluation en cours..."):
                er = st.session_state.extraction_result
                report = run_evaluation(
                    source_text=st.session_state.last_source_text,
                    extracted_data=er["extracted_data"],
                    confidence=er["confidence"],
                    schema=EXTRACTION_SCHEMA,
                    model=er.get("meta", {}).get("model", MISTRAL_MODEL),
                    api_key=MISTRAL_API_KEY if run_geval else None,
                    run_geval=run_geval,
                    confidence_threshold=CONFIDENCE_THRESHOLD,
                )
                # ── Sauvegarder + comparer vs baseline
                save_eval_run(report, source_file=st.session_state.get("source_file", ""))
                comparison = compare_to_baseline(report)
                alerts     = check_alerts(report)

            st.session_state.eval_report     = report
            st.session_state.eval_comparison = comparison
            st.session_state.eval_alerts     = alerts
            st.rerun()

        if run_cmp_btn and st.session_state.get("cmp_results"):
            with st.spinner("🔬 Évaluation comparative..."):
                cmp_eval = {}
                for model, mdata in st.session_state["cmp_results"].items():
                    if mdata["error"] is None and mdata.get("source_text"):
                        ext = mdata["extraction"]
                        r   = run_evaluation(
                            source_text=mdata["source_text"],
                            extracted_data=ext["extracted_data"],
                            confidence=ext["confidence"],
                            schema=EXTRACTION_SCHEMA,
                            model=model,
                            api_key=None, run_geval=False,
                            confidence_threshold=CONFIDENCE_THRESHOLD,
                        )
                        save_eval_run(r, source_file=st.session_state.get("cmp_filename", ""))
                        cmp_eval[model.split("/")[-1]] = r
            st.session_state["cmp_eval_reports"] = cmp_eval
            st.rerun()

        # ── Alertes
        if st.session_state.get("eval_alerts"):
            for alert in st.session_state.eval_alerts:
                color = "#ef4444" if alert["severity"] == "critical" else "#f59e0b"
                icon  = "🚨" if alert["severity"] == "critical" else "⚠️"
                st.markdown(
                    f'<div style="background:{color}12;border:1px solid {color}40;border-left:3px solid {color};'
                    f'border-radius:10px;padding:12px 16px;margin-bottom:8px;font-size:13px;color:{color};">'
                    f'{icon} {alert["message"]}</div>', unsafe_allow_html=True)

        # ── Comparaison vs baseline
        cmp_baseline = st.session_state.get("eval_comparison")
        if cmp_baseline and cmp_baseline.get("has_history"):
            t_icon  = trend_icon(cmp_baseline["trend"])
            t_color = trend_color(cmp_baseline["trend"])
            delta_s = f'+{cmp_baseline["delta"]:.0%}' if cmp_baseline["delta"] >= 0 else f'{cmp_baseline["delta"]:.0%}'
            st.markdown(
                f'<div style="background:rgba(255,255,255,0.02);border:1px solid rgba(255,255,255,0.08);'
                f'border-radius:16px;padding:20px;margin:16px 0;display:grid;grid-template-columns:repeat(4,1fr);gap:16px;">'
                f'<div style="text-align:center;"><div style="font-size:28px;">{t_icon}</div>'
                f'<div style="font-size:14px;font-weight:700;color:{t_color};margin-top:4px;">{cmp_baseline["trend"].capitalize()}</div>'
                f'<div style="font-size:11px;color:#64748b;margin-top:2px;">Tendance</div></div>'
                f'<div style="text-align:center;"><div style="font-size:22px;font-weight:800;font-family:Space Grotesk;color:{t_color};">{delta_s}</div>'
                f'<div style="font-size:11px;color:#64748b;margin-top:4px;">vs moy. historique</div></div>'
                f'<div style="text-align:center;"><div style="font-size:22px;font-weight:800;font-family:Space Grotesk;color:white;">{cmp_baseline["historical_avg"]:.0%}</div>'
                f'<div style="font-size:11px;color:#64748b;margin-top:4px;">Moy. historique</div></div>'
                f'<div style="text-align:center;"><div style="font-size:22px;font-weight:800;font-family:Space Grotesk;color:#a78bfa;">{cmp_baseline["n_previous_runs"]}</div>'
                f'<div style="font-size:11px;color:#64748b;margin-top:4px;">Runs précédents</div></div>'
                f'</div>', unsafe_allow_html=True)

        # ── Grade card + métriques
        if st.session_state.eval_report:
            report = st.session_state.eval_report
            st.markdown('<div style="height:16px;"></div>', unsafe_allow_html=True)
            gc = grade_color(report.grade)
            st.markdown(
                f'<div style="background:linear-gradient(135deg,{gc}15,rgba(0,0,0,0.3));'
                f'border:1px solid {gc}40;border-radius:20px;padding:28px;text-align:center;margin-bottom:24px;">'
                f'<div style="font-size:64px;font-weight:900;font-family:Space Grotesk;color:{gc};">{report.grade}</div>'
                f'<div style="font-size:18px;color:white;font-weight:600;margin-top:4px;">Score global : {report.overall_score:.0%}</div>'
                f'<div style="font-size:13px;color:#64748b;margin-top:8px;">'
                f'{report.model.split("/")[-1]} · {report.fields_found}/{report.fields_total} champs · {report.source_text_length} caractères</div>'
                f'</div>', unsafe_allow_html=True)

            st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin-bottom:16px;">MÉTRIQUES DÉTAILLÉES</p>', unsafe_allow_html=True)
            for metric in report.metrics:
                bar_w    = int(metric.score * 100)
                m_color  = "#10b981" if metric.score >= 0.75 else ("#f59e0b" if metric.score >= 0.5 else "#ef4444")
                border_c = "rgba(16,185,129,0.2)" if metric.passed else "rgba(239,68,68,0.15)"
                pass_badge = (
                    '<span style="font-size:11px;background:rgba(16,185,129,0.15);color:#10b981;padding:3px 10px;border-radius:100px;">✓ Passé</span>'
                    if metric.passed else
                    '<span style="font-size:11px;background:rgba(239,68,68,0.15);color:#ef4444;padding:3px 10px;border-radius:100px;">✕ Échoué</span>'
                )
                # Per-metric delta vs baseline
                per_m = (cmp_baseline or {}).get("per_metric", {}).get(metric.name)
                delta_badge = ""
                if per_m and per_m.get("delta") is not None:
                    d = per_m["delta"]
                    dc = "#10b981" if d > 0 else ("#ef4444" if d < 0 else "#64748b")
                    ds = f'+{d:.0%}' if d >= 0 else f'{d:.0%}'
                    delta_badge = f'<span style="font-size:11px;color:{dc};margin-left:8px;">{trend_icon(per_m["trend"])} {ds} vs base</span>'
                st.markdown(
                    f'<div style="background:rgba(255,255,255,0.02);border:1px solid {border_c};border-radius:16px;padding:20px;margin-bottom:12px;">'
                    f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">'
                    f'<span style="font-weight:600;color:white;font-family:Space Grotesk;">{metric.name}</span>'
                    f'<div style="display:flex;align-items:center;gap:8px;">{pass_badge}{delta_badge}'
                    f'<span style="font-size:16px;font-weight:700;color:{m_color};">{metric.score:.0%}</span></div></div>'
                    f'<div style="background:rgba(255,255,255,0.05);border-radius:100px;height:5px;margin-bottom:12px;">'
                    f'<div style="width:{bar_w}%;height:5px;background:{m_color};border-radius:100px;"></div></div>'
                    f'<div style="font-size:13px;color:#94a3b8;">{metric.reason}</div>'
                    f'</div>', unsafe_allow_html=True)

        # ── Comparative eval
        if st.session_state.get("cmp_eval_reports"):
            cmp_eval = st.session_state["cmp_eval_reports"]
            summary  = deepeval_compare_models(cmp_eval)
            best     = summary.get("best_model", "")

            st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)
            st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin-bottom:16px;">COMPARAISON DEEPEVAL — TOUS LES MODÈLES</p>', unsafe_allow_html=True)

            eval_cols = st.columns(len(cmp_eval))
            for i, (short, report) in enumerate(cmp_eval.items()):
                is_best = short == best
                with eval_cols[i]:
                    if is_best:
                        st.markdown('<div style="text-align:right;margin-bottom:4px;"><span style="font-size:10px;background:linear-gradient(135deg,#7c3aed,#9333ea);color:white;padding:2px 10px;border-radius:100px;">🏆 Meilleur</span></div>', unsafe_allow_html=True)
                    gc = grade_color(report.grade)
                    bc = "rgba(124,58,237,0.4)" if is_best else "rgba(255,255,255,0.06)"
                    bg = "rgba(124,58,237,0.08)" if is_best else "rgba(255,255,255,0.02)"
                    st.markdown(
                        f'<div style="background:{bg};border:1px solid {bc};border-radius:16px;padding:20px;text-align:center;margin-bottom:16px;">'
                        f'<div style="font-size:40px;font-weight:900;font-family:Space Grotesk;color:{gc};">{report.grade}</div>'
                        f'<div style="font-size:14px;font-weight:600;color:white;margin-top:4px;">{short}</div>'
                        f'<div style="font-size:22px;font-weight:700;color:{gc};margin-top:8px;">{report.overall_score:.0%}</div>'
                        f'<div style="font-size:12px;color:#64748b;margin-top:4px;">{report.fields_found}/{report.fields_total} champs</div>'
                        f'</div>', unsafe_allow_html=True)

            if summary.get("per_metric"):
                st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin:16px 0 12px;">SCORES PAR MÉTRIQUE (%)</p>', unsafe_allow_html=True)
                metric_df = pd.DataFrame(summary["per_metric"]).T * 100
                st.bar_chart(metric_df, use_container_width=True, height=260)


# ══════════════════════════════════════════════
# TAB 7 — ÉVOLUTION DES PERFORMANCES
# ══════════════════════════════════════════════
with tab7:
    st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)

    st.markdown(
        '<div style="background:linear-gradient(135deg,rgba(16,185,129,0.06),rgba(124,58,237,0.04));'
        'border:1px solid rgba(16,185,129,0.2);border-radius:24px;padding:28px;margin-bottom:24px;">'
        '<div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;">'
        '<span style="width:36px;height:36px;background:linear-gradient(135deg,#10b981,#7c3aed);border-radius:10px;font-size:16px;display:flex;align-items:center;justify-content:center;">📈</span>'
        '<h3 style="margin:0;font-family:Space Grotesk;color:white;font-size:18px;">Suivi d\'évolution des performances</h3></div>'
        '<p style="color:#64748b;font-size:13px;margin:0;">'
        'Chaque évaluation DeepEval est tracée automatiquement. '
        'Détectez les régressions <strong style="color:#ef4444">📉</strong>, '
        'améliorations <strong style="color:#10b981">📈</strong> '
        'et comparez les modèles dans le temps.</p>'
        '</div>', unsafe_allow_html=True)

    all_models_hist = get_models_with_history()

    if not all_models_hist:
        st.markdown(
            '<div style="text-align:center;padding:80px;color:#475569;border:1px dashed rgba(255,255,255,0.06);border-radius:20px;">'
            '<div style="font-size:56px;margin-bottom:16px;">📈</div>'
            '<h3 style="color:white;margin:0 0 8px;">Aucun historique disponible</h3>'
            '<p style="margin:0;">Lancez au moins une évaluation dans l\'onglet 🧪 DeepEval pour démarrer le suivi.</p>'
            '</div>', unsafe_allow_html=True)
    else:
        # ── Filtre modèle
        model_filter_opts = ["Tous les modèles"] + all_models_hist
        selected_hist_model = st.selectbox(
            "Filtrer par modèle", options=model_filter_opts,
            format_func=lambda x: x if x == "Tous les modèles" else x.split("/")[-1],
            key="sel_hist_model",
        )
        model_for_ts = None if selected_hist_model == "Tous les modèles" else selected_hist_model

        ts = get_time_series(model=model_for_ts)

        if not ts["timestamps"]:
            st.info("Aucun run pour ce modèle.")
        else:
            n_runs      = len(ts["timestamps"])
            last_score  = ts["overall"][-1]
            best_score  = max(ts["overall"])
            worst_score = min(ts["overall"])
            avg_score   = sum(ts["overall"]) / n_runs

            # ── KPI row
            k1, k2, k3, k4 = st.columns(4, gap="small")
            k1.metric("Runs total",      n_runs)
            k2.metric("Dernier score",   f"{last_score:.0%}")
            k3.metric("Meilleur score",  f"{best_score:.0%}")
            k4.metric("Moyenne globale", f"{avg_score:.0%}")

            st.markdown('<div style="height:8px;"></div>', unsafe_allow_html=True)

            # ── Tendance globale
            if n_runs >= 2:
                window     = min(3, max(1, n_runs // 2))
                recent_avg = sum(ts["overall"][-window:]) / window
                prev_n     = max(1, n_runs - window)
                prev_avg   = sum(ts["overall"][:prev_n]) / prev_n
                delta_g    = recent_avg - prev_avg
                t_color    = "#10b981" if delta_g > 0.03 else ("#ef4444" if delta_g < -0.03 else "#f59e0b")
                t_label    = "📈 Amélioration" if delta_g > 0.03 else ("📉 Régression" if delta_g < -0.03 else "➡️ Stable")
                delta_txt  = f'+{delta_g:.1%}' if delta_g >= 0 else f'{delta_g:.1%}'
                st.markdown(
                    f'<div style="background:rgba(255,255,255,0.02);border:1px solid {t_color}33;'
                    f'border-left:4px solid {t_color};border-radius:14px;padding:16px 20px;margin:8px 0 20px;">'
                    f'<span style="font-size:15px;font-weight:700;color:{t_color};">{t_label}</span>'
                    f'<span style="color:#64748b;font-size:13px;margin-left:12px;">'
                    f'Derniers {window} runs vs précédents : <strong style="color:{t_color};">{delta_txt}</strong>'
                    f' (meilleur : <strong style="color:#10b981;">{best_score:.0%}</strong> · '
                    f'pire : <strong style="color:#ef4444;">{worst_score:.0%}</strong>)'
                    f'</span></div>', unsafe_allow_html=True)

            # ── Score global dans le temps
            st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin-bottom:12px;">SCORE GLOBAL DANS LE TEMPS (%)</p>', unsafe_allow_html=True)
            overall_df = pd.DataFrame({
                "Run": ts["timestamps"],
                "Score global (%)": [round(s * 100, 1) for s in ts["overall"]],
            }).set_index("Run")
            st.line_chart(overall_df, use_container_width=True, height=260)

            # ── Scores par métrique dans le temps
            if ts["per_metric"]:
                st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin:20px 0 12px;">SCORES PAR MÉTRIQUE DANS LE TEMPS (%)</p>', unsafe_allow_html=True)
                metric_df_data: dict = {"Run": ts["timestamps"]}
                for metric_name, scores in ts["per_metric"].items():
                    metric_df_data[metric_name] = [round(s * 100, 1) for s in scores]
                metric_chart_df = pd.DataFrame(metric_df_data).set_index("Run")
                st.line_chart(metric_chart_df, use_container_width=True, height=300)

            # ── Comparaison multi-modèles
            model_comparison = get_model_comparison_over_time()
            if len(model_comparison) > 1:
                st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin:20px 0 12px;">SCORE MOYEN PAR MODÈLE (%)</p>', unsafe_allow_html=True)
                model_avg_data = {
                    short: round(sum(data["overall"]) / len(data["overall"]) * 100, 1)
                    for short, data in model_comparison.items()
                    if data["overall"]
                }
                model_avg_df = pd.DataFrame({
                    "Modèle": list(model_avg_data.keys()),
                    "Score moyen (%)": list(model_avg_data.values()),
                }).set_index("Modèle")
                st.bar_chart(model_avg_df, use_container_width=True, height=220)

            # ── Historique détaillé
            st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin:20px 0 12px;">HISTORIQUE DÉTAILLÉ</p>', unsafe_allow_html=True)
            history_rows = get_eval_history(model=model_for_ts, limit=50)

            if history_rows:
                for i, h in enumerate(history_rows):
                    scores_window = [r["overall_score"] for r in history_rows[max(0, i-2):i+1]][::-1]
                    t      = compute_trend(scores_window)
                    t_icon_str  = trend_icon(t)
                    t_color_str = trend_color(t)
                    short  = h["model"].split("/")[-1]
                    gc     = grade_color(h["grade"])
                    ts_str = h["timestamp"][:16].replace("T", " ")
                    score_pct = round(h["overall_score"] * 100, 1)

                    metric_pills = ""
                    for m in h.get("metrics", []):
                        mc = "#10b981" if m["score"] >= 0.75 else ("#f59e0b" if m["score"] >= 0.5 else "#ef4444")
                        short_name = m["name"].split(" ")[0]
                        metric_pills += f'<span style="font-size:10px;background:{mc}18;color:{mc};padding:2px 8px;border-radius:100px;margin-right:4px;">{short_name} {m["score"]:.0%}</span>'

                    st.markdown(
                        f'<div style="background:rgba(255,255,255,0.02);border:1px solid rgba(255,255,255,0.05);'
                        f'border-radius:12px;padding:14px 18px;margin-bottom:8px;">'
                        f'<div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;">'
                        f'<span style="font-size:18px;">{t_icon_str}</span>'
                        f'<span style="font-family:Space Grotesk;font-weight:700;font-size:20px;color:{gc};">{h["grade"]}</span>'
                        f'<span style="font-size:15px;font-weight:700;color:white;">{score_pct}%</span>'
                        f'<span style="font-size:12px;color:#a78bfa;">{short}</span>'
                        f'<span style="font-size:11px;color:#64748b;margin-left:auto;">{ts_str}</span>'
                        f'<span style="font-size:11px;color:#64748b;margin-left:12px;">{h["fields_found"]}/{h["fields_total"]} champs</span>'
                        f'</div>'
                        f'<div style="display:flex;flex-wrap:wrap;gap:4px;">{metric_pills}</div>'
                        f'</div>', unsafe_allow_html=True)


# ── FOOTER ──
st.markdown("""
<div style="text-align:center;padding:40px 20px 20px;font-size:12px;margin-top:40px;border-top:1px solid rgba(255,255,255,0.04);">
    <span style="color:#334155;">
        FormAI Extractor · Master IA · Propulsé par
        <strong style="color:#7c3aed;">Mistral AI</strong> via
        <strong style="color:#06b6d4;">OpenRouter</strong>
    </span>
</div>
""", unsafe_allow_html=True)