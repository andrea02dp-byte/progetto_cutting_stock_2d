from src.utils import preprocess_data, plot_solution, export_solution_to_pdf, seconds_to_hours_minutes
import pulp
import os
import sys
from datetime import datetime



# --- 1. FIX PER IL CARICAMENTO DELLE DLL ---
if os.name == 'nt':
    mingw_bin = r"C:\msys64\ucrt64\bin"
    if os.path.exists(mingw_bin):
        os.add_dll_directory(mingw_bin)

# --- 2. IMPORT ---
try:
    from src.cpp import pricing_cpp
except ImportError as e:
    print(f"Errore critico nel caricamento del modulo C++: {e}")
    sys.exit(1)

from src.models import Piece, Plate, Pattern
from src.utils import preprocess_data, plot_solution
from src.master_lp import generate_initial_patterns, solve_master_lp
from src.branch_and_price import run_branch_and_price

def get_pattern_hash(pieces_dict):
    """Crea una firma univoca del pattern basata sul dizionario dei pezzi."""
    # Ordiniamo per ID pezzo per garantire che lo stesso pattern abbia sempre lo stesso hash
    sorted_items = sorted(pieces_dict.items())
    return str(sorted_items)

def get_test_cases():
    return {

        # 🔥 1. Produzione realistica ma degenerata
        "realistic_heavy": {
            "plates": [
                Plate(id=0, width=2800, height=2070, quantity=80),
                Plate(id=1, width=2500, height=1250, quantity=120),
            ],
            "pieces": [
                Piece(id=0, width=598, height=402, demand=200),
                Piece(id=1, width=600, height=400, demand=200),
                Piece(id=2, width=602, height=398, demand=200),

                Piece(id=3, width=800, height=600, demand=150),
                Piece(id=4, width=750, height=500, demand=180),

                Piece(id=5, width=2700, height=120, demand=120),
                Piece(id=6, width=2400, height=100, demand=150),

                Piece(id=7, width=200, height=150, demand=60),
            ],
        },

        # 🔥 2. Simmetria tossica
        "symmetry_hell": {
            "plates": [
                Plate(id=0, width=3000, height=1500, quantity=100),
            ],
            "pieces": [
                *[
                    Piece(id=i, width=1000 + d, height=500 + d, demand=80)
                    for i, d in enumerate([-2, -1, 0, 1, 2])
                ],

                *[
                    Piece(id=10+i, width=500 + d, height=500 - d, demand=120)
                    for i, d in enumerate([-10, -5, 0, 5, 10])
                ],

                Piece(id=30, width=2900, height=80, demand=150),
                Piece(id=31, width=1500, height=90, demand=150),

                *[
                    Piece(id=40+i, width=100+i, height=100+i, demand=200)
                    for i in range(10)
                ],
            ],
        },

        # 🔥 3. DP killer (memoria + tempo)
        "dp_killer": {
            "plates": [
                Plate(id=0, width=6000, height=3000, quantity=30),
            ],
            "pieces": [
                Piece(id=0, width=1499, height=751, demand=100),
                Piece(id=1, width=1500, height=750, demand=100),
                Piece(id=2, width=1501, height=749, demand=100),

                Piece(id=3, width=5900, height=11, demand=200),
                Piece(id=4, width=11, height=2900, demand=200),

                Piece(id=5, width=400, height=300, demand=300),
                Piece(id=6, width=600, height=200, demand=300),

                *[
                    Piece(id=10+i, width=50+i, height=50+i, demand=400)
                    for i in range(20)
                ],
            ],
        },

        # 🔥 4. Infeasible realistico (non ovvio)
        "infeasible_realistic": {
            "plates": [
                Plate(id=0, width=2500, height=1250, quantity=20),
                Plate(id=1, width=1800, height=900, quantity=30),
            ],
            "pieces": [
                Piece(id=0, width=2400, height=1200, demand=25),
                Piece(id=1, width=800, height=600, demand=200),
                Piece(id=2, width=300, height=200, demand=800),
            ],
        },

        # 🔥 5. Inferno industriale (il più pesante)
        "industrial_nightmare": {
            "plates": [
                Plate(id=0, width=2800, height=2070, quantity=150),
                Plate(id=1, width=2500, height=1250, quantity=200),
                Plate(id=2, width=3100, height=1600, quantity=100),
            ],
            "pieces": [
                # 🔴 grandi incompatibili
                *[
                    Piece(id=i, width=1200 + i*10, height=800 + i*5, demand=80)
                    for i in range(10)
                ],

                # 🟠 medi
                *[
                    Piece(id=20+i, width=400 + i*5, height=300 + i*3, demand=150)
                    for i in range(20)
                ],

                # 🟡 listelli
                *[
                    Piece(id=50+i, width=2000 + i*50, height=100 + i*2, demand=120)
                    for i in range(10)
                ],

                # 🔵 piccoli
                *[
                    Piece(id=70+i, width=100 + i, height=80 + i, demand=200)
                    for i in range(15)
                ],
            ],
        },
    }

