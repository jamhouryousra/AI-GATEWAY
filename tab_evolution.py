# ═══════════════════════════════════════════════════════════════════
# PATCH app.py — Ajout du suivi d'évolution des performances
# ═══════════════════════════════════════════════════════════════════
#
# ÉTAPE 1 — Ajouter les imports en haut de app.py (après les autres imports) :
#
#   from eval_tracker import (
#       init_eval_tracker_db,
#       save_eval_run,
#       check_alerts,
#       compare_to_baseline,
#       get_time_series,
#       get_model_comparison_over_time,
#       get_models_with_history,
#       trend_icon,
#       trend_color,
#   )
#
# ÉTAPE 2 — Ajouter init_eval_tracker_db() juste après init_monitoring_db() :
#
#   init_db()
#   init_monitoring_db()
#   init_eval_tracker_db()   ← AJOUTER ICI
#
# ÉTAPE 3 — Modifier la ligne de définition des tabs :
#
#   tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
#       " Extraction",
#       " Historique",
#       " Analytiques",
#       " Comparateur",
#       " Monitoring",
#       " DeepEval",
#       " Évolution",    
#   ])
#
# ÉTAPE 4 — Dans Tab 6 (DeepEval), remplacer le bloc `if run_eval_btn:` par :

"""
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
                # ── NOUVEAU : sauvegarder + comparer ──
                save_eval_run(report, source_file=st.session_state.get("source_file", ""))
                comparison = compare_to_baseline(report)
                alerts     = check_alerts(report)
                st.session_state.eval_report   = report
                st.session_state.eval_comparison = comparison
                st.session_state.eval_alerts     = alerts
            st.rerun()
"""

# ÉTAPE 5 — Ajouter ces clés dans le bloc SESSION STATE :
#   "eval_comparison": None,
#   "eval_alerts":     [],

# ÉTAPE 6 — Ajouter dans Tab 6, juste avant les metric cards, ce bloc d'affichage
#            (après la grade card) :

"""
        # ── Alertes
        if st.session_state.get("eval_alerts"):
            for alert in st.session_state.eval_alerts:
                color = "#ef4444" if alert["severity"] == "critical" else "#f59e0b"
                icon  = "🚨" if alert["severity"] == "critical" else "⚠️"
                st.markdown(
                    f'<div style="background:{color}12;border:1px solid {color}40;border-left:3px solid {color};'
                    f'border-radius:10px;padding:12px 16px;margin-bottom:8px;font-size:13px;color:{color};">'
                    f'{icon} {alert["message"]}</div>',
                    unsafe_allow_html=True)

        # ── Comparaison vs baseline
        cmp = st.session_state.get("eval_comparison")
        if cmp and cmp["has_history"]:
            t_icon  = trend_icon(cmp["trend"])
            t_color = trend_color(cmp["trend"])
            delta_s = f'+{cmp["delta"]:.0%}' if cmp["delta"] >= 0 else f'{cmp["delta"]:.0%}'
            st.markdown(
                f'<div style="background:rgba(255,255,255,0.02);border:1px solid rgba(255,255,255,0.08);'
                f'border-radius:16px;padding:20px;margin:16px 0;display:grid;grid-template-columns:repeat(4,1fr);gap:16px;">'
                f'<div style="text-align:center;"><div style="font-size:28px;">{t_icon}</div>'
                f'<div style="font-size:14px;font-weight:700;color:{t_color};margin-top:4px;">{cmp["trend"].capitalize()}</div>'
                f'<div style="font-size:11px;color:#64748b;margin-top:2px;">Tendance</div></div>'
                f'<div style="text-align:center;"><div style="font-size:22px;font-weight:800;font-family:Space Grotesk;color:{t_color};">{delta_s}</div>'
                f'<div style="font-size:11px;color:#64748b;margin-top:4px;">vs moy. historique</div></div>'
                f'<div style="text-align:center;"><div style="font-size:22px;font-weight:800;font-family:Space Grotesk;color:white;">{cmp["historical_avg"]:.0%}</div>'
                f'<div style="font-size:11px;color:#64748b;margin-top:4px;">Moy. historique</div></div>'
                f'<div style="text-align:center;"><div style="font-size:22px;font-weight:800;font-family:Space Grotesk;color:#a78bfa;">{cmp["n_previous_runs"]}</div>'
                f'<div style="font-size:11px;color:#64748b;margin-top:4px;">Runs précédents</div></div>'
                f'</div>', unsafe_allow_html=True)
"""

