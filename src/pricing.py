
from .models import Pattern

def solve_pricing(plates, pieces, duals):
    """
    Punto 4: Pricing Problem (Generazione di nuove colonne).
    Risolve un 2D Knapsack per ogni tipo di lastra usando i duali come 'prezzi'.
    """
    best_overall_pattern = None
    best_overall_rc = -1e-6  # Tolleranza per numeri floating point

    for plate in plates:
        W, H = plate.w, plate.h
        
        # dp[w][h] = massimo valore duale ottenibile in un rettangolo w x h
        dp = [[0.0 for _ in range(H + 1)] for _ in range(W + 1)]
        
        # keep[w][h] memorizza la scelta fatta per il backtracking:
        # ('PIECE', index) oppure ('V_CUT', x_coord) oppure ('H_CUT', y_coord)
        keep = [[None for _ in range(H + 1)] for _ in range(W + 1)]

        # Riempimento della tabella DP
        for w in range(1, W + 1):
            for h in range(1, H + 1):
                # 1. Possibilità: Inserire un pezzo (se ci sta perfettamente)
                for i, p in enumerate(pieces):
                    if p.w <= w and p.h <= h:
                        if duals[i] > dp[w][h]:
                            dp[w][h] = duals[i]
                            keep[w][h] = ('PIECE', i)

                # 2. Possibilità: Taglio Verticale (divide in due rettangoli: i x h e (w-i) x h)
                for i in range(1, (w // 2) + 1):
                    val = dp[i][h] + dp[w - i][h]
                    if val > dp[w][h]:
                        dp[w][h] = val
                        keep[w][h] = ('V_CUT', i)

                # 3. Possibilità: Taglio Orizzontale (divide in w x j e w x (h-j))
                for j in range(1, (h // 2) + 1):
                    val = dp[w][j] + dp[w][h - j]
                    if val > dp[w][h]:
                        dp[w][h] = val
                        keep[w][h] = ('H_CUT', j)

        # Calcolo del Reduced Cost (RC = Costo Lastra - Valore Duale Totale)
        # Il costo di usare una lastra nel Master è 1.
        current_rc = 1.0 - dp[W][H]

        if current_rc < best_overall_rc:
            # Abbiamo trovato un pattern che migliora la soluzione!
            # Eseguiamo il backtracking per contare i pezzi
            piece_counts = {}
            
            def backtrack(curr_w, curr_h):
                decision = keep[curr_w][curr_h]
                if decision is None:
                    return
                
                msg, val = decision
                if msg == 'PIECE':
                    piece_counts[val] = piece_counts.get(val, 0) + 1
                elif msg == 'V_CUT':
                    backtrack(val, curr_h)
                    backtrack(curr_w - val, curr_h)
                elif msg == 'H_CUT':
                    backtrack(curr_w, val)
                    backtrack(curr_w, curr_h - val)

            backtrack(W, H)
            
            best_overall_rc = current_rc
            best_overall_pattern = Pattern(plate_id=plate.id, pieces_dict=piece_counts)

    return best_overall_pattern, best_overall_rc