def main():
    t1 = datetime.now()

    tests = get_test_cases()

    selected_test = "industrial_nightmare"  

    raw_plates = tests[selected_test]["plates"]
    raw_pieces = tests[selected_test]["pieces"]

    plates, pieces = preprocess_data(raw_plates, raw_pieces)
    patterns = generate_initial_patterns(plates, pieces)
    # Inizializziamo il set dei pattern già visti usando l'attributo corretto .pieces
    seen_pattern_hashes = {get_pattern_hash(p.pieces) for p in patterns}

    # --- 2. CICLO DI COLUMN GENERATION ---
    print("\n--- Inizio Column Generation (C++ Direct) ---")
    iteration = 0
    while True:
        iteration += 1
        
        # Risolvi Master LP
        prob, x_vars, status, duals = solve_master_lp(plates, pieces, patterns)
        if status != "Optimal": 
            print(f"Master LP non ottimale. Stato: {status}")
            break
        
        current_obj = pulp.value(prob.objective)
        
        best_pattern_this_iter = None
        best_rc = float('inf')
        current_hash = None

        # Prepariamo i pezzi con i duali per il pricing
        cpp_pieces = [
            pricing_cpp.Piece(p.id, p.w, p.h, duals[i]) 
            for i, p in enumerate(pieces)
        ]

        for plate in plates:
            # Chiamata alla funzione C++
            max_val_duale, pieces_used = pricing_cpp.solve_pricing(plate.w, plate.h, cpp_pieces)
            
            # Calcolo Reduced Cost (RC = Costo - Valore Duale)
            rc = 1.0 - max_val_duale
            
            if rc < best_rc:
                p_hash = get_pattern_hash(pieces_used)
                # Verifichiamo che il pattern non sia già presente per evitare cicli infiniti
                if p_hash not in seen_pattern_hashes:
                    best_rc = rc
                    # Usiamo il nome argomento pieces_dict come definito nel tuo __init__
                    best_pattern_this_iter = Pattern(plate_id=plate.id, pieces_dict=pieces_used)
                    current_hash = p_hash

        print(f"Iterazione {iteration:02d} | Obiettivo LP: {current_obj:.4f} | Miglior RC: {best_rc:.4f}")

        # Condizione di stop: nessun pattern utile o pattern già visto
        RC_THRESHOLD = -0.0001

        if best_pattern_this_iter is None or best_rc >= RC_THRESHOLD:
            print("Stopping: reduced cost too small")
            break
        
        patterns.append(best_pattern_this_iter)
        seen_pattern_hashes.add(current_hash)

    # --- 3. RISOLUZIONE FINALE (MIP) ---
    print("\n--- Risoluzione MIP Finale ---")
    final_solution = run_branch_and_price(plates, pieces, patterns)
    t = datetime.now() - t1

    hours, minutes = seconds_to_hours_minutes (t.total_seconds())

    print("Tempo trascorso:", hours, " ore, ", minutes, " minuti, ", t.total_seconds() % 60, " secondi\n")


    if final_solution:
        total_plates = sum(final_solution.values())
        
        print(f"\n✅ SOLUZIONE TROVATA: {total_plates:.0f} lastre.\n")

        print("--- DETTAGLIO PATTERN UTILIZZATI ---")
        for p_idx, qty in final_solution.items():
            # Usiamo una piccola tolleranza per i valori float
            if qty < 1e-5:
                continue

            pattern = patterns[p_idx]
            # Cerchiamo l'oggetto Plate originale per stamparne le dimensioni
            plate_info = next((pl for pl in plates if pl.id == pattern.plate_id), None)
            dim_str = f"({plate_info.w}x{plate_info.h})" if plate_info else ""
            
            print(f"\nPattern {p_idx} [Lastra {pattern.plate_id} {dim_str}] usato {qty:.0f} volte:")
            
            for piece_id, count in pattern.pieces.items():
                if count > 0:
                    print(f"   - Pezzo {piece_id}: {count} unità")

        
        
        export_solution_to_pdf(plates, pieces, patterns, final_solution, hours, minutes, t.total_seconds())
        plot_solution(plates, pieces, patterns, final_solution)

if __name__ == "__main__":
    main()