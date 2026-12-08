"""
Estudos de Caso Reais de Logística Urbana em Salto/SP e Região para Demonstração
e Apresentação do Problema de Roteirização de Veículos Capacitados (CVRP).
"""

from typing import Dict
from cvrp_engine import CVRPProblem, LocationNode


def get_preloaded_cvrp_cases() -> Dict[str, CVRPProblem]:
    return {
        "1. [Caso Principal - Slides] Distribuidora TietêBebidas — Salto/SP (12 Bairros, 3 VUCs)": CVRPProblem(
            title="Distribuidora TietêBebidas — Roteirização Urbana em Salto/SP",
            city="Salto - SP",
            vehicle_capacity_kg=1000.0,
            max_vehicles=3,
            cost_per_km=4.50,
            fixed_cost_per_vehicle=140.0,
            road_circuity_factor=1.32,
            avg_speed_kmh=28.0,
            description=(
                "Uma distribuidora localizada no Distrito Industrial do Lageado em Salto/SP precisa "
                "abastecer 12 comércios (supermercados, padarias e restaurantes) espalhados pelos bairros "
                "de Salto utilizando até 3 caminhões VUC (capacidade de 1.000 kg cada). Os pedidos chegam "
                "fora de ordem geográfica, gerando idas e vindas desnecessárias no despacho manual."
            ),
            depot=LocationNode(
                idx=0,
                code="CD",
                name="CD Distrito Industrial do Lageado",
                neighborhood="Distrito Industrial",
                lat=-23.1805,
                lon=-47.2902,
                demand_kg=0.0,
            ),
            # Cadastrados em ordem de chegada dos pedidos (alternando extremos Leste, Oeste e Sul de Salto)
            customers=[
                LocationNode(1, "C01", "Supermercado São Pedro", "São Pedro e São Paulo", -23.2070, -47.3084, 260.0),
                LocationNode(2, "C02", "Atacadinho Santa Cruz", "Jardim Santa Cruz", -23.2151, -47.2706, 290.0),
                LocationNode(3, "C03", "Empório Jardim Planalto", "Jardim Planalto", -23.1857, -47.2715, 210.0),
                LocationNode(4, "C04", "Padaria Nova Guaraú", "Guaraú", -23.2200, -47.3030, 240.0),
                LocationNode(5, "C05", "Restaurante das Nações", "Jardim das Nações", -23.1933, -47.2709, 230.0),
                LocationNode(6, "C06", "Mercado Av. Getúlio Vargas", "Jardim Celani", -23.1923, -47.3116, 220.0),
                LocationNode(7, "C07", "Mercearia Trabalhadores", "Jardim Marília", -23.2122, -47.2818, 200.0),
                LocationNode(8, "C08", "Hortifruti Monte Serrat", "CECAP", -23.1882, -47.2785, 190.0),
                LocationNode(9, "C09", "Choperia São José", "Salto de São José", -23.2147, -47.3110, 250.0),
                LocationNode(10, "C10", "Cantina Rua Nove de Julho", "Centro", -23.1996, -47.2931, 230.0),
                LocationNode(11, "C11", "Confeitaria Bela Vista", "Bela Vista", -23.1930, -47.2908, 180.0),
                LocationNode(12, "C12", "Bistrô Jardim Cidade", "Jardim Cidade", -23.1968, -47.2995, 250.0),
            ],
        ),
        "2. [Saúde Pública Municipal - 10 Pontos] Rede de Clínicas e UBSs — Prefeitura de Salto/SP": CVRPProblem(
            title="Logística da Saúde Municipal — Abastecimento de Clínicas e Hospital em Salto/SP",
            city="Salto - SP",
            vehicle_capacity_kg=750.0,
            max_vehicles=3,
            cost_per_km=4.20,
            fixed_cost_per_vehicle=130.0,
            road_circuity_factor=1.30,
            avg_speed_kmh=26.0,
            description=(
                "Aplicação em gestão pública em Salto/SP: distribuição semanal de insumos médicos e "
                "medicamentos partindo do Almoxarifado Central na Vila Nova para o Hospital Municipal "
                "e 9 Clínicas de Saúde nos bairros da cidade."
            ),
            depot=LocationNode(
                0, "CD", "Almoxarifado Central da Saúde", "Vila Nova", -23.2024, -47.2899, 0.0
            ),
            customers=[
                LocationNode(1, "U01", "Hospital Municipal Monte Serrat", "Jardim Celani", -23.1932, -47.3095, 240.0),
                LocationNode(2, "U02", "Clínica Saúde CECAP", "CECAP", -23.1885, -47.2780, 180.0),
                LocationNode(3, "U03", "Clínica Jardim Santa Cruz", "Jardim Santa Cruz", -23.2155, -47.2712, 210.0),
                LocationNode(4, "U04", "Clínica Salto de São José", "Salto de São José", -23.2142, -47.3102, 170.0),
                LocationNode(5, "U05", "Clínica Jardim das Nações", "Jardim das Nações", -23.1938, -47.2715, 200.0),
                LocationNode(6, "U06", "UBS Guaraú", "Guaraú", -23.2195, -47.3025, 160.0),
                LocationNode(7, "U07", "Clínica Bela Vista", "Bela Vista", -23.1925, -47.2905, 150.0),
                LocationNode(8, "U08", "Clínica Jardim Marília", "Jardim Marília", -23.2125, -47.2822, 190.0),
                LocationNode(9, "U09", "UBS São Pedro e São Paulo", "São Pedro e São Paulo", -23.2068, -47.3078, 175.0),
                LocationNode(10, "U10", "Ambulatório Centro", "Centro", -23.1992, -47.2935, 165.0),
            ],
        ),
        "3. [Escala Regional - 18 Pontos] E-Commerce Eixo SP-075 — Salto, Itu e Indaiatuba/SP": CVRPProblem(
            title="Expresso SP-075 — Entregas Last-Mile em Salto, Itu e Indaiatuba/SP (18 Clientes)",
            city="Região de Salto / Itu / Indaiatuba - SP",
            vehicle_capacity_kg=650.0,
            max_vehicles=4,
            cost_per_km=3.90,
            fixed_cost_per_vehicle=145.0,
            road_circuity_factor=1.28,
            avg_speed_kmh=38.0,
            description=(
                "Operação regional de e-commerce saindo de um Hub Logístico às margens da Rodovia "
                "Santos Dumont (SP-075) em Salto/SP para atender 18 lojistas distribuídos entre "
                "Salto, Itu e Indaiatuba com frota de 4 vans utilitárias."
            ),
            depot=LocationNode(
                0, "CD", "Hub Logístico SP-075 Salto", "Eixo Rod. Santos Dumont (Salto)", -23.1890, -47.2760, 0.0
            ),
            customers=[
                LocationNode(1, "R01", "Magazine Centro Salto", "Centro (Salto)", -23.1996, -47.2931, 130.0),
                LocationNode(2, "R02", "Shopping Plaza Itu", "Jardim Paraíso (Itu)", -23.2545, -47.2985, 155.0),
                LocationNode(3, "R03", "Polo Shopping Indaiatuba", "Jardim Tropical (Indaiatuba)", -23.1095, -47.2215, 160.0),
                LocationNode(4, "R04", "Loja São Pedro Salto", "São Pedro (Salto)", -23.2070, -47.3084, 115.0),
                LocationNode(5, "R05", "Comércio Cidade Nova Itu", "Cidade Nova / Pirapitingui (Itu)", -23.3080, -47.3260, 145.0),
                LocationNode(6, "R06", "Empório Parque Ecológico", "Jardim Esplanada (Indaiatuba)", -23.0915, -47.2110, 135.0),
                LocationNode(7, "R07", "Supermercado Nações Salto", "Jd. das Nações (Salto)", -23.1933, -47.2709, 125.0),
                LocationNode(8, "R08", "Galeria Centro Histórico Itu", "Centro (Itu)", -23.2642, -47.2992, 140.0),
                LocationNode(9, "R09", "Loja Centro Indaiatuba", "Centro (Indaiatuba)", -23.0880, -47.2180, 130.0),
                LocationNode(10, "R10", "Atacado Santa Cruz Salto", "Jd. Santa Cruz (Salto)", -23.2151, -47.2706, 140.0),
                LocationNode(11, "R11", "Autopeças Rancho Grande", "Rancho Grande (Itu)", -23.2430, -47.2890, 120.0),
                LocationNode(12, "R12", "Bazar Morada do Sol", "Morada do Sol (Indaiatuba)", -23.1220, -47.2430, 150.0),
                LocationNode(13, "R13", "Ferragens Guaraú Salto", "Guaraú (Salto)", -23.2200, -47.3030, 110.0),
                LocationNode(14, "R14", "Boutique Vila Nova Itu", "Vila Nova (Itu)", -23.2590, -47.2845, 105.0),
                LocationNode(15, "R15", "Casa Cecap Indaiatuba", "Cecap (Indaiatuba)", -23.0990, -47.2020, 120.0),
                LocationNode(16, "R16", "Papelaria Jd. Celani Salto", "Jd. Celani (Salto)", -23.1923, -47.3116, 95.0),
                LocationNode(17, "R17", "Eletro Jd. Marília Salto", "Jd. Marília (Salto)", -23.2122, -47.2818, 110.0),
                LocationNode(18, "R18", "Tech Itaici", "Itaici (Indaiatuba)", -23.1165, -47.1890, 115.0),
            ],
        ),
    }
