# 🚚 RotaOptima PO — Roteirização de Veículos Capacitados em Salto/SP (CVRP)

Software de otimização logística e apresentação desenvolvidos para a disciplina de **Pesquisa Operacional** (*Aplicações da Pesquisa Operacional — Desenvolvimento de Software de Otimização*).

---

## ✨ Destaques do Projeto

- **Mapeamento Real de Salto/SP e Região (OpenStreetMap + Modo Offline):** Plota os bairros de Salto/SP (Distrito Industrial do Lageado, Centro, Vila Nova, Bela Vista, Jardim Cidade, CECAP, Jardim Planalto, Jardim das Nações, Jardim Santa Cruz, Jardim Marília, Guaraú, Salto de São José, São Pedro e São Paulo e Jardim Celani), com comparativo visual **Antes (Sem PO) vs. Depois (Otimizado)** lado a lado.
- **Três Métodos Comparados no Próprio Código (`cvrp_engine.py`):**
  1. **Despacho Empírico (Baseline Sem PO):** Agrupamento por ordem de chegada dos pedidos.
  2. **Heurística Clássica de Clarke & Wright (1964) + Busca Local (`2-Opt`, `Relocate` e `Swap`):** Execução em menos de 1 ms com log passo a passo das economias $s_{ij} = d_{0i} + d_{0j} - d_{ij}$.
  3. **Otimização Exata Global (`Held-Karp` + `Set Partitioning Branch-and-Bound`):** Comprova matematicamente a solução ótima global para até 14 pontos.
- **Três Estudos de Caso Locais Pré-Carregados (`cases.py`):**
  1. **Distribuidora TietêBebidas — Salto/SP (Caso Principal dos Slides):** 12 comércios nos bairros de Salto atendidos por 3 VUCs saindo do Distrito Industrial do Lageado (**-40,2% de distância**).
  2. **Rede Municipal de Saúde — Prefeitura de Salto/SP:** Abastecimento do Hospital Municipal Monte Serrat e 9 Clínicas/UBSs a partir da Vila Nova (**-43,7% de distância**).
  3. **E-Commerce Eixo SP-075 — Salto, Itu e Indaiatuba/SP:** Operação regional com 18 entregas expressas ao longo da Rodovia Santos Dumont.

---

## ▶️ Como Executar o Programa

### Atalho Rápido (Windows)
Dê um **duplo clique** em **`executar.bat`**. O sistema abrirá automaticamente no navegador padrão.

### Via Terminal
```powershell
.\.venv\Scripts\streamlit run app.py
```

### Rodar Testes Automatizados
```powershell
.\.venv\Scripts\pytest -v
```

### Regerar os Slides PowerPoint (`.pptx`)
```powershell
.\.venv\Scripts\python gerar_slides.py
```