# ═══════════════════════════════════════════════════════════════════
# ÉTAPE 7 — Ajouter le Tab 7 complet à la fin de app.py
#            (avant le footer) :
# ═══════════════════════════════════════════════════════════════════

TAB7_CODE = '''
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
        'Chaque évaluation DeepEval est tracée dans le temps. '
        'Détectez automatiquement les régressions, améliorations et tendances par modèle.</p>'
        '</div>', unsafe_allow_html=True)

    all_models_hist = get_models_with_history()

    if not all_models_hist:
        st.markdown(
            '<div style="text-align:center;padding:80px;color:#475569;'
            'border:1px dashed rgba(255,255,255,0.06);border-radius:20px;">'
            '<div style="font-size:56px;margin-bottom:16px;">📈</div>'
            '<h3 style="color:white;margin:0 0 8px;">Aucun historique disponible</h3>'
            '<p style="margin:0;">Lancez au moins une évaluation dans l\'onglet 🧪 DeepEval pour commencer le suivi.</p>'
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
            n_runs = len(ts["timestamps"])
            last_score = ts["overall"][-1]
            best_score = max(ts["overall"])
            worst_score = min(ts["overall"])
            avg_score = sum(ts["overall"]) / n_runs

            # ── KPI row
            k1, k2, k3, k4 = st.columns(4, gap="small")
            k1.metric("Runs total",      n_runs)
            k2.metric("Dernier score",   f"{last_score:.0%}")
            k3.metric("Meilleur score",  f"{best_score:.0%}")
            k4.metric("Moyenne globale", f"{avg_score:.0%}")

            st.markdown('<div style="height:8px;"></div>', unsafe_allow_html=True)

            # ── Delta derniers vs précédents runs
            if n_runs >= 2:
                window = min(3, n_runs // 2)
                recent_avg = sum(ts["overall"][-window:]) / window
                prev_avg   = sum(ts["overall"][:max(1, n_runs - window)]) / max(1, n_runs - window)
                delta_g    = recent_avg - prev_avg
                t_color    = "#10b981" if delta_g > 0.03 else ("#ef4444" if delta_g < -0.03 else "#f59e0b")
                t_label    = "📈 Amélioration" if delta_g > 0.03 else ("📉 Régression" if delta_g < -0.03 else "➡️ Stable")
                delta_txt  = f'+{delta_g:.1%}' if delta_g >= 0 else f'{delta_g:.1%}'

                st.markdown(
                    f'<div style="background:rgba(255,255,255,0.02);border:1px solid {t_color}33;'
                    f'border-left:4px solid {t_color};border-radius:14px;padding:16px 20px;margin:8px 0 20px;">'
                    f'<span style="font-size:15px;font-weight:700;color:{t_color};">{t_label}</span>'
                    f'<span style="color:#64748b;font-size:13px;margin-left:12px;">'
                    f'Derniers {window} runs vs précédents : <strong style="color:{t_color};">{delta_txt}</strong></span>'
                    f'</div>', unsafe_allow_html=True)

            # ── Score global dans le temps
            st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin-bottom:12px;">SCORE GLOBAL DANS LE TEMPS (%)</p>', unsafe_allow_html=True)
            import pandas as pd
            overall_df = pd.DataFrame({
                "Run": ts["timestamps"],
                "Score global (%)": [round(s * 100, 1) for s in ts["overall"]],
            }).set_index("Run")
            st.line_chart(overall_df, use_container_width=True, height=260)

            # ── Scores par métrique dans le temps
            if ts["per_metric"]:
                st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin:20px 0 12px;">SCORES PAR MÉTRIQUE DANS LE TEMPS (%)</p>', unsafe_allow_html=True)
                metric_df_data = {"Run": ts["timestamps"]}
                for metric_name, scores in ts["per_metric"].items():
                    metric_df_data[metric_name] = [round(s * 100, 1) for s in scores]
                metric_chart_df = pd.DataFrame(metric_df_data).set_index("Run")
                st.line_chart(metric_chart_df, use_container_width=True, height=300)

            # ── Comparaison multi-modèles
            model_comparison = get_model_comparison_over_time()
            if len(model_comparison) > 1:
                st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin:20px 0 12px;">COMPARAISON GLOBALE PAR MODÈLE (score moyen %)</p>', unsafe_allow_html=True)
                model_avg_data = {
                    short: round(sum(data["overall"]) / len(data["overall"]) * 100, 1)
                    for short, data in model_comparison.items()
                    if data["overall"]
                }
                model_avg_df = pd.DataFrame.from_dict({"Modèle": list(model_avg_data.keys()), "Score moyen (%)": list(model_avg_data.values())}).set_index("Modèle")
                st.bar_chart(model_avg_df, use_container_width=True, height=220)

            # ── Tableau historique détaillé
            st.markdown('<p style="font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:#64748b;margin:20px 0 12px;">HISTORIQUE DÉTAILLÉ</p>', unsafe_allow_html=True)

            from eval_tracker import get_eval_history, trend_icon, trend_color, compute_trend
            history_rows = get_eval_history(model=model_for_ts, limit=50)

            if history_rows:
                # Compute per-row trend
                all_scores = [h["overall_score"] for h in history_rows]
                for i, h in enumerate(history_rows):
                    scores_from_here = [r["overall_score"] for r in history_rows[i:]]
                    trend = compute_trend(scores_from_here[::-1])
                    t_icon  = trend_icon(trend)
                    t_color = trend_color(trend)
                    short   = h["model"].split("/")[-1]
                    grade_c = {"A":"#10b981","B":"#06b6d4","C":"#f59e0b","D":"#f97316","F":"#ef4444"}.get(h["grade"],"#64748b")
                    ts_str  = h["timestamp"][:16].replace("T", " ")
                    score_pct = round(h["overall_score"] * 100, 1)

                    # Per-metric scores inline
                    metric_pills = ""
                    for m in h.get("metrics", []):
                        mc = "#10b981" if m["score"] >= 0.75 else ("#f59e0b" if m["score"] >= 0.5 else "#ef4444")
                        metric_pills += f'<span style="font-size:10px;background:{mc}18;color:{mc};padding:2px 8px;border-radius:100px;margin-right:4px;">{m["name"].split(" ")[0]} {m["score"]:.0%}</span>'

                    st.markdown(
                        f'<div style="background:rgba(255,255,255,0.02);border:1px solid rgba(255,255,255,0.05);'
                        f'border-radius:12px;padding:14px 18px;margin-bottom:8px;">'
                        f'<div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;">'
                        f'<span style="font-size:18px;">{t_icon}</span>'
                        f'<span style="font-family:Space Grotesk;font-weight:700;font-size:20px;color:{grade_c};">{h["grade"]}</span>'
                        f'<span style="font-size:15px;font-weight:700;color:white;">{score_pct}%</span>'
                        f'<span style="font-size:12px;color:#a78bfa;margin-left:4px;">{short}</span>'
                        f'<span style="font-size:12px;color:#64748b;margin-left:auto;">{ts_str}</span>'
                        f'<span style="font-size:12px;color:#64748b;margin-left:12px;">{h["fields_found"]}/{h["fields_total"]} champs</span>'
                        f'</div>'
                        f'<div style="display:flex;flex-wrap:wrap;gap:4px;">{metric_pills}</div>'
                        f'</div>', unsafe_allow_html=True)
'''