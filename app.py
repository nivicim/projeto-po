"""
RotaOptima PO — Sistema Interativo de Roteirização de Veículos Capacitados (CVRP)
Trabalho de Pesquisa Operacional: Aplicações em Logística Urbana, Grafos e Otimização Combinatória.
"""

from __future__ import annotations

from typing import List
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from cases import get_preloaded_cvrp_cases
from cvrp_engine import (
    CVRPProblem,
    CVRPSolution,
    LocationNode,
    compute_distance_matrix,
    solve_baseline_empirical,
    solve_clarke_wright_2opt,
    solve_exact_cvrp,
)

st.set_page_config(
    page_title="RotaOptima PO — Roteirização de Veículos (CVRP)",
    page_icon="🚚",
    layout="wide",
    initial_sidebar_state="expanded",
)

ROUTE_COLORS = [
    "#2563eb",  # Azul Royal (Veículo 1)
    "#10b981",  # Verde Esmeralda (Veículo 2)
    "#f59e0b",  # Âmbar / Laranja (Veículo 3)
    "#8b5cf6",  # Roxo (Veículo 4)
    "#ec4899",  # Rosa (Veículo 5)
    "#06b6d4",  # Ciano (Veículo 6)
    "#ef4444",  # Vermelho (Veículo 7)
]

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.4rem; padding-bottom: 2rem; }
    div[data-testid="stMetric"] {
        background: rgba(37, 99, 235, 0.06);
        border: 1px solid rgba(59, 130, 246, 0.25);
        padding: 12px 15px;
        border-radius: 10px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _customers_to_df(prob: CVRPProblem) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Código": c.code,
                "Cliente": c.name,
                "Bairro": c.neighborhood,
                "Demanda (kg)": float(c.demand_kg),
                "Latitude": float(c.lat),
                "Longitude": float(c.lon),
            }
            for c in prob.customers
        ]
    )


def _plot_routes_map(prob: CVRPProblem, sol: CVRPSolution, title: str, offline_mode: bool = False) -> go.Figure:
    nodes = prob.all_nodes
    depot = prob.depot
    fig = go.Figure()

    if not offline_mode:
        # Mapa Urbano Real via OpenStreetMap (Plotly Scattermap)
        for idx, r in enumerate(sol.routes):
            color = ROUTE_COLORS[idx % len(ROUTE_COLORS)]
            seq_nodes = [depot] + [nodes[i] for i in r.customer_indices] + [depot]
            lats = [nd.lat for nd in seq_nodes]
            lons = [nd.lon for nd in seq_nodes]
            hover_txts = [
                f"<b>{nd.code} — {nd.name}</b><br>Bairro: {nd.neighborhood}<br>Demanda: {nd.demand_kg:g} kg"
                for nd in seq_nodes
            ]

            fig.add_trace(
                go.Scattermap(
                    lat=lats,
                    lon=lons,
                    mode="lines+markers",
                    line=dict(width=4, color=color),
                    marker=dict(size=10, color=color),
                    name=f"Veículo {r.vehicle_id} ({r.total_load_kg:.0f} kg | {r.distance_km:.1f} km)",
                    text=hover_txts,
                    hovertemplate="%{text}<extra>" + f"Veículo {r.vehicle_id}" + "</extra>",
                )
            )

            # Rótulos de ordem de parada (1ª, 2ª, ...)
            stop_nodes = [nodes[i] for i in r.customer_indices]
            fig.add_trace(
                go.Scattermap(
                    lat=[nd.lat for nd in stop_nodes],
                    lon=[nd.lon for nd in stop_nodes],
                    mode="text",
                    text=[f"{ord_idx+1}º ({nd.code})" for ord_idx, nd in enumerate(stop_nodes)],
                    textposition="top right",
                    textfont=dict(size=11, color="#0f172a"),
                    showlegend=False,
                    hoverinfo="skip",
                )
            )

        # Marcador de destaque do Centro de Distribuição (CD)
        fig.add_trace(
            go.Scattermap(
                lat=[depot.lat],
                lon=[depot.lon],
                mode="markers+text",
                marker=dict(size=17, color="#dc2626"),
                text=["★ CD Central"],
                textposition="bottom center",
                textfont=dict(size=13, color="#991b1b"),
                name=f"CD: {depot.name}",
                hovertemplate=(
                    f"<b>{depot.name}</b><br>Bairro: {depot.neighborhood}<br>"
                    f"Coord: ({depot.lat:.4f}, {depot.lon:.4f})<extra>Depósito</extra>"
                ),
            )
        )

        all_lats = [nd.lat for nd in nodes]
        all_lons = [nd.lon for nd in nodes]
        center_lat = sum(all_lats) / len(all_lats)
        center_lon = sum(all_lons) / len(all_lons)
        lat_span = max(max(all_lats) - min(all_lats), 0.01)
        lon_span = max(max(all_lons) - min(all_lons), 0.01)
        max_span = max(lat_span, lon_span)
        if max_span < 0.06:
            zoom = 12.8  # Enquadramento urbano ideal para cidades como Salto-SP
        elif max_span < 0.14:
            zoom = 11.4
        elif max_span < 0.28:
            zoom = 10.4
        else:
            zoom = 9.5

        fig.update_layout(
            title=title,
            map=dict(
                style="open-street-map",
                center=dict(lat=center_lat, lon=center_lon),
                zoom=zoom,
            ),
            height=540,
            margin=dict(l=10, r=10, t=45, b=10),
            legend=dict(orientation="h", yanchor="bottom", y=0.01, xanchor="left", x=0.01, bgcolor="rgba(255,255,255,0.88)"),
        )
    else:
        # Modo Grafo Vetorial 100% Offline (caso não haja internet no projetor!)
        for idx, r in enumerate(sol.routes):
            color = ROUTE_COLORS[idx % len(ROUTE_COLORS)]
            seq_nodes = [depot] + [nodes[i] for i in r.customer_indices] + [depot]
            fig.add_trace(
                go.Scatter(
                    x=[nd.lon for nd in seq_nodes],
                    y=[nd.lat for nd in seq_nodes],
                    mode="lines+markers+text",
                    line=dict(width=3, color=color),
                    marker=dict(size=11, color=color),
                    text=[""] + [f"{k+1}º:{nd.code}" for k, nd in enumerate(seq_nodes[1:-1])] + [""],
                    textposition="top center",
                    name=f"Veículo {r.vehicle_id} ({r.distance_km:.1f} km)",
                )
            )
        fig.add_trace(
            go.Scatter(
                x=[depot.lon],
                y=[depot.lat],
                mode="markers+text",
                marker=dict(size=18, color="#dc2626", symbol="star"),
                text=["CD"],
                textposition="bottom center",
                name="Centro de Distribuição (CD)",
            )
        )
        fig.update_layout(
            title=f"{title} (Grafo Geográfico Offline)",
            xaxis_title="Longitude",
            yaxis_title="Latitude",
            height=520,
            yaxis=dict(scaleanchor="x", scaleratio=1),
        )

    return fig


