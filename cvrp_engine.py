"""
Motor de Pesquisa Operacional para o Problema de Roteirização de Veículos Capacitados (CVRP).

Estrutura algorítmica que dá origem ao código:
1. Grafo completo G = (V, A) com distâncias geodésicas de Haversine corrigidas por fator viário urbano.
2. Baseline Empírico (agrupamento sequencial por ordem de pedido) para comparação Antes vs. Depois da PO.
3. Heurística Construtiva Clássica: Algoritmo das Economias de Clarke & Wright (1964) com log passo a passo.
4. Heurística de Refinamento (Busca Local): 2-Opt Intra-Rota + Relocate/Swap Inter-Rotas.
5. Solver Exato Global (para até 15 clientes): Programação Dinâmica de Held-Karp (TSP nos subconjuntos viáveis)
   combinada com Branch-and-Bound de Particionamento de Conjuntos (Balinski & Quandt).
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import time
from typing import Dict, List, Optional, Tuple


@dataclass
class LocationNode:
    """Representa o Centro de Distribuição (id=0) ou um Cliente (id>=1)."""
    idx: int
    code: str
    name: str
    neighborhood: str
    lat: float
    lon: float
    demand_kg: float = 0.0


@dataclass
class CVRPProblem:
    """Instância completa do Problema de Roteirização de Veículos Capacitados (CVRP)."""
    title: str
    city: str
    depot: LocationNode
    customers: List[LocationNode]
    vehicle_capacity_kg: float
    max_vehicles: int
    cost_per_km: float = 4.20
    fixed_cost_per_vehicle: float = 120.0
    road_circuity_factor: float = 1.28
    avg_speed_kmh: float = 30.0
    description: str = ""

    @property
    def all_nodes(self) -> List[LocationNode]:
        return [self.depot] + self.customers


@dataclass
class VehicleRoute:
    """Rota detalhada atribuída a um veículo da frota."""
    vehicle_id: int
    customer_indices: List[int]  # Índices em all_nodes (1..n) na sequência de visita
    total_load_kg: float
    capacity_pct: float
    distance_km: float
    duration_min: float
    variable_cost: float
    fixed_cost: float
    total_cost: float


@dataclass
class SavingsStep:
    """Registro passo a passo da avaliação de economias de Clarke & Wright."""
    rank: int
    node_i: str
    node_j: str
    dist_0i: float
    dist_0j: float
    dist_ij: float
    saving_km: float
    merged_load_kg: float
    accepted: bool
    decision_note: str


@dataclass
class CVRPSolution:
    """Resultado consolidado de um método de resolução do CVRP."""
    method_name: str
    is_exact_optimal: bool
    feasible: bool
    message: str
    routes: List[VehicleRoute]
    total_distance_km: float
    total_variable_cost: float
    total_fixed_cost: float
    total_cost: float
    vehicles_used: int
    avg_utilization_pct: float
    estimated_co2_kg: float
    solve_time_ms: float
    savings_log: List[SavingsStep] = field(default_factory=list)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float, circuity: float = 1.28) -> float:
    """Calcula a distância rodoviária estimada entre dois pontos geográficos (km)."""
    r_earth = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return r_earth * c * circuity


def compute_distance_matrix(problem: CVRPProblem) -> List[List[float]]:
    """Gera a matriz simétrica D (n+1 x n+1) de distâncias entre CD (0) e clientes (1..n)."""
    nodes = problem.all_nodes
    size = len(nodes)
    dist = [[0.0] * size for _ in range(size)]
    for i in range(size):
        for j in range(i + 1, size):
            d = haversine_km(
                nodes[i].lat,
                nodes[i].lon,
                nodes[j].lat,
                nodes[j].lon,
                problem.road_circuity_factor,
            )
            dist[i][j] = d
            dist[j][i] = d
    return dist


def _route_distance(seq: List[int], dist: List[List[float]]) -> float:
    """Calcula a distância total de um roteiro 0 -> seq[0] -> ... -> seq[-1] -> 0."""
    if not seq:
        return 0.0
    total = dist[0][seq[0]] + dist[seq[-1]][0]
    for k in range(len(seq) - 1):
        total += dist[seq[k]][seq[k + 1]]
    return total


def _two_opt_single_route(seq: List[int], dist: List[List[float]]) -> List[int]:
    """Refinamento de Busca Local 2-Opt: remove cruzamentos invertendo sub-segmentos da rota."""
    if len(seq) < 3:
        return list(seq)

    best = list(seq)
    best_dist = _route_distance(best, dist)
    improved = True

    while improved:
        improved = False
        n = len(best)
        for i in range(n - 1):
            for j in range(i + 1, n):
                candidate = best[:i] + list(reversed(best[i : j + 1])) + best[j + 1 :]
                cand_dist = _route_distance(candidate, dist)
                if cand_dist < best_dist - 1e-7:
                    best = candidate
                    best_dist = cand_dist
                    improved = True
    return best


def _inter_route_local_search(
    routes: List[List[int]],
    demands: List[float],
    capacity: float,
    dist: List[List[float]],
) -> List[List[int]]:
    """
    Busca Local Inter-Rotas: testa movimentos de Relocate (mover 1 cliente para outra rota)
    e Swap (trocar 1 cliente entre duas rotas) respeitando a capacidade Q.
    """
    routes = [ _two_opt_single_route(r, dist) for r in routes if r ]
    loads = [ sum(demands[u] for u in r) for r in routes ]

    improved = True
    while improved:
        improved = False

        # 1. Operador Relocate: move cliente u da rota r1 para a melhor posição da rota r2
        for r1 in range(len(routes)):
            for pos1 in range(len(routes[r1])):
                u = routes[r1][pos1]
                dem_u = demands[u]
                old_r1 = routes[r1]
                new_r1 = old_r1[:pos1] + old_r1[pos1 + 1 :]
                cost_r1_before = _route_distance(old_r1, dist)
                cost_r1_after = _route_distance(new_r1, dist)

                for r2 in range(len(routes)):
                    if r1 == r2 or loads[r2] + dem_u > capacity + 1e-7:
                        continue
                    cost_r2_before = _route_distance(routes[r2], dist)
                    best_pos2 = None
                    best_new_r2 = None
                    best_delta = -1e-6

                    for pos2 in range(len(routes[r2]) + 1):
                        cand_r2 = routes[r2][:pos2] + [u] + routes[r2][pos2:]
                        delta = (cost_r1_after + _route_distance(cand_r2, dist)) - (
                            cost_r1_before + cost_r2_before
                        )
                        if delta < best_delta:
                            best_delta = delta
                            best_pos2 = pos2
                            best_new_r2 = cand_r2

                    if best_pos2 is not None and best_new_r2 is not None:
                        routes[r1] = _two_opt_single_route(new_r1, dist)
                        routes[r2] = _two_opt_single_route(best_new_r2, dist)
                        loads[r1] -= dem_u
                        loads[r2] += dem_u
                        routes = [r for r in routes if r]
                        loads = [sum(demands[x] for x in r) for r in routes]
                        improved = True
                        break
                if improved:
                    break
            if improved:
                break

        if improved:
            continue

        # 2. Operador Swap 1-1 entre rotas distintas
        for r1 in range(len(routes)):
            for r2 in range(r1 + 1, len(routes)):
                base_cost = _route_distance(routes[r1], dist) + _route_distance(routes[r2], dist)
                for p1, u in enumerate(routes[r1]):
                    for p2, v in enumerate(routes[r2]):
                        new_load1 = loads[r1] - demands[u] + demands[v]
                        new_load2 = loads[r2] - demands[v] + demands[u]
                        if new_load1 > capacity + 1e-7 or new_load2 > capacity + 1e-7:
                            continue
                        cand1 = routes[r1][:p1] + [v] + routes[r1][p1 + 1 :]
                        cand2 = routes[r2][:p2] + [u] + routes[r2][p2 + 1 :]
                        new_cost = _route_distance(cand1, dist) + _route_distance(cand2, dist)
                        if new_cost < base_cost - 1e-6:
                            routes[r1] = _two_opt_single_route(cand1, dist)
                            routes[r2] = _two_opt_single_route(cand2, dist)
                            loads[r1] = new_load1
                            loads[r2] = new_load2
                            improved = True
                            break
                    if improved:
                        break
                if improved:
                    break
            if improved:
                break

    return routes


def _build_solution_object(
    problem: CVRPProblem,
    raw_routes: List[List[int]],
    dist: List[List[float]],
    method_name: str,
    is_exact: bool,
    elapsed_ms: float,
    savings_log: Optional[List[SavingsStep]] = None,
) -> CVRPSolution:
    nodes = problem.all_nodes
    cap = problem.vehicle_capacity_kg

    # Ordena rotas por maior carga para numeração consistente (Veículo 1, 2, ...)
    raw_routes = [r for r in raw_routes if r]
    raw_routes.sort(key=lambda r: -sum(nodes[idx].demand_kg for idx in r))

    built_routes: List[VehicleRoute] = []
    for v_idx, seq in enumerate(raw_routes, start=1):
        load = sum(nodes[i].demand_kg for i in seq)
        d_km = _route_distance(seq, dist)
        # Tempo = deslocamento + 12 min médios de descarga por cliente
        dur_min = (d_km / max(problem.avg_speed_kmh, 5.0)) * 60.0 + 12.0 * len(seq)
        v_cost = d_km * problem.cost_per_km
        f_cost = problem.fixed_cost_per_vehicle
        built_routes.append(
            VehicleRoute(
                vehicle_id=v_idx,
                customer_indices=seq,
                total_load_kg=load,
                capacity_pct=(load / cap) * 100.0 if cap > 0 else 0.0,
                distance_km=d_km,
                duration_min=dur_min,
                variable_cost=v_cost,
                fixed_cost=f_cost,
                total_cost=v_cost + f_cost,
            )
        )

    tot_dist = sum(r.distance_km for r in built_routes)
    tot_var = sum(r.variable_cost for r in built_routes)
    tot_fix = sum(r.fixed_cost for r in built_routes)
    n_used = len(built_routes)
    avg_util = (
        sum(r.capacity_pct for r in built_routes) / n_used if n_used > 0 else 0.0
    )
    # Emissão média VUC diesel urbano ~ 0.74 kg CO2 / km
    co2_kg = tot_dist * 0.74

    feasible = n_used <= problem.max_vehicles and all(
        r.total_load_kg <= cap + 1e-6 for r in built_routes
    )
    if feasible:
        msg = (
            f"{method_name}: {n_used} veículo(s) utilizado(s) de {problem.max_vehicles} disponíveis | "
            f"Distância Total = {tot_dist:.2f} km | Custo Total = R$ {tot_var + tot_fix:,.2f}"
        )
    else:
        msg = (
            f"Atenção: foram necessários {n_used} veículos para respeitar a capacidade de {cap:g} kg "
            f"(frota configurada: {problem.max_vehicles} veículos). Aumente o nº de veículos ou a capacidade!"
        )

    return CVRPSolution(
        method_name=method_name,
        is_exact_optimal=is_exact and feasible,
        feasible=feasible,
        message=msg,
        routes=built_routes,
        total_distance_km=tot_dist,
        total_variable_cost=tot_var,
        total_fixed_cost=tot_fix,
        total_cost=tot_var + tot_fix,
        vehicles_used=n_used,
        avg_utilization_pct=avg_util,
        estimated_co2_kg=co2_kg,
        solve_time_ms=elapsed_ms,
        savings_log=savings_log or [],
    )


def solve_baseline_empirical(problem: CVRPProblem, dist: Optional[List[List[float]]] = None) -> CVRPSolution:
    """
    Simula o despacho empírico tradicional (sem Pesquisa Operacional):
    Aloca os pedidos sequencialmente na ordem de cadastro até atingir a capacidade Q do veículo.
    """
    t0 = time.perf_counter()
    if dist is None:
        dist = compute_distance_matrix(problem)

    cap = problem.vehicle_capacity_kg
    routes: List[List[int]] = []
    cur_route: List[int] = []
    cur_load = 0.0

    for cust in problem.customers:
        if cur_route and cur_load + cust.demand_kg > cap + 1e-7:
            routes.append(cur_route)
            cur_route = [cust.idx]
            cur_load = cust.demand_kg
        else:
            cur_route.append(cust.idx)
            cur_load += cust.demand_kg

    if cur_route:
        routes.append(cur_route)

    elapsed = (time.perf_counter() - t0) * 1000.0
    return _build_solution_object(
        problem=problem,
        raw_routes=routes,
        dist=dist,
        method_name="Despacho Empírico (Sem PO — Ordem de Pedido)",
        is_exact=False,
        elapsed_ms=elapsed,
    )


def solve_clarke_wright_2opt(problem: CVRPProblem, dist: Optional[List[List[float]]] = None) -> CVRPSolution:
    """
    Resolve o CVRP combinando:
    1. Heurística das Economias Paralela de Clarke & Wright (1964): s_ij = d_0i + d_0j - d_ij
    2. Refinamento 2-Opt Intra-Rota + Relocate/Swap Inter-Rotas.
    """
    t0 = time.perf_counter()
    if dist is None:
        dist = compute_distance_matrix(problem)

    nodes = problem.all_nodes
    n_cust = len(problem.customers)
    cap = problem.vehicle_capacity_kg
    demands = [nd.demand_kg for nd in nodes]

    # Passo 1: Inicialmente cada cliente i possui uma rota individual [i]
    routes: Dict[int, List[int]] = {i: [i] for i in range(1, n_cust + 1)}
    route_loads: Dict[int, float] = {i: demands[i] for i in range(1, n_cust + 1)}
    cust_to_route: Dict[int, int] = {i: i for i in range(1, n_cust + 1)}

    # Passo 2: Calcula economias s_ij = d(0,i) + d(0,j) - d(i,j) para todo par i < j
    savings_pairs: List[Tuple[float, int, int]] = []
    for i in range(1, n_cust + 1):
        for j in range(i + 1, n_cust + 1):
            s_ij = dist[0][i] + dist[0][j] - dist[i][j]
            savings_pairs.append((s_ij, i, j))

    # Ordena economias da maior para a menor
    savings_pairs.sort(key=lambda x: -x[0])

    savings_log: List[SavingsStep] = []

    # Passo 3: Fusão gulosa respeitando extremos de rota e capacidade Q
    for rank, (s_val, i, j) in enumerate(savings_pairs, start=1):
        r_i = cust_to_route[i]
        r_j = cust_to_route[j]

        if r_i == r_j:
            if rank <= 35:
                savings_log.append(
                    SavingsStep(
                        rank=rank,
                        node_i=nodes[i].code,
                        node_j=nodes[j].code,
                        dist_0i=dist[0][i],
                        dist_0j=dist[0][j],
                        dist_ij=dist[i][j],
                        saving_km=s_val,
                        merged_load_kg=route_loads[r_i],
                        accepted=False,
                        decision_note="Rejeitado: já estão na mesma rota",
                    )
                )
            continue

        seq_i = routes[r_i]
        seq_j = routes[r_j]
        combined_load = route_loads[r_i] + route_loads[r_j]

        if combined_load > cap + 1e-7:
            if rank <= 35:
                savings_log.append(
                    SavingsStep(
                        rank=rank,
                        node_i=nodes[i].code,
                        node_j=nodes[j].code,
                        dist_0i=dist[0][i],
                        dist_0j=dist[0][j],
                        dist_ij=dist[i][j],
                        saving_km=s_val,
                        merged_load_kg=combined_load,
                        accepted=False,
                        decision_note=f"Rejeitado: carga {combined_load:g} kg > cap. {cap:g} kg",
                    )
                )
            continue

        # Verifica se i e j são extremos (conectados diretamente ao depósito 0) nas suas rotas
        i_is_start = seq_i[0] == i
        i_is_end = seq_i[-1] == i
        j_is_start = seq_j[0] == j
        j_is_end = seq_j[-1] == j

        merged_seq: Optional[List[int]] = None
        if i_is_end and j_is_start:
            merged_seq = seq_i + seq_j
        elif j_is_end and i_is_start:
            merged_seq = seq_j + seq_i
        elif i_is_start and j_is_start:
            merged_seq = list(reversed(seq_i)) + seq_j
        elif i_is_end and j_is_end:
            merged_seq = seq_i + list(reversed(seq_j))

        if merged_seq is not None:
            routes[r_i] = merged_seq
            route_loads[r_i] = combined_load
            for u in seq_j:
                cust_to_route[u] = r_i
            del routes[r_j]
            del route_loads[r_j]

            if rank <= 35:
                savings_log.append(
                    SavingsStep(
                        rank=rank,
                        node_i=nodes[i].code,
                        node_j=nodes[j].code,
                        dist_0i=dist[0][i],
                        dist_0j=dist[0][j],
                        dist_ij=dist[i][j],
                        saving_km=s_val,
                        merged_load_kg=combined_load,
                        accepted=True,
                        decision_note=f"Aceito! Rotas unidas ({combined_load:g}/{cap:g} kg)",
                    )
                )
        else:
            if rank <= 35:
                savings_log.append(
                    SavingsStep(
                        rank=rank,
                        node_i=nodes[i].code,
                        node_j=nodes[j].code,
                        dist_0i=dist[0][i],
                        dist_0j=dist[0][j],
                        dist_ij=dist[i][j],
                        saving_km=s_val,
                        merged_load_kg=combined_load,
                        accepted=False,
                        decision_note="Rejeitado: nó interno (não adjacente ao CD)",
                    )
                )

    # Passo 4: Refinamento por Busca Local (2-Opt + Relocate/Swap)
    refined_routes = _inter_route_local_search(list(routes.values()), demands, cap, dist)

    elapsed = (time.perf_counter() - t0) * 1000.0
    return _build_solution_object(
        problem=problem,
        raw_routes=refined_routes,
        dist=dist,
        method_name="Clarke & Wright + Busca Local 2-Opt",
        is_exact=False,
        elapsed_ms=elapsed,
        savings_log=savings_log,
    )


def _held_karp_exact_tsp(subset_nodes: List[int], dist: List[List[float]]) -> Tuple[float, List[int]]:
    """
    Programação Dinâmica Exata de Held-Karp para encontrar o ciclo ótimo
    0 -> ... -> 0 cobrindo exatamente os clientes em `subset_nodes`.
    """
    k = len(subset_nodes)
    if k == 0:
        return 0.0, []
    if k == 1:
        u = subset_nodes[0]
        return 2.0 * dist[0][u], [u]
    if k == 2:
        u, v = subset_nodes[0], subset_nodes[1]
        return dist[0][u] + dist[u][v] + dist[v][0], [u, v]

    full_mask = (1 << k) - 1
    # dp[(mask, last_idx)] = (min_cost, prev_idx)
    dp: Dict[Tuple[int, int], Tuple[float, int]] = {}
    for i in range(k):
        dp[(1 << i, i)] = (dist[0][subset_nodes[i]], -1)

    for mask in range(1, full_mask + 1):
        if mask & (mask - 1) == 0:
            continue  # Máscaras de 1 bit já inicializadas
        for last in range(k):
            if not (mask & (1 << last)):
                continue
            prev_mask = mask ^ (1 << last)
            u_last = subset_nodes[last]
            best_c = math.inf
            best_prev = -1
            for prev in range(k):
                if prev_mask & (1 << prev):
                    cand_c = dp[(prev_mask, prev)][0] + dist[subset_nodes[prev]][u_last]
                    if cand_c < best_c:
                        best_c = cand_c
                        best_prev = prev
            dp[(mask, last)] = (best_c, best_prev)

    best_total = math.inf
    best_end = -1
    for last in range(k):
        tot = dp[(full_mask, last)][0] + dist[subset_nodes[last]][0]
        if tot < best_total:
            best_total = tot
            best_end = last

    # Reconstrói sequência ótima
    seq_rev: List[int] = []
    cur_mask = full_mask
    cur_idx = best_end
    while cur_idx != -1:
        seq_rev.append(subset_nodes[cur_idx])
        _, prev_idx = dp[(cur_mask, cur_idx)]
        cur_mask ^= 1 << cur_idx
        cur_idx = prev_idx

    seq_rev.reverse()
    return best_total, seq_rev


def solve_exact_cvrp(
    problem: CVRPProblem,
    dist: Optional[List[List[float]]] = None,
    heuristic_upper_bound: Optional[CVRPSolution] = None,
) -> Optional[CVRPSolution]:
    """
    Solver Exato Global para instâncias de até 14 clientes:
    1. Enumera todos os subconjuntos viáveis S <= Q e resolve cada um exatamente por Held-Karp (PD).
    2. Executa Branch-and-Bound sobre o Problema de Particionamento de Conjuntos (Set Partitioning)
       minimizando o Custo Total (Fixo + Variável por km) sujeito ao limite de K veículos.
    """
    n = len(problem.customers)
    if n > 14 or n == 0:
        return None

    t0 = time.perf_counter()
    if dist is None:
        dist = compute_distance_matrix(problem)

    nodes = problem.all_nodes
    cap = problem.vehicle_capacity_kg
    demands = [nodes[i].demand_kg for i in range(1, n + 1)]
    total_demand = sum(demands)

    if any(d > cap + 1e-7 for d in demands) or total_demand > cap * problem.max_vehicles + 1e-7:
        return None

    # 1. Pré-computa custo exato TSP para todos os subconjuntos de clientes com carga <= Q
    # Agrupa rotas viáveis pelo menor bit ativo (first_bit) para evitar permutações simétricas de veículos!
    routes_by_anchor: List[List[Tuple[int, float, float, List[int]]]] = [[] for _ in range(n)]

    for mask in range(1, 1 << n):
        load = 0.0
        subset: List[int] = []
        for bit in range(n):
            if mask & (1 << bit):
                load += demands[bit]
                if load > cap + 1e-7:
                    break
                subset.append(bit + 1)
        else:
            d_km, opt_seq = _held_karp_exact_tsp(subset, dist)
            route_cost = problem.fixed_cost_per_vehicle + d_km * problem.cost_per_km
            lowest_bit = (mask & -mask).bit_length() - 1
            routes_by_anchor[lowest_bit].append((mask, route_cost, load, opt_seq))

    # Ordena candidatos de cada âncora por menor custo por kg atendido (acelera poda B&B!)
    for bit in range(n):
        routes_by_anchor[bit].sort(key=lambda item: item[1] / max(item[2], 1.0))

    # Cota superior inicial (Incumbent) vinda da heurística Clarke-Wright + 2-Opt
    best_cost = math.inf
    best_seqs: Optional[List[List[int]]] = None
    if heuristic_upper_bound is not None and heuristic_upper_bound.feasible:
        best_cost = heuristic_upper_bound.total_cost + 1e-7
        best_seqs = [list(r.customer_indices) for r in heuristic_upper_bound.routes]

    full_mask = (1 << n) - 1

    # Cota inferior rápida para cada nó: metade das duas menores arestas incidentes * custo_km
    min_half_edge = [0.0] * n
    for bit in range(n):
        u = bit + 1
        incident = sorted(dist[u][v] for v in range(n + 1) if v != u)
        min_half_edge[bit] = 0.5 * (incident[0] + incident[1]) * problem.cost_per_km

    def branch_and_bound(
        covered_mask: int,
        vehicles_used: int,
        current_cost: float,
        rem_demand: float,
        chosen_seqs: List[List[int]],
    ) -> None:
        nonlocal best_cost, best_seqs

        if covered_mask == full_mask:
            if current_cost < best_cost - 1e-7:
                best_cost = current_cost
                best_seqs = [list(s) for s in chosen_seqs]
            return

        rem_vehicles_allowed = problem.max_vehicles - vehicles_used
        if rem_vehicles_allowed <= 0:
            return

        # Poda por capacidade residual da frota
        if rem_demand > rem_vehicles_allowed * cap + 1e-7:
            return

        # Poda por Lower Bound (mínimo de veículos restantes * custo fixo + arestas mínimas)
        min_more_vehicles = math.ceil((rem_demand - 1e-7) / cap) if cap > 0 else 1
        unvisited = full_mask ^ covered_mask
        edge_lb = 0.0
        tmp = unvisited
        while tmp:
            lsb = tmp & -tmp
            b_idx = lsb.bit_length() - 1
            edge_lb += min_half_edge[b_idx]
            tmp ^= lsb

        lb_total = current_cost + min_more_vehicles * problem.fixed_cost_per_vehicle + edge_lb
        if lb_total >= best_cost - 1e-6:
            return

        # Escolhe o primeiro cliente ainda não visitado (quebra total de simetria entre veículos)
        first_unvisited_bit = (unvisited & -unvisited).bit_length() - 1

        for r_mask, r_cost, r_load, r_seq in routes_by_anchor[first_unvisited_bit]:
            if r_mask & covered_mask:
                continue
            if current_cost + r_cost >= best_cost - 1e-6:
                continue
            chosen_seqs.append(r_seq)
            branch_and_bound(
                covered_mask | r_mask,
                vehicles_used + 1,
                current_cost + r_cost,
                rem_demand - r_load,
                chosen_seqs,
            )
            chosen_seqs.pop()

    branch_and_bound(0, 0, 0.0, total_demand, [])
    elapsed = (time.perf_counter() - t0) * 1000.0

    if best_seqs is None:
        return None

    return _build_solution_object(
        problem=problem,
        raw_routes=best_seqs,
        dist=dist,
        method_name="Otimização Exata Global (Set Partitioning + Held-Karp B&B)",
        is_exact=True,
        elapsed_ms=elapsed,
    )
