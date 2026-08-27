import pulp
from .models import Pattern

def generate_initial_patterns(plates, pieces):
    #Generazione dei pattern iniziali.
   
    patterns = []
    for plate in plates:
        for i_idx, piece in enumerate(pieces):
            if piece.w <= plate.w and piece.h <= plate.h:
                new_pattern = Pattern(plate_id=plate.id, pieces_dict={piece.id: 1})
                patterns.append(new_pattern)
    return patterns

def solve_master_lp(plates, pieces, patterns):
    #Restricted Master Problem con le variabili di slack.
    #Evita l'Infeasibility tagliando il massimo possibile.
    
    # 1. Inizializzazione (Minimizziamo costi + penalità)
    prob = pulp.LpProblem("Master_LP", pulp.LpMinimize)

    # 2. Variabili decisionali: x[p] quante volte usiamo il pattern p
    x = [pulp.LpVariable(f"x_{p}", lowBound=0) for p in range(len(patterns))]

    #SLACK VARIABLES ---
    # s[i] rappresenta quanti pezzi del tipo 'i' NON siamo riusciti a tagliare.
    # Il limite superiore è la domanda stessa del pezzo.
    s = [pulp.LpVariable(f"slack_{i}", lowBound=0, upBound=pieces[i].demand) for i in range(len(pieces))]

    #Funzione Obiettivo: 
    # Minimizzare (Lastre Usate) + (Pezzi Mancanti * Grande Penalità)
    # Usiamo 10000 così il solver preferirà usare una lastra in più piuttosto che lasciare un pezzo.
    penalty = 10000
    prob += pulp.lpSum(x) + pulp.lpSum(s[i] * penalty for i in range(len(pieces))), "Total_Cost"

    # Vincoli di Domanda (MODIFICATI)
    # Prodotti + Mancanti >= Domanda
    demand_constrs_names = []
    for i, piece in enumerate(pieces):
        name = f"demand_piece_{piece.id}"
        # Somma dei pezzi nei pattern + lo scarto (slack) deve coprire la domanda
        prob += pulp.lpSum(x[p] * patterns[p].get_count(piece.id) for p in range(len(patterns))) + s[i] >= piece.demand, name
        demand_constrs_names.append(name)

    # Vincoli di Capacità delle lastre (Magazzino)
    for plate in plates:
        prob += pulp.lpSum(x[p] for p in range(len(patterns)) if patterns[p].plate_id == plate.id) <= plate.quantity, f"cap_{plate.id}"

    # Risoluzione
    prob.solve(pulp.PULP_CBC_CMD(msg=0))
    status = pulp.LpStatus[prob.status]

    # Con le slack, lo stato sarà QUASI SEMPRE "Optimal" anche se il magazzino è vuoto
    if status != "Optimal":
        return None, None, status, None

    # Estrazione dei Valori Duali
    #se un pezzo viene soddisfatto tramite la Slack (pezzo mancante), 
    # il suo valore duale sarà esattamente uguale alla penalità (10000).
    duals = [prob.constraints[name].pi for name in demand_constrs_names]

    return prob, x, status, duals