def main():
    cases = get_preloaded_cvrp_cases()
    case_keys = list(cases.keys())

    with st.sidebar:
        st.title("🚚 Parâmetros da Frota")
        selected_key = st.selectbox("Estudo de Caso Logístico:", options=case_keys, index=0)
        base_prob = cases[selected_key]

        veh_cap = st.number_input(
            "Capacidade por Veículo Q (kg):",
            min_value=100.0,
            max_value=10000.0,
            value=float(base_prob.vehicle_capacity_kg),
            step=50.0,
        )
        max_veh = st.slider(
            "Tamanho Máximo da Frota (K veículos):",
            min_value=1,
            max_value=10,
            value=int(base_prob.max_vehicles),
        )
        cost_km = st.number_input(
            "Custo Variável (R$ / km rodado):",
            min_value=0.50,
            max_value=30.0,
            value=float(base_prob.cost_per_km),
            step=0.25,
        )
        fixed_cost = st.number_input(
            "Custo Fixo Diário por Veículo (R$):",
            min_value=0.0,
            max_value=2000.0,
            value=float(base_prob.fixed_cost_per_vehicle),
            step=10.0,
        )
        offline_map = st.toggle("Modo Grafo Offline (sem internet)", value=False)

        st.divider()
        st.caption(
            "💡 **Dica para Apresentação:** Altere a capacidade `Q` ou edite demandas na tabela para "
            "mostrar ao vivo as rotas sendo recalculadas no mapa!"
        )

    st.title("🚚 RotaOptima PO — Roteirização de Veículos Capacitados (CVRP)")
    st.markdown(f"**Operação Ativa:** {base_prob.title} — *{base_prob.city}*")
    st.info(base_prob.description)

    # Editor interativo de clientes e demandas
    init_df = _customers_to_df(base_prob)
    with st.expander("✏️ Editar Clientes, Bairros, Demandas (kg) ou Coordenadas", expanded=False):
        c1, c2, c3 = st.columns(3)
        dep_name = c1.text_input("Nome do Depósito (CD)", value=base_prob.depot.name)
        dep_lat = c2.number_input("Latitude CD", value=float(base_prob.depot.lat), format="%.4f")
        dep_lon = c3.number_input("Longitude CD", value=float(base_prob.depot.lon), format="%.4f")

        edited_df = st.data_editor(
            init_df,
            num_rows="dynamic",
            width="stretch",
            key=f"cust_editor_{selected_key}",
        )

    # Reconstrói problema ativo
    active_customers: List[LocationNode] = []
    for row_i, (_, row) in enumerate(edited_df.iterrows(), start=1):
        if pd.isna(row.get("Latitude")) or pd.isna(row.get("Longitude")):
            continue
        active_customers.append(
            LocationNode(
                idx=row_i,
                code=str(row.get("Código") or f"C{row_i:02d}"),
                name=str(row.get("Cliente") or f"Cliente {row_i}"),
                neighborhood=str(row.get("Bairro") or "Centro"),
                lat=float(row["Latitude"]),
                lon=float(row["Longitude"]),
                demand_kg=max(0.0, float(row.get("Demanda (kg)") if pd.notna(row.get("Demanda (kg)")) else 100.0)),
            )
        )

    active_prob = CVRPProblem(
        title=base_prob.title,
        city=base_prob.city,
        depot=LocationNode(0, "CD", dep_name, base_prob.depot.neighborhood, dep_lat, dep_lon, 0.0),
        customers=active_customers,
        vehicle_capacity_kg=veh_cap,
        max_vehicles=max_veh,
        cost_per_km=cost_km,
        fixed_cost_per_vehicle=fixed_cost,
        road_circuity_factor=base_prob.road_circuity_factor,
        avg_speed_kmh=base_prob.avg_speed_kmh,
        description=base_prob.description,
    )

    total_dem = sum(c.demand_kg for c in active_prob.customers)
    max_fleet_cap = veh_cap * max_veh
    if total_dem > max_fleet_cap:
        st.error(
            f"⚠️ **Capacidade Insuficiente da Frota:** A demanda somada dos clientes é de **{total_dem:,.0f} kg**, "
            f"mas {max_veh} veículos de {veh_cap:,.0f} kg comportam no máximo **{max_fleet_cap:,.0f} kg**. "
            "Aumente a capacidade Q ou o número de veículos na barra lateral!"
        )

    # Executa os métodos de resolução
    dist_mat = compute_distance_matrix(active_prob)
    sol_base = solve_baseline_empirical(active_prob, dist_mat)
    sol_cw = solve_clarke_wright_2opt(active_prob, dist_mat)
    sol_exact = solve_exact_cvrp(active_prob, dist_mat, heuristic_upper_bound=sol_cw)

    # Seleciona a melhor solução otimizada disponível
    best_sol = sol_exact if (sol_exact is not None and sol_exact.feasible) else sol_cw

    if best_sol.feasible:
        st.success(f"✅ {best_sol.message}")
    else:
        st.warning(f"⚠️ {best_sol.message}")

    tabs = st.tabs(
        [
            "🗺️ 1. Mapa Interativo & Manifesto de Rotas",
            "📊 2. Comparativo Antes vs. Depois (Algoritmos)",
            "🧮 3. Passo a Passo Clarke & Wright (Economias)",
            "📐 4. Modelagem Matemática (PLIM & Grafos)",
        ]
    )

    # =========================================================================
    # ABA 1: MAPA INTERATIVO & MANIFESTO DE CARGA
    # =========================================================================
    with tabs[0]:
        km_saved = sol_base.total_distance_km - best_sol.total_distance_km
        km_saved_pct = (km_saved / sol_base.total_distance_km * 100.0) if sol_base.total_distance_km > 0 else 0.0
        cost_saved = sol_base.total_cost - best_sol.total_cost
        cost_saved_pct = (cost_saved / sol_base.total_cost * 100.0) if sol_base.total_cost > 0 else 0.0
        annual_savings = cost_saved * 260  # 260 dias operacionais/ano
        co2_saved = sol_base.estimated_co2_kg - best_sol.estimated_co2_kg

        k1, k2, k3, k4 = st.columns(4)
        k1.metric(
            "Distância Otimizada",
            f"{best_sol.total_distance_km:.2f} km",
            delta=f"-{km_saved:.2f} km (-{km_saved_pct:.1f}% vs. Empírico)",
            delta_color="inverse",
        )
        k2.metric(
            "Custo Diário Total",
            f"R$ {best_sol.total_cost:,.2f}",
            delta=f"-R$ {cost_saved:,.2f}/dia (-{cost_saved_pct:.1f}%)",
            delta_color="inverse",
        )
        k3.metric(
            "Economia Anual Projetada (260d)",
            f"R$ {annual_savings:,.2f}",
            delta=f"-{co2_saved:.1f} kg CO₂/dia evitados",
            delta_color="normal",
        )
        k4.metric(
            "Ocupação Média da Frota",
            f"{best_sol.avg_utilization_pct:.1f}%",
            delta=f"{best_sol.vehicles_used}/{active_prob.max_vehicles} veículos | {best_sol.solve_time_ms:.1f} ms",
            delta_color="off",
        )

        map_mode = st.radio(
            "Visualização do Mapa:",
            options=[
                "Solução Otimizada (PO)",
                "Lado a Lado: Antes (Empírico) vs. Depois (Otimizado PO)",
                "Apenas Despacho Empírico (Sem PO)",
            ],
            horizontal=True,
        )

        if map_mode == "Solução Otimizada (PO)":
            st.plotly_chart(
                _plot_routes_map(active_prob, best_sol, f"Rotas Otimizadas — {best_sol.method_name}", offline_map),
                width="stretch",
            )
        elif map_mode == "Apenas Despacho Empírico (Sem PO)":
            st.plotly_chart(
                _plot_routes_map(active_prob, sol_base, "Despacho Empírico (Ordem de Pedido — Sem PO)", offline_map),
                width="stretch",
            )
        else:
            mc1, mc2 = st.columns(2)
            with mc1:
                st.plotly_chart(
                    _plot_routes_map(
                        active_prob,
                        sol_base,
                        f"❌ Antes (Sem PO): {sol_base.total_distance_km:.1f} km | R$ {sol_base.total_cost:,.2f}",
                        offline_map,
                    ),
                    width="stretch",
                )
            with mc2:
                st.plotly_chart(
                    _plot_routes_map(
                        active_prob,
                        best_sol,
                        f"✅ Depois (Com PO): {best_sol.total_distance_km:.1f} km | R$ {best_sol.total_cost:,.2f}",
                        offline_map,
                    ),
                    width="stretch",
                )

        st.subheader("📋 Manifesto Detalhado de Roteirização por Veículo")
        nodes = active_prob.all_nodes
        manifest_rows = []
        for r in best_sol.routes:
            seq_str = "CD ➔ " + " ➔ ".join(
                f"{nodes[i].code} ({nodes[i].neighborhood})" for i in r.customer_indices
            ) + " ➔ CD"
            manifest_rows.append(
                {
                    "Veículo": f"Veículo {r.vehicle_id}",
                    "Nº Entregas": len(r.customer_indices),
                    "Sequência Ótima de Visita": seq_str,
                    "Carga Total (kg)": f"{r.total_load_kg:.0f} / {veh_cap:.0f} kg",
                    "Ocupação (%)": f"{r.capacity_pct:.1f}%",
                    "Distância (km)": round(r.distance_km, 2),
                    "Tempo Est. (min)": round(r.duration_min, 0),
                    "Custo Total (R$)": f"R$ {r.total_cost:,.2f}",
                }
            )
        st.dataframe(pd.DataFrame(manifest_rows), width="stretch", hide_index=True)

    # =========================================================================
    # ABA 2: COMPARATIVO DE ALGORITMOS & GRÁFICOS DA FROTA
    # =========================================================================
    with tabs[1]:
        st.subheader("Comparativo entre Despacho Manual, Heurística e Otimização Exata")
        all_sols = [sol_base, sol_cw] + ([sol_exact] if sol_exact is not None else [])

        comp_df = pd.DataFrame(
            [
                {
                    "Método": s.method_name,
                    "Garantia de Otimalidade": "Ótimo Global Provado ★" if s.is_exact_optimal else "Heurística / Empírico",
                    "Veículos Usados": f"{s.vehicles_used} (limite: {max_veh})",
                    "Viável na Frota?": "✅ Sim" if s.feasible else "⚠️ Excede Frota",
                    "Distância Total (km)": round(s.total_distance_km, 2),
                    "Custo Variável (R$)": round(s.total_variable_cost, 2),
                    "Custo Fixo Frota (R$)": round(s.total_fixed_cost, 2),
                    "Custo Total (R$)": round(s.total_cost, 2),
                    "Ocupação Média (%)": f"{s.avg_utilization_pct:.1f}%",
                    "Tempo CPU (ms)": round(s.solve_time_ms, 2),
                }
                for s in all_sols
            ]
        )
        st.dataframe(comp_df, width="stretch", hide_index=True)

        if sol_exact is None and len(active_prob.customers) > 14:
            st.caption(
                f"ℹ️ O cenário atual possui **{len(active_prob.customers)} clientes** ($2^{{{len(active_prob.customers)}}} = {2**len(active_prob.customers):,}$ subconjuntos). "
                "Para instâncias acima de 14 clientes, o sistema utiliza automaticamente **Clarke & Wright + Busca Local 2-Opt/Relocate**, "
                "demonstrando na prática por que heurísticas polinomiais são essenciais em problemas NP-Difíceis de grande escala!"
            )

        g1, g2 = st.columns(2)
        with g1:
            fig_comp = go.Figure(
                data=[
                    go.Bar(
                        name="Distância Total (km)",
                        x=[s.method_name.split("(")[0].strip() for s in all_sols],
                        y=[s.total_distance_km for s in all_sols],
                        text=[f"{s.total_distance_km:.1f} km" for s in all_sols],
                        textposition="auto",
                        marker_color=["#94a3b8", "#3b82f6", "#10b981"][: len(all_sols)],
                    )
                ]
            )
            fig_comp.update_layout(
                title="Redução da Quilometragem Total por Método",
                yaxis_title="Quilômetros (km)",
                height=370,
            )
            st.plotly_chart(fig_comp, width="stretch")

        with g2:
            fig_load = go.Figure(
                data=[
                    go.Bar(
                        x=[f"Veículo {r.vehicle_id}" for r in best_sol.routes],
                        y=[r.total_load_kg for r in best_sol.routes],
                        text=[f"{r.total_load_kg:.0f} kg ({r.capacity_pct:.0f}%)" for r in best_sol.routes],
                        textposition="auto",
                        marker_color=[ROUTE_COLORS[i % len(ROUTE_COLORS)] for i in range(len(best_sol.routes))],
                    )
                ]
            )
            fig_load.add_hline(
                y=veh_cap,
                line_dash="dash",
                line_color="#dc2626",
                annotation_text=f"Capacidade Máx. Q = {veh_cap:g} kg",
            )
            fig_load.update_layout(
                title="Balanceamento de Carga nos Veículos (Solução Otimizada)",
                yaxis_title="Carga Alocada (kg)",
                yaxis=dict(range=[0, veh_cap * 1.18]),
                height=370,
            )
            st.plotly_chart(fig_load, width="stretch")

    # =========================================================================
    # ABA 3: PASSO A PASSO CLARKE & WRIGHT E MATRIZ DE DISTÂNCIAS
    # =========================================================================
    with tabs[2]:
        st.subheader("1. Algoritmo das Economias de Clarke & Wright (1964) — Passo a Passo")
        st.markdown(
            r"""
            Em vez de atender dois clientes $i$ e $j$ em viagens separadas $(0 \to i \to 0)$ e $(0 \to j \to 0)$,
            uni-los em uma mesma rota $(0 \to \dots \to i \to j \to \dots \to 0)$ gera uma **economia de distância** dada por:
            $$s_{ij} = d_{0i} + d_{0j} - d_{ij}$$
            Abaixo estão os maiores ganhos avaliados pelo código em ordem decrescente e o motivo de aceite ou rejeição:
            """
        )

        if sol_cw.savings_log:
            sav_df = pd.DataFrame(
                [
                    {
                        "Ordem": stp.rank,
                        "Par (i, j)": f"{stp.node_i} ↔ {stp.node_j}",
                        "d(CD, i) [km]": round(stp.dist_0i, 2),
                        "d(CD, j) [km]": round(stp.dist_0j, 2),
                        "d(i, j) [km]": round(stp.dist_ij, 2),
                        "Economia s_ij (km)": round(stp.saving_km, 2),
                        "Status": "✅ Aceito" if stp.accepted else "❌ Rejeitado",
                        "Justificativa Algorítmica": stp.decision_note,
                    }
                    for stp in sol_cw.savings_log
                ]
            )
            st.dataframe(sav_df, width="stretch", hide_index=True)

        st.subheader("2. Matriz de Distâncias Viárias Estimadas D(i, j) [km]")
        labels = [nd.code for nd in active_prob.all_nodes]
        fig_heat = go.Figure(
            data=go.Heatmap(
                z=[[round(val, 2) for val in row] for row in dist_mat],
                x=labels,
                y=labels,
                colorscale="Blues",
                text=[[f"{val:.1f}" for val in row] for row in dist_mat],
                texttemplate="%{text}",
                hovertemplate="De %{y} para %{x}: %{z:.2f} km<extra></extra>",
            )
        )
        fig_heat.update_layout(height=480, title="Matriz Simétrica de Distâncias Rodoviárias (Haversine × Fator Urbano)")
        st.plotly_chart(fig_heat, width="stretch")

    # =========================================================================
    # ABA 4: MODELAGEM MATEMÁTICA FORMAL (PARA OS SLIDES)
    # =========================================================================
    with tabs[3]:
        st.subheader("Formulação Matemática do CVRP (Programação Linear Inteira Mista)")
        st.markdown(
            "Esta é a modelagem formal da Pesquisa Operacional que fundamenta a arquitetura do software "
            "(formulação de fluxo de três índices com restrições de capacidade **MTZ — Miller-Tucker-Zemlin** "
            "e formulação equivalente de **Particionamento de Conjuntos**):"
        )

        st.latex(
            r"""
            \begin{aligned}
            \min \quad Z &= \sum_{k \in K} F \cdot \sum_{j \in N} x_{0jk} \;+\; \sum_{k \in K} \sum_{i \in V} \sum_{\substack{j \in V \\ j \neq i}} c \cdot d_{ij} \, x_{ijk} \\[6pt]
            \text{sujeito a:} \quad
            &\sum_{k \in K} \sum_{\substack{i \in V \\ i \neq j}} x_{ijk} = 1 && \forall j \in N \quad \text{(Cada cliente é atendido exatamente 1 vez)} \\
            &\sum_{\substack{i \in V \\ i \neq h}} x_{ihk} - \sum_{\substack{j \in V \\ j \neq h}} x_{hjk} = 0 && \forall h \in V, \, \forall k \in K \quad \text{(Conservação de fluxo no nó)} \\
            &\sum_{j \in N} x_{0jk} \le 1 && \forall k \in K \quad \text{(Cada veículo faz no máximo 1 viagem)} \\
            &u_i - u_j + Q \, x_{ijk} \le Q - q_j && \forall i, j \in N \, (i \neq j), \, \forall k \in K \quad \text{(Eliminação de subciclos e capacidade MTZ)} \\
            &q_i \le u_i \le Q && \forall i \in N \quad \text{(Limites de carga acumulada)} \\
            &x_{ijk} \in \{0, 1\} && \forall i, j \in V, \, \forall k \in K
            \end{aligned}
            """
        )

        col_m1, col_m2 = st.columns(2)
        with col_m1:
            st.markdown(
                """
                **Conjuntos e Parâmetros do Modelo:**
                - $V = \\{0, 1, \\dots, n\\}$: Conjunto de vértices ($0$ = Centro de Distribuição, $N = \\{1,\\dots,n\\}$ = Clientes).
                - $K = \\{1, \\dots, m\\}$: Frota disponível de veículos homogêneos.
                - $d_{ij}$: Distância viária entre os pontos $i$ e $j$ (km).
                - $c$: Custo operacional variável por quilômetro rodado (R\\$/km).
                - $F$: Custo fixo diário de ativação de cada veículo (R\\$).
                - $q_i$: Demanda de carga do cliente $i \\in N$ (kg).
                - $Q$: Capacidade máxima de carga de cada veículo (kg).
                """
            )
        with col_m2:
            st.markdown(
                """
                **Por que combinamos Heurística + Branch-and-Bound Exato no código?**
                - O CVRP pertence à classe **NP-Difícil** (generaliza o Problema do Caixeiro Viajante *TSP* e o *Bin Packing*).
                - Para **até 14 clientes**, nosso módulo `solve_exact_cvrp()` resolve de forma **100% exata** via *Programação Dinâmica de Held-Karp* nos subconjuntos viáveis acoplada a *Branch-and-Bound* sobre o modelo de Particionamento de Conjuntos.
                - Para **instâncias maiores** (ex.: 18+ pontos em SP), `solve_clarke_wright_2opt()` entrega soluções de alta qualidade em **menos de 2 milissegundos**, unindo a construtiva de Clarke & Wright com refinamento local *2-Opt*, *Relocate* e *Swap*.
                """
            )


if __name__ == "__main__":
    main()
