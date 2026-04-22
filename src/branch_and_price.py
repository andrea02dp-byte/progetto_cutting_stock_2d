import pulp

def run_branch_and_price(plates, pieces, patterns):
    # Creazione del problema
    mip_model = pulp.LpProblem("Final_MIP_Robust", pulp.LpMinimize)

    # 1. Variabili decisionali INTERE (quante volte usare ogni schema)
    x = [pulp.LpVariable(f"x_final_{p}", lowBound=0, cat='Integer') for p in range(len(patterns))]

    # 2. Variabili di SLACK (per gestire l'eventuale impossibilità di soddisfare tutta la domanda)
    # Le rendiamo intere così sappiamo esattamente quanti PEZZI mancano
    slack = [pulp.LpVariable(f"slack_{i}", lowBound=0, cat='Integer') for i in range(len(pieces))]

    # 3. OBIETTIVO
    # Minimizziamo il numero di lastre + una penalità altissima per ogni pezzo non tagliato
    BIG_M = 1000000 
    mip_model += pulp.lpSum(x) + pulp.lpSum(slack[i] * BIG_M for i in range(len(pieces)))

    # 4. VINCOLI DI DOMANDA (con slack)
    for i, piece in enumerate(pieces):
        # Somma (utilizzo_pattern * quanti_pezzi_i_nel_pattern) + pezzi_mancanti >= domanda
        mip_model += pulp.lpSum(x[p] * patterns[p].get_count(i) for p in range(len(patterns))) + slack[i] >= piece.demand

    # 5. VINCOLI DI CAPACITÀ LASTRE
    for plate in plates:
        mip_model += pulp.lpSum(x[p] for p in range(len(patterns)) if patterns[p].plate_id == plate.id) <= plate.quantity

    # Risoluzione
    mip_model.solve(pulp.PULP_CBC_CMD(msg=0))

    # Controllo stato
    status = pulp.LpStatus[mip_model.status]
    
    if status == "Optimal":
        # Controlliamo se ci sono pezzi non tagliati
        mancanti = sum(pulp.value(slack[i]) for i in range(len(pieces)))
        if mancanti > 0:
            print(f"\n⚠️ ATTENZIONE: Mancano all'appello {mancanti:.0f} pezzi perché il magazzino è insufficiente.")
            for i, piece in enumerate(pieces):
                val = pulp.value(slack[i])
                if val > 0:
                    print(f"   - Pezzo {piece.id}: {val:.0f} unità non tagliate")
        
        # Restituiamo il dizionario dei pattern usati
        solution = {p: int(pulp.value(x[p])) for p in range(len(patterns)) if pulp.value(x[p]) > 1e-5}
        return solution
    else:
        print(f"Errore critico del solver: {status}")
        return None